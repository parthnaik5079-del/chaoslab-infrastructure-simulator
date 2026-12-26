@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
if not exist frontend\node_modules (cd frontend && call npm ci && cd ..)
start "ChaosLab API" .venv\Scripts\python.exe -m uvicorn app.api.main:app --app-dir backend --host 127.0.0.1 --port 8000
cd frontend
call npm run dev

