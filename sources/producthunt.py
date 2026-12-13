"""Product Hunt API v2 (GraphQL). Cần PRODUCTHUNT_TOKEN (Developer Token) trong .env."""
import logging

import db
import envfile
from sources.common import clip, http_json

log = logging.getLogger("producthunt")
QUERY = """
query { posts(order: NEWEST, first: 50) { edges { node {
  id name tagline description votesCount commentsCount url createdAt
  topics(first: 5) { edges { node { name } } }
} } } }"""


def collect(con):
    tok = envfile.get("PRODUCTHUNT_TOKEN")
    if not tok:
        log.info("Product Hunt: chưa có khóa trong .env, bỏ qua.")
        return None
    try:
        res = http_json("https://api.producthunt.com/v2/api/graphql", data={"query": QUERY},
                        headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
                        method="POST")
    except Exception as e:
        log.warning("Product Hunt lỗi: %r", e)
        return None
    rows = []
    for edge in (res.get("data") or {}).get("posts", {}).get("edges", []):
        n = edge["node"]
        topics = ", ".join(t["node"]["name"] for t in n.get("topics", {}).get("edges", []))
        rows.append({
            "id": f"ph:{n['id']}", "source": "producthunt", "kind": "launch",
            "title": clip(f"{n['name']} — {n.get('tagline', '')}", 300),
            "body": clip(n.get("description")), "url": n.get("url"),
            "score": n.get("votesCount") or 0, "comments": n.get("commentsCount") or 0,
            "created": n.get("createdAt"), "query": "newest", "community": topics,
        })
    k = db.add_signals(con, rows)
    log.info("Product Hunt: %d tín hiệu mới (%d tìm thấy).", k, len(rows))
    return k
