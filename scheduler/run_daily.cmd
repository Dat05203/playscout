@echo off
rem Chạy PlayScout một lần bằng tay (có cửa sổ). Lịch 6:00 dùng run_hidden.py để chạy ngầm.
cd /d "%~dp0.."
if not exist logs mkdir logs
set PYTHONIOENCODING=utf-8
".venv\Scripts\python.exe" run_daily.py >> "logs\scheduler.txt" 2>&1
