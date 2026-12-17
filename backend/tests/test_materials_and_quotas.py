"""Uploaded course material is analysed before generation; Bloom counts hold in every set; any course plan can
get diagram questions."""
import json
from types import SimpleNamespace

from app.services.questions import materials as M
from app.services.questions import diagram_questions as D
from app.services.questions.engine import QuestionEngine, concept_phrases
import random

NOTES = """Clustering and nearest neighbours

--- Supporting Document: unit3_notes.pdf ---
3.1 K-Nearest Neighbours
KNN classifies a point by the majority class of its k nearest neighbours.
Euclidean distance: d = sqrt((x1 - x2)^2 + (y1 - y2)^2)
Manhattan Distance
d = |x1 - x2| + |y1 - y2|
<pool name = "high-priority">
SequenceFile = safe key-value storage for logs and binary data
Fig. 3.2: Decision boundary of a KNN classifier
Example 3: A dataset has points A(2, 3), B(5, 4) and C(1, 1) with classes red, blue and red. Find the Euclidean distance between A and B.
Solution: d = sqrt(9 + 1) = 3.16
"""


def _module(text, tree, mid=1, name="Clustering and Nearest Neighbour Models"):
    return SimpleNamespace(id=mid, module_number=mid, module_name=name, co_mapping="CO1", extracted_text=text, topics="",
                           topic_tree_json=json.dumps(tree), file_path=None)


def _subject():
    return SimpleNamespace(id=7, subject_name="Machine Learning", course_name="Machine Learning",
                           co_definitions=json.dumps([{"code": "CO1", "description": "Apply clustering algorithms to data"}]))


def test_material_analysis_finds_formulas_problems_and_figures():
    ins = M.analyse(NOTES)
    formulas = {f["name"]: f["formula"] for f in ins.formulas}
    assert formulas["Euclidean distance"].startswith("d = sqrt(")
    assert formulas["Manhattan Distance"] == "d = |x1 - x2| + |y1 - y2|"
    assert len(ins.formulas) == 2                       # XML and a prose definition are not formulas
    assert ins.figures == ["Decision boundary of a KNN classifier"]
    assert len(ins.numericals) == 1 and "Solution" not in ins.numericals[0]
    stmt = M.numerical_statement(ins.numericals[0])
    assert stmt.endswith("Calculate the Euclidean distance between A and B.")


def test_questions_are_built_from_uploaded_notes():
    mod = _module(NOTES, [{"topic": "K-Nearest Neighbors (KNN)", "subtopics": []},
                          {"topic": "Distance measures", "subtopics": []}])
    eng = QuestionEngine(_subject(), [mod])
    assert eng.topics[1][1].subtopics == ["Manhattan Distance"]          # heading from the notes sharpens the topic
    q = eng.generate_one(mod, 2, "short answer", "Easy", None, None, "Set A", slot_key="f", pool=[], bloom_quota="L1")
    assert q["generation_source"] == "material" and q["question_text"] == "State the formula for Euclidean distance."
    cands = [c for t in eng.topics[1] for c in eng._material_candidates(mod, t, 5, "L3")]
    assert any(c["kind"] == "numerical" and "Calculate the Euclidean distance" in c["question_text"] for c in cands)
    assert any(c["diagram_required"] and "decision boundary of a KNN classifier" in c["question_text"] for c in cands)


def test_any_course_plan_gets_an_elements_figure():
    q = D.build_components("Data Preparation Foundations", ["Cleaning", "Imputation", "Noise Reduction"], 10, "L2", random.Random(1))
    assert q["figure"]["type"] == "graph" and q["figure"]["nodes"][0] == "Data Preparation Foundations"
    assert sorted(n for n in q["figure"]["nodes"] if n in ("P", "Q")) == ["P", "Q"]
    assert "elements of data preparation foundations" in q["question_text"]
    assert D.build_components("X", ["a1", "b2"], 10, "L2", random.Random(1)) is None     # needs three elements


def test_long_subtopic_sentences_are_read_for_their_concepts():
    assert concept_phrases("Uninformed search strategies—how computers search blindly using BFS and DFS") == \
        ["Uninformed search strategies", "BFS", "DFS"]


def test_bloom_counts_hold_in_every_set():
    tree = [{"topic": t, "subtopics": s} for t, s in [
        ("Finding Answers", ["Translating a real-world problem into a clean state-space representation"]),
        ("Blind Searching", ["Uninformed search strategies—how computers search blindly using BFS and DFS"]),
        ("Smart Searching", ["Informed search strategies—introducing Heuristics in smart searching"])]]
    mod = _module("Problem solving and path searching", tree, name="Problem Solving & Path Searching")
    eng = QuestionEngine(_subject(), [mod])
    quotas = ["L1", "L1", "L2", "L2", "L1", "L2"]
    pool = []
    for set_label in ("Set A", "Set B", "Set C"):
        for i, quota in enumerate(quotas):
            q = eng.generate_one(mod, 2, "short answer", "Easy", None, None, set_label, slot_key=f"{set_label}{i}",
                                 pool=pool, bloom_quota=quota)
            pool.append({"question_text": q["question_text"]})
            assert q["bloom_code"] == quota, (set_label, i, q["question_text"])
