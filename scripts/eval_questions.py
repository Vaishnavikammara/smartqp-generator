"""
Question-quality evaluation (Q8).

Generates three sets per real course plan through the real API flow (upload, confirm,
generate) in an isolated database, then checks module coverage, CO coverage, marks fit,
banned stems, duplicate pairs, Bloom distribution against target, question length by
marks, diagrams and numericals. It also measures the old fallback generator on the same
syllabus for a before/after comparison, and lists every generated question.

Usage:  venv\\Scripts\\python.exe scripts\\eval_questions.py [--live]
        --live uses Gemini through the LLM wrapper when a key is configured (otherwise mock).
Writes docs/QUESTION_QUALITY_REPORT.md. Exit code 1 if any hard check fails.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "course_plans"
PLANS = ["CAI2502_Deep_Learning.docx", "CAI3400_Image_Processing.docx"]

ap = argparse.ArgumentParser()
ap.add_argument("--live", action="store_true")
ap.add_argument("--sets", type=int, default=3)
ARGS = ap.parse_args()

_db = Path(tempfile.gettempdir()) / "smartqp_eval_questions.db"
if _db.exists():
    _db.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{_db.as_posix()}"
os.environ["SMARTQP_LLM_MODE"] = "live" if ARGS.live else "mock"
for k in ("RESEND_API_KEY", "BREVO_API_KEY", "SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD"):
    os.environ[k] = ""
if not ARGS.live:
    os.environ["GEMINI_API_KEY"] = ""
sys.path.insert(0, str(ROOT / "backend"))

from app.services import otp_service  # noqa: E402

otp_service.generate_otp = lambda length=6: "246810"
from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402
from app.services.questions.engine import BANNED_STEMS, LENGTH_BY_BAND, band_for  # noqa: E402
from app.services.questions import bloom  # noqa: E402
from app.services.uniqueness import UniquenessEngine  # noqa: E402
from app.services.generator import GenerationOrchestrator as QuestionGenerator  # noqa: E402
from tests.helpers import faculty_token  # noqa: E402

CATEGORIES = [
    {"category_id": "A", "name": "Part A (10 x 2 = 20)", "question_type": "short answer", "marks_per_question": 2,
     "num_questions": 10, "module_distribution": {}, "difficulty": "Easy", "bloom_level": "Remember"},
    {"category_id": "B", "name": "Part B (6 x 5 = 30)", "question_type": "descriptive", "marks_per_question": 5,
     "num_questions": 6, "module_distribution": {}, "difficulty": "Medium", "bloom_level": "Understand"},
    {"category_id": "C", "name": "Part C (5 x 10 = 50)", "question_type": "descriptive", "marks_per_question": 10,
     "num_questions": 5, "module_distribution": {}, "difficulty": "Hard", "bloom_level": "Apply"},
]
GENERIC_PATTERNS = [r"with a suitable example\.?$", r"discuss two limitations of", r"state two advantages of",
                    r"^define [a-z ]{1,40}\.$", r"analyse the advantages and limitations of"]


def banned(text):
    return [p for p in BANNED_STEMS if re.search(p, text.lower())]


def stem(text, n=4):
    return " ".join(re.sub(r"[^a-z ]", " ", text.lower()).split()[:n])


def check_sets(sets, plan, target_total):
    ue = UniquenessEngine(threshold=0.85)
    res = {"sets": [], "dup_pairs": [], "cross_topic_overlap": 0}
    all_q = []
    co_codes = [c["code"] for c in plan["course_outcomes"]]
    mod_names = [m["module_name"] for m in plan["modules"]]
    for s in sets:
        qs = s["questions"]
        marks = sum(q["marks"] for q in qs)
        mods = Counter(q["module_name"] for q in qs)
        cos = Counter(q["co_level"] for q in qs)
        blooms = Counter(q.get("bloom_code") or bloom.to_code(q.get("bloom_level")) for q in qs)
        lengths = {}
        violations = []
        for q in qs:
            b = band_for(q["marks"])
            n = len(q["question_text"].split())
            lengths.setdefault(b, []).append(n)
            lo, hi = LENGTH_BY_BAND[b]
            if not lo <= n <= hi:
                violations.append(q["question_text"][:60])
        res["sets"].append({
            "label": s["set_label"], "count": len(qs), "marks": marks, "marks_ok": marks == target_total,
            "modules_covered": f"{sum(1 for m in mod_names if mods.get(m))}/{len(mod_names)}",
            "cos_covered": f"{sum(1 for c in co_codes if cos.get(c))}/{len(co_codes)}",
            "bloom": dict(sorted(blooms.items(), key=lambda x: str(x[0]))),
            "banned": sum(1 for q in qs if banned(q["question_text"])),
            "len_avg": {b: round(sum(v) / len(v), 1) for b, v in sorted(lengths.items())},
            "len_violations": violations,
            "diagram": sum(1 for q in qs if q.get("diagram_required")),
            "numerical": sum(1 for q in qs if (q.get("question_kind") == "numerical")),
            "generic": [q["question_text"] for q in qs if any(re.search(p, q["question_text"].lower()) for p in GENERIC_PATTERNS)],
            "repeated_stems": [k for k, v in Counter(stem(q["question_text"]) for q in qs).items() if v > 1],
        })
        for q in qs:
            for prev in all_q:
                sim = ue.compute_similarity(q["question_text"], prev["question_text"]) if hasattr(ue, "compute_similarity") else None
                if sim is None:
                    is_dup, sim, _ = ue.check_against_existing(q["question_text"], [prev])
                if sim >= 0.85:
                    res["dup_pairs"].append((round(sim, 2), q["question_text"][:70], prev["question_text"][:70]))
            all_q.append(q)
    topics = [Counter((q.get("topic") or "") for q in s["questions"]) for s in sets]
    overlap = 0
    for i in range(len(topics)):
        for j in range(i + 1, len(topics)):
            overlap += len(set(topics[i]) & set(topics[j]))
    res["cross_topic_overlap"] = overlap
    return res


def old_generator_sample(plan):
    """Runs the pre-sprint fallback templates on the same syllabus (no LLM) for comparison."""
    gen = QuestionGenerator.__new__(QuestionGenerator)
    out = []
    for m in plan["modules"]:
        mod = SimpleNamespace(id=m["module_number"], module_number=m["module_number"], module_name=m["module_name"],
                              topics=m["topics"], extracted_text=m["extracted_text"])
        for marks, qt, diff in ((2, "short answer", "Easy"), (5, "descriptive", "Medium"), (10, "descriptive", "Hard")):
            try:
                qs = gen._create_fallback_questions(count_needed=2, marks=marks, q_type=qt, mod=mod, diff=diff, set_label="Set A",
                                                    q_counter_start=1, subject_name=plan["course_name"], sample_questions=[])
            except Exception as e:  # pragma: no cover
                qs = [{"question_text": f"(old generator error: {e})", "marks": marks}]
            for q in qs:
                q.setdefault("marks", marks)
                out.append(q)
    return out


def summarise_old(qs):
    stems = Counter(stem(q["question_text"]) for q in qs)
    return {
        "count": len(qs),
        "banned": sum(1 for q in qs if banned(q["question_text"])),
        "distinct_stems": len(stems),
        "most_common_stem": stems.most_common(1)[0] if stems else ("", 0),
    }


def main():
    client = TestClient(app)
    token, _ = faculty_token(client)
    h = {"Authorization": f"Bearer {token}"}
    lines = [f"# Question quality report", "",
             f"Generated {datetime.now():%Y-%m-%d %H:%M} by `scripts/eval_questions.py{' --live' if ARGS.live else ''}`. "
             f"LLM mode: **{os.environ['SMARTQP_LLM_MODE']}**{' (no Gemini key configured, so deterministic generation)' if not os.environ.get('GEMINI_API_KEY') else ''}.", "",
             "Paper pattern used: Part A 10 x 2 marks (target L1 Remember), Part B 6 x 5 marks (target L2 Understand), "
             "Part C 5 x 10 marks (target L3 Apply), 100 marks, three sets, generated through the real upload, confirm and generate API flow.", ""]
    hard_fail = []
    faculty = list((ROOT / "tests" / "fixtures" / "faculty_papers").glob("*"))
    for name in PLANS:
        with open(FIX / name, "rb") as f:
            plan = client.post("/api/subjects/parse-course-plan", files={"file": (name, f)}, headers=h).json()
        sid = client.post("/api/subjects/save-confirmed-plan", json={**plan, "confirmed": True}, headers=h).json()["id"]
        r = client.post("/api/papers/generate", headers=h, json={
            "subject_id": sid, "examination_name": "End Semester Examination", "duration_minutes": 180,
            "num_sets": ARGS.sets, "target_total_marks": 100, "categories": CATEGORIES, "similarity_threshold": 0.85})
        if r.status_code != 200:
            hard_fail.append(f"{name}: generation failed {r.status_code} {r.text[:200]}")
            continue
        paper = r.json()
        res = check_sets(paper["sets"], plan, 100)
        vlogs = client.get(f"/api/papers/{paper['id']}", headers=h).json().get("validation_logs", [])
        lines += [f"## {plan['course_code']} {plan['course_name']}", "",
                  "| Set | Questions | Marks | Modules | COs | Bloom (actual) | Banned stems | Avg words by marks | Length issues | Diagram | Numerical | Repeated stems |",
                  "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for s in res["sets"]:
            lines.append(f"| {s['label']} | {s['count']} | {s['marks']}{'' if s['marks_ok'] else ' (!)'} | {s['modules_covered']} | {s['cos_covered']} | "
                         f"{', '.join(f'{k}:{v}' for k, v in s['bloom'].items())} | {s['banned']} | "
                         f"{', '.join(f'{b}m:{v}' for b, v in s['len_avg'].items())} | {len(s['len_violations'])} | {s['diagram']} | {s['numerical']} | {len(s['repeated_stems'])} |")
            if not s["marks_ok"]:
                hard_fail.append(f"{name} {s['label']}: marks {s['marks']} != 100")
            if s["banned"]:
                hard_fail.append(f"{name} {s['label']}: {s['banned']} banned stems")
        lines += ["", f"Near-duplicate pairs (similarity >= 0.85) within and across sets: **{len(res['dup_pairs'])}**"]
        for d in res["dup_pairs"][:10]:
            lines.append(f"- {d[0]}: \"{d[1]}...\" vs \"{d[2]}...\"")
        lines += [f"Topics shared between sets: **{res['cross_topic_overlap']}**", ""]
        for v in vlogs:
            if v["rule_name"] in ("Set Equivalence", "Bloom Distribution (L1-L6)"):
                lines.append(f"- **{v['rule_name']}** ({v['status']}): {v['message']}")
                try:
                    for mm in json.loads(v.get("details_json") or "{}").get("mismatches", []):
                        lines.append(f"  - {mm}")
                except Exception:
                    pass
        generic = [g for s in res["sets"] for g in s["generic"]]
        lines += ["", f"Questions matching generic patterns (to review): **{len(generic)}**"]
        lines += [f"- {g}" for g in generic] or ["- None."]
        old = summarise_old(old_generator_sample(plan))
        lines += ["", "### Before and after (same confirmed syllabus)", "",
                  "| Generator | Questions sampled | Banned stems | Distinct 4-word stems | Most repeated stem |", "|---|---|---|---|---|",
                  f"| Old fallback templates | {old['count']} | {old['banned']} | {old['distinct_stems']} | \"{old['most_common_stem'][0]}\" x{old['most_common_stem'][1]} |"]
        new_qs = [q for s in paper["sets"] for q in s["questions"]]
        ns = Counter(stem(q["question_text"]) for q in new_qs)
        lines.append(f"| New engine | {len(new_qs)} | {sum(1 for q in new_qs if banned(q['question_text']))} | {len(ns)} | \"{ns.most_common(1)[0][0]}\" x{ns.most_common(1)[0][1]} |")
        lines += ["", "### All generated questions", ""]
        for s in paper["sets"]:
            lines.append(f"**{s['set_label']}**")
            lines.append("")
            for q in s["questions"]:
                tags = f"{q['marks']}m, {q.get('bloom_code') or ''} {q.get('bloom_level') or ''}, {q.get('co_level')}, {q['module_name']}"
                extra = (" [diagram]" if q.get("diagram_required") else "") + (" [numerical]" if q.get("question_kind") == "numerical" else "")
                lines.append(f"{q['question_number']}. {q['question_text']}  _({tags}){extra}_")
            lines.append("")
    lines += ["## Faculty style comparison", "",
              ("Sample faculty papers found: " + ", ".join(p.name for p in faculty)) if faculty else
              "No sample faculty papers were supplied (`tests/fixtures/faculty_papers/` is empty), so style agreement could not be measured. Listed under Needs from client.",
              "", "## Result", "", ("Hard checks failed: " + "; ".join(hard_fail)) if hard_fail else "All hard checks passed (marks fit, no banned stems, generation succeeded).", ""]
    out = ROOT / "docs" / "QUESTION_QUALITY_REPORT.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:60]))
    print(f"... full report: {out}")
    sys.exit(1 if hard_fail else 0)


if __name__ == "__main__":
    main()
