"""E8: faculty confirmation is required before generation; confirmed structure is stored."""
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from tests.helpers import faculty_token

FIX = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "course_plans"

GEN = {
    "examination_name": "End Semester Examination 2026", "duration_minutes": 60, "num_sets": 1, "target_total_marks": 10,
    "categories": [{"category_id": "c1", "name": "Part A", "question_type": "short answer", "marks_per_question": 2,
                    "num_questions": 5, "module_distribution": {}, "difficulty": "Easy", "bloom_level": "Remember"}],
    "similarity_threshold": 0.85,
}


def _upload(client, headers, name):
    with open(FIX / name, "rb") as f:
        res = client.post("/api/subjects/parse-course-plan", files={"file": (name, f)}, headers=headers)
    assert res.status_code == 200, res.text
    return res.json()


def test_upload_parse_returns_structured_review_data():
    client = TestClient(app)
    token, _ = faculty_token(client)
    h = {"Authorization": f"Bearer {token}"}
    plan = _upload(client, h, "CAI3400_Image_Processing.docx")
    assert plan["course_code"] == "CAI3400"
    assert len(plan["course_outcomes"]) == 5
    assert [m["module_number"] for m in plan["modules"]] == [1, 2, 3, 4, 5]
    assert plan["field_meta"]["prerequisites"]["status"] == "needs_review"
    assert any(i["code"] == "title_content_mismatch" for i in plan["validation"]["issues"])
    assert len(plan["lab_content"]) == 15
    assert plan["document_blocks"], "original document view needs the blocks"
    assert plan["requires_confirmation"] is True


def test_generation_refused_until_confirmed_then_allowed():
    client = TestClient(app)
    token, _ = faculty_token(client)
    h = {"Authorization": f"Bearer {token}"}
    plan = _upload(client, h, "CAI2502_Deep_Learning.docx")

    # Saved from the upload flow but not confirmed -> generation refused
    saved = client.post("/api/subjects/save-confirmed-plan", json={**plan, "confirmed": False}, headers=h)
    assert saved.status_code == 200, saved.text
    sid = saved.json()["id"]
    res = client.post("/api/papers/generate", json={**GEN, "subject_id": sid}, headers=h)
    assert res.status_code == 409, res.text

    # Faculty edits one topic and confirms -> stored as the authoritative syllabus
    plan["modules"][0]["topic_tree"][0]["topic"] = "Fundamentals of Deep Learning and ANNs"
    confirmed = client.post("/api/subjects/save-confirmed-plan", json={**plan, "id": sid, "confirmed": True}, headers=h)
    assert confirmed.status_code == 200, confirmed.text
    body = confirmed.json()
    assert body["id"] == sid
    subj = client.get(f"/api/subjects/{sid}", headers=h).json()
    assert subj["syllabus_confirmed"] is True
    assert len(subj["modules"]) == 5
    tree = json.loads(subj["modules"][0]["topic_tree_json"])
    assert tree[0]["topic"] == "Fundamentals of Deep Learning and ANNs"
    assert tree[3] == {"topic": "Activation Functions", "subtopics": ["Sigmoid", "Tanh", "ReLU", "Leaky ReLU"]}
    assert subj["modules"][0]["co_mapping"] == "CO1"

    res = client.post("/api/papers/generate", json={**GEN, "subject_id": sid}, headers=h)
    assert res.status_code == 200, res.text
    assert len(res.json()["sets"][0]["questions"]) == 5
