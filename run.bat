@echo off
REM Free Meeting Notes — run the web app (Windows)
cd /d %~dp0
if not exist .venv python -m venv .venv
.venv\Scripts\pip install -q -r requirements.txt
.venv\Scripts\python -m meeting_notes
