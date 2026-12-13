@echo off
rem Chạy PlayScout một lần. Task Scheduler gọi file này mỗi sáng.
cd /d "%~dp0.."
set PYTHONIOENCODING=utf-8
".venv\Scripts\python.exe" run_daily.py >> "logs\scheduler.txt" 2>&1
