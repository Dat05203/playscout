"""Đọc file .env (nếu có) vào biến môi trường. Không ghi đè biến đã đặt sẵn."""
import os

import config


def load():
    path = config.ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if v and k not in os.environ:
            os.environ[k] = v


def get(name):
    load()
    return os.environ.get(name) or None


load()
