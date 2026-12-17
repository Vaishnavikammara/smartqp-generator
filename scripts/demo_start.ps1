# Starts SmartQP for the client demo without editing backend\.env.
#   powershell -ExecutionPolicy Bypass -File scripts\demo_start.ps1            (mock LLM, offline, OTP on this console)
#   powershell -ExecutionPolicy Bypass -File scripts\demo_start.ps1 -Live      (Gemini, if a key is configured)
#   add -RealEmail to keep the configured mail gateway (OTP sent by email instead of printed here)
param([switch]$Live, [switch]$RealEmail, [int]$Port = 8000)

$Root = Split-Path -Parent $PSScriptRoot
$Py = Join-Path $Root "venv\Scripts\python.exe"
if (-not (Test-Path $Py)) { Write-Host "venv not found. Run setup.bat first." -ForegroundColor Red; exit 1 }

# Demo: no OTP at login and no email sent (process only; backend\.env is not changed)
$env:SMARTQP_DISABLE_OTP = "true"
if ($Live) { $env:SMARTQP_LLM_MODE = "live" } else { $env:SMARTQP_LLM_MODE = "mock" }
if (-not $RealEmail) {
  # Blank mail gateways for this process only, so OTP codes print in this window (development path).
  foreach ($k in "RESEND_API_KEY","BREVO_API_KEY","SMTP_HOST","SMTP_USER","SMTP_PASSWORD") { Set-Item -Path "Env:$k" -Value "" }
}

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " SmartQP demo  |  LLM mode: $($env:SMARTQP_LLM_MODE)  |  OTP: $(if ($RealEmail) {'email'} else {'printed in this window'})" -ForegroundColor Green
Write-Host " Open http://localhost:$Port    (Ctrl+C to stop)" -ForegroundColor Yellow
Write-Host "==========================================================" -ForegroundColor Cyan
Set-Location (Join-Path $Root "backend")
& $Py -m uvicorn app.main:app --host 127.0.0.1 --port $Port
