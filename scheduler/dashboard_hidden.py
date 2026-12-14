"""Chạy dashboard Streamlit ngầm (pythonw, không cửa sổ) ở http://localhost:8501. Log: logs/dashboard.txt.
Nếu cổng 8501 đã có dashboard chạy thì thoát luôn."""
import os
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
with socket.socket() as s:
    s.settimeout(1)
    if s.connect_ex(("127.0.0.1", 8501)) == 0:
        sys.exit(0)
(ROOT / "logs").mkdir(exist_ok=True)
sys.stdout = sys.stderr = open(ROOT / "logs" / "dashboard.txt", "a", encoding="utf-8", buffering=1)
from streamlit.web import cli  # noqa: E402

sys.argv = ["streamlit", "run", str(ROOT / "dashboard" / "app.py"), "--server.headless", "true"]
sys.exit(cli.main())
