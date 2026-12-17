"""
Builds ..\\SmartQP_Submission.zip from tracked files plus the built UI and a clean demo database.
Excludes .env files, node_modules, backups, papers, __pycache__ and any database with real data.
"""
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT.parent / "SmartQP_Submission.zip"
EXCLUDE_PARTS = {"node_modules", "backups", "papers", "__pycache__", ".pytest_cache", "venv"}

# 1. Clean demo database containing only demo accounts and the two confirmed plans
demo_db = Path(tempfile.gettempdir()) / "smartqp_demo_submission.db"
if demo_db.exists():
    demo_db.unlink()
env = dict(os.environ, DATABASE_URL=f"sqlite:///{demo_db.as_posix()}", SMARTQP_LLM_MODE="mock")
subprocess.run([sys.executable, str(ROOT / "scripts" / "seed_demo.py")], env=env, check=True, capture_output=True)
import sqlite3  # noqa: E402
con = sqlite3.connect(demo_db)
users = [r[0] for r in con.execute("select user_id from users")]
con.close()
assert all(u.startswith("demo.") for u in users), users

# 2. Files
tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
files = []
for f in tracked:
    parts = set(Path(f).parts)
    name = Path(f).name
    if parts & EXCLUDE_PARTS or name == ".env" or name.endswith(".env") or name.endswith(".db"):
        continue
    if (ROOT / f).is_file():
        files.append(f)
dist = ROOT / "frontend" / "dist"
files += [p.relative_to(ROOT).as_posix() for p in dist.rglob("*") if p.is_file()]

if OUT.exists():
    OUT.unlink()
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(set(files)):
        z.write(ROOT / f, f"SmartQP/{f}")
    z.write(demo_db, "SmartQP/smartqp.db")
with zipfile.ZipFile(OUT) as z:
    names = z.namelist()
bad = [n for n in names if n.endswith("/.env") or "/node_modules/" in n or "/backups/" in n or "/papers/" in n or "__pycache__" in n]
assert not bad, bad
print(f"{OUT} : {len(names)} files, {OUT.stat().st_size // 1024} KB; demo users: {', '.join(users)}")
