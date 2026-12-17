@echo off
title SmartQP - AI Question Paper Generator
cd /d "%~dp0"
rem OTP verification is ON (uses backend\.env settings and SMTP delivery)
set SMARTQP_DISABLE_OTP=false

echo =====================================================================
echo         SmartQP - AI-Based Question Paper Generation System
echo =====================================================================
echo.
echo Server starting at: http://localhost:8000
echo Swagger API Docs:   http://localhost:8000/docs
echo Health Check:       http://localhost:8000/api/health
echo.
echo Press Ctrl+C in this window anytime to stop the server.
echo =====================================================================
echo.

if exist "venv\Scripts\python.exe" (
    "venv\Scripts\python.exe" run_app.py
) else (
    echo [WARNING] venv not found, falling back to system python...
    python run_app.py
)

pause
