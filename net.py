"""Gửi yêu cầu tới Google Play: giới hạn tốc độ chung, thử lại khi lỗi, đếm thống kê."""
import random
import threading
import time
import urllib.error
import urllib.request

import config

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")


class NotFound(Exception):
    pass


class Stats:
    def __init__(self):
        self.lock = threading.Lock()
        self.requests = 0
        self.errors = 0
        self.rate_limited = 0
        self.seconds = 0.0

    def add(self, secs=0.0, error=False, limited=False):
        with self.lock:
            self.requests += 1
            self.seconds += secs
            self.errors += int(error)
            self.rate_limited += int(limited)


stats = Stats()
_lock = threading.Lock()
_next_slot = {}
_pause_until = 0.0


def _rate(bucket):
    return config.SEARCH_REQ_PER_SEC if bucket == "search" else config.MAX_REQ_PER_SEC


def wait_turn(bucket="page"):
    """Chờ tới lượt gửi. Mỗi loại yêu cầu (trang app / tìm kiếm) có giới hạn tốc độ riêng."""
    with _lock:
        now = time.monotonic()
        start = max(now, _next_slot.get(bucket, 0.0), _pause_until)
        _next_slot[bucket] = start + 1.0 / _rate(bucket)
    delay = start - time.monotonic() + random.uniform(0, 0.15)
    if delay > 0:
        time.sleep(delay)


def pause_all(seconds):
    """Khi bị Google hạn chế: tạm dừng mọi luồng."""
    global _pause_until
    with _lock:
        _pause_until = max(_pause_until, time.monotonic() + seconds)


def get(url):
    last = None
    for attempt in range(config.MAX_RETRIES):
        wait_turn()
        t = time.perf_counter()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                       "Accept-Language": "en-US,en;q=0.9"})
            with urllib.request.urlopen(req, timeout=config.TIMEOUT_SEC) as r:
                html = r.read().decode("utf-8", "ignore")
            stats.add(time.perf_counter() - t)
            return html
        except urllib.error.HTTPError as e:
            if e.code == 404:
                stats.add(time.perf_counter() - t)
                raise NotFound(url)
            limited = e.code in (429, 503)
            stats.add(time.perf_counter() - t, error=True, limited=limited)
            last = e
            if limited:
                pause_all(config.BACKOFF_BASE_SEC * (2 ** attempt))
        except Exception as e:  # mạng chập chờn, timeout
            stats.add(time.perf_counter() - t, error=True)
            last = e
        time.sleep(config.BACKOFF_BASE_SEC * (attempt + 1))
    raise last


def call(fn, *a, bucket="page", **kw):
    """Gọi một hàm của thư viện scraper (vd search) nhưng vẫn tuân theo giới hạn tốc độ."""
    last = None
    for attempt in range(config.MAX_RETRIES):
        wait_turn(bucket)
        t = time.perf_counter()
        try:
            res = fn(*a, **kw)
            stats.add(time.perf_counter() - t)
            return res
        except Exception as e:
            limited = "429" in str(e) or "503" in str(e)
            stats.add(time.perf_counter() - t, error=True, limited=limited)
            last = e
            if limited:
                pause_all(config.BACKOFF_BASE_SEC * (2 ** attempt))
            time.sleep(config.BACKOFF_BASE_SEC * (attempt + 1))
    raise last
