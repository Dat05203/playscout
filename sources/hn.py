"""Hacker News qua API Algolia (công khai, không cần tài khoản)."""
import html
import logging
import re
import time
from datetime import datetime, timezone

import db
from sources.common import REQUEST_PHRASES, clip, http_json

log = logging.getLogger("hn")
API = "https://hn.algolia.com/api/v1/search_by_date"
EXTRA = ['"Ask HN" app', '"Show HN" app']
TAG_RE = re.compile(r"<[^>]+>")


def _text(s):
    return html.unescape(TAG_RE.sub(" ", s or "")).strip()


def collect(con, days=3):
    since = int(time.time()) - days * 86400
    rows = []
    for q in REQUEST_PHRASES + EXTRA:
        try:
            res = http_json(API, {"query": q, "tags": "(story,comment)",
                                  "numericFilters": f"created_at_i>{since}", "hitsPerPage": 50})
        except Exception as e:
            log.warning("HN '%s' lỗi: %r", q, e)
            continue
        for h in res.get("hits", []):
            is_story = "story" in (h.get("_tags") or [])
            title = h.get("title") or h.get("story_title") or ""
            body = _text(h.get("story_text") or h.get("comment_text"))
            rows.append({
                "id": f"hn:{h['objectID']}", "source": "hn",
                "kind": "launch" if "Show HN" in title and is_story else "request",
                "title": clip(title, 300), "body": clip(body),
                "url": f"https://news.ycombinator.com/item?id={h['objectID']}",
                "score": h.get("points") or 0, "comments": h.get("num_comments") or 0,
                "created": datetime.fromtimestamp(h["created_at_i"], timezone.utc).isoformat(),
                "query": q, "community": "Hacker News",
            })
        time.sleep(0.5)
    n = db.add_signals(con, rows)
    log.info("Hacker News: %d tín hiệu mới (%d tìm thấy).", n, len(rows))
    return n
