"""Extraction tests against hand-verified golden files (Milestone 1)."""
import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("SMARTQP_LLM_MODE", "mock")
ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "course_plans"

spec = importlib.util.spec_from_file_location("eval_extraction", ROOT / "scripts" / "eval_extraction.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)

GOLDENS = sorted(FIX.glob("*.golden.json"))


@pytest.mark.parametrize("gpath", GOLDENS, ids=[g.stem for g in GOLDENS])
def test_extraction_matches_golden(gpath):
    gold = json.loads(gpath.read_text(encoding="utf-8"))
    doc = FIX / gold["file"]
    if not doc.exists():
        pytest.skip(f"fixture {doc.name} missing")
    if gold.get("requires") == "tesseract" and not ev.tesseract_available():
        pytest.skip("Tesseract OCR not installed")
    out = ev.run_new(doc)
    r = ev.evaluate(gold, out)
    assert r["cos"][:2] == (1.0, 1.0), f"CO precision/recall {r['cos']}"
    assert r["modules"][:2] == (1.0, 1.0), f"module precision/recall {r['modules']}: {[m[1] for m in out['modules']]}"
    assert r["topics"][1] >= 0.9, f"topic recall {r['topics']}"
    assert not r["forbidden_hits"], f"forbidden terms leaked into modules/topics: {r['forbidden_hits']}"
    assert not r["missing_warnings"], f"expected validation warnings missing: {r['missing_warnings']}"
    assert r["lab_ok"], "lab item count differs"
    assert r["details"][0] == r["details"][1], r["details"][2]


def test_no_fabricated_cos_or_defaults(tmp_path):
    """A plan without COs or credits must report them as missing, never invent them."""
    p = tmp_path / "plan.txt"
    p.write_text("COURSE CONTENT:\nModule 1: Sets\nUnion; intersection\nModule 2: Relations\nPartial orders\n", encoding="utf-8")
    from app.services.extraction.adapter import parse_course_plan_document
    res = parse_course_plan_document(str(p), "plan.txt")
    assert res["course_outcomes"] == []
    assert res["credits"] == 0 and "credits" in res["missing_fields"]
    assert res["field_meta"]["course_code"]["value"] == "Not Found"
    assert [m["module_name"] for m in res["modules"]] == ["Sets", "Relations"]
    assert any(i["code"] == "no_outcomes" for i in res["validation"]["issues"])


def test_legacy_parser_never_invents_cos():
    from app.services.doc_parser import parse_course_plan_metadata
    res = parse_course_plan_metadata("Module 1: Graphs\nBFS, DFS\nModule 2: Trees\nAVL trees, B-trees\n", "x.txt")
    assert res["course_outcomes"] == []
    assert res["credits"] == 0


def test_scanned_pdf_without_ocr_does_not_crash():
    doc = FIX / "syn_scanned.pdf"
    if not doc.exists():
        pytest.skip("scanned fixture missing")
    from app.services.extraction.adapter import parse_course_plan_document
    from app.services.doc_parser import DocumentProcessingError
    try:
        res = parse_course_plan_document(str(doc), doc.name)
    except DocumentProcessingError:
        return  # clear error for the user, handled as HTTP 422 by the router
    assert "modules" in res
