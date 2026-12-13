"""Gom danh sách app và chụp số liệu hằng ngày.

Một lần chạy:
  1. Tìm theo từ khóa ở mọi quốc gia  -> ứng viên
  2. Lấy chi tiết (1 yêu cầu/app):  app mới + app đến hạn chụp số liệu
     - lưu thông tin app + số liệu hôm nay
     - đọc link "app liên quan" trên trang -> mở rộng danh sách
  3. App trẻ tăng nhanh -> đọc thêm trang nhà phát triển
"""
import logging
import re
import urllib.parse
import zlib
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import date, datetime, timedelta

from google_play_scraper import search
from google_play_scraper.features.app import parse_dom

import config
import db
import net

log = logging.getLogger("collect")
LINK_RE = re.compile(r"/store/apps/details\?id=([\w.]+)")


# ---------- tiện ích ----------

def load_keywords(path=config.KEYWORDS_FILE):
    all_countries = [c for c, _ in config.COUNTRIES]
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "@" in line:
            kw, cs = line.rsplit("@", 1)
            countries = [c.strip() for c in cs.split(",") if c.strip()]
        else:
            kw, countries = line, all_countries
        out.append((kw.strip(), countries))
    return out


def parse_released(s):
    if not s:
        return None
    for fmt in ("%b %d, %Y", "%d %b %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def detail_url(app_id, with_country=True):
    q = {"id": app_id, "hl": config.DETAIL_LANG}
    if with_country:
        q["gl"] = config.DETAIL_COUNTRY
    return "https://play.google.com/store/apps/details?" + urllib.parse.urlencode(q)


def dev_url(developer_id):
    if developer_id and developer_id.isdigit():
        return f"https://play.google.com/store/apps/dev?id={developer_id}&hl=en&gl=us"
    # developerId dạng tên đã mã hóa sẵn (khoảng trắng = "+"), giữ nguyên dấu +
    name = urllib.parse.quote(developer_id or "", safe="+")
    return f"https://play.google.com/store/apps/developer?id={name}&hl=en&gl=us"


# ---------- các bước gọi mạng (chạy trong luồng phụ) ----------

def fetch_detail(app_id):
    """Trả về (dữ liệu app, các link app khác) hoặc None nếu app không còn."""
    for with_country in (True, False):
        url = detail_url(app_id, with_country)
        try:
            html = net.get(url)
        except net.NotFound:
            continue
        d = parse_dom(dom=html, app_id=app_id, url=url)
        if not d.get("title"):
            return None
        if with_country:
            d["_us_status"] = store_status(html)
        links = sorted(set(LINK_RE.findall(html)) - {app_id})
        return d, links
    return None


INSTALL_RE = re.compile(r'aria-label="(Install|Pre-register|Buy[^"]*|\$[\d.,]+[^"]*)"')


def store_status(html):
    """Trạng thái app ở quốc gia của trang: ok / pre (đăng ký trước) / no (không phát hành ở đây)."""
    # Nút cài có 2 kiểu markup: aria-label="Install" hoặc <span>Install</span>; app có offer thì có itemprop="price"
    if re.search(r'(aria-label="Pre-register"|>Pre-register<)', html):
        return "pre"
    if INSTALL_RE.search(html) or re.search(r'>(Install|Buy|\$[\d.,]+)</span>', html) or 'itemprop="price"' in html:
        return "ok"
    return "no"


def fetch_dev_links(developer_id):
    html = net.get(dev_url(developer_id))
    return sorted(set(LINK_RE.findall(html)))


def do_search(kw, country, lang):
    res = net.call(search, kw, lang=lang, country=country, n_hits=config.SEARCH_HITS,
                   bucket="search")
    return [r["appId"] for r in res if r.get("appId")]


# ---------- quy trình ----------

def due_for_snapshot(con):
    """App đã biết cần chụp số liệu hôm nay."""
    t = date.today()
    young_cut = (t - timedelta(days=config.YOUNG_MAX_DAYS)).isoformat()
    old_cut = (t - timedelta(days=config.OLD_SNAPSHOT_EVERY_DAYS)).isoformat()
    # App không có ngày ra mắt trên Play (thường là app rất cũ) được coi là app cũ.
    rows = con.execute(
        """SELECT a.app_id, a.depth FROM apps a
           LEFT JOIN (SELECT app_id, MAX(day) last FROM snapshots GROUP BY app_id) s
                  ON s.app_id = a.app_id
           WHERE a.unavailable = 0
             AND (s.last IS NULL OR s.last < ?)
             AND (a.released >= ? OR s.last IS NULL OR s.last <= ?)""",
        (db.today(), young_cut, old_cut),
    ).fetchall()
    return [(r["app_id"], r["depth"] or 0) for r in rows]


def todays_keywords(kws, all_keywords=False):
    """Chia từ khóa thành SEARCH_ROTATE_DAYS nhóm, mỗi ngày tìm một nhóm (để Google không chặn)."""
    n = config.SEARCH_ROTATE_DAYS
    if all_keywords or n <= 1:
        return kws
    slot = date.today().toordinal() % n
    return [(kw, cs) for kw, cs in kws if zlib.crc32(kw.encode("utf-8")) % n == slot]


def run(max_keywords=None, countries=None, max_new=None, skip_search=False, all_keywords=False):
    con = db.connect()
    started = datetime.now().isoformat(timespec="seconds")
    max_new = max_new or config.MAX_NEW_APPS_PER_RUN
    lang_of = dict(config.COUNTRIES)
    known = db.known_ids(con)
    log.info("Bắt đầu. Đã biết %d app.", len(known))

    # 1. Tìm theo từ khóa
    candidates = {}  # app_id -> (found_via, depth)
    if not skip_search:
        kws = load_keywords()[:max_keywords] if max_keywords else load_keywords()
        kws = todays_keywords(kws, all_keywords or not known)  # lần chạy đầu: tìm hết
        jobs = [(kw, c) for kw, cs in kws for c in cs
                if c in lang_of and (not countries or c in countries)]
        log.info("Tìm kiếm: %d lượt (%d từ khóa).", len(jobs), len(kws))
        with ThreadPoolExecutor(config.WORKERS) as ex:
            futs = {ex.submit(do_search, kw, c, lang_of[c]): (kw, c) for kw, c in jobs}
            done_n = 0
            for f in futs:
                kw, c = futs[f]
                try:
                    ids = f.result()
                except Exception as e:
                    log.warning("Tìm '%s'@%s lỗi: %r", kw, c, e)
                    continue
                con.executemany(
                    "INSERT OR REPLACE INTO search_hits VALUES (?,?,?,?,?)",
                    [(db.today(), kw, c, i + 1, a) for i, a in enumerate(ids)])
                for a in ids:
                    candidates.setdefault(a, (f"search:{kw}@{c}", 0))
                done_n += 1
                if done_n % 100 == 0:
                    con.commit()
                    log.info("  ... %d/%d lượt tìm, %d ứng viên", done_n, len(jobs), len(candidates))
        con.commit()
        log.info("Tìm xong: %d app ứng viên, %d app mới.",
                 len(candidates), len(set(candidates) - known))

    # 2. Hàng đợi lấy chi tiết
    queue = []
    queued = set()

    def enqueue(app_id, via, depth):
        if app_id in queued:
            return 0
        queued.add(app_id)
        queue.append((app_id, via, depth))
        return 1

    for app_id, depth in due_for_snapshot(con):
        enqueue(app_id, "due", depth)
    n_due = len(queue)
    for app_id, (via, depth) in candidates.items():
        if app_id not in known:
            enqueue(app_id, via, depth)
    log.info("Cần lấy chi tiết: %d đến hạn + %d mới.", n_due, len(queue) - n_due)

    new_apps = snapshots = last_log = expanded = 0
    dev_done = {r[0] for r in con.execute("SELECT DISTINCT app_id FROM related WHERE kind='dev'")}
    t0 = datetime.now()

    with ThreadPoolExecutor(config.WORKERS) as ex:
        pending = {}

        def fill():
            while queue and len(pending) < config.WORKERS * 3:
                app_id, via, depth = queue.pop(0)
                pending[ex.submit(fetch_detail, app_id)] = ("detail", app_id, via, depth)

        fill()
        while pending:
            done, _ = wait(pending, return_when=FIRST_COMPLETED)
            for f in done:
                kind, app_id, via, depth = pending.pop(f)
                try:
                    res = f.result()
                except Exception as e:
                    log.warning("%s %s lỗi: %r", kind, app_id, e)
                    continue

                if kind == "dev":
                    db.add_related(con, app_id, res, "dev")
                    for r in res:
                        if r not in known and expanded < max_new:
                            expanded += enqueue(r, f"dev:{app_id}", depth + 1)
                    continue

                if res is None:
                    con.execute("UPDATE apps SET unavailable=1 WHERE app_id=?", (app_id,))
                    continue
                d, links = res
                rel = parse_released(d.get("released"))
                is_new = app_id not in known
                db.upsert_app(con, d, rel.isoformat() if rel else None, via, depth)
                db.insert_snapshot(con, d)
                db.add_related(con, app_id, links, "related")
                snapshots += 1
                if is_new:
                    known.add(app_id)
                    new_apps += 1

                age = (date.today() - rel).days if rel else None
                young = age is not None and age <= config.YOUNG_MAX_DAYS
                expand_young = age is not None and age <= config.EXPAND_MAX_DAYS
                # Mở rộng danh sách (lấy cả app tương tự để đếm đối thủ)
                if depth < config.MAX_DEPTH and (
                        (expand_young and config.EXPAND_FROM_YOUNG)
                        or (is_new and depth < config.EXPAND_FROM_OLD_DEPTH)):
                    for r in links:
                        if r not in known and expanded < max_new:
                            expanded += enqueue(r, f"related:{app_id}", depth + 1)
                # App trẻ tăng nhanh -> xem trang nhà phát triển
                inst = d.get("realInstalls") or 0
                if (young and app_id not in dev_done and d.get("developerId")
                        and inst / max(age, 1) >= config.DEV_PAGE_MIN_INSTALLS_PER_DAY):
                    dev_done.add(app_id)
                    pending[ex.submit(fetch_dev_links, d["developerId"])] = ("dev", app_id, via, depth)

            if snapshots - last_log >= 200:
                last_log = snapshots
                con.commit()
                rate = snapshots / max((datetime.now() - t0).total_seconds(), 1)
                log.info("  ... %d app đã lấy (%d mới), còn %d trong hàng đợi, %.1f app/giây, lỗi %d",
                         snapshots, new_apps, len(queue) + len(pending), rate, net.stats.errors)
            fill()

    con.commit()
    s = net.stats
    notes = (f"rate_limited={s.rate_limited}; avg_req_sec="
             f"{(s.seconds / s.requests if s.requests else 0):.2f}")
    con.execute(
        "INSERT INTO runs (started, finished, requests, errors, new_apps, snapshots, notes)"
        " VALUES (?,?,?,?,?,?,?)",
        (started, datetime.now().isoformat(timespec="seconds"), s.requests, s.errors,
         new_apps, snapshots, notes))
    con.commit()
    log.info("Xong: %d yêu cầu, %d lỗi (%d bị hạn chế), %d app mới, %d số liệu.",
             s.requests, s.errors, s.rate_limited, new_apps, snapshots)
    return con
