"""Every question in a generated paper is unique: within its set, across all sets, and between
internal-choice alternatives; numerical problems are not repeated with only the values changed."""
from fastapi.testclient import TestClient

from app.main import app
from app.services.uniqueness import UniquenessEngine, normalize_question_text
from tests.helpers import faculty_token
from tests.test_demo_e2e import FIX


def test_numbers_are_masked_and_within_set_pairs_are_found():
    a = "An input of size 32 x 32 is convolved with a 3 x 3 filter using stride 1 and padding 1. Calculate the output size."
    b = "An input of size 64 x 64 is convolved with a 5 x 5 filter using stride 2 and padding 2. Calculate the output size."
    assert normalize_question_text(a) == normalize_question_text(b)
    eng = UniquenessEngine(threshold=0.85)
    pairs = eng.find_duplicate_pairs([a, "Define a perceptron.", b])
    assert (0, 2, 1.0) in pairs
    audit = eng.audit_all_sets({"Set A": [{"question_text": a, "question_number": 1}, {"question_text": b, "question_number": 2}]})
    assert audit and audit[0]["scope"] == "same set"


def test_generated_four_sets_are_fully_unique():
    c = TestClient(app)
    token, _ = faculty_token(c)
    h = {"Authorization": f"Bearer {token}"}
    with open(FIX / "CAI3400_Image_Processing.docx", "rb") as f:
        plan = c.post("/api/subjects/parse-course-plan", files={"file": ("ip.docx", f)}, headers=h).json()
    sid = c.post("/api/subjects/save-confirmed-plan", json={**plan, "confirmed": True}, headers=h).json()["id"]
    cats = [
        {"category_id": "A", "name": "Part A", "question_type": "short answer", "marks_per_question": 2, "num_questions": 6,
         "module_distribution": {}, "difficulty": "Easy"},
        {"category_id": "B", "name": "Part B", "question_type": "descriptive", "marks_per_question": 5, "num_questions": 3,
         "module_distribution": {}, "difficulty": "Medium"},
        {"category_id": "C", "name": "Part C", "question_type": "descriptive", "marks_per_question": 10, "num_questions": 2,
         "module_distribution": {}, "difficulty": "Hard", "has_internal_choice": True, "enable_internal_choice": True, "choice_style": "alternatives",
         "num_main_questions": 1},
    ]
    r = c.post("/api/papers/generate", headers=h, json={
        "subject_id": sid, "examination_name": "End Semester Examination", "duration_minutes": 180, "num_sets": 4,
        "target_total_marks": 37, "categories": cats, "similarity_threshold": 0.85})
    assert r.status_code == 200, r.text
    paper = r.json()
    texts = [q["question_text"] for s in paper["sets"] for q in s["questions"]]
    assert len(paper["sets"]) == 4 and len(texts) >= 40
    eng = UniquenessEngine(threshold=0.85)
    pairs = eng.find_duplicate_pairs(texts)
    assert pairs == [], [(texts[i][:70], texts[j][:70], s) for i, j, s in pairs[:5]]
    logs = {v["rule_name"]: v for v in c.get(f"/api/papers/{paper['id']}", headers=h).json()["validation_logs"]}
    assert logs["Cross-Set Uniqueness & Similarity"]["status"] == "passed"
    assert logs["Global Uniqueness Repair"]["status"] == "passed"

    # Plant duplicates (an exact copy and a numbers-only variant) and check the repair pass replaces them
    from app.database import SessionLocal
    from app.models import QuestionPaper, Question
    from app.services.generator import GenerationOrchestrator
    from app.services.questions.engine import QuestionEngine
    db = SessionLocal()
    p = db.query(QuestionPaper).filter(QuestionPaper.id == paper["id"]).first()
    sets = sorted(p.sets, key=lambda s: s.set_label)
    a_qs = [q for q in sets[0].questions if q.marks == 2]
    b_qs = [q for q in sets[1].questions if q.marks == 2]
    original = a_qs[0].question_text
    b_qs[0].question_text = original
    b_qs[1].question_text = a_qs[1].question_text.replace("2", "7") + " "
    db.commit()
    mods = [m for m in p.subject.modules if m.is_included] or list(p.subject.modules)
    orch = GenerationOrchestrator(db)
    ue = UniquenessEngine(threshold=0.85)
    report = orch._enforce_global_uniqueness(p.sets, QuestionEngine(p.subject, mods, uniqueness=ue), ue, mods, lambda cq: {})
    db.commit()
    assert len(report["repaired"]) >= 1 and report["unresolved"] == []
    all_texts = [q.question_text for s in p.sets for q in s.questions]
    assert ue.find_duplicate_pairs(all_texts) == []
    assert db.query(Question).filter(Question.id == b_qs[0].id).first().question_text != original
    db.close()
