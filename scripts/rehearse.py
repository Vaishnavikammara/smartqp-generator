"""
Demo rehearsal through the API (no browser), with SMARTQP_DISABLE_OTP=true.

Runs on a throwaway copy of the database so real data is untouched:
login (admin, faculty, moderator), upload both course plans, confirm syllabus, generate 3 sets,
edit a question, export DOCX and PDF, submit, moderator approves, admin lists it.
Prints PASS or the failing step.   Usage: venv\\Scripts\\python.exe scripts\\rehearse.py
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = Path(tempfile.gettempdir()) / "smartqp_rehearsal.db"
if DB.exists():
    DB.unlink()
os.environ.update({"DATABASE_URL": f"sqlite:///{DB.as_posix()}", "SMARTQP_DISABLE_OTP": "true", "SMARTQP_LLM_MODE": "mock",
                   "RESEND_API_KEY": "", "BREVO_API_KEY": "", "SMTP_HOST": "", "SMTP_USER": "", "SMTP_PASSWORD": ""})
sys.path.insert(0, str(ROOT / "backend"))
from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402

PW = "Rehearse#2026"
FIX = ROOT / "tests" / "fixtures" / "course_plans"
CATS = [
    {"category_id": "A", "name": "Part A", "question_type": "short answer", "marks_per_question": 2, "num_questions": 10,
     "module_distribution": {}, "difficulty": "Easy", "bloom_level": "Remember"},
    {"category_id": "B", "name": "Part B", "question_type": "descriptive", "marks_per_question": 5, "num_questions": 6,
     "module_distribution": {}, "difficulty": "Medium", "bloom_level": "Understand"},
    {"category_id": "C", "name": "Part C", "question_type": "descriptive", "marks_per_question": 10, "num_questions": 5,
     "module_distribution": {}, "difficulty": "Hard", "bloom_level": "Apply"},
]


def step(name, ok, detail=""):
    if not ok:
        print(f"FAIL at step: {name} {detail}")
        sys.exit(1)
    print(f"  ok  {name}")


def login(c, uid, portal):
    r = c.post("/api/auth/login-step1", json={"user_id_or_email": uid, "password": PW, "portal": portal})
    step(f"login {uid} ({portal}) without OTP", r.status_code == 200 and r.json().get("access_token"), r.text[:200])
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def main():
    c = TestClient(app)
    r = c.post("/api/auth/admin/setup-initial", json={"user_id": "rehearse.admin", "full_name": "Rehearsal Admin",
               "email": "rehearse.admin@example.edu", "mobile_number": "9000000001", "institute_name": "Presidency University",
               "password": PW})
    step("admin setup", r.status_code == 200, r.text[:200])
    ah = login(c, "rehearse.admin", "admin")
    for fid in ("rehearse.fac", "rehearse.mod"):
        r = c.post("/api/admin/faculty", headers=ah, json={"faculty_name": fid, "faculty_id": fid, "email": f"{fid}@example.edu",
                   "mobile_number": "9000000002", "department": "AI and Robotics", "initial_password": PW})
        step(f"admin creates {fid}", r.status_code == 200, r.text[:200])
    users = c.get("/api/admin/users", headers=ah).json()
    users = users.get("users", users) if isinstance(users, dict) else users
    mod = next(u for u in users if u["user_id"] == "rehearse.mod")
    r = c.post(f"/api/admin/users/{mod['id']}/roles", headers=ah, json={"roles": ["faculty", "moderator"], "primary_role": "faculty"})
    step("admin grants moderator role", r.status_code == 200, r.text[:200])

    fh = login(c, "rehearse.fac", "faculty")
    paper = None
    for name in ("CAI2502_Deep_Learning.docx", "CAI3400_Image_Processing.docx"):
        with open(FIX / name, "rb") as f:
            r = c.post("/api/subjects/parse-course-plan", files={"file": (name, f)}, headers=fh)
        plan = r.json() if r.status_code == 200 else {}
        step(f"upload {name}: {len(plan.get('course_outcomes', []))} COs, {len(plan.get('modules', []))} modules",
             r.status_code == 200 and len(plan["course_outcomes"]) == 5 and len(plan["modules"]) == 5, r.text[:200])
        r = c.post("/api/subjects/save-confirmed-plan", json={**plan, "confirmed": True}, headers=fh)
        step(f"confirm syllabus {plan['course_code']}", r.status_code == 200, r.text[:200])
        sid = r.json()["id"]
        r = c.post("/api/papers/generate", headers=fh, json={"subject_id": sid, "examination_name": "End Semester Examination",
                   "duration_minutes": 180, "num_sets": 3, "target_total_marks": 100, "categories": CATS, "similarity_threshold": 0.85})
        ok = r.status_code == 200 and len(r.json()["sets"]) == 3 and all(s["total_marks"] == 100 for s in r.json()["sets"])
        step(f"generate 3 sets for {plan['course_code']}", ok, r.text[:200])
        paper = paper or r.json()

    q = paper["sets"][0]["questions"][0]
    r = c.put(f"/api/papers/questions/{q['id']}", headers=fh, json={"question_text": q["question_text"] + " Give one example.", "bloom_code": "L2"})
    step("edit a question", r.status_code == 200 and r.json()["bloom_code"] == "L2", r.text[:200])
    sid0 = paper["sets"][0]["id"]
    for fmt in ("docx", "pdf"):
        r = c.get(f"/api/export/{paper['id']}/set/{sid0}/{fmt}", headers=fh)
        step(f"export {fmt.upper()} ({len(r.content)} bytes)", r.status_code == 200 and len(r.content) > 1000, r.text[:200] if r.status_code != 200 else "")
    r = c.post(f"/api/papers/{paper['id']}/submit", headers=fh, json={"notes": "Rehearsal"})
    step("submit to moderator", r.status_code == 200, r.text[:200])

    mh = login(c, "rehearse.mod", "moderator")
    r = c.post(f"/api/moderator/papers/{paper['id']}/start-review", headers=mh)
    step("moderator starts review", r.status_code == 200, r.text[:200])
    r = c.post(f"/api/moderator/papers/{paper['id']}/request-approval-otp", headers=mh)
    code = r.json().get("dev_otp") if r.status_code == 200 else None
    step("moderator approval code issued without email", bool(code), r.text[:200])
    r = c.post(f"/api/moderator/papers/{paper['id']}/verify-approval-otp", headers=mh, json={"otp_code": code})
    step("moderator approves", r.status_code == 200, r.text[:200])
    r = c.get("/api/admin/approved-papers", headers=ah)
    body = r.json() if r.status_code == 200 else {}
    items = body.get("papers", body) if isinstance(body, dict) else body
    step("admin lists approved paper", any(p.get("id") == paper["id"] for p in items), str(body)[:200])
    print("PASS")


if __name__ == "__main__":
    main()
