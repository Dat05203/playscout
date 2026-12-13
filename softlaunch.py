"""Tìm app/game đang soft launch: chỉ phát hành ở một vài quốc gia.

Cách nhận biết: mở trang app trên Google Play theo từng quốc gia (gl=xx). Ở quốc gia app chưa phát hành,
trang không có nút "Install" (chỉ còn "Add to wishlist"); app đăng ký trước có nút "Pre-register".

    python softlaunch.py            # kiểm tra ứng viên (mặc định tối đa 300 app)
    python softlaunch.py --limit 50
"""
import argparse
import logging
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import collect
import config
import db
import net

log = logging.getLogger("softlaunch")

# Thị trường dùng để kiểm tra: tier 1 + các nước hay được chọn để soft launch
PANEL = ["us", "gb", "ca", "au", "de", "jp", "kr", "br", "in", "id", "ph", "vn"]
COUNTRY_NAMES = {"us": "Mỹ", "gb": "Anh", "ca": "Canada", "au": "Úc", "de": "Đức", "jp": "Nhật", "kr": "Hàn",
                 "br": "Brazil", "in": "Ấn Độ", "id": "Indonesia", "ph": "Philippines", "vn": "Việt Nam"}
RECHECK_DAYS = 7
MAX_AGE_DAYS = 365


def status_in(app_id, gl, with_html=False):
    url = f"https://play.google.com/store/apps/details?id={app_id}&hl=en&gl={gl}"
    try:
        html = net.get(url)
        s = collect.store_status(html)
    except net.NotFound:
        html, s = None, "no"
    except Exception as e:
        log.debug("%s %s lỗi: %r", app_id, gl, e)
        html, s = None, None
    return (s, html) if with_html else s


def check(app_id, known_us=None):
    """Trả về (dict quốc gia -> ok/pre/no, ngày phát hành lấy ở nước đầu tiên đã phát hành).
    Trang Play ở nước chưa phát hành không có ngày phát hành, nên phải lấy ở nước khác."""
    from google_play_scraper.features.app import parse_dom
    out, released = {}, None
    for gl in PANEL:
        if gl == "us" and known_us:
            out[gl] = known_us
            continue
        s, html = status_in(app_id, gl, with_html=True)
        if s:
            out[gl] = s
        if s == "ok" and released is None and html:
            try:
                released = collect.parse_released(parse_dom(dom=html, app_id=app_id, url="")
                                                   .get("released"))
            except Exception:
                pass
    return out, released


def encode(res):
    """Lưu dạng 'us:no,gb:ok,…'."""
    return ",".join(f"{k}:{v}" for k, v in res.items())


def decode(s):
    if not s:
        return {}
    return dict(x.split(":", 1) for x in s.split(",") if ":" in x)


def label(res):
    """Nhãn tóm tắt từ kết quả kiểm tra."""
    if not res:
        return ""
    ok = [k for k, v in res.items() if v == "ok"]
    pre = [k for k, v in res.items() if v == "pre"]
    if pre and not ok:
        return "Đăng ký trước"
    if len(ok) == len(res):
        return "Toàn cầu"
    if not ok:
        return "Không phát hành"
    if res.get("us") != "ok":
        return "Soft launch"          # chưa có ở Mỹ nhưng đã phát hành ở vài nước (app cũ -> "Bản khu vực", xem analytics)
    return "Giới hạn khu vực" if len(ok) <= len(res) * 0.75 else "Gần toàn cầu"


def candidates(con, limit):
    """Ứng viên: app ra mắt ≤ 1 năm (hoặc chưa có ngày ra mắt), chưa phát hành ở Mỹ hoặc đang đăng ký trước,
    chưa kiểm tra trong 7 ngày. Ưu tiên game và app nhiều lượt cài."""
    recheck = (date.today() - timedelta(days=RECHECK_DAYS)).isoformat()
    rows = con.execute(
        """SELECT a.app_id, a.us_status FROM apps a
           LEFT JOIN (SELECT app_id, MAX(COALESCE(real_installs, min_installs, 0)) inst FROM snapshots GROUP BY 1) s
             ON s.app_id = a.app_id
           WHERE a.unavailable = 0 AND a.us_status IN ('no', 'pre')
             AND (a.released IS NULL OR a.released >= date('now', ?))
             AND (a.avail_checked IS NULL OR a.avail_checked < ?)
           ORDER BY a.is_game DESC, s.inst DESC LIMIT ?""", (f"-{MAX_AGE_DAYS} days", recheck, limit)).fetchall()
    return [(r[0], r[1]) for r in rows]


def run(con=None, limit=300):
    con = con or db.connect()
    todo = candidates(con, limit)
    log.info("Soft launch: kiểm tra %d app trên %d quốc gia", len(todo), len(PANEL))
    with ThreadPoolExecutor(config.WORKERS) as ex:
        for app_id, (res, rel) in ex.map(lambda t: (t[0], check(t[0], t[1])), todo):
            con.execute("""UPDATE apps SET avail_countries = ?, avail_checked = ?,
                           released = COALESCE(released, ?) WHERE app_id = ?""",
                        (encode(res), db.today(), rel.isoformat() if rel else None, app_id))
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM apps WHERE avail_checked IS NOT NULL").fetchone()[0]
    log.info("Soft launch: xong, %d app đã có dữ liệu quốc gia", n)
    return len(todo)


def backfill_us(con=None, limit=None):
    """Lấy trạng thái ở Mỹ cho app ≤ 1 năm chưa có (một lần, cho dữ liệu cũ). Lấy luôn số liệu mới."""
    con = con or db.connect()
    cut = (date.today() - timedelta(days=MAX_AGE_DAYS)).isoformat()
    ids = [r[0] for r in con.execute(
        "SELECT app_id FROM apps WHERE us_status IS NULL AND unavailable = 0 AND (released IS NULL OR released >= ?)"
        + (f" LIMIT {int(limit)}" if limit else ""), (cut,))]
    log.info("Lấy trạng thái phát hành ở Mỹ cho %d app", len(ids))

    def get(a):
        try:
            return a, collect.fetch_detail(a)
        except Exception:
            return a, None
    done = 0
    with ThreadPoolExecutor(config.WORKERS) as ex:
        for i, (a, r) in enumerate(ex.map(get, ids), 1):
            if r:
                d, _ = r
                rel = collect.parse_released(d.get("released"))
                db.upsert_app(con, d, rel.isoformat() if rel else None, "backfill", 9)
                db.insert_snapshot(con, d)
                done += 1
            if i % 200 == 0:
                con.commit()
                log.info("... %d/%d", i, len(ids))
    con.commit()
    return done


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--limit", type=int, default=300)
    p.add_argument("--backfill-us", action="store_true", help="lấy trạng thái ở Mỹ cho app cũ trước")
    a = p.parse_args()
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(asctime)s %(levelname)-6s %(message)s",
                        datefmt="%H:%M:%S")
    con = db.connect()
    if a.backfill_us:
        backfill_us(con)
    run(con, a.limit)


if __name__ == "__main__":
    main()
