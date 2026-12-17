"""
Measures course-plan extraction against the golden files.

Usage:  venv\\Scripts\\python.exe scripts\\eval_extraction.py [--legacy] [--json out.json]
Writes docs/EXTRACTION_REPORT.md (or docs/BASELINE_EXTRACTION_REPORT.md with --legacy).
Precision and recall are computed for COs, modules, topics and subtopics using
normalised text matching (case, punctuation and spacing ignored).
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_src = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--src=")), None)
sys.path.insert(0, str(Path(_src) if _src else ROOT / "backend"))
FIX = ROOT / "tests" / "fixtures" / "course_plans"


def norm(s) -> str:
    s = str(s).lower().replace("\u2019", "'")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def close(a, b, thr=0.9) -> bool:
    a, b = norm(a), norm(b)
    return a == b or SequenceMatcher(None, a, b).ratio() >= thr


def pr(pred, gold, thr=0.9):
    used = set()
    tp = 0
    for p in pred:
        for i, g in enumerate(gold):
            if i not in used and close(p, g, thr):
                used.add(i)
                tp += 1
                break
    precision = tp / len(pred) if pred else (1.0 if not gold else 0.0)
    recall = tp / len(gold) if gold else 1.0
    return precision, recall, tp


def tesseract_available() -> bool:
    if shutil.which("tesseract"):
        return True
    return any(Path(p).exists() for p in (r"C:\Program Files\Tesseract-OCR\tesseract.exe",
                                         r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"))


def run_new(path: Path):
    from app.services.extraction import extract_course_plan
    r = extract_course_plan(str(path), path.name)
    return {
        "details": {k: v.get("value") for k, v in r["details"].items()},
        "cos": [(c["code"], c["description"]) for c in r["course_outcomes"]],
        "modules": [(m["number"], m["title"], m["topics"]) for m in r["modules"]],
        "issues": [f"{i['code']}:{i['target']}" for i in r["validation"]["issues"]],
        "lab": len(r["lab_content"]),
    }


def run_legacy(path: Path):
    from app.services.doc_parser import extract_text_from_file, parse_course_plan_metadata
    text, _ = extract_text_from_file(str(path), path.name)
    r = parse_course_plan_metadata(text, path.name)
    mods = []
    for m in r.get("modules", []):
        tops = [{"topic": s, "subtopics": []} for s in (m.get("subtopics") or [])]
        mods.append((m.get("module_number"), m.get("module_name"), tops))
    return {
        "details": {"course_code": r.get("course_code"), "course_name": r.get("course_name"),
                    "credits": f"{r.get('lecture_hours')}-{r.get('tutorial_hours')}-{r.get('practical_hours')}-{r.get('credits')}",
                    "contact_hours": r.get("contact_hours"), "semester": r.get("semester"),
                    "academic_year": r.get("academic_year")},
        "cos": [(c.get("code"), c.get("description")) for c in r.get("course_outcomes", [])],
        "modules": mods, "issues": [], "lab": 0, "raw": r,
    }


def evaluate(gold, out):
    res = {}
    gc = [f"{c['code']} {c['description']}" for c in gold["course_outcomes"]]
    pc = [f"{c} {d}" for c, d in out["cos"]]
    res["cos"] = pr(pc, gc, 0.95)
    gm = [m["title"] for m in gold["modules"]]
    pm = [m[1] for m in out["modules"]]
    res["modules"] = pr(pm, gm, 0.95)
    gt, pt, gs, ps = [], [], [], []
    for gmod in gold["modules"]:
        match = next((m for m in out["modules"] if close(m[1], gmod["title"], 0.95)), None)
        for t in gmod["topics"]:
            gt.append(f"{gmod['number']}|{t['topic']}")
            for s in t["subtopics"]:
                gs.append(f"{gmod['number']}|{t['topic']}|{s}")
    for m in out["modules"]:
        gnum = next((g["number"] for g in gold["modules"] if close(g["title"], m[1], 0.95)), "x")
        for t in m[2]:
            pt.append(f"{gnum}|{t['topic']}")
            for s in t["subtopics"]:
                ps.append(f"{gnum}|{t['topic']}|{s}")
    res["topics"] = pr(pt, gt)
    res["subtopics"] = pr(ps, gs)
    det_ok, det_bad = 0, []
    for k, v in gold["details"].items():
        got = out["details"].get(k)
        if got is not None and close(got, v, 0.97):
            det_ok += 1
        else:
            det_bad.append(f"{k}: expected '{v}', got '{got}'")
    res["details"] = (det_ok, len(gold["details"]), det_bad)
    flat = " || ".join([m[1] for m in out["modules"]] + [t["topic"] + " " + " ".join(t["subtopics"]) for m in out["modules"] for t in m[2]]).lower()
    res["forbidden_hits"] = [f for f in gold.get("forbidden_module_or_topic_terms", []) if f.lower() in flat]
    res["missing_warnings"] = [w for w in gold.get("expected_warnings", []) if w not in out["issues"]]
    res["lab_ok"] = out["lab"] == gold.get("lab_items", 0)
    return res


def pct(x):
    return f"{x * 100:.1f}%"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--legacy", action="store_true", help="evaluate the old flat-text parser")
    ap.add_argument("--json", help="write raw output JSON here")
    ap.add_argument("--src", help="backend folder to import (for example the baseline worktree)")
    args = ap.parse_args()
    runner = run_legacy if args.legacy else run_new
    rows, raw, all_pass = [], {}, True
    real_ok = True
    for gpath in sorted(FIX.glob("*.golden.json")):
        gold = json.loads(gpath.read_text(encoding="utf-8"))
        doc = FIX / gold["file"]
        if not doc.exists():
            continue
        if gold.get("requires") == "tesseract" and not tesseract_available():
            rows.append((gold["file"], None, "SKIPPED: Tesseract OCR not installed on this machine"))
            continue
        try:
            out = runner(doc)
        except Exception as e:
            rows.append((gold["file"], None, f"ERROR: {type(e).__name__}: {e}"))
            all_pass = False
            continue
        raw[gold["file"]] = {k: v for k, v in out.items() if k != "raw"} if not args.legacy else out.get("raw")
        r = evaluate(gold, out)
        ok = (r["cos"][1] == 1 and r["cos"][0] == 1 and r["modules"][0] == 1 and r["modules"][1] == 1
              and r["topics"][1] >= 0.9 and not r["forbidden_hits"])
        all_pass &= ok
        if not gold.get("synthetic"):
            real_ok &= ok
        rows.append((gold["file"], r, "PASS" if ok else "FAIL"))

    lines = [f"# {'Baseline (legacy parser)' if args.legacy else 'Extraction'} report", "",
             f"Generated {datetime.now():%Y-%m-%d %H:%M} by `scripts/eval_extraction.py{' --legacy' if args.legacy else ''}`.", "",
             "Targets: COs and modules 100% precision and recall on both real plans, topics recall at least 90%.", "",
             "| Fixture | COs P/R | Modules P/R | Topics P/R | Subtopics P/R | Details | Forbidden hits | Result |",
             "|---|---|---|---|---|---|---|---|"]
    notes = []
    for f, r, status in rows:
        if r is None:
            lines.append(f"| {f} | - | - | - | - | - | - | {status} |")
            continue
        lines.append(
            f"| {f} | {pct(r['cos'][0])} / {pct(r['cos'][1])} | {pct(r['modules'][0])} / {pct(r['modules'][1])} | "
            f"{pct(r['topics'][0])} / {pct(r['topics'][1])} | {pct(r['subtopics'][0])} / {pct(r['subtopics'][1])} | "
            f"{r['details'][0]}/{r['details'][1]} | {', '.join(r['forbidden_hits']) or 'none'} | {status} |")
        for b in r["details"][2]:
            notes.append(f"- {f}: detail mismatch, {b}")
        for w in r["missing_warnings"]:
            notes.append(f"- {f}: expected validation warning not raised: {w}")
        if not r["lab_ok"]:
            notes.append(f"- {f}: lab item count differs from golden")
    lines += ["", "## Notes", ""] + (notes or ["- None."])
    lines += ["", f"Real course plans meet target: **{'YES' if real_ok else 'NO'}**",
              f"All evaluated fixtures meet target: **{'YES' if all_pass else 'NO'}**", ""]
    report = ROOT / "docs" / ("BASELINE_EXTRACTION_REPORT.md" if args.legacy else "EXTRACTION_REPORT.md")
    report.parent.mkdir(exist_ok=True)
    report.write_text("\n".join(lines), encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps(raw, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print("\n".join(lines))
    sys.exit(0 if real_ok else 1)


if __name__ == "__main__":
    main()
