"""Review 1–2 sao trên Google Play của các app trẻ tăng nhanh (không cần tài khoản)."""
import logging
from datetime import date, timedelta

from google_play_scraper import Sort, reviews

import config
import db
import net
from sources.common import clip

log = logging.getLogger("playreviews")


def fetch_low_star(app_id, n=None, lang="en", country="us"):
    """Review 1 và 2 sao mới nhất của một app."""
    n = n or config.REVIEWS_PER_APP
    out = []
    for star in (1, 2):
        try:
            items, _ = net.call(reviews, app_id, lang=lang, country=country, sort=Sort.NEWEST,
                                count=n // 2, filter_score_with=star)
            out += items
        except Exception as e:
            log.warning("Review %s %d★ lỗi: %r", app_id, star, e)
    return out


def fetch_sample(app_id, per_star=100, praise=50, lang="en", country="us"):
    """Mẫu cho Review Miner: review mới nhất 1★, 2★, 3★ (mỗi loại per_star) + 5★ (praise) để biết điểm mạnh."""
    out = []
    for star, n in ((1, per_star), (2, per_star), (3, per_star), (5, praise)):
        if not n:
            continue
        try:
            items, _ = net.call(reviews, app_id, lang=lang, country=country, sort=Sort.NEWEST,
                                count=n, filter_score_with=star)
            out += items
        except Exception as e:
            log.warning("Review %s %d★ lỗi: %r", app_id, star, e)
    return out


def to_rows(app_id, title, items):
    return [{
        "id": f"pr:{r['reviewId']}", "source": "play_review",
        "kind": "praise" if (r.get("score") or 0) >= 4 else "complaint",
        "title": f"{r['score']}★ {title}", "body": clip(r.get("content")),
        "url": f"https://play.google.com/store/apps/details?id={app_id}&showAllReviews=true",
        "score": r.get("thumbsUpCount") or 0, "comments": None,
        "created": r["at"].isoformat() if r.get("at") else None,
        "query": None, "community": title, "app_id": app_id,
    } for r in items if (r.get("content") or "").strip()]


def pick_apps(con, n):
    """App trẻ, ≥ 50k cài, không có cảnh báo, chưa lấy review trong 7 ngày; ưu tiên tăng nhanh."""
    import breakout
    rows = breakout.compute(con, min_installs=50_000)
    week = (date.today() - timedelta(days=7)).isoformat()
    done = {r[0] for r in con.execute(
        "SELECT DISTINCT app_id FROM signals WHERE source='play_review' AND fetched_day >= ?", (week,))}
    return [(r["app_id"], r["title"]) for r in rows if not r["flags"] and r["app_id"] not in done][:n]


def collect(con):
    apps = pick_apps(con, config.REVIEW_APPS_PER_DAY)
    total = 0
    for app_id, title in apps:
        total += db.add_signals(con, to_rows(app_id, title, fetch_low_star(app_id)))
    log.info("Review Play: %d tín hiệu mới từ %d app.", total, len(apps))
    return total
