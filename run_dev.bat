@echo off
title SmartQP - Developer Mode (Live Reload)
cd /d "%~dp0"
rem OTP verification is ON (uses backend\.env settings and SMTP delivery)
set SMARTQP_DISABLE_OTP=false

echo =====================================================================
echo         SmartQP - Developer Mode (Dual Live-Reload)
echo =====================================================================
echo  * Starting Backend API with --reload on http://127.0.0.1:8000
echo  * Starting Vite React Frontend on http://127.0.0.1:3000
echo =====================================================================
echo.

start "SmartQP Backend (Uvicorn)" cmd /k "cd /d "%~dp0backend" && "..\venv\Scripts\python.exe" -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"

start "SmartQP Frontend (Vite)" cmd /k "cd /d "%~dp0frontend" && npm run dev"

echo Both backend and frontend development servers have been launched in separate windows!
echo   Frontend (Vite UI): http://localhost:3000
echo   Backend (FastAPI):  http://localhost:8000
echo   API Docs:           http://localhost:8000/docs
echo.
pause
