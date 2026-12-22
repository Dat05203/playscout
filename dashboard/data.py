"""Đọc dữ liệu từ SQLite cho dashboard (chỉ đọc)."""
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402
import analytics  # noqa: E402
import db  # noqa: E402

db.connect().close()  # đảm bảo đã có đủ bảng (signals, ideas…)
TTL = 600  # giây giữ cache


def _con():
    uri = f"file:{config.DB_PATH.as_posix()}?mode=ro"
    return sqlite3.connect(uri, uri=True)


def q(sql, params=()):
    with _con() as con:
        return pd.read_sql_query(sql, con, params=params)


@st.cache_data(ttl=TTL)
def apps():
    """Mỗi app một dòng với mọi chỉ số (xem analytics.py)."""
    import niches
    with _con() as con:
        df = analytics.build_apps(con)
        rel = pd.read_sql_query("SELECT app_id, related_id, kind FROM related", con)
        days = con.execute("SELECT COUNT(DISTINCT day) FROM snapshots").fetchone()[0]
    import scoring
    df = niches.competition(df, rel)
    return scoring.score(df, reviews(), data_days=days, weights=scoring.get_weights())


@st.cache_data(ttl=TTL)
def history(app_id):
    df = q("""SELECT day, COALESCE(real_installs, min_installs) AS installs, ratings, reviews, score,
                     histogram FROM snapshots WHERE app_id = ? ORDER BY day""", (app_id,))
    df["day"] = pd.to_datetime(df["day"])
    return df


@st.cache_data(ttl=TTL)
def related(app_id):
    return q("""SELECT r.related_id AS app_id, r.kind FROM related r WHERE r.app_id = ?
                UNION SELECT r.app_id, 'được nhắc tới bởi' FROM related r WHERE r.related_id = ?""",
             (app_id, app_id))


@st.cache_data(ttl=TTL)
def keyword_hits(app_id=None):
    sql = """SELECT h.keyword, h.country, h.rank, h.app_id, h.day FROM search_hits h
             JOIN (SELECT keyword, country, MAX(day) d FROM search_hits GROUP BY keyword, country) m
               ON m.keyword = h.keyword AND m.country = h.country AND m.d = h.day"""
    if app_id:
        return q(sql + " WHERE h.app_id = ? ORDER BY h.rank", (app_id,))
    return q(sql)


@st.cache_data(ttl=TTL)
def description(app_id):
    r = q("SELECT description FROM apps WHERE app_id = ?", (app_id,))
    return r["description"].iloc[0] if len(r) else ""


@st.cache_data(ttl=TTL)
def runs():
    return q("SELECT * FROM runs ORDER BY id DESC")


@st.cache_data(ttl=60)
def ideas_df():
    df = q("SELECT * FROM ideas ORDER BY day DESC, score DESC")
    for col in ("keywords", "mvp", "evidence", "competitors", "report"):
        df[col] = df[col].map(lambda s: json.loads(s) if s else None)
    return df


@st.cache_data(ttl=60)
def signals_df(days=14):
    return q("""SELECT * FROM signals WHERE fetched_day >= date('now', ?)
                ORDER BY fetched_day DESC, COALESCE(score,0) DESC""", (f"-{days} day",))


def signals_by_ids(ids):
    if not ids:
        return pd.DataFrame()
    return q(f"SELECT * FROM signals WHERE id IN ({','.join('?' * len(ids))})", tuple(ids))


@st.cache_data(ttl=TTL)
def app_icons():
    """{app_id: (icon, 'Game'|'App')} — nhẹ, cho thẻ ý tưởng."""
    df = q("SELECT app_id, icon, is_game FROM apps")
    return {r.app_id: (r.icon, "Game" if r.is_game else "App") for r in df.itertuples()}


@st.cache_data(ttl=TTL)
def app_ids_by_title():
    """{tên app: app_id} — tìm app gốc cho thẻ cũ chỉ ghi tên (ưu tiên app nhiều lượt cài)."""
    df = q("""SELECT a.app_id, a.title FROM apps a LEFT JOIN snapshots s ON s.app_id = a.app_id
              AND s.day = (SELECT MAX(day) FROM snapshots) ORDER BY s.real_installs""")
    return dict(zip(df["title"], df["app_id"]))


def delete_idea(idea_id):
    """Xóa hẳn một thẻ ý tưởng."""
    with sqlite3.connect(config.DB_PATH, timeout=30) as con:
        con.execute("DELETE FROM ideas WHERE id = ?", (idea_id,))
    ideas_df.clear()


def update_idea(idea_id, **fields):
    """Ghi trạng thái/ghi chú của thẻ ý tưởng (kết nối ghi riêng)."""
    sets = ", ".join(f"{k} = ?" for k in fields)
    with sqlite3.connect(config.DB_PATH, timeout=30) as con:
        con.execute(f"UPDATE ideas SET {sets} WHERE id = ?", (*fields.values(), idea_id))
    ideas_df.clear()


def fmt(n):
    if n is None or pd.isna(n):
        return "–"
    n = float(n)
    for div, suf in ((1e9, "B"), (1e6, "M"), (1e3, "k")):
        if abs(n) >= div:
            return f"{n / div:.1f}{suf}"
    return f"{n:.0f}"


# ---------------------------------------------------------------- ngách, review, từ khóa

@st.cache_data(ttl=TTL)
def reviews(max_star=3):
    """Review Google Play đã thu (nguồn play_review). Mặc định chỉ review chê (1–3★)."""
    df = q("""SELECT id, app_id, title, body AS text, score AS thumbs, created, url, fetched_day
              FROM signals WHERE source = 'play_review'""")
    df["stars"] = pd.to_numeric(df["title"].str.extract(r"^(\d)")[0], errors="coerce")
    df["created"] = pd.to_datetime(df["created"], errors="coerce", utc=True).dt.tz_localize(None)
    return df[df["stars"] <= max_star] if max_star else df


@st.cache_data(ttl=TTL)
def niche_table():
    import niches
    n, _ = niches.build(apps())
    return n


@st.cache_data(ttl=TTL)
def suggestions(days=7):
    return q("""SELECT keyword, seed, rank, first_seen, last_seen FROM suggestions
                WHERE first_seen >= date((SELECT MAX(last_seen) FROM suggestions), ?)
                ORDER BY first_seen DESC, seed, rank""", (f"-{days} days",))


@st.cache_data(ttl=TTL)
def keyword_table():
    import kwscore
    with _con() as con:
        return kwscore.table(con, apps())


def counts():
    return q("""SELECT (SELECT COUNT(*) FROM apps) apps, (SELECT COUNT(*) FROM snapshots) snaps,
                       (SELECT COUNT(DISTINCT day) FROM snapshots) days,
                       (SELECT COUNT(DISTINCT keyword) FROM search_hits) kws,
                       (SELECT COUNT(*) FROM suggestions) sugs, (SELECT COUNT(*) FROM signals) sigs,
                       (SELECT COUNT(*) FROM ideas) ideas""").iloc[0]


def write_con():
    return db.connect()


def related_many(app_ids):
    ids = list(app_ids)
    return q(f"SELECT app_id, related_id FROM related WHERE kind = 'related' AND app_id IN ({','.join('?' * len(ids))})",
             tuple(ids))


# ---------------------------------------------------------------- danh sách theo dõi

@st.cache_data(ttl=60)
def watchlist():
    return q("SELECT * FROM watchlist ORDER BY added_day DESC")


def watched(kind, ref):
    w = watchlist()
    return bool(((w["kind"] == kind) & (w["ref"] == ref)).any())


def watch(kind, ref, title, installs=None, ratings=None, score=None, value=None):
    con = db.connect()
    con.execute("""INSERT OR REPLACE INTO watchlist (kind, ref, title, added_day, base_installs, base_ratings,
                   base_score, base_value) VALUES (?,?,?,?,?,?,?,?)""",
                (kind, ref, title, db.today(), _num(installs), _num(ratings), _num(score), _num(value)))
    con.commit()
    con.close()
    watchlist.clear()


def unwatch(kind, ref):
    con = db.connect()
    con.execute("DELETE FROM watchlist WHERE kind = ? AND ref = ?", (kind, ref))
    con.commit()
    con.close()
    watchlist.clear()


def _num(x):
    return None if x is None or pd.isna(x) else float(x)


def add_idea(row):
    """Lưu một bản brief thành thẻ ý tưởng (trạng thái 'lưu')."""
    con = db.connect()
    cols = ", ".join(row)
    cur = con.execute(f"INSERT INTO ideas ({cols}) VALUES ({','.join('?' * len(row))})", tuple(row.values()))
    con.commit()
    con.close()
    ideas_df.clear()
    return cur.lastrowid


@st.cache_data(ttl=TTL)
def app_updates():
    """Lần cập nhật gần nhất trên Play (ngày) và phiên bản, mỗi app một dòng."""
    df = q("""SELECT s.app_id, s.updated, s.version FROM snapshots s
              JOIN (SELECT app_id, MAX(day) d FROM snapshots WHERE updated IS NOT NULL GROUP BY app_id) m
                ON m.app_id = s.app_id AND m.d = s.day""")
    df["updated_day"] = pd.to_datetime(df["updated"], unit="s", errors="coerce").dt.normalize()
    return df[["app_id", "updated_day", "version"]]
