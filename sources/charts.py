"""Top chart hằng ngày: Google Play (top miễn phí / doanh thu cao) và App Store (RSS công khai của Apple),
và đối chiếu "hit iPhone chưa có bản Android".

Google Play: dùng cùng yêu cầu `vyAe2` mà trang Play gọi (mẫu lấy từ thư viện mã nguồn mở
google-play-scraper của facundoolano, giấy phép MIT) — không cần tài khoản.
App Store: https://itunes.apple.com/{nước}/rss/{chart}/limit=200[/genre=6014]/json — công khai.
"""
import json
import logging
import re
import urllib.parse
import urllib.request
from pathlib import Path

import config
import db
import net

log = logging.getLogger("charts")

PLAY_CHARTS = {"topselling_free": "Top miễn phí", "topgrossing": "Doanh thu cao"}
PLAY_CATS_ALL = ["APPLICATION", "GAME"]        # mọi quốc gia
PLAY_CATS_US = ["PRODUCTIVITY", "TOOLS", "LIFESTYLE", "HEALTH_AND_FITNESS", "EDUCATION",
                "PERSONALIZATION", "PHOTOGRAPHY", "ENTERTAINMENT", "FINANCE", "MUSIC_AND_AUDIO"]
IOS_CHARTS = {"topfreeapplications": "Top miễn phí", "topgrossingapplications": "Doanh thu cao",
              "newfreeapplications": "Mới (miễn phí)"}
IOS_GENRES = {"": "Tất cả", "6014": "Game"}
CHART_LABEL = {**PLAY_CHARTS, **IOS_CHARTS}
BODY = (Path(__file__).with_name("play_chart_body.txt")).read_text(encoding="utf-8")
PLAY_URL = ("https://play.google.com/_/PlayStoreUi/data/batchexecute?rpcids=vyAe2&source-path=%2Fstore%2Fapps"
            "&authuser=0&soc-app=121&soc-platform=1&soc-device=1&rt=c&hl=en&gl={gl}")
SCHEMA = """
CREATE TABLE IF NOT EXISTS charts (
    store TEXT, country TEXT, chart TEXT, category TEXT, day TEXT, rank INTEGER,
    app_id TEXT, title TEXT, developer TEXT, genre TEXT, icon TEXT, url TEXT, released TEXT,
    PRIMARY KEY (store, country, chart, category, day, rank)
);
CREATE INDEX IF NOT EXISTS idx_charts_app ON charts(app_id);
CREATE INDEX IF NOT EXISTS idx_charts_day ON charts(day);
CREATE TABLE IF NOT EXISTS ios_android (
    ios_id TEXT PRIMARY KEY, title TEXT, developer TEXT, android_id TEXT, method TEXT, checked TEXT
);
"""


def ensure(con):
    con.executescript(SCHEMA)


def _post(url, body):
    net.wait_turn("search")
    req = urllib.request.Request(url, data=body.encode(), headers={
        "User-Agent": net.UA, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
    with urllib.request.urlopen(req, timeout=config.TIMEOUT_SEC) as r:
        return r.read().decode("utf-8")


def _at(x, *path):
    for p in path:
        try:
            x = x[p]
        except (IndexError, KeyError, TypeError):
            return None
    return x


def play_chart(chart, category, gl, num=200):
    body = BODY.replace("${num}", str(num)).replace("${collection}", chart).replace("${category}", category)
    last = None
    for attempt in range(config.MAX_RETRIES):
        try:
            txt = _post(PLAY_URL.format(gl=gl), body)
            obj = json.loads(json.loads(txt.split("\n")[3])[0][2])
            items = _at(obj, 0, 1, 0, 28, 0) or []
            return [dict(rank=i + 1, app_id=_at(it, 0, 0, 0), title=_at(it, 0, 3), developer=_at(it, 0, 14),
                         icon=_at(it, 0, 1, 3, 2), genre=None, released=None,
                         url=f"https://play.google.com/store/apps/details?id={_at(it, 0, 0, 0)}")
                    for i, it in enumerate(items) if _at(it, 0, 0, 0)]
        except Exception as e:
            last = e
            net.pause_all(config.BACKOFF_BASE_SEC * (attempt + 1))
    raise last


def ios_chart(chart, genre, cc, num=200):
    url = f"https://itunes.apple.com/{cc}/rss/{chart}/limit={num}" + (f"/genre={genre}" if genre else "") + "/json"
    j = json.loads(net.get(url))
    out = []
    for i, e in enumerate(j.get("feed", {}).get("entry", []) or []):
        imgs = e.get("im:image") or [{}]
        out.append(dict(rank=i + 1, app_id=e["id"]["attributes"]["im:id"], title=e["im:name"]["label"],
                        developer=e.get("im:artist", {}).get("label"),
                        genre=e.get("category", {}).get("attributes", {}).get("label"),
                        icon=imgs[-1].get("label"), url=e["id"]["label"].split("?")[0],
                        released=(e.get("im:releaseDate", {}).get("label") or "")[:10] or None))
    return out


def _save(con, store, cc, chart, cat, rows):
    day = db.today()
    con.execute("DELETE FROM charts WHERE store=? AND country=? AND chart=? AND category=? AND day=?",
                (store, cc, chart, cat, day))
    con.executemany("""INSERT INTO charts VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    [(store, cc, chart, cat, day, r["rank"], r["app_id"], r["title"], r["developer"], r["genre"],
                      r["icon"], r["url"], r["released"]) for r in rows])
    con.commit()
    return len(rows)


def collect_all(con, countries=None, new_limit=300):
    """Thu chart cả 2 cửa hàng. Trả về (số dòng, lỗi)."""
    ensure(con)
    countries = countries or [c for c, _ in config.COUNTRIES]
    n, errors = 0, []
    for cc in countries:
        cats = PLAY_CATS_ALL + (PLAY_CATS_US if cc == "us" else [])
        for cat in cats:
            for chart in PLAY_CHARTS:
                try:
                    n += _save(con, "play", cc, chart, cat, play_chart(chart, cat, cc))
                except Exception as e:
                    errors.append(f"play {cc} {chart} {cat}: {e!r}")
        for chart in IOS_CHARTS:
            for g in IOS_GENRES:
                if g and chart == "newfreeapplications":
                    continue  # RSS "mới" bỏ qua bộ lọc thể loại -> trùng với "Tất cả"
                try:
                    n += _save(con, "ios", cc, chart, g or "ALL", ios_chart(chart, g, cc))
                except Exception as e:
                    errors.append(f"ios {cc} {chart} {g}: {e!r}")
    log.info("Chart: %d dòng, %d lỗi", n, len(errors))
    for e in errors[:5]:
        log.warning(e)
    added = add_new_play_apps(con, new_limit)
    return n, errors, added


def add_new_play_apps(con, limit):
    """App trong chart Play mà chưa có dữ liệu -> lấy chi tiết (thêm nguồn phát hiện app mới)."""
    import collect
    from concurrent.futures import ThreadPoolExecutor
    ids = [r[0] for r in con.execute(
        """SELECT DISTINCT c.app_id FROM charts c LEFT JOIN apps a ON a.app_id = c.app_id
           WHERE c.store='play' AND c.day = ? AND a.app_id IS NULL LIMIT ?""", (db.today(), limit))]

    def get(a):
        try:
            return a, collect.fetch_detail(a)
        except Exception:
            return a, None
    done = 0
    with ThreadPoolExecutor(config.WORKERS) as ex:
        for a, r in ex.map(get, ids):
            if not r:
                continue
            d, links = r
            rel = collect.parse_released(d.get("released"))
            db.upsert_app(con, d, rel.isoformat() if rel else None, "chart", 0)
            db.insert_snapshot(con, d)
            db.add_related(con, a, links, "related")
            done += 1
            if done % 20 == 0:
                con.commit()   # lưu từng đợt để dashboard không bị chờ khóa ghi
    con.commit()
    log.info("Chart: thêm %d app Play mới từ chart", done)
    return done


# ---------------------------------------------------------------- hit iOS chưa có Android

def _norm(s):
    s = (s or "").lower()
    s = re.split(r"\s[-–—:|]\s|:\s", s)[0]
    return re.sub(r"[^a-z0-9]", "", s)


def _norm_dev(s):
    s = re.sub(r"\b(inc|llc|ltd|limited|co|corp|corporation|gmbh|pte|games?|studios?|technology|technologies)\b\.?",
               "", (s or "").lower())
    return re.sub(r"[^a-z0-9]", "", s)


def _tokens(s):
    return {w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if len(w) > 1} - {"the", "app", "and", "for"}


def same_app(t1, d1, t2, d2, top=True):
    """Cùng một app trên 2 cửa hàng? (tên gần giống, ưu tiên khi cùng nhà phát triển)."""
    n1, n2 = _norm(t1), _norm(t2)
    if not n1 or not n2:
        return False
    if n1 == n2:
        return True
    f1, f2 = re.sub(r"[^a-z0-9]", "", (t1 or "").lower()), re.sub(r"[^a-z0-9]", "", (t2 or "").lower())
    contain = min(len(n1), len(n2)) >= 5 and (n1 in f2 or n2 in f1)
    a, b = _norm_dev(d1), _norm_dev(d2)
    dev = bool(a and b and (a in b or b in a or a[:5] == b[:5]))
    tk1, tk2 = _tokens(t1), _tokens(t2)
    jac = len(tk1 & tk2) / max(len(tk1 | tk2), 1)
    return (dev and (jac >= 0.3 or contain)) or (contain and top)


def match_android(con, limit=400, recheck_days=14):
    """Với app trong chart iOS (US), tìm bản Android: trước trong dữ liệu sẵn có, sau đó tìm trên Google Play."""
    from google_play_scraper import search
    ensure(con)
    rows = con.execute(
        """SELECT c.app_id, MAX(c.title) title, MAX(c.developer) dev FROM charts c
           LEFT JOIN ios_android m ON m.ios_id = c.app_id
           WHERE c.store='ios' AND c.country='us' AND c.day = (SELECT MAX(day) FROM charts WHERE store='ios')
             AND (m.ios_id IS NULL OR m.checked < date('now', ?))
           GROUP BY c.app_id LIMIT ?""", (f"-{recheck_days} days", limit)).fetchall()
    local = {}
    for a, t, d in con.execute("SELECT app_id, title, developer FROM apps"):
        local.setdefault(_norm(t), []).append((a, _norm_dev(d)))
    found = 0
    for ios_id, title, dev in rows:
        nt, nd = _norm(title), _norm_dev(dev)
        hit, method = None, None
        for a, d in local.get(nt, []):
            hit, method = a, "tên trùng (dữ liệu sẵn có)"
            if nd and d and (nd in d or d in nd):
                method = "tên + nhà phát triển (dữ liệu sẵn có)"
                break
        if not hit:
            try:
                res = net.call(search, title, lang="en", country="us", n_hits=10, bucket="search")
            except Exception as e:
                log.debug("search %s lỗi %r", title, e)
                continue
            for i, r in enumerate(res or []):
                if same_app(title, dev, r.get("title"), r.get("developer"), top=i < 3):
                    hit, method = r.get("appId"), "tìm trên Google Play"
                    break
        con.execute("INSERT OR REPLACE INTO ios_android VALUES (?,?,?,?,?,?)",
                    (ios_id, title, dev, hit, method or "không tìm thấy", db.today()))
        found += bool(hit)
        con.commit()
    log.info("iOS↔Android: kiểm tra %d app, %d có bản Android", len(rows), found)
    return len(rows), found
