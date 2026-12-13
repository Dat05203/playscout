"""Điểm Cơ hội theo Master Plan (bản cho app) — minh bạch, có độ phủ và độ tin cậy.

Điểm = trung bình có trọng số của các thành phần ĐÃ CÓ dữ liệu (0–1), × 100.
Thành phần thiếu dữ liệu để trống (NaN), không tính là 0. Độ phủ = tổng trọng số các phần đã có.
Không xếp "tin cậy cao" nếu độ phủ < 70% hoặc thiếu Nhu cầu / Vừa sức.
"""
import re

import numpy as np
import pandas as pd

VERSION = "co-hoi-v2-app · 2026-12-13"
WEIGHTS = {"demand": 0.20, "growth": 0.15, "gap": 0.15, "money": 0.15, "feasible": 0.25, "pain": 0.10}
LABELS = {"demand": "Nhu cầu", "growth": "Tăng trưởng", "gap": "Khoảng trống cạnh tranh",
          "money": "Kiếm tiền", "feasible": "Vừa sức 1 người", "pain": "Điểm đau"}
MIN_COVERAGE = 0.70
ACTIONS = [(80, "Nghiên cứu ngay"), (65, "Xem thêm"), (0, "Để sau")]

# ---- tiêu chí riêng cho app (vừa sức 1 người) ----
HEAVY = [  # (nhãn, regex trên tên + mô tả ngắn, trừ điểm)
    ("cần server/realtime", r"\b(chat|messenger|social|dating|meet|community|multiplayer|live ?stream|video call|calls?)\b", 0.25),
    ("API AI tốn phí", r"\b(ai|gpt|chatbot|generator|avatar|face ?swap|headshot|text to)\b", 0.15),
    ("dữ liệu tài chính/y tế", r"\b(bank|loan|wallet|pay|upi|crypto|trading|stock|medical|doctor|clinic|pharmacy|insurance)\b", 0.30),
    ("cần nội dung lớn", r"\b(movies?|tv|drama|series|stream|music streaming|news|novel|manga|comics?)\b", 0.15),
    ("phụ thuộc phần cứng/hệ thống", r"\b(vpn|cleaner|booster|antivirus|launcher|printer|cast|mirror|remote)\b", 0.10),
]
LIGHT = [
    ("offline được", r"\b(offline|timer|counter|calculator|converter|notes?|list|planner|journal|diary|"
                      r"compass|flashlight|qibla|quran|bible|prayer|wallpaper|ringtone|keyboard|widget|scanner|qr)\b", 0.10),
    ("dùng hằng ngày", r"\b(habit|reminder|tracker|daily|routine|prayer|bible|quran|water|period|sleep|budget|"
                       r"expense|todo|to-do|planner|journal|fasting|step)\b", 0.10),
]
# ---- tiêu chí riêng cho game
HEAVY_GAME = [
    ("multiplayer / online", r"\b(multiplayer|online|pvp|mmo\w*|battle royale|co-?op|clan|guild|arena|real-?time)\b", 0.35),
    ("3D / thế giới mở", r"\b(3d|open world|shooter|fps|survival|sandbox)\b", 0.20),
    ("nhiều nội dung / art", r"\b(rpg|gacha|anime|story|chapter|episode|heroes?|summon|card collect\w*)\b", 0.15),
    ("dùng IP / thương hiệu", r"\b(official|licensed|™|®)\b", 0.15),
]
LIGHT_GAME = [
    ("cơ chế đơn giản", r"\b(puzzle|sort|merge|match|idle|tap|tile|block|word|color|asmr|jam|stack|connect|"
                         r"nonogram|sudoku|solitaire|mahjong|bubble|hyper|casual|arrow|knot|screw)\b", 0.10),
    ("dễ làm nhiều level", r"\b(levels?|puzzles?|sort|tile|block|nonogram|sudoku|word|screw|jam)\b", 0.10),
]
HEAVY_RE = [(n, re.compile(p, re.I), d) for n, p, d in HEAVY]
HEAVY_GAME_RE = [(n, re.compile(p, re.I), d) for n, p, d in HEAVY_GAME]
LIGHT_GAME_RE = [(n, re.compile(p, re.I), d) for n, p, d in LIGHT_GAME]
LIGHT_RE = [(n, re.compile(p, re.I), d) for n, p, d in LIGHT]


def _pct(s, mask):
    return s.where(mask).rank(pct=True)


def _clip(x):
    return x.clip(0, 1)


def feasibility(df):
    """0–1 và nhãn lý do, cho từng app."""
    text = (df["title"].fillna("") + " " + df["summary"].fillna("")).str.lower()
    base = (5 - df["difficulty"]) / 4
    adj, flags = [], []
    for t, is_game in zip(text, df["type"] == "Game"):
        d, f = 0.0, []
        heavy, light = (HEAVY_GAME_RE, LIGHT_GAME_RE) if is_game else (HEAVY_RE, LIGHT_RE)
        for n, rx, w in heavy:
            if rx.search(t):
                d -= w
                f.append("⚠ " + n)
        for n, rx, w in light:
            if rx.search(t):
                d += w
                f.append("✓ " + n)
        adj.append(d)
        flags.append(", ".join(f))
    return _clip(base + np.array(adj)), pd.Series(flags, index=df.index)


def pain_by_niche(df, reviews):
    """Điểm đau của ngách: tỷ lệ review 1–3★ chê vấn đề hay gặp nhất, chỉ tính vấn đề xuất hiện ở ≥ 2 app."""
    import niches
    if reviews is None or reviews.empty or "niche_key" not in df:
        return pd.Series(dtype=float), pd.Series(dtype=float), pd.Series(dtype=object)
    r = reviews.merge(df[["app_id", "niche_key"]], on="app_id")
    r = r[r["niche_key"].notna()]
    r["tags"] = r["text"].map(niches.classify)
    share, n, top = {}, {}, {}
    for key, g in r.groupby("niche_key"):
        n[key] = len(g)
        if len(g) < 20:
            continue
        ex = g.explode("tags").dropna(subset=["tags"])
        apps_per = ex.groupby("tags")["app_id"].nunique()
        cnt = ex["tags"].value_counts()
        cnt = cnt[cnt.index.isin(apps_per[apps_per >= 2].index)]
        if len(cnt):
            share[key] = cnt.iloc[0] / len(g)
            top[key] = cnt.index[0]
        else:
            share[key] = 0.0
    return pd.Series(share), pd.Series(n), pd.Series(top)


def get_weights(con=None):
    """Trọng số do người dùng chỉnh (bảng settings), thiếu thì dùng mặc định Master Plan."""
    import json
    import db
    own = con is None
    con = con or db.connect()
    try:
        r = con.execute("SELECT value FROM settings WHERE key='weights'").fetchone()
        w = {**WEIGHTS, **json.loads(r[0])} if r else dict(WEIGHTS)
    finally:
        if own:
            con.close()
    tot = sum(w.values()) or 1
    return {k: w[k] / tot for k in WEIGHTS}


def score(df, reviews=None, data_days=1, weights=None):
    """Thêm cột s_* (0–1 hoặc NaN), opportunity, coverage, confidence, action, feas_flags."""
    df = df.copy()
    pool = df["new_1y"] & (df["installs"] >= 10_000)
    key = df["niche_key"] if "niche_key" in df else pd.Series(np.nan, index=df.index)

    # Thống kê ngách
    new_clean = df["new_1y"] & (df["warn"] == "")
    niche_pd = df[new_clean].groupby(key[new_clean])["per_day"].sum()
    niche_score = df.groupby(key)["score"].mean()
    niche_money = df.groupby(key)["monetization"].agg(lambda s: s.isin(["iap", "iap+ads"]).mean())
    k_pd = key.map(niche_pd)
    k_score = key.map(niche_score)

    # 1. Nhu cầu
    parts = pd.concat([_pct(np.log1p(df["per_day"]), pool),
                       _pct(np.log1p(k_pd), pool & k_pd.notna()),
                       _pct(np.log1p(df["ratings"].fillna(0)), pool),
                       (1 - df["best_rank"].astype(float) / 200).clip(0, 1) if "best_rank" in df else None], axis=1)
    demand = parts.mean(axis=1, skipna=True)
    demand = demand.where(df["warn"] == "", demand * 0.6)

    # 2. Tăng trưởng (cần ≥ 3 ngày dữ liệu; chart cần ≥ 2 ngày)
    parts = [_pct(df["v7"], pool & df["v7"].notna()), _clip(df["accel"] - 0.5)]
    if "r7" in df:
        parts.append(_pct(df["r7"], pool & df["r7"].notna()))
    if "rank_up" in df:
        ru = _clip(df["rank_up"].astype(float) / 50)
        parts.append(ru.where(~df["new_in_chart"].astype(bool), 0.7))
    growth = pd.concat(parts, axis=1).mean(axis=1, skipna=True)

    # 3. Khoảng trống cạnh tranh
    gap = (0.4 * (1 - _clip(df["comp_n"] / 25)) + 0.3 * (1 - _clip(df["comp_big"] / 6))
           + 0.3 * _clip((4.6 - k_score.fillna(df["score"])) / 0.8).fillna(0.3))
    gap = gap.where(df["ocean"] != "⚪ Chưa rõ")

    # 4. Kiếm tiền
    import analytics
    money = 0.5 * df["monetization"].map(analytics.MONEY_FACTOR) + 0.5 * key.map(niche_money).fillna(
        df["monetization"].map(analytics.MONEY_FACTOR))

    # 5. Vừa sức 1 người
    feasible, flags = feasibility(df)

    # 6. Điểm đau
    p_share, p_n, p_top = pain_by_niche(df, reviews)
    pain = _clip(key.map(p_share) / 0.5)
    df["pain_top"] = key.map(p_top)
    df["niche_reviews"] = key.map(p_n).fillna(0).astype(int)

    comps = {"demand": demand, "growth": growth, "gap": gap, "money": money, "feasible": feasible, "pain": pain}
    w = pd.Series(weights or WEIGHTS)
    vals = pd.DataFrame(comps)
    have = vals.notna()
    cov = have.mul(w).sum(axis=1)
    sc = vals.fillna(0).mul(w).sum(axis=1) / cov.replace(0, np.nan) * 100
    for k, v in comps.items():
        df[f"s_{k}"] = v.where(pool)
    df["coverage"] = cov.where(pool)
    df["opportunity"] = sc.where(pool).round()
    df["feas_flags"] = flags

    # Độ tin cậy (heuristic, không phải xác suất)
    pts = ((cov >= 0.85).astype(int) + int(data_days >= 7)
           + (df["niche_reviews"] >= 50).astype(int) + (df["comp_missing"].fillna(9) <= 2).astype(int))
    conf = np.select([pts >= 3, pts == 2], ["Cao", "Trung bình"], "Thấp")
    weak = (cov < MIN_COVERAGE) | vals["demand"].isna() | vals["feasible"].isna()
    conf = np.where(weak, "Thấp", conf)
    if data_days < 7:   # chưa đủ 1 tuần lịch sử thì tối đa "Trung bình"
        conf = np.where(conf == "Cao", "Trung bình", conf)
    df["confidence"] = pd.Series(conf, index=df.index).where(pool)
    df["action"] = df["opportunity"].map(lambda s: next(a for t, a in ACTIONS if s >= t) if pd.notna(s) else None)
    df.loc[pool & weak, "action"] = "Thiếu dữ liệu"
    df["score_version"] = VERSION
    return df


def explain(row):
    """Bảng giải thích điểm của 1 app: thành phần, trọng số, giá trị, đóng góp."""
    out = []
    for k, wt in get_weights().items():
        v = row.get(f"s_{k}")
        out.append({"Thành phần": LABELS[k], "Trọng số": wt,
                    "Giá trị (0–1)": None if pd.isna(v) else round(float(v), 2),
                    "Đóng góp": None if pd.isna(v) else round(float(v) * wt * 100, 1),
                    "Ghi chú": "chưa đủ dữ liệu" if pd.isna(v) else ""})
    return pd.DataFrame(out)
