@echo off
rem SmartQP demo start for cmd. Mock LLM, OTP printed in this window. Does not edit backend\.env.
rem Usage: scripts\demo_start.bat          (mock)
rem        scripts\demo_start.bat live     (Gemini, if a key is configured)
cd /d "%~dp0.."
if not exist "venv\Scripts\python.exe" (
  echo venv not found. Run setup.bat first.
  exit /b 1
)
if /I "%1"=="live" (set SMARTQP_LLM_MODE=live) else (set SMARTQP_LLM_MODE=mock)
set SMARTQP_DISABLE_OTP=true
set RESEND_API_KEY=
set BREVO_API_KEY=
set SMTP_HOST=
set SMTP_USER=
set SMTP_PASSWORD=
echo SmartQP demo - LLM mode %SMARTQP_LLM_MODE% - OTP printed in this window - http://localhost:8000
cd backend
"..\venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
