"""
Seeds demo accounts and two confirmed course plans for the client demo.

Idempotent: existing users and plans are left alone. Never edits backend/.env.
Accounts (local demo only):
  demo.faculty    faculty
  demo.moderator  faculty + moderator
Password: the value of SMARTQP_DEMO_PASSWORD if set, otherwise DEMO_PASSWORD below.
A primary admin is created only if the database has no admin yet (user id: demo.admin).

Usage:  venv\\Scripts\\python.exe scripts\\seed_demo.py
"""
import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.chdir(ROOT / "backend")

DEMO_PASSWORD = os.environ.get("SMARTQP_DEMO_PASSWORD") or "SmartQP#Demo2026"
PLANS = ["CAI2502_Deep_Learning.docx", "CAI3400_Image_Processing.docx"]

from app.main import app  # noqa: E402,F401  (runs the additive migrations)
from app.database import SessionLocal  # noqa: E402
from app.models import User, SubjectCoursePlan  # noqa: E402
from app.auth import get_password_hash  # noqa: E402
from app.routers.modules_router import save_confirmed_plan  # noqa: E402
from app.services.extraction.adapter import parse_course_plan_document  # noqa: E402


def ensure_user(db, user_id, name, email, role, roles, institute, admin=False):
    u = db.query(User).filter(User.user_id == user_id).first()
    if u:
        print(f"  exists : {user_id}")
        return u
    kwargs = dict(user_id=user_id, email=email, full_name=name, institute_name=institute,
                  department="Artificial Intelligence and Robotics", role=role, mobile_number="9000000000",
                  is_active=True, is_first_login=False, hashed_password=get_password_hash(DEMO_PASSWORD))
    if hasattr(User, "roles"):
        kwargs["roles"] = roles
    if admin and hasattr(User, "is_primary_admin"):
        kwargs["is_primary_admin"] = True
    u = User(**kwargs)
    db.add(u)
    db.commit()
    db.refresh(u)
    print(f"  created: {user_id} ({roles})")
    return u


def main():
    db = SessionLocal()
    try:
        print("Accounts")
        if db.query(User).filter(User.role == "admin").count() == 0:
            ensure_user(db, "demo.admin", "Demo Administrator", "demo.admin@smartqp.local", "admin", "admin",
                        "Presidency University", admin=True)
        else:
            print("  admin  : an administrator already exists; not creating one")
        fac = ensure_user(db, "demo.faculty", "Demo Faculty", "demo.faculty@smartqp.local", "faculty", "faculty",
                          "Presidency University")
        ensure_user(db, "demo.moderator", "Demo Moderator", "demo.moderator@smartqp.local", "faculty",
                    "faculty,moderator", "Presidency University")

        print("Confirmed course plans for demo.faculty")
        for name in PLANS:
            path = ROOT / "tests" / "fixtures" / "course_plans" / name
            plan = parse_course_plan_document(str(path), name)
            exists = db.query(SubjectCoursePlan).filter(SubjectCoursePlan.user_id == fac.id,
                                                        SubjectCoursePlan.subject_code == plan["course_code"]).first()
            if exists:
                print(f"  exists : {plan['course_code']} {plan['course_name']} (id {exists.id})")
                continue
            payload = {k: v for k, v in plan.items() if k not in ("document_blocks", "raw_text")}
            payload.update({"confirmed": True, "filename": name})
            subj = asyncio.run(save_confirmed_plan(payload, current_user=fac, db=db))
            print(f"  created: {plan['course_code']} {plan['course_name']} (id {subj.id}, {len(plan['modules'])} modules, "
                  f"{len(plan['course_outcomes'])} COs, confirmed)")
        print("\nDone. Log in at http://localhost:8000 with user id demo.faculty (password: SMARTQP_DEMO_PASSWORD or the"
              " default in scripts/seed_demo.py).")
    finally:
        db.close()


if __name__ == "__main__":
    main()
