"""Chạy run_daily.py không mở cửa sổ (Task Scheduler gọi bằng pythonw.exe). Ghi log vào logs/scheduler.txt."""
import os
import runpy
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
(ROOT / "logs").mkdir(exist_ok=True)
log = open(ROOT / "logs" / "scheduler.txt", "a", encoding="utf-8", buffering=1)
sys.stdout = sys.stderr = log
print(f"\n===== {datetime.now():%Y-%m-%d %H:%M} bắt đầu (Task Scheduler) =====")
if "--selftest" in sys.argv:   # kiểm tra đường dẫn + log, không quét
    import config  # noqa: F401
    print(f"===== selftest ok: {sys.executable} · {ROOT} =====")
    sys.exit(0)
sys.argv = ["run_daily.py"] + sys.argv[1:]
try:
    runpy.run_path(str(ROOT / "run_daily.py"), run_name="__main__")
    print(f"===== {datetime.now():%Y-%m-%d %H:%M} xong =====")
except SystemExit as e:
    print(f"===== {datetime.now():%Y-%m-%d %H:%M} kết thúc, mã {e.code} =====")
except Exception:
    import traceback
    traceback.print_exc()
    print(f"===== {datetime.now():%Y-%m-%d %H:%M} LỖI =====")
