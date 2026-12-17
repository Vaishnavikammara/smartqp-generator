"""Developer probe: runs the question engine directly on a course plan and prints questions and gate rejections."""
import json
import os
import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("SMARTQP_LLM_MODE", "mock")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.extraction.adapter import parse_course_plan_document  # noqa: E402
from app.services.questions.engine import QuestionEngine  # noqa: E402
from app.services.uniqueness import UniquenessEngine  # noqa: E402


def fake_modules(plan):
    mods = []
    for m in plan["modules"]:
        mods.append(SimpleNamespace(id=m["module_number"], module_number=m["module_number"], module_name=m["module_name"],
                                    topic_tree_json=json.dumps(m["topic_tree"]), topics=m["topics"],
                                    extracted_text=m["extracted_text"], co_mapping=",".join(m["co_mapping"])))
    return mods


def run(name, sets=3, show_rejections=True):
    f = ROOT / "tests" / "fixtures" / "course_plans" / name
    plan = parse_course_plan_document(str(f), f.name)
    subj = SimpleNamespace(id=1, subject_name=plan["course_name"], course_name=plan["course_name"],
                           co_definitions=json.dumps(plan["course_outcomes"]))
    mods = fake_modules(plan)
    eng = QuestionEngine(subj, mods, uniqueness=UniquenessEngine(threshold=0.85))
    cats = [("A", 2, "short answer", "Remember", 1), ("B", 5, "descriptive", "Understand", 1), ("C", 10, "descriptive", "Apply", 1)]
    pool = []
    for s in range(sets):
        lab = f"Set {chr(65 + s)}"
        print("==", lab)
        for cid, marks, qt, bl, per in cats:
            for m in mods:
                for q in eng.generate_batch(m, per, marks, qt, "Medium", bl, None, lab, f"{cid}:{m.id}", pool):
                    pool.append(q)
                    print(f"  [{marks}m {q['bloom_code']} {q['co_level']} M{m.module_number} {q['generation_source']}] {q['question_text']}")
    if show_rejections:
        print("REJECTION REASONS:", Counter(r["reason"].split(" (")[0] for r in eng.rejections).most_common(12))
    return eng


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "CAI2502_Deep_Learning.docx", int(sys.argv[2]) if len(sys.argv) > 2 else 3)
