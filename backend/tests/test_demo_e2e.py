"""
D1: full demo flow in mock mode, through the real API.

Admin sets up, creates a faculty member and a moderator; faculty logs in with OTP (test path),
uploads the CAI2502 course plan, reviews and confirms the syllabus, configures and generates
three sets, edits one question (Bloom L4), regenerates one, reorders one, exports PDF and DOCX,
submits to the moderator; the moderator approves with OTP; the admin sees the approved paper.
"""
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import TEST_OTP
from tests.helpers import ensure_admin, create_faculty, login, FACULTY_PASSWORD

FIX = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "course_plans"
CATEGORIES = [
    {"category_id": "A", "name": "Part A", "question_type": "short answer", "marks_per_question": 2, "num_questions": 5,
     "module_distribution": {}, "difficulty": "Easy", "bloom_level": "Remember"},
    {"category_id": "B", "name": "Part B", "question_type": "descriptive", "marks_per_question": 5, "num_questions": 2,
     "module_distribution": {"1": 1, "3": 1}, "difficulty": "Medium", "bloom_level": "Understand"},
    {"category_id": "C", "name": "Part C", "question_type": "descriptive", "marks_per_question": 10, "num_questions": 2,
     "module_distribution": {}, "difficulty": "Hard", "bloom_level": "Apply", "has_internal_choice": True,
     "enable_internal_choice": True, "choice_style": "alternatives", "num_main_questions": 1, "num_answerable_questions": 1},
]


def test_full_demo_flow():
    c = TestClient(app)
    admin = ensure_admin(c)
    ah = {"Authorization": f"Bearer {admin}"}
    fac_id = create_faculty(c, admin)
    mod_id = create_faculty(c, admin)
    users = c.get("/api/admin/users", headers=ah).json()
    users = users.get("users", users) if isinstance(users, dict) else users
    mod_user = next(u for u in users if u.get("user_id") == mod_id)
    r = c.post(f"/api/admin/users/{mod_user['id']}/roles", headers=ah, json={"roles": ["faculty", "moderator"], "primary_role": "faculty"})
    assert r.status_code == 200, r.text

    fh = {"Authorization": f"Bearer {login(c, fac_id, FACULTY_PASSWORD)}"}

    # Upload and review
    with open(FIX / "CAI2502_Deep_Learning.docx", "rb") as f:
        plan = c.post("/api/subjects/parse-course-plan", files={"file": ("CAI2502_Deep_Learning.docx", f)}, headers=fh).json()
    assert plan["course_code"] == "CAI2502" and len(plan["modules"]) == 5 and len(plan["course_outcomes"]) == 5

    # Confirm (faculty edits nothing here) and generate three sets
    sid = c.post("/api/subjects/save-confirmed-plan", json={**plan, "confirmed": True}, headers=fh).json()["id"]
    gen = c.post("/api/papers/generate", headers=fh, json={
        "subject_id": sid, "examination_name": "End Semester Examination", "duration_minutes": 90, "num_sets": 3,
        "target_total_marks": 30, "categories": CATEGORIES, "similarity_threshold": 0.85})
    assert gen.status_code == 200, gen.text
    paper = gen.json()
    assert [s["set_label"] for s in paper["sets"]] == ["Set A", "Set B", "Set C"]
    all_q = [q for s in paper["sets"] for q in s["questions"]]
    assert all(q["bloom_code"] in {"L1", "L2", "L3", "L4", "L5", "L6"} for q in all_q)
    assert len({q["question_text"] for q in all_q}) == len(all_q)
    logs = {v["rule_name"] for v in c.get(f"/api/papers/{paper['id']}", headers=fh).json()["validation_logs"]}
    # the report keeps the core checks; Set Equivalence and Bloom Distribution were removed at the faculty's request
    assert {"Total Marks Verification", "Cross-Set Uniqueness & Similarity", "Structural Equivalence Across Sets"} <= logs
    assert not ({"Set Equivalence", "Bloom Distribution (L1-L6)"} & logs)

    set_a = paper["sets"][0]
    q1, q2 = set_a["questions"][0], set_a["questions"][1]

    # Edit one question: text, marks stay, Bloom set to L4
    e = c.put(f"/api/papers/questions/{q1['id']}", headers=fh, json={
        "question_text": "Compare the perceptron and the multi-layer perceptron in terms of decision boundaries.",
        "bloom_code": "L4", "difficulty": "Medium", "co_level": "CO1"})
    assert e.status_code == 200, e.text
    assert e.json()["bloom_code"] == "L4" and e.json()["bloom_level"] == "Analyse"

    # Regenerate one question
    rg = c.post(f"/api/papers/questions/{q2['id']}/regenerate", headers=fh)
    assert rg.status_code == 200 and rg.json()["question_text"] != q2["question_text"]

    # Reorder: move question 2 up
    mv = c.post(f"/api/papers/questions/{q2['id']}/move", headers=fh, json={"direction": "up"})
    assert mv.status_code == 200 and mv.json()["moved"] is True
    reloaded = c.get(f"/api/papers/{paper['id']}", headers=fh).json()["sets"][0]["questions"]
    assert reloaded[0]["id"] == q2["id"]

    # Export
    pdf = c.get(f"/api/export/{paper['id']}/set/{set_a['id']}/pdf", headers=fh)
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf" and len(pdf.content) > 1000
    docx = c.get(f"/api/export/{paper['id']}/set/{set_a['id']}/docx", headers=fh)
    assert docx.status_code == 200 and len(docx.content) > 1000

    # Submit to moderator (explicit action in the UI after a confirmation modal)
    sub = c.post(f"/api/papers/{paper['id']}/submit", headers=fh, json={"notes": "Ready for review"})
    assert sub.status_code == 200, sub.text

    # Moderator approves with OTP
    mh = {"Authorization": f"Bearer {login(c, mod_id, FACULTY_PASSWORD, portal='moderator')}"}
    pending = c.get("/api/moderator/pending-papers", headers=mh)
    assert pending.status_code == 200 and any(p.get("id") == paper["id"] for p in pending.json())
    assert c.post(f"/api/moderator/papers/{paper['id']}/start-review", headers=mh).status_code == 200
    otp = c.post(f"/api/moderator/papers/{paper['id']}/request-approval-otp", headers=mh)
    assert otp.status_code == 200, otp.text
    ok = c.post(f"/api/moderator/papers/{paper['id']}/verify-approval-otp", headers=mh,
                json={"otp_code": otp.json().get("dev_otp") or TEST_OTP})
    assert ok.status_code == 200, ok.text

    # Admin sees the approved paper
    approved = c.get("/api/admin/approved-papers", headers=ah)
    assert approved.status_code == 200
    body = approved.json()
    items = body.get("papers", body) if isinstance(body, dict) else body
    assert any(p.get("id") == paper["id"] for p in items)


def test_tenant_isolation_between_faculty():
    """A faculty member cannot read, edit or export another faculty member's paper."""
    c = TestClient(app)
    admin = ensure_admin(c)
    a = {"Authorization": f"Bearer {login(c, create_faculty(c, admin), FACULTY_PASSWORD)}"}
    b = {"Authorization": f"Bearer {login(c, create_faculty(c, admin), FACULTY_PASSWORD)}"}
    with open(FIX / "CAI3400_Image_Processing.docx", "rb") as f:
        plan = c.post("/api/subjects/parse-course-plan", files={"file": ("ip.docx", f)}, headers=a).json()
    sid = c.post("/api/subjects/save-confirmed-plan", json={**plan, "confirmed": True}, headers=a).json()["id"]
    paper = c.post("/api/papers/generate", headers=a, json={
        "subject_id": sid, "examination_name": "Quiz", "duration_minutes": 30, "num_sets": 1, "target_total_marks": 10,
        "categories": [CATEGORIES[0]], "similarity_threshold": 0.85}).json()
    qid = paper["sets"][0]["questions"][0]["id"]
    assert c.get(f"/api/subjects/{sid}", headers=b).status_code == 404
    assert c.get(f"/api/papers/{paper['id']}", headers=b).status_code in (403, 404)
    assert c.put(f"/api/papers/questions/{qid}", headers=b, json={"question_text": "x" * 20}).status_code == 404
    assert c.post(f"/api/papers/questions/{qid}/move", headers=b, json={"direction": "down"}).status_code == 404
    assert c.post("/api/papers/generate", headers=b, json={
        "subject_id": sid, "examination_name": "x", "duration_minutes": 30, "num_sets": 1, "target_total_marks": 10,
        "categories": [CATEGORIES[0]], "similarity_threshold": 0.85}).status_code == 404


def test_roles_enforced():
    c = TestClient(app)
    admin = ensure_admin(c)
    fh = {"Authorization": f"Bearer {login(c, create_faculty(c, admin), FACULTY_PASSWORD)}"}
    assert c.get("/api/admin/users", headers=fh).status_code == 403
    assert c.get("/api/moderator/pending-papers", headers=fh).status_code == 403
    r = c.post("/api/auth/login-step1", json={"user_id_or_email": "admin01", "password": "wrong-password", "portal": "admin"})
    assert r.status_code == 401
