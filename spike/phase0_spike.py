"""Giai đoạn 0 — kiểm tra scraper Google Play còn lấy đủ dữ liệu cho PlayScout.

Kiểm tra:
  1. app(): có realInstalls, released, ratings, histogram, genre, ads/IAP không
  2. search(): mỗi từ khóa trả về bao nhiêu app
  3. Mở rộng danh sách: đọc link app khác trên trang chi tiết (thay cho similar())
  4. reviews(): lấy được review 1-2 sao mới nhất, có token để lấy tiếp
  5. Tốc độ: bao nhiêu giây cho một lần lấy chi tiết app, có bị chặn không
  6. Thử chấm "bứt phá": app ra mắt <= 180 ngày, installs / số ngày tuổi

Chạy: .venv\\Scripts\\python spike\\phase0_spike.py
Kết quả: spike/out/phase0_result.json
"""
import json
import re
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

from google_play_scraper import Sort, app, reviews, search

OUT = Path(__file__).parent / "out"
OUT.mkdir(exist_ok=True)
TODAY = datetime.now()
DELAY = 1.0  # giây giữa các yêu cầu

KNOWN_APPS = ["com.whatsapp", "com.zing.zalo", "com.openai.chatgpt"]
KEYWORDS = ["ai astrology", "ai photo generator", "obby", "ai photo editor", "horoscope"]
COUNTRIES = [("us", "en"), ("vn", "vi")]

FIELDS = ["title", "installs", "minInstalls", "realInstalls", "released", "updated",
          "score", "ratings", "reviews", "histogram", "genre", "genreId",
          "containsAds", "offersIAP", "free", "developer", "developerId"]

result = {"run_at": TODAY.isoformat(timespec="seconds"), "checks": {}, "errors": []}
timings = []


def timed(fn, *a, **kw):
    t = time.perf_counter()
    try:
        return fn(*a, **kw)
    finally:
        timings.append(time.perf_counter() - t)
        time.sleep(DELAY)


def parse_released(s):
    if not s:
        return None
    for fmt in ("%b %d, %Y", "%d thg %m, %Y", "%d %b %Y"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None


# 1. Chi tiết app
details = {}
for country, lang in COUNTRIES:
    for pid in KNOWN_APPS:
        try:
            d = timed(app, pid, lang=lang, country=country)
            details[f"{pid}@{country}"] = {f: d.get(f) for f in FIELDS}
        except Exception as e:
            result["errors"].append(f"app {pid}@{country}: {e!r}")
result["checks"]["app_details"] = details
present = {f: all(v.get(f) is not None for v in details.values()) for f in FIELDS}
result["checks"]["field_presence"] = present

# 2. Tìm theo từ khóa
search_hits = {}
found_ids = set()
for country, lang in COUNTRIES:
    for kw in KEYWORDS:
        try:
            r = timed(search, kw, lang=lang, country=country, n_hits=30)
            ids = [x["appId"] for x in r if x.get("appId")]
            search_hits[f"{kw}@{country}"] = len(ids)
            found_ids.update(ids)
        except Exception as e:
            result["errors"].append(f"search {kw}@{country}: {e!r}")
result["checks"]["search_hits"] = search_hits
result["checks"]["unique_ids_from_search"] = len(found_ids)

# 3. Mở rộng: link app khác trên trang chi tiết (app tương tự / cùng nhà phát triển)
def page_links(pid, country="us", lang="en"):
    url = f"https://play.google.com/store/apps/details?id={pid}&hl={lang}&gl={country}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore")
    ids = set(re.findall(r"/store/apps/details\?id=([\w.]+)", html)) - {pid}
    return sorted(ids)

expand = {}
for pid in list(found_ids)[:3]:
    try:
        links = timed(page_links, pid)
        expand[pid] = {"n": len(links), "sample": links[:5]}
    except Exception as e:
        result["errors"].append(f"expand {pid}: {e!r}")
result["checks"]["expand_from_detail_page"] = expand

# 4. Review 1 sao mới nhất
rv = {}
target = next(iter(found_ids), "com.whatsapp")
for star in (1, 2):
    try:
        items, token = timed(reviews, target, lang="en", country="us",
                             sort=Sort.NEWEST, count=100, filter_score_with=star)
        rv[f"{star}_star"] = {
            "n": len(items),
            "has_next_token": bool(token and token.token),
            "newest": str(items[0]["at"]) if items else None,
            "sample": [i["content"][:140] for i in items[:3]],
            "fields": sorted(items[0].keys()) if items else [],
        }
    except Exception as e:
        result["errors"].append(f"reviews {target} {star}*: {e!r}")
result["checks"]["reviews"] = {"app": target, **rv}

# 5 + 6. Lấy chi tiết các app tìm được, đo tốc độ, chấm bứt phá
young = []
for pid in sorted(found_ids)[:60]:
    try:
        d = timed(app, pid, lang="en", country="us")
    except Exception as e:
        result["errors"].append(f"app {pid}: {e!r}")
        continue
    rel = parse_released(d.get("released"))
    if not rel:
        continue
    age = max((TODAY - rel).days, 1)
    if age <= 180:
        inst = d.get("realInstalls") or d.get("minInstalls") or 0
        young.append({"appId": pid, "title": d["title"], "genre": d.get("genre"),
                      "released": d["released"], "age_days": age,
                      "realInstalls": inst, "installs_per_day": round(inst / age),
                      "ratings": d.get("ratings"), "score": d.get("score"),
                      "containsAds": d.get("containsAds")})
young.sort(key=lambda x: x["installs_per_day"], reverse=True)
result["checks"]["young_apps_breakout"] = young

result["checks"]["timing"] = {
    "requests": len(timings),
    "avg_sec": round(sum(timings) / len(timings), 2) if timings else None,
    "max_sec": round(max(timings), 2) if timings else None,
    "est_minutes_for_5000_apps": round(5000 * (sum(timings) / len(timings) + DELAY) / 60)
    if timings else None,
}

(OUT / "phase0_result.json").write_text(
    json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

print("Thiếu trường:", [f for f, ok in present.items() if not ok] or "không")
print("Tìm kiếm:", search_hits, "| app duy nhất:", len(found_ids))
print("Mở rộng:", {k: v["n"] for k, v in expand.items()})
print("Review:", {k: v["n"] for k, v in rv.items()})
print("App trẻ (<=180 ngày):", len(young))
for y in young[:10]:
    print(f"  {y['installs_per_day']:>8,}/ngày  {y['realInstalls']:>11,} cài  {y['age_days']:>3} ngày  {y['title'][:50]}")
print("Thời gian:", result["checks"]["timing"])
print("Lỗi:", len(result["errors"]))
for e in result["errors"][:10]:
    print("  ", e)
sys.exit(0)
