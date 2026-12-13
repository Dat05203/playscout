"""Điểm cơ hội cho từ khóa: nhu cầu từ app mới đang tăng trong top kết quả tìm kiếm,
top có bị chiếm chặt không, studio lớn, độ khó."""
import numpy as np
import pandas as pd

import niches

TOP_N = 30


def table(con, apps_df):
    hits = pd.read_sql_query(
        """SELECT h.keyword, h.country, h.rank, h.app_id FROM search_hits h
           JOIN (SELECT keyword, country, MAX(day) d FROM search_hits GROUP BY 1, 2) m
             ON h.keyword = m.keyword AND h.country = m.country AND h.day = m.d
           WHERE h.rank <= ?""", con, params=(TOP_N,))
    return score(hits, apps_df)


def analyze(con, keyword, country="us", lang="en", progress=None):
    """Phân tích nhanh: tìm trên Play, lấy chi tiết app chưa có snapshot hôm nay, lưu vào DB.
    Trả về DataFrame search hits của từ khóa này."""
    from concurrent.futures import ThreadPoolExecutor

    import collect
    import db

    keyword = keyword.strip().lower()
    today = db.today()
    ids = list(dict.fromkeys(collect.do_search(keyword, country, lang)))[:TOP_N]
    con.executemany("INSERT OR REPLACE INTO search_hits VALUES (?,?,?,?,?)",
                    [(today, keyword, country, i, a) for i, a in enumerate(ids, 1)])
    have = {r[0] for r in con.execute(
        f"SELECT app_id FROM snapshots WHERE day = ? AND app_id IN ({','.join('?' * len(ids))})",
        [today, *ids])} if ids else set()
    todo = [a for a in ids if a not in have]
    if progress:
        progress(f"Tìm thấy {len(ids)} app, lấy chi tiết {len(todo)} app…")
    with ThreadPoolExecutor(4) as ex:
        results = list(ex.map(lambda a: (a, _safe_detail(collect, a)), todo))
    for app_id, r in results:
        if not r:
            continue
        d, _ = r
        rel = collect.parse_released(d.get("released"))
        db.upsert_app(con, d, rel.isoformat() if rel else None, f"kw:{keyword}", 9)
        db.insert_snapshot(con, d)
    con.commit()
    return pd.DataFrame({"keyword": keyword, "country": country, "rank": range(1, len(ids) + 1), "app_id": ids})


def _safe_detail(collect, app_id):
    try:
        return collect.fetch_detail(app_id)
    except Exception:
        return None


def score(hits, apps_df):
    if hits.empty:
        return pd.DataFrame()
    a = apps_df.set_index("app_id")
    h = hits.drop_duplicates(["keyword", "app_id"]).join(a, on="app_id", how="inner")
    rows = []
    for kw, g in h.groupby("keyword"):
        if len(g) < 5:
            continue
        new = g[g["new_1y"] & (g["warn"] == "")]
        growing = new[new["per_day"] >= niches.GROW_MIN_PER_DAY]
        inst = g["installs"].sort_values(ascending=False)
        tot = inst.sum()
        rows.append(dict(
            keyword=kw, n_apps=len(g), n_growing=len(growing), new_per_day=new["per_day"].sum(),
            top3_share=inst.head(3).sum() / tot if tot else np.nan,
            big_share=(g["big_studio"] * g["installs"]).sum() / tot if tot else 0,
            difficulty=float(np.average(g["difficulty"], weights=np.log1p(g["installs"]) + 0.01)),
            avg_score=g["score"].mean(), rev_month=new["rev_month"].sum(),
        ))
    k = pd.DataFrame(rows)
    if k.empty:
        return k
    demand = k["new_per_day"].map(np.log1p).rank(pct=True)
    momentum = (k["n_growing"] / 4).clip(0, 1)
    open_ = (1 - k["top3_share"].fillna(1)) * 0.5 + (1 - k["big_share"]) * 0.5
    ease = (5 - k["difficulty"]) / 4
    k["score"] = (100 * (0.40 * demand + 0.20 * momentum + 0.20 * open_ + 0.20 * ease)).round()
    k[["new_per_day", "rev_month"]] = k[["new_per_day", "rev_month"]].round()
    return k.sort_values("score", ascending=False).reset_index(drop=True)
