import re
"""Milestone 2: question engine, quality gate, Bloom codes and numerical verification."""
import json
import random
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services.questions import bloom
from app.services.questions.engine import QuestionEngine, BANNED_STEMS, band_for
from app.services.questions.numericals import GENERATORS, verify_numerical, conv_output
from app.services.uniqueness import UniquenessEngine

FIX = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "course_plans"


def _engine(name="CAI2502_Deep_Learning.docx"):
    from app.services.extraction.adapter import parse_course_plan_document
    plan = parse_course_plan_document(str(FIX / name), name)
    mods = [SimpleNamespace(id=m["module_number"], module_number=m["module_number"], module_name=m["module_name"],
                            topic_tree_json=json.dumps(m["topic_tree"]), topics=m["topics"], extracted_text=m["extracted_text"],
                            co_mapping=",".join(m["co_mapping"])) for m in plan["modules"]]
    subj = SimpleNamespace(id=7, subject_name=plan["course_name"], course_name=plan["course_name"],
                           co_definitions=json.dumps(plan["course_outcomes"]))
    return QuestionEngine(subj, mods, uniqueness=UniquenessEngine(threshold=0.85)), mods, plan


@pytest.mark.parametrize("text,marks,kind,code", [
    ("Define stride and padding in the context of a convolution layer.", 2, "", "L1"),
    ("Explain the batch normalisation transform applied to a mini-batch.", 5, "", "L2"),
    ("Calculate the storage required for a 512 x 512 image with 8 bits per pixel.", 2, "numerical", "L3"),
    ("Compare AdaGrad, RMSprop and Adam in terms of how each adapts the learning rate.", 5, "", "L4"),
    ("Evaluate VGG, ResNet and MobileNet for a mobile app and justify which you would deploy.", 10, "", "L5"),
    ("Design an LSTM-based model to forecast next-day air quality.", 10, "", "L6"),
])
def test_bloom_classification_codes(text, marks, kind, code):
    c, name, reason = bloom.classify(text, marks, kind)
    assert c == code and name == bloom.LEVELS[code] and reason


def test_bloom_name_and_code_round_trip():
    assert bloom.to_code("Apply") == "L3" and bloom.to_code("analyze") == "L4" and bloom.to_code("L5 Evaluate") == "L5"
    assert bloom.label("L2") == "L2 Understand"


def test_numericals_verify_and_are_consistent():
    rng = random.Random(3)
    for g in GENERATORS:
        for b in g["bands"]:
            for _ in range(5):
                q = g["fn"](rng, b)
                if q is None:
                    continue
                assert verify_numerical(q), q["question_text"]
                q2 = dict(q)
                q2["data"] = {**q["data"]}
                key = next(iter(q2["data"]))
                if isinstance(q2["data"][key], (int, float)):
                    q2["data"][key] = q2["data"][key] + 1  # corrupt the data: recomputation must disagree
                    assert not verify_numerical(q2) or g["fn"] in (), q["question_text"]


def test_conv_numerical_always_integer_output():
    rng = random.Random(11)
    for _ in range(40):
        q = conv_output(rng, 5)
        d = q["data"]
        assert (d["W"] - d["F"] + 2 * d["P"]) % d["S"] == 0
        assert d["P"] <= d["F"] // 2


def test_gate_rejects_banned_stems_off_module_and_short_text():
    eng, mods, _ = _engine()
    m = mods[0]
    bad = {"question_text": "Explain the importance of activation functions in neural networks.", "kind": "explanation", "source": "template"}
    assert not eng.gate(bad, m, 5, [])[0]
    off = {"question_text": "Explain the working of a Wiener filter for restoring a blurred photograph.", "kind": "explanation", "source": "template"}
    ok, why = eng.gate(off, m, 5, [])
    assert not ok and "off-module" in why
    short = {"question_text": "Define ReLU.", "kind": "definition", "source": "template"}
    assert not eng.gate(short, m, 2, [])[0]
    dup_pool = [{"question_text": "Compare the Sigmoid, Tanh and ReLU activation functions in terms of output range."}]
    dup = {"question_text": "Compare the Sigmoid, Tanh and ReLU activation functions in terms of output range and cost.", "kind": "comparison", "source": "library"}
    assert not eng.gate(dup, m, 5, dup_pool)[0]


def test_generated_questions_are_grounded_varied_and_tagged():
    eng, mods, plan = _engine("CAI3400_Image_Processing.docx")
    pool = []
    for set_label in ("Set A", "Set B"):
        for marks, bl, n in ((2, "Remember", 2), (5, "Understand", 1), (10, "Apply", 1)):
            for m in mods:
                qs = eng.generate_batch(m, n, marks, "descriptive", "Medium", bl, None, set_label, f"{marks}:{m.id}", pool)
                pool += qs
    assert len(pool) == 2 * 5 * 4
    texts = [q["question_text"] for q in pool]
    assert len(set(t.lower() for t in texts)) == len(texts), "no repeated questions across sets"
    for q in pool:
        assert q["bloom_code"] in bloom.LEVELS and q["bloom_reason"]
        assert q["co_level"] in {c["code"] for c in plan["course_outcomes"]}
        assert not any(__import__("re").search(p, q["question_text"].lower()) for p in BANNED_STEMS)
        assert q["module_name"] in {m.module_name for m in mods}
    stems = [" ".join(t.lower().split()[:4]) for t in texts]
    assert max(stems.count(s) for s in stems) <= 3, "openings should vary"
    assert any(q["diagram_required"] for q in pool)


def test_llm_failure_falls_back_to_deterministic(monkeypatch):
    """Live mode with a broken LLM reply must not crash generation."""
    eng, mods, _ = _engine()

    class BrokenLLM:
        def available(self):
            return True

        def complete_json(self, *a, **k):
            return "not json at all"

    eng.llm = BrokenLLM()
    q = eng.generate_one(mods[1], 5, "descriptive", "Medium", "Understand", None, "Set A", slot_key="x", pool=[])
    assert q["question_text"] and q["generation_source"] in ("library", "numerical", "template")


def test_band_mapping():
    assert [band_for(m) for m in (1, 2, 3, 4, 5, 7, 8, 10, 16)] == [2, 2, 2, 5, 5, 5, 10, 10, 10]


def test_module_stored_as_one_comma_list_gives_one_topic_per_question():
    """A course plan whose module topics were saved as ONE comma-separated topic must still give questions
    on one topic each, short enough for their marks (regression: Machine Learning Algorithms, Module 2)."""
    from app.services.questions.engine import QuestionEngine
    lst = ("K-Nearest Neighbors(KNN), based on k-dimensional(k-d) trees and ball tress, K-means and K-means++, "
           "Clustering Fundamentals, Evaluation of clustering models on the ground truth, Hierarchical clustering "
           "algorithms, Spectral clustering, DBSCAN, Clustering as a Mixture of Gaussians")
    mod = SimpleNamespace(id=1, module_number=2, module_name="Clustering and Unsupervised Models",
                          topic_tree_json=json.dumps([{"topic": lst, "subtopics": []}]), topics=lst, extracted_text=lst,
                          co_mapping="CO2")
    subj = SimpleNamespace(id=9, subject_name="Machine Learning Algorithms", course_name="Machine Learning Algorithms",
                           co_definitions=json.dumps([{"code": "CO2", "description": "Apply unsupervised machine learning techniques",
                                                       "bloom_level": "Apply"}]))
    eng = QuestionEngine(subj, [mod], uniqueness=UniquenessEngine(threshold=0.85))
    assert len(eng.topics[1]) == 8
    pool = []
    for marks in (2, 2, 2, 2, 5, 10):
        q = eng.generate_one(mod, marks, "descriptive", "Medium", None, None, "Set A", slot_key=f"k{len(pool)}", pool=pool)
        pool.append(q)
        t = q["question_text"]
        assert "DBSCAN" not in t or "K-means" not in t, t          # one topic, not the whole list
        assert "core mechanisms" not in t, t
        if marks == 2:
            assert len(t.split()) <= 26, t



def test_topics_read_as_the_syllabus_means_them():
    """"Social, Ethical, and Economic Effects of AI" is ONE topic (not "Social", "Ethical"); aspect topics are asked
    with "the ..." and never defined; a catchy heading is asked through the concept its description names."""
    from app.services.questions.engine import (_sanitize_tree, is_aspect_topic, described_concept, QuestionEngine)
    assert _sanitize_tree([("Social, Ethical, and Economic Effects of AI", [])]) == [("Social, Ethical, and Economic Effects of AI", [])]
    assert [t for t, _ in _sanitize_tree([("Self-training, Co-training, and Transductive learning", [])])] == \
        ["Self-training", "Co-training", "Transductive learning"]
    assert is_aspect_topic("Evolution of AI") and is_aspect_topic("Ethical issues in AI") and not is_aspect_topic("DBSCAN")
    assert described_concept("Uninformed search strategies\u2014how computers search blindly using BFS and DFS") == "Uninformed search strategies"
    tree = [{"topic": "Social, Ethical, and Economic Effects of AI", "subtopics": []},
            {"topic": "Evolution of AI", "subtopics": []},
            {"topic": "Blind Searching", "subtopics": ["Uninformed search strategies\u2014how computers search blindly using "
                                                       "Breadth-First Search (BFS) and Depth-First Search (DFS)"]}]
    mod = SimpleNamespace(id=1, module_number=1, module_name="AI Foundations", topic_tree_json=json.dumps(tree), topics="",
                          extracted_text="", co_mapping="CO1")
    subj = SimpleNamespace(id=3, subject_name="Essentials of AI", course_name="Essentials of AI",
                           co_definitions=json.dumps([{"code": "CO1", "description": "Explain AI", "bloom_level": "Understand"}]))
    eng = QuestionEngine(subj, [mod], uniqueness=UniquenessEngine(threshold=0.85))
    pool = []
    for i in range(6):
        q = eng.generate_one(mod, 2 if i < 3 else 5, "descriptive", "Medium", None, None, "Set A", slot_key=f"t{i}", pool=pool)
        pool.append(q)
        t = q["question_text"]
        assert not re.search(r"\bof (social|ethical)\.$", t, re.I) and "Blind Searching" not in t, t
        assert not re.match(r"Define (the )?evolution", t), t
