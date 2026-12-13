"""Reddit qua API chính thức (OAuth "application-only" với app loại script).
Cần REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET, REDDIT_USERNAME trong .env."""
import base64
import logging
import time
import urllib.parse
from datetime import datetime, timezone

import config
import db
import envfile
from sources.common import REQUEST_PHRASES, clip, http_json

log = logging.getLogger("reddit")
SUBS_FILE = config.ROOT / "seeds" / "reddit_subs.txt"


def _token():
    cid, secret = envfile.get("REDDIT_CLIENT_ID"), envfile.get("REDDIT_CLIENT_SECRET")
    if not (cid and secret):
        return None
    auth = base64.b64encode(f"{cid}:{secret}".encode()).decode()
    res = http_json("https://www.reddit.com/api/v1/access_token",
                    headers={"Authorization": f"Basic {auth}", "User-Agent": _ua(),
                             "Content-Type": "application/x-www-form-urlencoded"},
                    data=urllib.parse.urlencode({"grant_type": "client_credentials"}).encode(),
                    method="POST")
    return res.get("access_token")


def _ua():
    user = envfile.get("REDDIT_USERNAME") or "unknown"
    return f"windows:playscout:v0.2 (by /u/{user})"


def _subs():
    if not SUBS_FILE.exists():
        return []
    return [s.strip() for s in SUBS_FILE.read_text(encoding="utf-8").splitlines()
            if s.strip() and not s.startswith("#")]


def _row(p, q, kind="request"):
    d = p["data"]
    return {
        "id": f"reddit:{d['id']}", "source": "reddit", "kind": kind,
        "title": clip(d.get("title"), 300), "body": clip(d.get("selftext")),
        "url": "https://www.reddit.com" + d.get("permalink", ""),
        "score": d.get("score") or 0, "comments": d.get("num_comments") or 0,
        "created": datetime.fromtimestamp(d.get("created_utc", 0), timezone.utc).isoformat(),
        "query": q, "community": "r/" + d.get("subreddit", ""),
    }


def collect(con):
    try:
        tok = _token()
    except Exception as e:
        log.warning("Reddit: không lấy được token: %r", e)
        return None
    if not tok:
        log.info("Reddit: chưa có khóa trong .env, bỏ qua.")
        return None
    h = {"Authorization": f"Bearer {tok}", "User-Agent": _ua()}
    api = "https://oauth.reddit.com"
    rows = []
    # 1. Tìm cụm "xin app" trên toàn Reddit trong tuần qua
    for q in REQUEST_PHRASES:
        try:
            res = http_json(f"{api}/search", {"q": q, "sort": "new", "t": "week", "limit": 100,
                                              "type": "link"}, headers=h)
            rows += [_row(p, q) for p in res["data"]["children"]]
        except Exception as e:
            log.warning("Reddit tìm '%s' lỗi: %r", q, e)
        time.sleep(1.1)  # giới hạn API miễn phí ~100 yêu cầu/phút
    # 2. Bài mới trong các subreddit chuyên xin/bàn ý tưởng app
    for sub in _subs():
        try:
            res = http_json(f"{api}/r/{sub}/new", {"limit": 50}, headers=h)
            rows += [_row(p, f"r/{sub}", "request" if "idea" in sub.lower() or "make" in sub.lower()
                     else "discussion") for p in res["data"]["children"]]
        except Exception as e:
            log.warning("Reddit r/%s lỗi: %r", sub, e)
        time.sleep(1.1)
    n = db.add_signals(con, rows)
    log.info("Reddit: %d tín hiệu mới (%d tìm thấy).", n, len(rows))
    return n
