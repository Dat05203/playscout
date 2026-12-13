"""Google Trends: mức quan tâm TƯƠNG ĐỐI (0–100) theo tuần trong 12 tháng, cho 1–5 từ khóa.

Không có API chính thức công khai; tool gọi cùng địa chỉ mà trang trends.google.com dùng, chỉ khi bạn bấm
(không quét hằng ngày) và lưu kết quả 1 ngày. Google hay trả lỗi 429 (quá nhiều yêu cầu): khi đó hiện link
mở thẳng trang Google Trends. Đây KHÔNG phải số lượt tìm kiếm tuyệt đối.
"""
import http.cookiejar
import json
import urllib.parse
import urllib.request

import db
import net

BASE = "https://trends.google.com/trends"
SCHEMA = "CREATE TABLE IF NOT EXISTS trends_cache (key TEXT PRIMARY KEY, day TEXT, data TEXT)"


def link(keywords, geo="US"):
    q = ",".join(keywords)
    return f"{BASE}/explore?date=today%2012-m&geo={geo}&q={urllib.parse.quote(q)}"


def _opener():
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.addheaders = [("User-Agent", net.UA), ("Accept-Language", "en-US")]
    try:
        op.open(f"{BASE}/explore?geo=US", timeout=20).read()   # lấy cookie NID (trang có thể trả 429, vẫn có cookie)
    except Exception:
        pass
    return op


def _json(txt):
    return json.loads(txt[txt.index("{"):])


def interest(keywords, geo="US", timeframe="today 12-m"):
    """Trả về list dict {date, <từ khóa>: giá trị}. Ném lỗi nếu Google từ chối."""
    keywords = [k.strip() for k in keywords if k.strip()][:5]
    key = f"{geo}|{timeframe}|{'|'.join(keywords)}"
    con = db.connect()
    con.execute(SCHEMA)
    r = con.execute("SELECT data FROM trends_cache WHERE key = ? AND day = ?", (key, db.today())).fetchone()
    if r:
        con.close()
        return json.loads(r[0])
    op = _opener()
    req = {"comparisonItem": [{"keyword": k, "geo": geo, "time": timeframe} for k in keywords],
           "category": 0, "property": ""}
    j = _json(op.open(f"{BASE}/api/explore?hl=en-US&tz=0&req={urllib.parse.quote(json.dumps(req))}",
                      timeout=20).read().decode("utf-8"))
    w = next(x for x in j["widgets"] if x["id"] == "TIMESERIES")
    j2 = _json(op.open(f"{BASE}/api/widgetdata/multiline?hl=en-US&tz=0&req="
                       f"{urllib.parse.quote(json.dumps(w['request']))}&token={w['token']}",
                       timeout=20).read().decode("utf-8"))
    rows = []
    for p in j2["default"]["timelineData"]:
        d = {"date": int(p["time"])}
        for k, v in zip(keywords, p["value"]):
            d[k] = v
        rows.append(d)
    con.execute("INSERT OR REPLACE INTO trends_cache VALUES (?,?,?)", (key, db.today(), json.dumps(rows)))
    con.commit()
    con.close()
    return rows
