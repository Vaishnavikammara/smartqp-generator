# SmartQP verify: backend tests (mock LLM), frontend type check and build, backend startup smoke test.
# Usage:  powershell -ExecutionPolicy Bypass -File scripts\verify.ps1 [-SkipBuild]
# Prints exactly "VERIFY: PASS" or "VERIFY: FAIL <reason>" on the last line.
param([switch]$SkipBuild)

$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
$Py = Join-Path $Root "venv\Scripts\python.exe"
if (-not (Test-Path $Py)) { $Py = "py" }

function Fail($reason) { Write-Host "VERIFY: FAIL $reason"; exit 1 }

# Offline, isolated environment. load_dotenv() never overrides these.
$TmpDb = Join-Path $env:TEMP "smartqp_verify.db"
$env:SMARTQP_LLM_MODE = "mock"
$env:SMARTQP_TEST_DB = $TmpDb
foreach ($k in "GEMINI_API_KEY","RESEND_API_KEY","BREVO_API_KEY","BREVO_SENDER_EMAIL","SMTP_HOST","SMTP_USER","SMTP_PASSWORD","FAST2SMS_API_KEY","TWILIO_ACCOUNT_SID","TWILIO_AUTH_TOKEN","SMS_GATEWAY_URL") {
  Set-Item -Path "Env:$k" -Value ""
}

Write-Host "== 1/4 Backend tests (mock mode) =="
Push-Location (Join-Path $Root "backend")
& $Py -m pytest tests -q -p no:warnings -p no:cacheprovider
$code = $LASTEXITCODE
Pop-Location
if ($code -ne 0) { Fail "backend tests (exit $code)" }

Write-Host "== 2/4 Frontend type check =="
Push-Location (Join-Path $Root "frontend")
& npx tsc --noEmit
$code = $LASTEXITCODE
if ($code -ne 0) { Pop-Location; Fail "frontend type check" }

if (-not $SkipBuild) {
  Write-Host "== 3/4 Frontend build =="
  & npm run build --silent
  $code = $LASTEXITCODE
  if ($code -ne 0) { Pop-Location; Fail "frontend build" }
} else { Write-Host "== 3/4 Frontend build skipped ==" }
Pop-Location

Write-Host "== 4/4 Backend startup smoke test =="
$SmokeDb = Join-Path $env:TEMP "smartqp_smoke.db"
if (Test-Path $SmokeDb) { Remove-Item $SmokeDb -Force }
$env:DATABASE_URL = "sqlite:///" + ($SmokeDb -replace '\\','/')
$port = 8765
$proc = Start-Process -FilePath $Py -ArgumentList "-m","uvicorn","app.main:app","--host","127.0.0.1","--port",$port -WorkingDirectory (Join-Path $Root "backend") -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $env:TEMP "smartqp_smoke.out") -RedirectStandardError (Join-Path $env:TEMP "smartqp_smoke.err")
$ok = $false
for ($i = 0; $i -lt 60; $i++) {
  Start-Sleep -Milliseconds 500
  try {
    $r = Invoke-RestMethod -Uri "http://127.0.0.1:$port/api/health" -TimeoutSec 2
    if ($r.status -eq "healthy") { $ok = $true; break }
  } catch { }
}
try { Stop-Process -Id $proc.Id -Force -ErrorAction Stop } catch { }
Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
if (-not $ok) { Fail "backend did not report healthy on /api/health (see $env:TEMP\smartqp_smoke.err)" }

Write-Host "VERIFY: PASS"
exit 0
