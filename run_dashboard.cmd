@echo off
rem Mở dashboard PlayScout tại http://localhost:8501
cd /d "%~dp0"
".venv\Scripts\streamlit.exe" run dashboard\app.py --server.headless false
