"""Đóng gói dữ liệu (data/playscout.db + reports/) thành playscout-data.zip để chuyển sang máy khác.

Chạy:  .venv\\Scripts\\python backup_data.py
An toàn cả khi dashboard đang mở (dùng sao lưu của SQLite). Không bao giờ đưa .env vào gói.
"""
import sqlite3
import tempfile
import zipfile
from pathlib import Path

import config

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "playscout-data.zip"


def main():
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "playscout.db"
        src, dst = sqlite3.connect(config.DB_PATH), sqlite3.connect(copy)
        src.backup(dst)
        src.close()
        dst.execute("PRAGMA journal_mode=DELETE")
        ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
        dst.close()
        if ok != "ok":
            raise SystemExit(f"Dữ liệu lỗi: {ok}")
        with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            z.write(copy, "data/playscout.db")
            for f in sorted((ROOT / "reports").glob("*.*")):
                z.write(f, f"reports/{f.name}")
    print(f"{OUT.name}: {OUT.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
