"""
Maps the structured extraction result onto the response shape the existing
frontend and save endpoint already understand, and adds the new structured
fields (field metadata, topic trees, section map, validation) alongside.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Dict, Any, List

from .course_plan import extract_course_plan, NOT_FOUND

logger = logging.getLogger(__name__)

BLOOM_HINT_TO_NAME = {
    "remember": "Remember", "knowledge": "Remember", "understand": "Understand", "comprehension": "Understand",
    "apply": "Apply", "application": "Apply", "analyze": "Analyze", "analyse": "Analyze", "analysis": "Analyze",
    "evaluate": "Evaluate", "evaluation": "Evaluate", "create": "Create", "synthesis": "Create",
}


def ensure_module_topic_tree(m: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Guarantees every module has a structured topic_tree of [{"topic": str, "subtopics": [str]}]."""
    tree = m.get("topic_tree") or m.get("topics_tree") or []
    if isinstance(tree, list) and len(tree) > 0:
        valid = []
        for t in tree:
            if isinstance(t, dict) and t.get("topic"):
                valid.append({
                    "topic": str(t["topic"]).strip(),
                    "subtopics": [str(s).strip() for s in (t.get("subtopics") or []) if str(s).strip()]
                })
        if valid:
            return valid

    new_tree: List[Dict[str, Any]] = []
    subtopics = m.get("subtopics") or m.get("sub_topics") or []
    if isinstance(subtopics, list) and len(subtopics) > 0:
        for item in subtopics:
            item_str = str(item).strip()
            if not item_str:
                continue
            if ":" in item_str:
                top, _, subs = item_str.partition(":")
                sub_list = [s.strip() for s in subs.split(",") if s.strip()]
                new_tree.append({"topic": top.strip(), "subtopics": sub_list})
            else:
                new_tree.append({"topic": item_str, "subtopics": []})

    if not new_tree:
        topics_str = m.get("topics") or ""
        if isinstance(topics_str, str) and topics_str.strip():
            parts = [p.strip() for p in re.split(r"[;\n]", topics_str) if p.strip()]
            for part in parts:
                if ":" in part:
                    top, _, subs = part.partition(":")
                    sub_list = [s.strip() for s in subs.split(",") if s.strip()]
                    new_tree.append({"topic": top.strip(), "subtopics": sub_list})
                else:
                    new_tree.append({"topic": part, "subtopics": []})

    if not new_tree:
        fallback_name = m.get("module_name") or m.get("topic") or f"Module {m.get('module_number', 1)}"
        new_tree.append({"topic": fallback_name, "subtopics": []})

    return new_tree


def topic_tree_to_text(tree: List[Dict[str, Any]]) -> str:
    parts = []
    for t in tree:
        subs = t.get("subtopics") or []
        parts.append(f"{t['topic']}: {', '.join(subs)}" if subs else t["topic"])
    return "; ".join(parts)


def module_extracted_text(number, title, tree) -> str:
    lines = [f"Module {number}: {title}"]
    for t in tree:
        subs = t.get("subtopics") or []
        lines.append(f"- {t['topic']}" + (f": {', '.join(subs)}" if subs else ""))
    return "\n".join(lines)


def _v(details, key):
    v = details.get(key, {}).get("value")
    return "" if v in (None, NOT_FOUND) else v


def to_legacy(result: Dict[str, Any], filename: str = "") -> Dict[str, Any]:
    d = result["details"]
    ltpc = d.get("credits", {}).get("ltpc") or {}
    missing = [k for k, v in d.items() if v.get("status") == "not_found"]

    cos = []
    for c in result["course_outcomes"]:
        hint = (c.get("bloom_hint") or "").strip()
        cos.append({
            "code": c["code"],
            "description": c["description"],
            # Kept only as a hint from the document. Generation Bloom levels are set separately.
            "bloom_level": BLOOM_HINT_TO_NAME.get(hint.lower(), hint) if hint else "",
            "bloom_hint": hint,
            "source_location": c.get("source_location", ""),
        })

    issues_by_target: Dict[str, List[str]] = {}
    for i in result["validation"]["issues"]:
        issues_by_target.setdefault(i.get("target") or "", []).append(i["message"])

    modules = []
    for m in result["modules"]:
        tree = ensure_module_topic_tree({"topic_tree": m.get("topics"), "module_name": m.get("title", ""), "topic": m.get("title", "")})
        flat = [t["topic"] for t in tree]
        tgt = f"module_{m['number']}"
        warn = issues_by_target.get(tgt, [])
        conf = 0.95 if m["method"] == "content_table" else 0.85
        if warn:
            conf = min(conf, 0.7)
        modules.append({
            "module_number": m["number"],
            "module_name": m["title"],
            "topic": m["title"],
            "topic_tree": tree,
            "subtopics": flat,
            "sub_topics": flat,
            "topics": topic_tree_to_text(tree),
            "extracted_text": module_extracted_text(m["number"], m["title"], tree),
            "co_mapping": m.get("co_mapping", []),
            "bloom_level": "",
            "hours": m.get("hours", ""),
            "extraction_method": m["method"],
            "confidence_score": conf,
            "warnings": warn,
            "source_reference": m["source"],
            "source_text": m.get("source_text", ""),
            "is_included": True,
        })

    university = _v(d, "university") or "Presidency University"
    school = _v(d, "school") or _v(d, "institute")
    department = _v(d, "department")
    program = _v(d, "program")
    res: Dict[str, Any] = {
        "institute_name": university,
        "university_name": university,
        "school_name": school,
        "department_name": department,
        "program_name": program,
        "course_name": _v(d, "course_name"),
        "course_code": _v(d, "course_code"),
        "semester": _v(d, "semester"),
        "academic_year": _v(d, "academic_year"),
        "examination_name": "",
        "examination_type": "End-Semester Examination",
        "lecture_hours": ltpc.get("L", 0),
        "tutorial_hours": ltpc.get("T", 0),
        "practical_hours": ltpc.get("P", 0),
        "credits": ltpc.get("C", 0),
        "credit_structure": _v(d, "credits"),
        "contact_hours": _v(d, "contact_hours") or 0,
        "course_in_charge": _v(d, "course_in_charge"),
        "prerequisites": _v(d, "prerequisites"),
        "course_description": _v(d, "description"),
        "weightage": "100%",
        "course_objectives": [_v(d, "objectives")] if _v(d, "objectives") else [],
        "course_outcomes": cos,
        "textbooks": result["references"]["textbooks"],
        "references": result["references"]["references"],
        "online_resources": result["references"]["online_resources"],
        "modules": modules,
        "lab_content": result["lab_content"],
        "sample_questions": [],
        "missing_fields": missing,
        "field_meta": d,
        "section_map": result["section_map"],
        "validation": result["validation"],
        "extraction_method": f"structured:{result.get('extraction_method')}",
        "document_blocks": result["blocks"],
        "requires_confirmation": True,
    }

    # Hierarchy and low-confidence items for the existing review UI
    hierarchy = [{
        "item_id": "course_root", "parent_id": None, "hierarchy_level": 1,
        "original_label": res["course_code"] or "COURSE", "normalized_type": "course",
        "original_text": res["course_name"] or NOT_FOUND, "normalized_text": res["course_name"] or NOT_FOUND,
        "extraction_method": "structured", "confidence_score": d.get("course_name", {}).get("confidence", 0.0),
        "faculty_approval_status": "pending",
    }]
    for m in modules:
        mid = f"mod_{m['module_number']}"
        hierarchy.append({
            "item_id": mid, "parent_id": "course_root", "hierarchy_level": 2,
            "original_label": f"Module {m['module_number']}", "normalized_type": "module",
            "original_text": m["module_name"], "normalized_text": m["module_name"],
            "module_or_unit_identifier": str(m["module_number"]), "topic": m["module_name"],
            "source_table_or_section": m["source_reference"], "extraction_method": m["extraction_method"],
            "confidence_score": m["confidence_score"], "faculty_approval_status": "pending",
        })
        for t_idx, t in enumerate(m["topic_tree"], 1):
            tid = f"{mid}_t{t_idx}"
            hierarchy.append({
                "item_id": tid, "parent_id": mid, "hierarchy_level": 3,
                "original_label": f"{m['module_number']}.{t_idx}", "normalized_type": "topic",
                "original_text": t["topic"], "normalized_text": t["topic"],
                "module_or_unit_identifier": str(m["module_number"]), "topic": t["topic"],
                "source_table_or_section": m["source_reference"], "extraction_method": m["extraction_method"],
                "confidence_score": m["confidence_score"], "faculty_approval_status": "pending",
            })
            for s_idx, s in enumerate(t["subtopics"], 1):
                hierarchy.append({
                    "item_id": f"{tid}_s{s_idx}", "parent_id": tid, "hierarchy_level": 4,
                    "original_label": f"{m['module_number']}.{t_idx}.{s_idx}", "normalized_type": "subtopic",
                    "original_text": s, "normalized_text": s, "module_or_unit_identifier": str(m["module_number"]),
                    "topic": t["topic"], "subtopic": s, "source_table_or_section": m["source_reference"],
                    "extraction_method": m["extraction_method"], "confidence_score": m["confidence_score"],
                    "faculty_approval_status": "pending",
                })
    low = []
    for k, v in d.items():
        if v.get("status") != "extracted":
            low.append({
                "field": k.replace("_", " ").title(), "item_id": f"field_{k}", "current_value": v.get("value"),
                "reason": v.get("note") or ("Not found in the document." if v.get("status") == "not_found" else "Low extraction confidence."),
                "suggested_action": f"Check and enter the {k.replace('_', ' ')} if it applies.",
            })
    for i in result["validation"]["issues"]:
        if i["severity"] in ("warning", "error"):
            low.append({"field": i["code"], "item_id": i.get("target", ""), "current_value": "",
                        "reason": i["message"], "suggested_action": "Review and edit before confirming."})
    res["hierarchy_items"] = hierarchy
    res["low_confidence_items"] = low
    ext = Path(filename).suffix.lower() if filename else ""
    res["document_type_detected"] = {".pdf": "scanned_pdf" if result.get("used_ocr") else "text_pdf",
                                     ".docx": "word_document", ".doc": "word_document",
                                     ".txt": "plain_text"}.get(ext, "document")
    pages = {b.get("page") for b in result["blocks"] if b.get("page")}
    res["total_pages"] = max(pages) if pages else max(1, sum(len((b.get("text") or "").split()) for b in result["blocks"]) // 350)
    return res


def parse_course_plan_document(path: str, filename: str) -> Dict[str, Any]:
    """Structured extraction first; the legacy flat-text parser is a last resort."""
    ext = Path(filename).suffix.lower()
    if ext in (".docx", ".pdf", ".txt", ".md", ".doc"):
        try:
            from app.services.llm import LLM
            result = extract_course_plan(path, filename, llm=LLM())
            if result["modules"] or result["course_outcomes"]:
                out = to_legacy(result, filename)
                out["used_ocr"] = bool(result.get("used_ocr"))
                return out
            logger.warning("Structured extraction found no modules or COs in %s; using legacy text fallback", filename)
        except Exception as e:
            logger.exception("Structured extraction failed for %s, using legacy text fallback: %s", filename, e)
    from app.services.doc_parser import extract_text_from_file, parse_course_plan_metadata, DocumentProcessingError
    try:
        text, used_ocr = extract_text_from_file(path, filename)
    except DocumentProcessingError:
        raise
    except Exception as e:
        raise DocumentProcessingError(
            "This file could not be read. If it is a scanned PDF, no OCR engine could extract its text. "
            "Install Tesseract (winget install UB-Mannheim.TesseractOCR) or upload a DOCX or text PDF.") from e
    if not (text or "").strip():
        raise DocumentProcessingError(
            "This file could not be read: no text was found. If it is a scanned PDF, install Tesseract "
            "(winget install UB-Mannheim.TesseractOCR) or upload a DOCX or text PDF.")
    out = parse_course_plan_metadata(text, filename)
    out["used_ocr"] = used_ocr
    out["extraction_method"] = "legacy_text_fallback"
    out["requires_confirmation"] = True
    for mod in out.get("modules", []):
        tree = ensure_module_topic_tree(mod)
        mod["topic_tree"] = tree
        mod["subtopics"] = [t["topic"] for t in tree]
        mod["sub_topics"] = mod["subtopics"]
        mod["topics"] = topic_tree_to_text(tree)
        mod["extracted_text"] = module_extracted_text(mod.get("module_number", 1), mod.get("module_name", ""), tree)
    out.setdefault("validation", {"status": "needs_review", "issues": [{
        "code": "legacy_fallback", "severity": "warning", "target": "",
        "message": "The document structure could not be read, so a simpler text parser was used. Please review every field."}],
        "errors": 0, "warnings": 1})
    return out
