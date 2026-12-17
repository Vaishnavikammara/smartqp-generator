"""
First-run check: Python, Node, Tesseract, API key and database state, with clear fixes.
Prints only yes/no for secrets; never prints or edits backend/.env.

Usage:  venv\\Scripts\\python.exe scripts\\first_run_check.py
"""
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OK, WARN, BAD = "[ OK ]", "[WARN]", "[FAIL]"
problems = 0


def line(status, what, fix=""):
    global problems
    if status == BAD:
        problems += 1
    print(f"{status} {what}" + (f"\n       Fix: {fix}" if fix and status != OK else ""))


v = sys.version_info
if v[:2] >= (3, 10) and v[:2] <= (3, 12):
    line(OK, f"Python {v.major}.{v.minor}.{v.micro}")
elif v[:2] > (3, 12):
    line(WARN, f"Python {v.major}.{v.minor} (newer than tested)", "Install Python 3.10 to 3.12 and re-run setup.bat; some packages lack wheels for very new versions.")
else:
    line(BAD, f"Python {v.major}.{v.minor}", "Install Python 3.10 or later from python.org (tick 'Add to PATH').")

venv = ROOT / "venv" / "Scripts" / "python.exe"
line(OK if venv.exists() else BAD, "Virtual environment venv\\", "Run setup.bat.")

missing = []
for mod in ("fastapi", "sqlalchemy", "docx", "fitz", "sklearn", "reportlab", "pytesseract"):
    try:
        __import__(mod)
    except Exception:
        missing.append(mod)
line(OK if not missing else BAD, "Python packages" + (f" (missing: {', '.join(missing)})" if missing else ""),
     "Run: venv\\Scripts\\python.exe -m pip install -r requirements.txt")

node = shutil.which("node")
if node:
    try:
        ver = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        ver = "?"
    line(OK, f"Node.js {ver}")
else:
    line(WARN, "Node.js not found", "Only needed to rebuild the UI. The prebuilt frontend\\dist still works.")
dist = ROOT / "frontend" / "dist" / "index.html"
line(OK if dist.exists() else BAD, "Built frontend (frontend\\dist)", "Run: cd frontend && npm install && npm run build")

tess = shutil.which("tesseract") or next((p for p in (r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                                                       r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe") if Path(p).exists()), None)
line(OK if tess else WARN, "Tesseract OCR" + ("" if tess else " not found (scanned PDFs cannot be read)"),
     "Install from https://github.com/UB-Mannheim/tesseract/wiki (default path).")

env_file = ROOT / "backend" / ".env"
line(OK if env_file.exists() else WARN, "backend\\.env present", "Copy backend\\.env.example to backend\\.env and fill in values.")
sys.path.insert(0, str(ROOT / "backend"))
try:
    from app import config  # loads backend/.env the same way the app does
    key = bool((os.getenv("GEMINI_API_KEY") or "").strip())
    mode = (os.getenv("SMARTQP_LLM_MODE") or "").strip() or ("live" if key else "mock")
    line(OK if key else WARN, f"Gemini API key configured: {'yes' if key else 'no'} (LLM mode: {mode})",
         "Optional. Without a key SmartQP uses its offline question engine (mock mode). Add GEMINI_API_KEY to backend\\.env for live mode.")
    mail = any((os.getenv(k) or "").strip() for k in ("RESEND_API_KEY", "BREVO_API_KEY", "SMTP_USER"))
    line(OK, f"Email gateway configured: {'yes (OTP sent by email)' if mail else 'no (OTP printed in the server window)'}")
    db_url = config.DATABASE_URL
    if db_url.startswith("sqlite:///"):
        p = Path(db_url.replace("sqlite:///", ""))
        if p.exists():
            con = sqlite3.connect(str(p))
            tables = {r[0] for r in con.execute("select name from sqlite_master where type='table'")}
            users = con.execute("select count(*) from users").fetchone()[0] if "users" in tables else 0
            admins = con.execute("select count(*) from users where role='admin'").fetchone()[0] if "users" in tables else 0
            plans = con.execute("select count(*) from subject_course_plans").fetchone()[0] if "subject_course_plans" in tables else 0
            con.close()
            line(OK, f"Database {p.name}: {users} users ({admins} admin), {plans} course plans")
            if admins == 0:
                line(WARN, "No administrator yet", "Open http://localhost:8000 and complete the first admin setup, or run scripts\\seed_demo.py.")
        else:
            line(WARN, f"Database {p} not created yet", "It is created on first start (run.bat).")
    else:
        line(OK, "Database: non-SQLite DATABASE_URL configured")
except Exception as e:
    line(BAD, f"Could not load app configuration: {e}", "Run setup.bat, then re-run this check.")

print("\nResult:", "ready" if problems == 0 else f"{problems} problem(s) to fix")
sys.exit(1 if problems else 0)
