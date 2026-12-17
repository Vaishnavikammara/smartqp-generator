"""
Bloom levels from the faculty's verb table, faculty-set Bloom counts per category, diagram-based
and figure-carrying questions, and editable figures.
"""
import json
import random

from fastapi.testclient import TestClient

from app.main import app
from app.services.questions import bloom
from app.services.questions.diagram_questions import TEMPLATES, build
from tests.helpers import faculty_token
from tests.test_demo_e2e import FIX


def test_level_comes_from_leading_command_verbs():
    # a verb inside the scenario sentence does not count; the instruction's verb does
    assert bloom.classify("A team must design a classifier for X-rays. Apply pooling in this situation.", 5)[0] == "L3"
    assert bloom.classify("(a) Explain the LSTM cell. (4 marks) (b) Calculate h2 for x = 2. (6 marks)", 10)[0] == "L3"
    # the faculty's table (page 5) decides: "use" is Apply (L3); "identify" is Remember/Analyze (L1/L4)
    assert bloom.classify("Use the figure to trace an input through every block.", 5)[0] == "L3"
    assert bloom.levels_of("identify") == ["L1", "L4"]
    assert bloom.classify("Explain the function of P and Q.", 5)[0] == "L2"
    assert bloom.classify("Compare max pooling and average pooling.", 2)[0] == "L2"
    assert bloom.classify("Compare max pooling and average pooling.", 5)[0] == "L4"
    assert not bloom.has_command_verb("The convolution layer and the pooling layer.")


def test_diagram_questions_hit_their_level_with_pdf_verbs():
    rng = random.Random(3)
    for t in TEMPLATES:
        for band, tgt in ((5, "L2"), (5, "L3"), (5, "L4"), (10, "L2"), (10, "L3"), (10, "L4")):
            q = build(t, band, tgt, rng)
            assert bloom.classify(q["question_text"], band, "diagram", intended=tgt)[0] == tgt, (t["id"], band, tgt, q["question_text"])
            assert bloom.verb_fits(q["question_text"], tgt), (t["id"], tgt, q["question_text"])
            assert sum(1 for s in (q["figure"].get("steps") or q["figure"].get("nodes")) if s in ("P", "Q")) == 2


def _plan(c, h, fixture="CAI2502_Deep_Learning.docx"):
    with open(FIX / fixture, "rb") as f:
        plan = c.post("/api/subjects/parse-course-plan", files={"file": (fixture, f)}, headers=h).json()
    return c.post("/api/subjects/save-confirmed-plan", json={**plan, "confirmed": True}, headers=h).json()["id"], plan


def test_bloom_counts_per_category_and_figures_end_to_end():
    c = TestClient(app)
    token, _ = faculty_token(c)
    h = {"Authorization": f"Bearer {token}"}
    sid, plan = _plan(c, h)
    cats = [
        {"category_id": "A", "name": "Part A", "question_type": "short answer", "marks_per_question": 2, "num_questions": 5,
         "module_distribution": {}, "difficulty": "Easy", "bloom_distribution": {"L1": 3, "L2": 2}},
        {"category_id": "B", "name": "Part B", "question_type": "descriptive", "marks_per_question": 5, "num_questions": 4,
         "module_distribution": {}, "difficulty": "Medium", "bloom_distribution": {"L2": 1, "L3": 2, "L4": 1}},
        {"category_id": "C", "name": "Part C", "question_type": "descriptive", "marks_per_question": 10, "num_questions": 4,
         "module_distribution": {}, "difficulty": "Hard", "has_internal_choice": True, "enable_internal_choice": True, "choice_style": "alternatives",
         "num_main_questions": 2, "bloom_distribution": {"L3": 1, "L4": 1}},
    ]
    r = c.post("/api/papers/generate", headers=h, json={
        "subject_id": sid, "examination_name": "End Semester Examination", "duration_minutes": 180, "num_sets": 2,
        "target_total_marks": 50, "categories": cats, "similarity_threshold": 0.85})
    assert r.status_code == 200, r.text
    paper = c.get(f"/api/papers/{r.json()['id']}", headers=h).json()
    for s in paper["sets"]:
        by_marks = {}
        seen = set()
        for q in s["questions"]:
            if q.get("is_internal_choice") and q.get("choice_group") is not None:
                if q["choice_group"] in seen:
                    continue
                seen.add(q["choice_group"])
            by_marks.setdefault(q["marks"], []).append(q["bloom_code"])
        assert sorted(by_marks[2]) == ["L1", "L1", "L1", "L2", "L2"], by_marks[2]
        assert sorted(by_marks[5]) == ["L2", "L3", "L3", "L4"], by_marks[5]
        assert sorted(by_marks[10]) == ["L3", "L4"], by_marks[10]
        # every question begins its instructions with a verb from the reference table
        assert all(bloom.has_command_verb(q["question_text"]) for q in s["questions"])
    logs = {v["rule_name"]: v for v in paper["validation_logs"]}
    assert all(logs[f"Bloom Level Counts (Part {x})"]["status"] == "passed" for x in "ABC")
    figs = [q for s in paper["sets"] for q in s["questions"] if q.get("figure_json")]
    assert figs, "expected at least one question with a data-driven figure (diagram-based or numerical)"
    assert all(q.get("diagram_svg") for q in figs)

    # editable figure: preview, save on a question without one, then remove
    q = next(q for s in paper["sets"] for q in s["questions"] if not q.get("diagram_svg"))
    spec = {"type": "flow", "title": "Pipeline", "steps": ["Input", "P", "Output"]}
    pv = c.post("/api/papers/figures/render", headers=h, json={"figure": spec})
    assert pv.status_code == 200 and "<svg" in pv.json()["svg"]
    assert c.post("/api/papers/figures/render", headers=h, json={"figure": {"type": "pie"}}).status_code == 400
    sv = c.put(f"/api/papers/questions/{q['id']}/figure", headers=h, json={"figure": spec, "caption": "Figure 1"})
    assert sv.status_code == 200 and json.loads(sv.json()["figure_json"])["steps"] == ["Input", "P", "Output"]
    assert "<svg" in sv.json()["diagram_svg"] and sv.json()["diagram_caption"] == "Figure 1"
    rm = c.delete(f"/api/papers/questions/{q['id']}/diagram", headers=h)
    assert rm.status_code == 200 and not rm.json().get("figure_json") and not rm.json().get("diagram_svg")

    # CO levels for the pattern table, from each CO statement's verb
    lv = c.post("/api/papers/bloom/co-levels", headers=h, json={"cos": [
        {"code": "CO1", "description": "Explain the basics of neural networks"},
        {"code": "CO2", "description": "Apply CNNs to image classification"},
        {"code": "CO3", "description": "Analyse sequence models"},
        {"code": "CO6", "description": "Design and evaluate generative models"}]}).json()
    got = {x["code"]: x["level"] for x in lv["levels"]}
    assert got == {"CO1": "L2", "CO2": "L3", "CO3": "L4", "CO6": "L4"}
    assert lv["levels"][1]["from_verb"] == "apply"


def test_one_bloom_keyword_per_question():
    assert bloom.single_keyword("Apply convolution to a 5 x 5 image, showing each step.", "L3")
    assert not bloom.single_keyword("Apply convolution to the image. Show each step.")
    assert not bloom.single_keyword("Define stride and explain its effect.")
    assert not bloom.single_keyword("Find the output size.")               # not in the faculty's table
    assert bloom.single_keyword("Calculate the output size.", "L3")         # Apply column of the table
    assert bloom.single_keyword("(a) Define stride. (b) Apply padding to a 4 x 4 input.")   # one per sub-question


def test_faculty_split_sub_questions_end_to_end():
    c = TestClient(app)
    token, _ = faculty_token(c)
    h = {"Authorization": f"Bearer {token}"}
    sid, _ = _plan(c, h)
    cats = [
        {"category_id": "A", "name": "Part A", "question_type": "short answer", "marks_per_question": 2, "num_questions": 5,
         "module_distribution": {}, "difficulty": "Easy"},
        {"category_id": "B", "name": "Part B", "question_type": "descriptive", "marks_per_question": 10, "num_questions": 4,
         "module_distribution": {}, "difficulty": "Hard", "has_internal_choice": True, "enable_internal_choice": True, "choice_style": "alternatives",
         "num_main_questions": 2,
         "sub_parts": {"1a": [{"marks": 6, "bloom": "L3"}, {"marks": 4, "bloom": "L2"}]}},
        {"category_id": "C", "name": "Part C", "question_type": "descriptive", "marks_per_question": 10, "num_questions": 2,
         "module_distribution": {}, "difficulty": "Hard", "sub_parts": {"2": [{"marks": 5, "bloom": "L1"}, {"marks": 5, "bloom": "L4"}]}},
    ]
    r = c.post("/api/papers/generate", headers=h, json={
        "subject_id": sid, "examination_name": "End Semester Examination", "duration_minutes": 180, "num_sets": 1,
        "target_total_marks": 50, "categories": cats, "similarity_threshold": 0.85})
    assert r.status_code == 200, r.text
    qs = c.get(f"/api/papers/{r.json()['id']}", headers=h).json()["sets"][0]["questions"]
    split = [q for q in qs if q.get("sub_parts_json")]
    assert len(split) == 2, [q["question_text"][:60] for q in qs]
    for q in split:
        parts = json.loads(q["sub_parts_json"])
        assert sum(p["marks"] for p in parts) == q["marks"] == 10
        for p in parts:
            assert bloom.single_keyword(p["question_text"]), p["question_text"]
    b = next(q for q in split if q["is_internal_choice"])
    assert b["question_text"].startswith("(i) ") and "(ii) " in b["question_text"]
    assert [p["bloom_code"] for p in json.loads(b["sub_parts_json"])] == ["L3", "L2"]
    cq = next(q for q in split if not q["is_internal_choice"])
    assert cq["question_text"].startswith("(a) ") and [p["bloom_code"] for p in json.loads(cq["sub_parts_json"])] == ["L1", "L4"]
    # questions nobody split stay single tasks with one Bloom keyword
    for q in qs:
        if not q.get("sub_parts_json"):
            assert bloom.single_keyword(q["question_text"]), q["question_text"]


def test_pairs_share_co_order_by_co_no_repeats_simple_short_questions():
    import re as _re
    c = TestClient(app)
    token, _ = faculty_token(c)
    h = {"Authorization": f"Bearer {token}"}
    sid, _ = _plan(c, h)
    cats = [
        {"category_id": "A", "name": "Part A", "question_type": "short answer", "marks_per_question": 2, "num_questions": 10,
         "module_distribution": {}, "difficulty": "Easy"},
        {"category_id": "B", "name": "Part B", "question_type": "descriptive", "marks_per_question": 10, "num_questions": 8,
         "module_distribution": {}, "difficulty": "Hard", "has_internal_choice": True, "enable_internal_choice": True, "choice_style": "alternatives",
         "num_main_questions": 4},
        {"category_id": "C", "name": "Part C", "question_type": "descriptive", "marks_per_question": 10, "num_questions": 4,
         "module_distribution": {}, "difficulty": "Hard"},
    ]
    r = c.post("/api/papers/generate", headers=h, json={
        "subject_id": sid, "examination_name": "End Semester Examination", "duration_minutes": 180, "num_sets": 3,
        "target_total_marks": 100, "categories": cats, "similarity_threshold": 0.85})
    assert r.status_code == 200, r.text
    paper = c.get(f"/api/papers/{r.json()['id']}", headers=h).json()
    norm = lambda t: _re.sub(r"\s+", " ", t.lower()).strip()
    seen = {}
    conum = lambda q: int(_re.search(r"(\d+)", q["co_level"]).group(1))
    for st in paper["sets"]:
        qs = sorted(st["questions"], key=lambda q: (q["question_number"], q.get("sub_question_label") or ""))
        for q in qs:
            key = norm(q["question_text"])
            assert key not in seen, f"repeated: {q['question_text']} ({seen.get(key)} and {st['set_label']})"
            seen[key] = st["set_label"]
            if q["marks"] == 2:
                assert len(q["question_text"].split()) <= 26, q["question_text"]
            if q["marks"] == 10 and not q.get("sub_parts_json"):
                assert bloom.keyword_of(q["question_text"]) not in ("list", "recall"), q["question_text"]
        # Either/Or alternatives share one CO
        groups = {}
        for q in qs:
            if q.get("is_internal_choice"):
                groups.setdefault(q["choice_group"], set()).add(q["co_level"])
        assert groups and all(len(v) == 1 for v in groups.values()), groups
        # within each part, questions run CO by CO
        for marks, choice in ((2, False), (10, True), (10, False)):
            part = [q for q in qs if q["marks"] == marks and bool(q.get("is_internal_choice")) == choice
                    and (not choice or q.get("sub_question_label") == "a")]
            nums = [conum(q) for q in part]
            assert nums == sorted(nums), (marks, choice, [(q["question_number"], q["co_level"]) for q in part])



def test_either_question_pair_format_mirrors_parts():
    """Internal choice: EITHER Q11 [(a) + (b)] OR Q12 [(a) + (b)]. All four parts on one CO; 12(a) at the level of
    11(a) and 12(b) at the level of 11(b); every question uses one verb from the faculty's Bloom table."""
    import re as _re
    c = TestClient(app)
    token, _ = faculty_token(c)
    h = {"Authorization": f"Bearer {token}"}
    sid, _ = _plan(c, h)
    cats = [
        {"category_id": "A", "name": "Part A", "question_type": "short answer", "marks_per_question": 2, "num_questions": 10,
         "module_distribution": {}, "difficulty": "Easy"},
        {"category_id": "B", "name": "Part B", "question_type": "descriptive", "marks_per_question": 10, "num_questions": 8,
         "module_distribution": {}, "difficulty": "Hard", "has_internal_choice": True, "enable_internal_choice": True,
         "num_main_questions": 2, "bloom_distribution": {"L2": 2, "L3": 2}},
    ]
    r = c.post("/api/papers/generate", headers=h, json={
        "subject_id": sid, "examination_name": "End Semester Examination", "duration_minutes": 180, "num_sets": 2,
        "target_total_marks": 60, "categories": cats, "similarity_threshold": 0.85})
    assert r.status_code == 200, r.text
    paper = c.get(f"/api/papers/{r.json()['id']}", headers=h).json()
    logs = {v["rule_name"]: v for v in paper["validation_logs"]}
    assert logs["Total Marks Verification"]["status"] == "passed", logs["Total Marks Verification"]["message"]
    for st in paper["sets"]:
        groups = {}
        for q in st["questions"]:
            assert bloom.single_keyword(q["question_text"]), q["question_text"]
            if q.get("is_internal_choice"):
                groups.setdefault(q["choice_group"], []).append(q)
        assert len(groups) == 2
        for g, rows in groups.items():
            nums = sorted({q["question_number"] for q in rows})
            assert len(rows) == 4 and nums == [g, g + 1], [(q["question_number"], q["sub_question_label"]) for q in rows]
            assert len({q["co_level"] for q in rows}) == 1, [q["co_level"] for q in rows]
            part = {(q["question_number"], q["sub_question_label"]): q for q in rows}
            for lab in ("a", "b"):
                assert part[(g, lab)]["bloom_code"] == part[(g + 1, lab)]["bloom_code"]
                assert part[(g, lab)]["marks"] == 10
        firsts = sorted(q["bloom_code"] for q in st["questions"] if q.get("is_internal_choice") and q["question_number"] == q["choice_group"])
        assert firsts == ["L2", "L2", "L3", "L3"], firsts

    # a second paper for the same subject is a different paper
    r2 = c.post("/api/papers/generate", headers=h, json={
        "subject_id": sid, "examination_name": "End Semester Examination", "duration_minutes": 180, "num_sets": 2,
        "target_total_marks": 60, "categories": cats, "similarity_threshold": 0.85})
    p2 = c.get(f"/api/papers/{r2.json()['id']}", headers=h).json()
    t1 = {q["question_text"] for s_ in paper["sets"] for q in s_["questions"]}
    t2 = {q["question_text"] for s_ in p2["sets"] for q in s_["questions"]}
    assert len(t1 & t2) <= len(t1) // 4, sorted(t1 & t2)[:5]
