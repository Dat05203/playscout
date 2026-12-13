"""Gợi ý tìm kiếm (autocomplete) của Google Play — cùng endpoint trang web Play dùng khi bạn gõ ô tìm kiếm.
Từ khóa gợi ý xuất hiện lần đầu thường là dấu hiệu sớm của trend."""
import json
import logging
import urllib.parse
import urllib.request

import collect
import db
import net

log = logging.getLogger("playsuggest")
URL = "https://play.google.com/_/PlayStoreUi/data/batchexecute?rpcids=IJ4APc&hl=en&gl=us"


def suggest(term):
    inner = json.dumps([[None, [term], [10], [2], 4]])
    body = urllib.parse.urlencode({"f.req": json.dumps([[["IJ4APc", inner]]])}).encode()

    def _do():
        req = urllib.request.Request(URL, data=body, headers={
            "User-Agent": net.UA, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read().decode("utf-8")

    raw = net.call(_do, bucket="search")
    # Phản hồi dạng: )]}'\n\n[["wrb.fr","IJ4APc","<json>",...]]
    for line in raw.splitlines():
        if line.startswith("[["):
            outer = json.loads(line)
            data = json.loads(outer[0][2]) if outer[0][2] else None
            if not data:
                return []
            return [s[0] for s in (data[0][0] or []) if s and s[0]]
    return []


def collect_all(con, seeds=None):
    """Lấy gợi ý cho mọi từ khóa hạt giống; lưu lần đầu thấy / lần cuối thấy."""
    seeds = seeds or [kw for kw, _ in collect.load_keywords() if kw.isascii()]
    today = db.today()
    new = 0
    for i, seed in enumerate(seeds):
        if i % 20 == 0:
            con.commit()  # lưu dần, lỡ bị ngắt giữa chừng vẫn giữ được phần đã lấy
        try:
            sugs = suggest(seed)
        except Exception as e:
            log.warning("Gợi ý '%s' lỗi: %r", seed, e)
            continue
        for rank, s in enumerate(sugs, 1):
            kw = s.lower().strip()
            if con.execute("SELECT 1 FROM suggestions WHERE keyword = ?", (kw,)).fetchone():
                con.execute("UPDATE suggestions SET last_seen = ?, rank = ? WHERE keyword = ?", (today, rank, kw))
            else:
                con.execute("INSERT INTO suggestions VALUES (?,?,?,?,?)", (kw, seed, rank, today, today))
                new += 1
    con.commit()
    log.info("Gợi ý Play: %d từ khóa gợi ý thấy hôm nay lần đầu (từ %d từ gốc).", new, len(seeds))
    return new
