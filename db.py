"""Cơ sở dữ liệu SQLite của PlayScout."""
import json
import sqlite3
from datetime import date

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS apps (
    app_id          TEXT PRIMARY KEY,
    title           TEXT,
    developer       TEXT,
    developer_id    TEXT,
    genre           TEXT,
    genre_id        TEXT,
    is_game         INTEGER,
    released        TEXT,      -- ISO yyyy-mm-dd (theo Play US), có thể NULL
    first_seen      TEXT,      -- ngày tool thấy app lần đầu
    last_detail     TEXT,      -- ngày lấy chi tiết gần nhất
    free            INTEGER,
    price           REAL,
    contains_ads    INTEGER,
    offers_iap      INTEGER,
    summary         TEXT,
    description     TEXT,
    icon            TEXT,
    found_via       TEXT,      -- search:<từ khóa>@<nước> | related:<app> | dev:<app>
    depth           INTEGER,
    unavailable     INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS snapshots (
    app_id          TEXT,
    day             TEXT,
    real_installs   INTEGER,
    min_installs    INTEGER,
    ratings         INTEGER,
    reviews         INTEGER,
    score           REAL,
    histogram       TEXT,      -- JSON [1*,2*,3*,4*,5*]
    updated         INTEGER,   -- thời điểm app cập nhật trên Play (epoch)
    version         TEXT,
    PRIMARY KEY (app_id, day)
);

CREATE TABLE IF NOT EXISTS related (
    app_id          TEXT,
    related_id      TEXT,
    kind            TEXT,      -- related | dev
    first_seen      TEXT,
    PRIMARY KEY (app_id, related_id)
);

CREATE TABLE IF NOT EXISTS search_hits (
    day             TEXT,
    keyword         TEXT,
    country         TEXT,
    rank            INTEGER,
    app_id          TEXT,
    PRIMARY KEY (day, keyword, country, rank)
);

CREATE TABLE IF NOT EXISTS runs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    started         TEXT,
    finished        TEXT,
    requests        INTEGER,
    errors          INTEGER,
    new_apps        INTEGER,
    snapshots       INTEGER,
    notes           TEXT
);

-- Tín hiệu từ các nền tảng: bài xin app, lời chê, sản phẩm mới, video...
CREATE TABLE IF NOT EXISTS signals (
    id              TEXT PRIMARY KEY,   -- <nguồn>:<id gốc>
    source          TEXT,               -- reddit | hn | producthunt | youtube | play_review
    kind            TEXT,               -- request | complaint | launch | discussion
    title           TEXT,
    body            TEXT,
    url             TEXT,
    score           INTEGER,            -- upvote / like / vote / số sao (review)
    comments        INTEGER,
    created         TEXT,               -- ISO thời điểm đăng
    query           TEXT,               -- từ khóa/cụm tìm ra
    community       TEXT,               -- subreddit / kênh / chủ đề
    app_id          TEXT,               -- với review Play
    fetched_day     TEXT,
    used_in_ideas   INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_signals_day ON signals(fetched_day);

CREATE TABLE IF NOT EXISTS ideas (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    day             TEXT,
    origin          TEXT,               -- auto | research
    title           TEXT,
    one_liner       TEXT,
    problem         TEXT,
    target_user     TEXT,
    category        TEXT,
    keywords        TEXT,               -- JSON list
    mvp             TEXT,               -- JSON list
    monetization    TEXT,
    differentiation TEXT,
    build_difficulty INTEGER,
    evidence        TEXT,               -- JSON list id tín hiệu
    competitors     TEXT,               -- JSON list
    s_demand REAL, s_pain REAL, s_gap REAL, s_build REAL, s_money REAL, score REAL,
    report          TEXT,               -- JSON báo cáo nghiên cứu (nếu có)
    status          TEXT DEFAULT 'mới', -- mới | lưu | bỏ | đang nghiên cứu
    notes           TEXT
);

-- Gợi ý tìm kiếm của Google Play (autocomplete)
CREATE TABLE IF NOT EXISTS suggestions (
    keyword     TEXT PRIMARY KEY,
    seed        TEXT,
    rank        INTEGER,
    first_seen  TEXT,
    last_seen   TEXT
);

-- Danh sách theo dõi: app hoặc ngách, kèm số liệu lúc bắt đầu theo dõi
CREATE TABLE IF NOT EXISTS watchlist (
    kind        TEXT,               -- app | niche
    ref         TEXT,               -- app_id hoặc niche_key
    title       TEXT,
    added_day   TEXT,
    base_installs REAL, base_ratings REAL, base_score REAL, base_value REAL,
    note        TEXT,
    PRIMARY KEY (kind, ref)
);

-- Cài đặt (trọng số điểm, trần chi phí Claude…)
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);

-- Mỗi lần gọi Claude: số token và chi phí ước tính
CREATE TABLE IF NOT EXISTS llm_usage (
    ts TEXT, purpose TEXT, model TEXT, input_tokens INTEGER, output_tokens INTEGER, cost REAL
);

-- Kết quả từng nguồn trong mỗi lượt chạy
CREATE TABLE IF NOT EXISTS source_log (
    ts TEXT, source TEXT, status TEXT, records INTEGER, seconds REAL, error TEXT
);

CREATE INDEX IF NOT EXISTS idx_snap_day ON snapshots(day);
CREATE INDEX IF NOT EXISTS idx_apps_released ON apps(released);
"""


def connect():
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(config.DB_PATH, timeout=60)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    _migrate(con)
    return con


def _migrate(con):
    """Thêm cột mới vào DB cũ (an toàn khi chạy nhiều lần)."""
    have = {r[1] for r in con.execute("PRAGMA table_info(apps)")}
    for col, typ in [("us_status", "TEXT"), ("avail_countries", "TEXT"), ("avail_checked", "TEXT")]:
        if col not in have:
            con.execute(f"ALTER TABLE apps ADD COLUMN {col} {typ}")
    con.commit()


def get_setting(con, key, default=None):
    r = con.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return r[0] if r else default


def set_setting(con, key, value):
    con.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))
    con.commit()


def log_source(con, source, status, records=0, seconds=0.0, error=None):
    from datetime import datetime
    con.execute("INSERT INTO source_log VALUES (?,?,?,?,?,?)",
                (datetime.now().isoformat(timespec="seconds"), source, status, records, round(seconds, 1),
                 (error or "")[:500] or None))
    con.commit()


def today():
    return date.today().isoformat()


def known_ids(con):
    return {r[0] for r in con.execute("SELECT app_id FROM apps")}


def upsert_app(con, d, released_iso, found_via, depth):
    con.execute(
        """INSERT INTO apps (app_id, title, developer, developer_id, genre, genre_id, is_game,
               released, first_seen, last_detail, free, price, contains_ads, offers_iap,
               summary, description, icon, found_via, depth, us_status)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(app_id) DO UPDATE SET
               title=excluded.title, developer=excluded.developer,
               developer_id=excluded.developer_id, genre=excluded.genre,
               genre_id=excluded.genre_id, is_game=excluded.is_game,
               released=COALESCE(excluded.released, apps.released),
               last_detail=excluded.last_detail, free=excluded.free, price=excluded.price,
               contains_ads=excluded.contains_ads, offers_iap=excluded.offers_iap,
               summary=excluded.summary, description=excluded.description,
               icon=excluded.icon, unavailable=0,
               us_status=COALESCE(excluded.us_status, apps.us_status)""",
        (
            d["appId"], d.get("title"), d.get("developer"), d.get("developerId"),
            d.get("genre"), d.get("genreId"),
            int((d.get("genreId") or "").startswith("GAME")),
            released_iso, today(), today(), d.get("free"), d.get("price"),
            d.get("containsAds"), d.get("offersIAP"), d.get("summary"),
            d.get("description"), d.get("icon"), found_via, depth, d.get("_us_status"),
        ),
    )


def insert_snapshot(con, d):
    con.execute(
        """INSERT OR REPLACE INTO snapshots
           (app_id, day, real_installs, min_installs, ratings, reviews, score, histogram, updated, version)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (
            d["appId"], today(), d.get("realInstalls"), d.get("minInstalls"),
            d.get("ratings"), d.get("reviews"), d.get("score"),
            json.dumps(d.get("histogram")), d.get("updated"), d.get("version"),
        ),
    )


SIGNAL_COLS = ["id", "source", "kind", "title", "body", "url", "score", "comments", "created",
               "query", "community", "app_id"]


def add_signals(con, rows):
    """rows: list dict có các khóa trong SIGNAL_COLS. Bỏ qua tín hiệu đã có. Trả về số tín hiệu mới."""
    before = con.total_changes
    con.executemany(
        f"INSERT OR IGNORE INTO signals ({', '.join(SIGNAL_COLS)}, fetched_day) "
        f"VALUES ({', '.join('?' * len(SIGNAL_COLS))}, ?)",
        [tuple(r.get(c) for c in SIGNAL_COLS) + (today(),) for r in rows])
    con.commit()
    return con.total_changes - before


def add_related(con, app_id, ids, kind):
    con.executemany(
        "INSERT OR IGNORE INTO related (app_id, related_id, kind, first_seen) VALUES (?,?,?,?)",
        [(app_id, r, kind, today()) for r in ids],
    )
