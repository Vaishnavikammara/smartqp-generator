#!/usr/bin/env bash
# SmartQP verify (Git Bash / Linux / macOS). Mirrors scripts/verify.ps1.
# Prints exactly "VERIFY: PASS" or "VERIFY: FAIL <reason>" on the last line.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ -x "$ROOT/venv/Scripts/python.exe" ]; then PY="$ROOT/venv/Scripts/python.exe";
elif [ -x "$ROOT/venv/bin/python" ]; then PY="$ROOT/venv/bin/python"; else PY=python3; fi
fail() { echo "VERIFY: FAIL $1"; exit 1; }

export SMARTQP_LLM_MODE=mock
TMPD="${TMPDIR:-${TEMP:-/tmp}}"
export SMARTQP_TEST_DB="$TMPD/smartqp_verify.db"
for k in GEMINI_API_KEY RESEND_API_KEY BREVO_API_KEY BREVO_SENDER_EMAIL SMTP_HOST SMTP_USER SMTP_PASSWORD \
         FAST2SMS_API_KEY TWILIO_ACCOUNT_SID TWILIO_AUTH_TOKEN SMS_GATEWAY_URL; do export "$k="; done

echo "== 1/4 Backend tests (mock mode) =="
(cd "$ROOT/backend" && "$PY" -m pytest tests -q -p no:warnings -p no:cacheprovider) || fail "backend tests"

echo "== 2/4 Frontend type check =="
(cd "$ROOT/frontend" && npx tsc --noEmit) || fail "frontend type check"

if [ "${1:-}" != "--skip-build" ]; then
  echo "== 3/4 Frontend build =="
  (cd "$ROOT/frontend" && npm run build --silent) || fail "frontend build"
fi

echo "== 4/4 Backend startup smoke test =="
SMOKE_DB="$TMPD/smartqp_smoke.db"; rm -f "$SMOKE_DB"
(cd "$ROOT/backend" && DATABASE_URL="sqlite:///$SMOKE_DB" "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port 8766 >/dev/null 2>&1) &
PID=$!
OK=0
for _ in $(seq 1 60); do
  sleep 0.5
  if curl -s http://127.0.0.1:8766/api/health | grep -q healthy; then OK=1; break; fi
done
kill $PID 2>/dev/null; wait $PID 2>/dev/null
[ $OK -eq 1 ] || fail "backend did not report healthy on /api/health"
echo "VERIFY: PASS"
