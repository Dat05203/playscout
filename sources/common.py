"""Tiện ích HTTP chung cho các nguồn tín hiệu."""
import json
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "windows:playscout:v0.2 (personal app research tool)"

# Cụm từ cho thấy người dùng đang CẦN một app
REQUEST_PHRASES = [
    '"is there an app"',
    '"looking for an app"',
    '"I wish there was an app"',
    '"app that can"',
    '"any app that"',
    '"someone should make an app"',
    '"why is there no app"',
]


def http_json(url, params=None, headers=None, data=None, method=None, timeout=30, retries=3):
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    body = None
    if data is not None:
        body = data if isinstance(data, bytes) else json.dumps(data).encode("utf-8")
    h = {"User-Agent": UA, "Accept": "application/json", **(headers or {})}
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=body, headers=h, method=method)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 500, 502, 503):
                time.sleep(5 * (attempt + 1))
                continue
            raise
        except urllib.error.URLError as e:
            last = e
            time.sleep(3 * (attempt + 1))
    raise last


def clip(text, n=1500):
    text = (text or "").strip()
    return text if len(text) <= n else text[:n] + "…"
