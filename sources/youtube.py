"""YouTube Data API v3. Cần YOUTUBE_API_KEY trong .env.
Hạn mức miễn phí 10.000 đơn vị/ngày: mỗi lần tìm tốn 100, mỗi lần lấy bình luận tốn 1."""
import logging
from datetime import datetime, timedelta, timezone

import db
import envfile
from sources.common import clip, http_json

log = logging.getLogger("youtube")
API = "https://www.googleapis.com/youtube/v3"
QUERIES = ["is there an app for", "best app for", "I need an app that", "app idea",
           "worst app", "this app is terrible", "app recommendation android", "useful apps you didn't know"]
VIDEOS_FOR_COMMENTS = 3   # mỗi từ khóa: đọc bình luận của 3 video nhiều xem nhất


def collect(con, days=3):
    key = envfile.get("YOUTUBE_API_KEY")
    if not key:
        log.info("YouTube: chưa có khóa trong .env, bỏ qua.")
        return None
    after = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []
    for q in QUERIES:
        try:
            res = http_json(f"{API}/search", {"part": "snippet", "q": q, "type": "video",
                                              "order": "viewCount", "publishedAfter": after,
                                              "maxResults": 15, "relevanceLanguage": "en", "key": key})
        except Exception as e:
            log.warning("YouTube tìm '%s' lỗi: %r", q, e)
            continue
        items = res.get("items", [])
        for i, it in enumerate(items):
            vid, sn = it["id"]["videoId"], it["snippet"]
            rows.append({
                "id": f"yt:{vid}", "source": "youtube", "kind": "discussion",
                "title": clip(sn.get("title"), 300), "body": clip(sn.get("description"), 600),
                "url": f"https://www.youtube.com/watch?v={vid}", "score": None, "comments": None,
                "created": sn.get("publishedAt"), "query": q, "community": sn.get("channelTitle"),
            })
            if i >= VIDEOS_FOR_COMMENTS:
                continue
            try:
                cm = http_json(f"{API}/commentThreads", {"part": "snippet", "videoId": vid,
                                                         "maxResults": 50, "order": "relevance",
                                                         "textFormat": "plainText", "key": key})
            except Exception:
                continue  # video tắt bình luận
            for c in cm.get("items", []):
                s = c["snippet"]["topLevelComment"]["snippet"]
                text = s.get("textDisplay") or ""
                if len(text) < 40:
                    continue
                rows.append({
                    "id": f"ytc:{c['id']}", "source": "youtube", "kind": "request",
                    "title": clip(text, 200), "body": clip(text),
                    "url": f"https://www.youtube.com/watch?v={vid}&lc={c['id']}",
                    "score": s.get("likeCount") or 0, "comments": c["snippet"].get("totalReplyCount"),
                    "created": s.get("publishedAt"), "query": q, "community": sn.get("title"),
                })
    n = db.add_signals(con, rows)
    log.info("YouTube: %d tín hiệu mới (%d tìm thấy).", n, len(rows))
    return n
