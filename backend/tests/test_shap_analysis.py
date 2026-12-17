"""
SHAP analysis for moderators: the explained model is real, the values are exact and
reproducible, and the API stores a report linked to the paper and its revision.
"""
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from app.main import app
from app.services import shap_analysis as sa
from tests.helpers import ensure_admin, create_faculty, login, FACULTY_PASSWORD
from tests.test_demo_e2e import CATEGORIES

FIX = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "course_plans"


def test_models_reproduce_rubric():
    for m in (sa.PAPER_MODEL, sa.QUESTION_MODEL):
        card = m.card()
        assert card["metrics"]["r2_holdout"] > 0.95, card["metrics"]


def test_shap_matches_exact_enumeration_and_is_additive():
    m = sa.PAPER_MODEL.load_or_train()
    rng = np.random.default_rng(7)
    x = sa._sample_paper_space(rng, 1)
    bg = m.background[:12]
    import shap
    ex = shap.TreeExplainer(m.model, data=bg, feature_perturbation="interventional")
    tree = np.asarray(ex.shap_values(x, check_additivity=False))[0]
    exact = sa.exact_shapley(m.model.predict, x[0], bg)
    assert np.allclose(tree, exact, atol=1e-6)
    assert abs(float(np.ravel(ex.expected_value)[0]) + tree.sum() - m.model.predict(x)[0]) < 1e-6


def test_moderator_shap_report_end_to_end():
    c = TestClient(app)
    admin = ensure_admin(c)
    ah = {"Authorization": f"Bearer {admin}"}
    fac_id, mod_id = create_faculty(c, admin), create_faculty(c, admin)
    users = c.get("/api/admin/users", headers=ah).json()
    users = users.get("users", users) if isinstance(users, dict) else users
    mod_user = next(u for u in users if u.get("user_id") == mod_id)
    assert c.post(f"/api/admin/users/{mod_user['id']}/roles", headers=ah,
                  json={"roles": ["faculty", "moderator"], "primary_role": "faculty"}).status_code == 200
    fh = {"Authorization": f"Bearer {login(c, fac_id, FACULTY_PASSWORD)}"}
    with open(FIX / "CAI2502_Deep_Learning.docx", "rb") as f:
        plan = c.post("/api/subjects/parse-course-plan", files={"file": ("CAI2502_Deep_Learning.docx", f)}, headers=fh).json()
    sid = c.post("/api/subjects/save-confirmed-plan", json={**plan, "confirmed": True}, headers=fh).json()["id"]
    paper = c.post("/api/papers/generate", headers=fh, json={
        "subject_id": sid, "examination_name": "End Semester Examination", "duration_minutes": 90, "num_sets": 2,
        "target_total_marks": 30, "categories": CATEGORIES, "similarity_threshold": 0.85}).json()
    all_q = [q for s in paper["sets"] for q in s["questions"]]
    assert all(q["bloom_code"] in {"L1", "L2", "L3", "L4"} for q in all_q), [q["bloom_code"] for q in all_q]
    assert c.post(f"/api/papers/{paper['id']}/submit", headers=fh, json={"notes": "for SHAP"}).status_code == 200

    mh = {"Authorization": f"Bearer {login(c, mod_id, FACULTY_PASSWORD, portal='moderator')}"}
    # faculty may not generate moderator analyses
    assert c.post(f"/api/moderator/papers/{paper['id']}/shap-analysis", headers=fh).status_code == 403

    r = c.post(f"/api/moderator/papers/{paper['id']}/shap-analysis", headers=mh)
    assert r.status_code == 200, r.text
    body = r.json()
    rep = body["report"]
    assert rep["paper"]["id"] == paper["id"] and body["summary"]["revision_id"] == rep["revision"]["id"]
    assert rep["revision"]["id"] is not None
    o = rep["overall"]
    assert o["additivity_max_error"] < 1e-5
    assert abs(o["base_value"] + sum(f["shap"] for f in rep["paper_features"]) - o["predicted_score"]) < 0.05
    assert len(rep["paper_features"]) == len(sa.PAPER_FEATURES)
    assert len(rep["question_explanations"]) == len(all_q)
    for q in rep["question_explanations"]:
        assert abs(rep["question_model"]["base"] + sum(c_["shap"] for c_ in q["contributions"]) - q["predicted_score"]) < 0.05
    assert "does not explain gemini" in rep["scope_statement"].lower() or "do not explain gemini" in rep["scope_statement"].lower()

    # deterministic: same paper -> same SHAP values
    r2 = c.post(f"/api/moderator/papers/{paper['id']}/shap-analysis", headers=mh).json()["report"]
    assert [f["shap"] for f in r2["paper_features"]] == [f["shap"] for f in rep["paper_features"]]

    pend = c.get("/api/moderator/pending-papers", headers=mh).json()
    row = next(p for p in pend if p["id"] == paper["id"])
    assert row["latest_shap_report"]["id"] == r2.get("report_id") or row["latest_shap_report"]["id"] >= body["report_id"]

    g = c.get(f"/api/moderator/shap-reports/{body['report_id']}", headers=mh)
    assert g.status_code == 200 and g.json()["report"]["paper"]["id"] == paper["id"]
    lst = c.get(f"/api/moderator/papers/{paper['id']}/shap-analysis", headers=mh).json()
    assert len(lst) >= 2
    pdf = c.get(f"/api/moderator/shap-reports/{body['report_id']}/pdf", headers=mh)
    assert pdf.status_code == 200 and pdf.headers["content-type"] == "application/pdf" and pdf.content[:4] == b"%PDF"



def test_shap_correction_comments_round_trip():
    """Moderator drafts comments from a SHAP report and sends them back; the faculty applies them (SmartQP
    changes the questions), marks manual ones done, and resubmits; the moderator sees what was done."""
    c = TestClient(app)
    admin = ensure_admin(c)
    ah = {"Authorization": f"Bearer {admin}"}
    fac_id, mod_id = create_faculty(c, admin), create_faculty(c, admin)
    users = c.get("/api/admin/users", headers=ah).json()
    users = users.get("users", users) if isinstance(users, dict) else users
    mod_user = next(u for u in users if u.get("user_id") == mod_id)
    c.post(f"/api/admin/users/{mod_user['id']}/roles", headers=ah, json={"roles": ["faculty", "moderator"], "primary_role": "faculty"})
    fh = {"Authorization": f"Bearer {login(c, fac_id, FACULTY_PASSWORD)}"}
    with open(FIX / "CAI2502_Deep_Learning.docx", "rb") as f:
        plan = c.post("/api/subjects/parse-course-plan", files={"file": ("CAI2502_Deep_Learning.docx", f)}, headers=fh).json()
    sid = c.post("/api/subjects/save-confirmed-plan", json={**plan, "confirmed": True}, headers=fh).json()["id"]
    paper = c.post("/api/papers/generate", headers=fh, json={
        "subject_id": sid, "examination_name": "End Semester Examination", "duration_minutes": 90, "num_sets": 2,
        "target_total_marks": 30, "categories": CATEGORIES, "similarity_threshold": 0.85}).json()
    pid = paper["id"]
    assert c.post(f"/api/papers/{pid}/submit", headers=fh, json={"notes": "first submission"}).status_code == 200
    mh = {"Authorization": f"Bearer {login(c, mod_id, FACULTY_PASSWORD, portal='moderator')}"}
    rid = c.post(f"/api/moderator/papers/{pid}/shap-analysis", headers=mh).json()["report_id"]

    draft = c.get(f"/api/moderator/shap-reports/{rid}/draft-comments", headers=mh)
    assert draft.status_code == 200 and set(draft.json()) == {"general", "comments"}

    qs = [q for s_ in paper["sets"] for q in s_["questions"]]
    q1, q2, q3 = qs[0], qs[1], qs[2]
    comments = [
        {"question_id": q1["id"], "action": "regenerate", "comment": "Too close to a textbook definition; set a new question."},
        {"question_id": q2["id"], "action": "set_bloom", "target_bloom": "L1", "comment": "Lower this to L1 recall."},
        {"question_id": q3["id"], "action": "note", "comment": "Add the unit of measurement to the data."},
    ] + [dict(x, source="shap") for x in draft.json()["comments"][:1]]
    sent = c.post(f"/api/moderator/papers/{pid}/send-corrections", headers=mh,
                  json={"report_id": rid, "general_comment": "Please balance Bloom levels.", "comments": comments})
    assert sent.status_code == 200, sent.text
    assert c.get(f"/api/papers/{pid}", headers=fh).json()["current_status"] == "CHANGES_REQUESTED"
    # faculty may not send corrections
    assert c.post(f"/api/moderator/papers/{pid}/send-corrections", headers=fh, json={"comments": comments}).status_code == 403

    lst = c.get(f"/api/papers/{pid}/correction-comments", headers=fh).json()
    assert any(x["action"] == "note" and x["question_id"] is None for x in lst)        # the general comment
    by_q = {x["question_id"]: x for x in lst if x["question_id"] in (q1["id"], q2["id"], q3["id"])}
    r1 = c.post(f"/api/papers/{pid}/correction-comments/{by_q[q1['id']]['id']}/apply", headers=fh)
    assert r1.status_code == 200, r1.text
    assert r1.json()["status"] == "applied" and r1.json()["text_after"] != r1.json()["text_before"]
    allr = c.post(f"/api/papers/{pid}/correction-comments/apply-all", headers=fh).json()
    after = {q["id"]: q for s_ in c.get(f"/api/papers/{pid}", headers=fh).json()["sets"] for q in s_["questions"]}
    assert after[q2["id"]]["bloom_code"] == "L1" and after[q2["id"]]["question_text"] != q2["question_text"]
    assert any(x["id"] == by_q[q3["id"]]["id"] for x in allr["skipped"])                  # manual comment left open
    # a manual comment cannot be "applied"; the faculty marks it done with a reply
    assert c.post(f"/api/papers/{pid}/correction-comments/{by_q[q3['id']]['id']}/apply", headers=fh).status_code == 400
    done = c.post(f"/api/papers/{pid}/correction-comments/{by_q[q3['id']]['id']}/resolve", headers=fh,
                  json={"note": "Units added."})
    assert done.status_code == 200 and done.json()["status"] == "resolved"

    assert c.post(f"/api/papers/{pid}/resubmit", headers=fh, json={"notes": "corrections done"}).status_code == 200
    seen = c.get(f"/api/moderator/papers/{pid}/correction-comments", headers=mh).json()
    st = {x["question_id"]: x["status"] for x in seen if x["question_id"]}
    assert st[q1["id"]] == "applied" and st[q2["id"]] == "applied" and st[q3["id"]] == "resolved"



def test_shap_can_be_switched_off_without_breaking_corrections(monkeypatch):
    """SMARTQP_ENABLE_SHAP=false hides SHAP (404, health says off); correction comments still work without a report."""
    c = TestClient(app)
    monkeypatch.setenv("SMARTQP_ENABLE_SHAP", "false")
    assert c.get("/api/health").json()["features"]["shap_analysis"] is False
    admin = ensure_admin(c)
    ah = {"Authorization": f"Bearer {admin}"}
    fac_id, mod_id = create_faculty(c, admin), create_faculty(c, admin)
    users = c.get("/api/admin/users", headers=ah).json()
    users = users.get("users", users) if isinstance(users, dict) else users
    mod_user = next(u for u in users if u.get("user_id") == mod_id)
    c.post(f"/api/admin/users/{mod_user['id']}/roles", headers=ah, json={"roles": ["faculty", "moderator"], "primary_role": "faculty"})
    fh = {"Authorization": f"Bearer {login(c, fac_id, FACULTY_PASSWORD)}"}
    with open(FIX / "CAI2502_Deep_Learning.docx", "rb") as f:
        plan = c.post("/api/subjects/parse-course-plan", files={"file": ("CAI2502_Deep_Learning.docx", f)}, headers=fh).json()
    sid = c.post("/api/subjects/save-confirmed-plan", json={**plan, "confirmed": True}, headers=fh).json()["id"]
    paper = c.post("/api/papers/generate", headers=fh, json={
        "subject_id": sid, "examination_name": "End Semester Examination", "duration_minutes": 90, "num_sets": 1,
        "target_total_marks": 30, "categories": CATEGORIES, "similarity_threshold": 0.85}).json()
    c.post(f"/api/papers/{paper['id']}/submit", headers=fh, json={"notes": "x"})
    mh = {"Authorization": f"Bearer {login(c, mod_id, FACULTY_PASSWORD, portal='moderator')}"}
    assert c.post(f"/api/moderator/papers/{paper['id']}/shap-analysis", headers=mh).status_code == 404
    assert c.get("/api/moderator/shap-model", headers=mh).status_code == 404
    q = paper["sets"][0]["questions"][0]
    r = c.post(f"/api/moderator/papers/{paper['id']}/send-corrections", headers=mh,
               json={"general_comment": "", "comments": [{"question_id": q["id"], "action": "regenerate", "comment": "Use another topic."}]})
    assert r.status_code == 200, r.text
    monkeypatch.setenv("SMARTQP_ENABLE_SHAP", "true")
    assert c.get("/api/health").json()["features"]["shap_analysis"] is True
