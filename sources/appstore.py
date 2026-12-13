"""Tìm đối thủ trên App Store qua API tìm kiếm công khai của Apple (không cần tài khoản)."""
from sources.common import http_json


def search(term, country="us", limit=8):
    res = http_json("https://itunes.apple.com/search",
                    {"term": term, "entity": "software", "country": country, "limit": limit})
    return [{
        "store": "App Store", "app_id": str(r.get("trackId")), "title": r.get("trackName"),
        "developer": r.get("artistName"), "score": r.get("averageUserRating"),
        "ratings": r.get("userRatingCount"), "price": r.get("price"),
        "released": (r.get("releaseDate") or "")[:10], "updated": (r.get("currentVersionReleaseDate") or "")[:10],
        "genre": r.get("primaryGenreName"), "url": r.get("trackViewUrl"), "icon": r.get("artworkUrl100"),
        "installs": None,
    } for r in res.get("results", [])]
