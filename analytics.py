"""Tính chỉ số cho từng app: tốc độ tăng, indie hay studio lớn, độ khó làm lại, thời gian MVP,
mô hình kiếm tiền, doanh thu ước tính thô, điểm Mới nổi và điểm Cơ hội.

Mọi con số "ước tính" ở đây là heuristic để XẾP HẠNG, không phải số liệu thật.
"""
import json
import re

import numpy as np
import pandas as pd

import config

WINDOW_DAYS = 365  # "app mới" = ra mắt trong 1 năm

# ---------------------------------------------------------------- độ khó (1 dễ … 5 khó cho 1 người)

GENRE_DIFFICULTY = {
    # App
    "Personalization": 1.5, "Libraries & Demo": 1.5, "Tools": 2.0, "Productivity": 2.0,
    "Books & Reference": 1.8, "Lifestyle": 2.0, "Weather": 2.0, "Beauty": 2.0,
    "Music & Audio": 2.2, "Entertainment": 2.0, "Photography": 2.2, "Art & Design": 2.2,
    "Parenting": 2.2, "Education": 2.5, "Health & Fitness": 2.5, "News & Magazines": 2.5,
    "Auto & Vehicles": 2.5, "House & Home": 2.5, "Comics": 2.5, "Events": 2.5, "Sports": 2.5,
    "Food & Drink": 2.8, "Maps & Navigation": 2.8, "Video Players & Editors": 2.8,
    "Business": 3.0, "Travel & Local": 3.0, "Medical": 3.0, "Communication": 3.5,
    "Shopping": 3.5, "Finance": 3.8, "Social": 4.0, "Dating": 4.0,
    # Game
    "Trivia": 1.6, "Puzzle": 1.8, "Word": 1.8, "Casual": 2.0, "Educational": 2.0, "Board": 2.2,
    "Arcade": 2.2, "Card": 2.5, "Music": 2.5, "Simulation": 3.0, "Casino": 3.0, "Racing": 3.2,
    "Adventure": 3.5, "Action": 3.8, "Strategy": 4.0, "Role Playing": 4.5,
}
GAME_SPORTS = 3.2
ADJUST = [
    (r"\b(ai|gpt|chatbot|generator|avatar)\b", +0.4),           # cần API AI, chi phí chạy
    (r"\b(multiplayer|online|pvp|mmo|battle royale|co-op)\b", +1.2),
    (r"\b3d\b", +0.4),
    (r"\b(chat|social|dating|community|messenger)\b", +0.6),
    (r"\bvpn\b", +1.0),
    (r"\b(scanner|translator|translate)\b", +0.3),
    (r"\b(idle|merge|sort|asmr|wallpaper|ringtone|keyboard|widget|flashlight|qr|quran|bible|"
     r"compass|timer|counter|calculator|sticker|theme|icon)\b", -0.4),
]
MVP_STEPS = [(1.7, "1–2 tuần", 2), (2.5, "2–4 tuần", 4), (3.3, "4–6 tuần", 6),
             (4.0, "6–10 tuần", 10), (9.9, "> 10 tuần", 16)]

# ---------------------------------------------------------------- studio lớn

BIG_NAMES = ["google", "adobe", "microsoft", "bytedance", "meta platforms", "facebook", "tencent",
             "level infinite", "supercell", "playrix", "king", "zynga", "voodoo", "rollic", "saygames",
             "lion studios", "azur games", "crazylabs", "miniclip", "netflix", "amazon", "samsung",
             "picsart", "canva", "snap inc", "spotify", "garena", "moonton", "playtika", "scopely",
             "electronic arts", "ubisoft", "gameloft", "outfit7", "habby", "dream games", "peak",
             "homa games", "supersonic", "kwalee", "tapnation", "ketchapp", "playgendary", "yandex",
             "apple", "openai", "baidu", "naver", "lg electronics", "xiaomi", "huawei"]
BIG_TOTAL_INSTALLS = 100_000_000
BIG_APP_COUNT = 25

# ---------------------------------------------------------------- doanh thu thô

REV_PER_INSTALL = {"iap+ads": 0.12, "iap": 0.15, "ads": 0.03, "none": 0.0}  # USD / lượt cài mới
REV_BOOST_GENRES = {"Lifestyle", "Photography", "Art & Design", "Productivity", "Education",
                    "Health & Fitness"}
MONEY_FACTOR = {"iap+ads": 1.0, "iap": 0.9, "ads": 0.6, "none": 0.2}


def _q(con, sql, params=()):
    return pd.read_sql_query(sql, con, params=params)


def difficulty(genre, is_game, text):
    base = GENRE_DIFFICULTY.get(genre, 2.5)
    if is_game and genre == "Sports":
        base = GAME_SPORTS
    t = (text or "").lower()
    for pat, delta in ADJUST:
        if re.search(pat, t):
            base += delta
    return float(min(5.0, max(1.0, base)))


def mvp(d):
    for limit, label, weeks in MVP_STEPS:
        if d <= limit:
            return label, weeks
    return MVP_STEPS[-1][1], MVP_STEPS[-1][2]


def _low_share(h):
    try:
        hs = json.loads(h) if h else None
    except (TypeError, ValueError):
        return np.nan
    if not hs:
        return np.nan
    tot = sum(x or 0 for x in hs)
    return (sum(x or 0 for x in hs[:2]) / tot) if tot else np.nan


def chart_stats(con):
    """Mỗi app Play: best_rank (hạng tốt nhất hôm nay), rank_up (tăng nhiều bậc nhất so với lần trước),
    chart_where (chart nào), new_in_chart (mới vào chart)."""
    cols = ["best_rank", "rank_up", "chart_where", "new_in_chart"]
    try:
        days = [r[0] for r in con.execute(
            "SELECT DISTINCT day FROM charts WHERE store='play' ORDER BY day DESC LIMIT 2")]
    except Exception:
        return pd.DataFrame(columns=cols)
    if not days:
        return pd.DataFrame(columns=cols)
    cur = _q(con, "SELECT country, chart, category, app_id, rank FROM charts WHERE store='play' AND day=?", (days[0],))
    if len(days) > 1:
        prev = _q(con, "SELECT country, chart, category, app_id, rank AS prev FROM charts WHERE store='play' AND day=?",
                  (days[1],))
        cur = cur.merge(prev, on=["country", "chart", "category", "app_id"], how="left")
        cur["up"] = cur["prev"] - cur["rank"]
        cur["new"] = cur["prev"].isna()
    else:
        cur["up"], cur["new"] = np.nan, False
    cur["where"] = (cur["country"].str.upper() + " " + cur["chart"].map(
        {"topselling_free": "free", "topgrossing": "grossing"}) + " " + cur["category"].str.lower()
        + " #" + cur["rank"].astype(str))
    best = cur.sort_values("rank").groupby("app_id")
    return pd.DataFrame({"best_rank": best["rank"].min(), "rank_up": best["up"].max(),
                         "chart_where": best["where"].first(),
                         "new_in_chart": best["new"].any() if len(days) > 1 else False})


def build_apps(con):
    """Bảng mọi app (1 dòng/app) với toàn bộ chỉ số."""
    a = _q(con, """SELECT app_id, title, developer, developer_id, genre, is_game, released, first_seen,
                          contains_ads, offers_iap, free, icon, found_via, summary,
                          us_status, avail_countries, avail_checked
                   FROM apps WHERE unavailable = 0""")
    s = _q(con, """SELECT app_id, day, COALESCE(real_installs, min_installs, 0) AS installs,
                          ratings, reviews, score, histogram FROM snapshots""")
    s["day"] = pd.to_datetime(s["day"])
    s = s.sort_values(["app_id", "day"])
    last = s.groupby("app_id").tail(1).set_index("app_id")

    # Tốc độ 7 ngày: so với snapshot cũ nhất cách 3–8 ngày
    j = s.merge(last[["day", "installs", "ratings"]], left_on="app_id", right_index=True,
                suffixes=("", "_now"))
    j["gap"] = (j["day_now"] - j["day"]).dt.days
    w = j[(j["gap"] >= 3) & (j["gap"] <= 8)]
    base = w.sort_values("day").groupby("app_id").head(1).set_index("app_id")
    v7 = (base["installs_now"] - base["installs"]) / base["gap"]
    # Tốc độ tuần trước đó (gap 10–16 ngày so với hiện tại, so với mốc 7 ngày) -> gia tốc
    w2 = j[(j["gap"] >= 10) & (j["gap"] <= 16)]
    base2 = w2.sort_values("day").groupby("app_id").head(1).set_index("app_id")
    vprev = (base["installs"] - base2["installs"]) / (base2["gap"] - base["gap"])

    df = a.set_index("app_id").join(last.rename(columns={"day": "last_day"}), how="inner")
    df["v7"] = v7
    df["r7"] = (base["ratings_now"] - base["ratings"]) / base["gap"]   # đánh giá mới/ngày (khó bơm hơn lượt cài)
    df["accel"] = (v7 / vprev.where(vprev > 0))
    today = df["last_day"].max()
    df["released"] = pd.to_datetime(df["released"], errors="coerce")
    df["age_days"] = (today - df["released"]).dt.days.clip(lower=1)
    df["ipd_life"] = df["installs"] / df["age_days"]
    df["young"] = df["age_days"] <= config.YOUNG_MAX_DAYS
    df["new_1y"] = df["age_days"] <= WINDOW_DAYS
    df["per_day"] = df["v7"].fillna(df["ipd_life"])
    df["basis"] = np.where(df["v7"].notna(), "7 ngày", "từ lúc ra mắt")
    df["type"] = np.where(df["is_game"] == 1, "Game", "App")
    df["rating_ratio"] = df["ratings"].fillna(0) / df["installs"].where(df["installs"] > 0)
    df["low_share"] = df["histogram"].map(_low_share)

    # Cảnh báo
    relist = df["v7"].isna() & (df["age_days"] <= 30) & (df["ipd_life"] >= 1_000_000)
    ua = (df["installs"] >= 1_000_000) & (df["rating_ratio"] < 0.0005)
    df["warn"] = ""
    df.loc[relist, "warn"] = "nghi đăng lại"
    df.loc[ua, "warn"] = df.loc[ua, "warn"].where(df.loc[ua, "warn"] == "", df.loc[ua, "warn"] + ", ") + "nghi chạy UA"

    # Studio lớn / indie
    dev = df.groupby("developer").agg(dev_apps=("title", "count"), dev_installs=("installs", "sum"))
    df = df.join(dev, on="developer")
    name_big = df["developer"].fillna("").str.lower().map(lambda d: any(n in d for n in BIG_NAMES))
    df["big_studio"] = name_big | (df["dev_installs"] >= BIG_TOTAL_INSTALLS) | (df["dev_apps"] >= BIG_APP_COUNT)
    df["indie"] = ~df["big_studio"]

    # Độ khó, MVP
    text = df["title"].fillna("") + " " + df["summary"].fillna("")
    df["difficulty"] = [difficulty(g, ig == 1, t) for g, ig, t in zip(df["genre"], df["is_game"], text)]
    mv = df["difficulty"].map(mvp)
    df["mvp"] = mv.map(lambda x: x[0])
    df["mvp_weeks"] = mv.map(lambda x: x[1])

    # Kiếm tiền + doanh thu thô ($/tháng từ lượt cài mới)
    ads = df["contains_ads"].fillna(0).astype(bool)
    iap = df["offers_iap"].fillna(0).astype(bool)
    df["monetization"] = np.select([ads & iap, iap, ads], ["iap+ads", "iap", "ads"], "none")
    boost = np.where(df["genre"].isin(REV_BOOST_GENRES) & (df["monetization"] != "ads"), 1.5, 1.0)
    df["rev_month"] = df["per_day"] * 30 * df["monetization"].map(REV_PER_INSTALL) * boost

    # Điểm Mới nổi & Cơ hội (0–100) — chỉ có nghĩa với app ≤ 1 năm
    pool = df["new_1y"] & (df["installs"] >= 10_000)
    speed = np.log1p(df["per_day"])
    p_speed = speed.where(pool).rank(pct=True).fillna(0)
    youth = (1 - df["age_days"] / WINDOW_DAYS).clip(0, 1).fillna(0)
    quality = ((df["score"] - 3.5) / 1.2).clip(0, 1).fillna(0.5)
    accel_b = ((df["accel"] - 1)).clip(0, 1).fillna(0.5)
    emerging = 100 * (0.55 * p_speed + 0.15 * youth + 0.15 * quality + 0.15 * accel_b)
    emerging = emerging.where(df["warn"] == "", emerging * 0.6)
    df["emerging"] = emerging.where(pool).round()

    ease = (5 - df["difficulty"]) / 4
    money = df["monetization"].map(MONEY_FACTOR)
    gap = (((4.7 - df["score"]) / 1.0).clip(0, 1).fillna(0.3) * 0.5
           + (df["low_share"] / 0.4).clip(0, 1).fillna(0.3) * 0.5)
    opp = 100 * (0.35 * p_speed + 0.25 * ease + 0.15 * money + 0.15 * np.where(df["indie"], 1, 0.4) + 0.10 * gap)
    opp = opp.where(df["warn"] == "", opp * 0.7)
    df["opportunity"] = opp.where(pool).round()

    for col in ("per_day", "rev_month", "ipd_life"):
        df[col] = df[col].round()
    # Quốc gia app đứng trong top tìm kiếm
    hc = _q(con, "SELECT app_id, GROUP_CONCAT(DISTINCT country) c FROM search_hits GROUP BY app_id").set_index("app_id")["c"]
    df["hit_countries"] = hc.reindex(df.index).fillna("")
    # Phát hành ở đâu (từ kiểm tra soft launch)
    import softlaunch
    av = df["avail_countries"].map(softlaunch.decode)
    df["launch"] = av.map(softlaunch.label)
    df["live_countries"] = av.map(lambda r: ", ".join(k.upper() for k, v in r.items() if v == "ok"))
    df["n_live"] = av.map(lambda r: sum(v == "ok" for v in r.values()))
    df.loc[(df["launch"] == "") & (df["us_status"] == "pre"), "launch"] = "Đăng ký trước"
    # Soft launch phải là app mới; app đã ra > 1 năm chỉ ở vài nước là bản theo khu vực (PUBG VN, Free Fire India…)
    old = (df["launch"] == "Soft launch") & (df["age_days"] > softlaunch.MAX_AGE_DAYS)
    df.loc[old, "launch"] = "Bản khu vực"
    # Chart Google Play: hạng tốt nhất hôm nay + số bậc tăng so với lần thu trước
    ch = chart_stats(con)
    df = df.join(ch, how="left")
    df["new_in_chart"] = df["new_in_chart"].astype("boolean").fillna(False).astype(bool)
    df["url"] = "https://play.google.com/store/apps/details?id=" + df.index
    df["ads_iap"] = df["monetization"].replace({"none": ""})
    return df.reset_index()
