"""Chạy thu thập hằng ngày.

  .venv\\Scripts\\python run_daily.py                  # chạy đầy đủ
  .venv\\Scripts\\python run_daily.py --max-keywords 5 --countries us --max-new 100   # chạy thử nhỏ
"""
import argparse
import logging
import sys
from datetime import date, timedelta

import config
import collect


def setup_logging():
    config.LOG_DIR.mkdir(exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    fh = logging.FileHandler(config.LOG_DIR / f"run_{date.today():%Y%m%d}.log", encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    root.addHandler(fh)
    root.addHandler(sh)


def summary(con, top=15):
    cut = (date.today() - timedelta(days=config.YOUNG_MAX_DAYS)).isoformat()
    tot = con.execute("SELECT COUNT(*) FROM apps WHERE unavailable=0").fetchone()[0]
    young = con.execute("SELECT COUNT(*) FROM apps WHERE released >= ?", (cut,)).fetchone()[0]
    print(f"\nTổng app đang theo dõi: {tot:,} | ra mắt <= {config.YOUNG_MAX_DAYS} ngày: {young:,}")
    rows = con.execute(
        """SELECT a.title, a.genre, a.released, s.real_installs,
                  julianday('now') - julianday(a.released) AS age
           FROM apps a JOIN snapshots s ON s.app_id = a.app_id AND s.day = date('now','localtime')
           WHERE a.released >= ? AND s.real_installs > 0
           ORDER BY s.real_installs / MAX(julianday('now') - julianday(a.released), 1) DESC
           LIMIT ?""", (cut, top)).fetchall()
    print(f"Top {top} app trẻ theo lượt cài/ngày (từ lúc ra mắt):")
    for r in rows:
        age = max(int(r["age"]), 1)
        print(f"  {r['real_installs'] // age:>9,}/ngày {r['real_installs']:>12,} cài "
              f"{age:>4} ngày  {(r['genre'] or '')[:14]:<14} {r['title'][:45]}")


def step(con, name, fn):
    """Chạy một bước, ghi kết quả vào source_log (xem trang Hệ thống)."""
    import time
    import db
    t = time.time()
    try:
        res = fn()
        n = res[0] if isinstance(res, tuple) else (res if isinstance(res, int) else 0)
        db.log_source(con, name, "ok", n or 0, time.time() - t)
        return res
    except Exception as e:
        logging.getLogger("run").exception("Lỗi ở bước %s", name)
        db.log_source(con, name, "lỗi", 0, time.time() - t, repr(e))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--max-keywords", type=int)
    p.add_argument("--countries", help="vd: us,vn")
    p.add_argument("--max-new", type=int)
    p.add_argument("--skip-search", action="store_true")
    p.add_argument("--all-keywords", action="store_true", help="tìm hết từ khóa thay vì 1 nhóm/ngày")
    p.add_argument("--no-ideas", action="store_true", help="bỏ bước thu tín hiệu + viết ý tưởng")
    p.add_argument("--workers", type=int)
    p.add_argument("--rps", type=float, help="số yêu cầu tối đa mỗi giây")
    a = p.parse_args()
    if a.workers:
        config.WORKERS = a.workers
    if a.rps:
        config.MAX_REQ_PER_SEC = a.rps
    setup_logging()
    con = collect.run(max_keywords=a.max_keywords,
                      countries=a.countries.split(",") if a.countries else None,
                      max_new=a.max_new, skip_search=a.skip_search,
                      all_keywords=a.all_keywords)
    summary(con)
    import db
    db.log_source(con, "google_play", "ok", con.execute("SELECT COUNT(*) FROM snapshots WHERE day = ?",
                                                         (db.today(),)).fetchone()[0])
    from sources import charts, playsuggest
    import softlaunch
    if not a.skip_search:
        step(con, "play_suggest", lambda: playsuggest.collect_all(con))  # gợi ý tìm kiếm -> từ khóa mới
    step(con, "charts", lambda: charts.collect_all(con))                  # top chart Play + App Store
    step(con, "ios_android", lambda: charts.match_android(con))           # hit iOS chưa có Android
    step(con, "softlaunch", lambda: softlaunch.run(con))                  # Top soft launch
    if not a.no_ideas:
        import ideas
        ideas.run()  # thu tín hiệu + viết thẻ ý tưởng (nguồn thiếu khóa tự bỏ qua)


if __name__ == "__main__":
    main()
