"""Giai đoạn 2 — chấm điểm app "mới mà tăng nhanh".

Chỉ số cho mỗi app trẻ:
  ipd_life  = lượt cài / số ngày tuổi                (có ngay từ ngày đầu)
  v7        = lượt cài tăng mỗi ngày trong ~7 ngày qua  (cần >= 3 ngày dữ liệu)
  accel     = v7 / tốc độ 7 ngày trước đó              (cần ~14 ngày dữ liệu)
  rv7       = số đánh giá tăng mỗi ngày (thước đo phụ khi lượt cài bị làm tròn)
Điểm xếp hạng = v7 nếu có, không thì ipd_life.

  .venv\\Scripts\\python breakout.py            # in top + ghi reports/breakout_<ngày>.md/.csv
  .venv\\Scripts\\python breakout.py --top 50 --min-installs 50000
"""
import argparse
import csv
import sys
from datetime import date, timedelta

import config
import db

REPORT_DIR = config.ROOT / "reports"


def _installs(row):
    return row["real_installs"] or row["min_installs"] or 0


def velocity(snaps, end_day, window=7, min_gap=3):
    """Tốc độ tăng/ngày kết thúc ở end_day, dùng snapshot cách xa nhất trong cửa sổ."""
    end = next((s for s in snaps if s["day"] == end_day), None)
    if not end:
        return None, None
    start_limit = (date.fromisoformat(end_day) - timedelta(days=window + 1)).isoformat()
    older = [s for s in snaps if start_limit <= s["day"] < end_day]
    if not older:
        return None, None
    start = older[0]  # snaps đã sắp theo ngày tăng dần -> cũ nhất trong cửa sổ
    gap = (date.fromisoformat(end_day) - date.fromisoformat(start["day"])).days
    if gap < min_gap:
        return None, None
    v = (_installs(end) - _installs(start)) / gap
    rv = ((end["ratings"] or 0) - (start["ratings"] or 0)) / gap
    return v, rv


def compute(con, day=None, min_installs=10_000):
    day = day or db.today()
    cut = (date.fromisoformat(day) - timedelta(days=config.YOUNG_MAX_DAYS)).isoformat()
    # App không có ngày ra mắt (thường là app rất cũ như Google Translate) bị loại.
    apps = con.execute(
        """SELECT a.app_id, a.title, a.genre, a.is_game, a.released, a.first_seen,
                  a.developer, a.contains_ads, a.offers_iap, a.found_via
           FROM apps a JOIN snapshots s ON s.app_id = a.app_id AND s.day = ?
           WHERE a.unavailable = 0 AND a.released >= ?""",
        (day, cut)).fetchall()

    out = []
    for a in apps:
        snaps = con.execute(
            "SELECT * FROM snapshots WHERE app_id=? AND day<=? ORDER BY day", (a["app_id"], day)
        ).fetchall()
        now = snaps[-1]
        inst = _installs(now)
        if inst < min_installs:
            continue
        age = max((date.fromisoformat(day) - date.fromisoformat(a["released"])).days, 1)
        ipd = inst / age
        v7, rv7 = velocity(snaps, day)
        prev_end = (date.fromisoformat(day) - timedelta(days=7)).isoformat()
        prev_day = max((s["day"] for s in snaps if s["day"] <= prev_end), default=None)
        vprev, _ = velocity(snaps, prev_day) if prev_day else (None, None)
        accel = (v7 / vprev) if (v7 is not None and vprev) else None
        # Cờ cảnh báo
        flags = []
        if v7 is None and age <= 30 and ipd >= 1_000_000:
            flags.append("nghi đăng lại")  # quá nhiều cài so với tuổi: có thể app cũ bị đặt lại ngày ra mắt
        ratio = (now["ratings"] or 0) / inst
        if inst >= 1_000_000 and ratio < 0.0005:
            flags.append("ít đánh giá")    # nhiều cài nhưng rất ít đánh giá: có thể mua lượt cài/cài sẵn
        out.append({
            "app_id": a["app_id"], "title": a["title"], "genre": a["genre"],
            "type": "Game" if a["is_game"] else "App", "developer": a["developer"],
            "released": a["released"], "age_days": age, "installs": inst,
            "ratings": now["ratings"], "score": round(now["score"] or 0, 2),
            "ipd_life": round(ipd), "v7": round(v7) if v7 is not None else None,
            "accel": round(accel, 2) if accel else None,
            "rv7": round(rv7, 1) if rv7 is not None else None,
            "ads": bool(a["contains_ads"]), "iap": bool(a["offers_iap"]),
            "found_via": a["found_via"], "flags": ", ".join(flags),
            "rank_value": v7 if v7 is not None else ipd,
            "basis": "7 ngày" if v7 is not None else "từ lúc ra mắt",
        })
    out.sort(key=lambda r: r["rank_value"], reverse=True)
    return out


def fmt_n(n):
    if n is None:
        return "–"
    if n >= 1e6:
        return f"{n / 1e6:.1f}M"
    if n >= 1e3:
        return f"{n / 1e3:.0f}k"
    return str(int(n))


def write_report(rows, day, top):
    REPORT_DIR.mkdir(exist_ok=True)
    with open(REPORT_DIR / f"breakout_{day}.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=[k for k in rows[0] if k != "rank_value"] if rows else ["empty"],
                           extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    lines = [f"# App mới tăng nhanh — {day}", "",
             f"{len(rows)} app ra mắt ≤ {config.YOUNG_MAX_DAYS} ngày. "
             "Xếp theo lượt cài/ngày (7 ngày gần nhất nếu đủ dữ liệu, không thì tính từ lúc ra mắt).", "",
             "Cờ **nghi đăng lại**: quá nhiều lượt cài so với tuổi, có thể là app cũ bị đặt lại ngày ra mắt "
             "(sau 7 ngày sẽ tự rõ). Cờ **ít đánh giá**: trên 1 triệu lượt cài nhưng rất ít đánh giá, "
             "có thể do mua lượt cài hoặc cài sẵn trên máy.", ""]
    for kind in ("App", "Game"):
        part = [r for r in rows if r["type"] == kind][:top]
        lines += [f"## {kind}", "",
                  "| # | Tên | Thể loại | Tuổi | Lượt cài | Cài/ngày | Tăng tốc | Điểm | QC/IAP | Cờ |",
                  "|---|---|---|---|---|---|---|---|---|---|"]
        for i, r in enumerate(part, 1):
            per_day = fmt_n(r["v7"] if r["v7"] is not None else r["ipd_life"])
            flag = " (7n)" if r["v7"] is not None else ""
            acc = f"×{r['accel']}" if r["accel"] else "–"
            lines.append(f"| {i} | [{r['title']}](https://play.google.com/store/apps/details?id={r['app_id']}) "
                         f"| {r['genre']} | {r['age_days']}n | {fmt_n(r['installs'])} | {per_day}{flag} "
                         f"| {acc} | {r['score']} | {'QC' if r['ads'] else ''}{'/IAP' if r['iap'] else ''} "
                         f"| {r['flags']} |")
        lines.append("")
    path = REPORT_DIR / f"breakout_{day}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--day")
    p.add_argument("--top", type=int, default=25)
    p.add_argument("--min-installs", type=int, default=10_000)
    a = p.parse_args()
    con = db.connect()
    day = a.day or db.today()
    rows = compute(con, day, a.min_installs)
    path = write_report(rows, day, a.top)
    for kind in ("App", "Game"):
        print(f"\n== {kind} ==")
        for r in [x for x in rows if x["type"] == kind][:a.top]:
            per = r["v7"] if r["v7"] is not None else r["ipd_life"]
            print(f"  {fmt_n(per):>6}/ngày ({r['basis']:<13}) {fmt_n(r['installs']):>6} cài "
                  f"{r['age_days']:>4}n  {(r['genre'] or '')[:14]:<14} {r['title'][:40]}"
                  + (f"  [{r['flags']}]" if r["flags"] else ""))
    print(f"\nĐã ghi {path}")


if __name__ == "__main__":
    sys.exit(main())
