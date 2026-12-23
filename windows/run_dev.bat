@echo off
cd /d "%~dp0"
if not exist ".venv" (
    python -m venv .venv
    .venv\Scripts\pip install --upgrade pip
    .venv\Scripts\pip install -r requirements.txt
)
.venv\Scripts\python.exe desktop_app.py
