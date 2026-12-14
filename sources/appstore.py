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


# ------------------------------------------------------------------ tra cứu app iOS (trang Tra cứu)

def _full(r):
    """Bản ghi đầy đủ từ API search/lookup của Apple."""
    return {
        "ios_id": str(r.get("trackId")), "title": r.get("trackName"), "developer": r.get("artistName"),
        "seller": r.get("sellerName"), "seller_url": r.get("sellerUrl"), "bundle_id": r.get("bundleId"),
        "genre": r.get("primaryGenreName"), "genres": r.get("genres") or [],
        "is_game": r.get("primaryGenreName") == "Games" or "Games" in (r.get("genres") or []),
        "score": r.get("averageUserRating"), "ratings": r.get("userRatingCount"),
        "score_cur": r.get("averageUserRatingForCurrentVersion"),
        "ratings_cur": r.get("userRatingCountForCurrentVersion"),
        "price": r.get("price"), "price_text": r.get("formattedPrice"),
        "released": (r.get("releaseDate") or "")[:10], "updated": (r.get("currentVersionReleaseDate") or "")[:10],
        "version": r.get("version"), "release_notes": r.get("releaseNotes"),
        "age_rating": r.get("trackContentRating") or r.get("contentAdvisoryRating"),
        "size_mb": round(int(r["fileSizeBytes"]) / 1e6, 1) if r.get("fileSizeBytes") else None,
        "languages": r.get("languageCodesISO2A") or [], "min_os": r.get("minimumOsVersion"),
        "description": r.get("description") or "", "url": r.get("trackViewUrl"),
        "icon": r.get("artworkUrl512") or r.get("artworkUrl100"),
        "screenshots": r.get("screenshotUrls") or r.get("ipadScreenshotUrls") or [],
    }


def search_full(term, country="us", limit=50):
    res = http_json("https://itunes.apple.com/search",
                    {"term": term, "entity": "software", "country": country, "limit": limit})
    return [_full(r) for r in res.get("results", []) if r.get("trackId")]


def lookup(ios_id, country="us"):
    res = http_json("https://itunes.apple.com/lookup", {"id": ios_id, "country": country})
    rs = [r for r in res.get("results", []) if r.get("trackId")]
    return _full(rs[0]) if rs else None


def reviews(ios_id, country="us", pages=4):
    """Review mới nhất (RSS công khai của Apple, tối đa 10 trang × 50)."""
    out = []
    for p in range(1, pages + 1):
        try:
            d = http_json(f"https://itunes.apple.com/{country}/rss/customerreviews/page={p}/id={ios_id}"
                          "/sortby=mostrecent/json")
        except Exception:
            break
        entries = (d.get("feed") or {}).get("entry") or []
        if isinstance(entries, dict):
            entries = [entries]
        got = 0
        for e in entries:
            if "im:rating" not in e:
                continue
            got += 1
            out.append({"stars": int(e["im:rating"]["label"]), "title": e.get("title", {}).get("label", ""),
                        "text": e.get("content", {}).get("label", ""), "version": e.get("im:version", {}).get("label"),
                        "date": (e.get("updated", {}).get("label") or "")[:10],
                        "author": e.get("author", {}).get("name", {}).get("label", "")})
        if got < 50:
            break
    return out


def find_android(con, ios_id, title, developer, recheck_days=14):
    """Bản Android của app iOS (dùng lại bảng ios_android; tìm trên Google Play nếu chưa kiểm tra)."""
    import db
    import net
    from google_play_scraper import search
    from sources import charts
    charts.ensure(con)
    row = con.execute("SELECT android_id, method, checked FROM ios_android WHERE ios_id = ? "
                      "AND checked >= date('now', ?)", (ios_id, f"-{recheck_days} days")).fetchone()
    if row:
        return row[0], row[1]
    hit, method = None, None
    nt, nd = charts._norm(title), charts._norm_dev(developer)
    for a, t, d in con.execute("SELECT app_id, title, developer FROM apps"):
        if charts._norm(t) == nt and (not nd or not charts._norm_dev(d) or nd in charts._norm_dev(d)
                                      or charts._norm_dev(d) in nd):
            hit, method = a, "trùng tên + nhà phát triển (dữ liệu sẵn có)"
            break
    if not hit:
        try:
            res = net.call(search, title, lang="en", country="us", n_hits=10, bucket="search")
        except Exception:
            res = None
            method = "lỗi khi tìm"
        for i, r in enumerate(res or []):
            if charts.same_app(title, developer, r.get("title"), r.get("developer"), top=i < 3):
                hit, method = r.get("appId"), "tìm trên Google Play"
                break
    con.execute("INSERT OR REPLACE INTO ios_android VALUES (?,?,?,?,?,?)",
                (ios_id, title, developer, hit, method or "không tìm thấy", db.today()))
    con.commit()
    return hit, method or "không tìm thấy"


IOS_SNAP_SQL = """CREATE TABLE IF NOT EXISTS ios_snapshots (
    ios_id TEXT, day TEXT, ratings INTEGER, score REAL, version TEXT, PRIMARY KEY (ios_id, day))"""


def snapshot(con, a):
    """Lưu số đánh giá hôm nay → xem tốc độ tăng đánh giá khi tra lại các ngày sau."""
    import db
    con.execute(IOS_SNAP_SQL)
    con.execute("INSERT OR REPLACE INTO ios_snapshots VALUES (?,?,?,?,?)",
                (a["ios_id"], db.today(), a.get("ratings"), a.get("score"), a.get("version")))
    con.commit()
    return con.execute("SELECT day, ratings, score FROM ios_snapshots WHERE ios_id = ? ORDER BY day",
                       (a["ios_id"],)).fetchall()
