"""
Section classifier: labels every block with the course-plan section it belongs to.

Headings and table captions open sections; tables can also be classified from their
own header row. Exclusion sections (mapping, attainment, sample questions, SDG and so
on) are checked before inclusion sections so that, for example, "Threshold and Target
Set for Course Outcomes" is never treated as the Course Outcomes table.
"""
from __future__ import annotations

import re
from typing import List, Optional, Dict, Any

from .blocks import Block

SECTIONS = [
    "institute", "course_info", "prerequisites", "description", "objectives",
    "outcomes", "po_mapping", "content", "lab", "lesson_plan", "assessment",
    "references", "other",
]

# Ordered: first match wins. Exclusions first.
_RULES = [
    ("po_mapping", r"\bmapping\b|\bco\s*[-–]\s*p(s)?o\b|program(me)?\s+(specific\s+)?outcomes?|\bpsos?\b|\bpo\d"),
    ("other", r"threshold|attainment|target\s+set|sample\s+questions?|question\s+bank|\bsdgs?\b|sustainable\s+development|pedagog|special\s+delivery|clearance|guidelines|contact\s+timings|chamber|rubric|summary\s+of\s+course\s+schedule|^summary"),
    ("lesson_plan", r"lesson\s+plan|schedule\s+of\s+instruction|session\s+plan|teaching\s+plan|course\s+schedule|detailed\s+schedule|list\s+of\s+experiments\s+schedule|weekly\s+plan|plan\s+of\s+delivery|weekly\s+(teaching\s+)?schedule|teaching\s+schedule|week\s*-?\s*wise|^schedule$"),
    ("lab", r"practical|laborator|\blab\b|list\s+of\s+experiments|experiments?"),
    ("assessment", r"assessment|evaluation\s+scheme|scheme\s+of\s+evaluation|examination\s+scheme|marks\s+distribution|grading"),
    ("references", r"reference|text\s*books?|bibliograph|online\s+resources|suggested\s+reading|recommended\s+books|web\s+resources|journals"),
    ("outcomes", r"course\s+outcomes?|\bcos\b|learning\s+outcomes?"),
    ("objectives", r"objectives?|course\s+aims?"),
    ("content", r"course\s+content|syllabus|theory\s+content|course\s+outline|detailed\s+contents?|course\s+structure|units?\s+of\s+study|^modules?$|^contents?$"),
    ("description", r"course\s+description|description|about\s+the\s+course|overview|introduction\s+to\s+the\s+course"),
    ("prerequisites", r"pre\s*-?\s*requisites?|prior\s+knowledge"),
    ("course_info", r"course\s+(details|information)|course\s+code|credit\s+structure|general\s+information"),
]


def classify_heading(text: str) -> Optional[str]:
    t = re.sub(r"^\s*(table\s*\d+[a-z]?\s*[:.\-–]?|\d{1,2}(\.\w{1,2})?[\.\)]?)\s*", "", text.strip(), flags=re.I)
    t = t.strip(" :.-–").lower()
    if not t:
        return None
    for sec, pat in _RULES:
        if re.search(pat, t, re.I):
            # "Learning Objectives" are objectives, not outcomes; handled by rule order
            return sec
    return None


def _table_caption(block: Block) -> str:
    if not block.rows:
        return ""
    first = block.rows[0]
    non_empty = [c.text for c in first if c.text.strip()]
    if len(non_empty) == 1 and (first[0].span > 1 or len(first) == 1 or re.match(r"^\s*table\s*\d", non_empty[0], re.I)):
        return non_empty[0]
    return ""


def classify_table(block: Block) -> Optional[str]:
    cap = _table_caption(block)
    if cap:
        sec = classify_heading(cap)
        if sec:
            return sec
    hdr_rows = block.rows[1:2] if cap else block.rows[:1]
    if hdr_rows and len([c for c in hdr_rows[0] if c.text.strip()]) <= 1 and len(block.rows) > 2:
        hdr_rows = block.rows[: (3 if cap else 2)]
    header = " | ".join(c.text for r in hdr_rows for c in r).lower()
    first_col = [r[0].text.strip() for r in block.rows if r]
    co_rows = sum(1 for x in first_col if re.fullmatch(r"co\s*-?\s*\d{1,2}\.?", x, re.I))
    po_cols = len(re.findall(r"\bpso?\s*\d{1,2}\b", header))
    if po_cols >= 3:
        return "po_mapping"
    if re.search(r"session|week|date|lecture\s*no|hour\s*no|class\s*no", header) and re.search(r"topic", header):
        return "lesson_plan"
    if re.search(r"experiment", header):
        return "lab"
    if re.search(r"assessment|weightage", header) and re.search(r"marks|duration|weight", header):
        return "assessment"
    if re.search(r"\b(module|unit|chapter)\b", header) and re.search(r"name|title|content|topics?|syllabus|description", header):
        return "content"
    if co_rows >= 2 and re.search(r"statement|outcome|description|course outcome|co\s*number", header):
        return "outcomes"
    if re.search(r"course\s*code|credit\s*structure|l-t-p-c|semester", header):
        return "course_info"
    if len(block.rows) == 2 and len(block.rows[0]) == 1:
        sec = classify_heading(block.rows[0][0].text)
        if sec:
            return sec
    return None


def classify_blocks(blocks: List[Block], llm=None) -> List[Dict[str, Any]]:
    """Assigns block.section in place. Returns a section map for faculty display."""
    current = "institute"
    current_heading = "Document header"
    section_map: List[Dict[str, Any]] = []

    def open_section(sec: str, heading: str, block: Block):
        nonlocal current, current_heading
        current, current_heading = sec, heading
        section_map.append({"section": sec, "heading": heading, "location": block.location(), "position": block.position})

    for b in blocks:
        if b.type == "heading" or (b.type == "paragraph" and len(b.text) < 80 and b.text.rstrip().endswith(":")):
            sec = classify_heading(b.text)
            if sec is None and llm is not None and b.type == "heading":
                sec = llm.classify_heading(b.text, SECTIONS)
            if sec:
                # Keep lab and theory content distinct even inside the content section
                open_section(sec, b.text, b)
            b.section, b.section_heading = current, current_heading
            continue
        if b.type == "paragraph" and _short_title_line(b.text):
            # Plain-text plans have no heading styles: a short Title Case or UPPER line that names a
            # known section ("Weekly Teaching Schedule", "Course Outcomes") opens that section.
            sec = classify_heading(b.text)
            if sec and sec not in ("lab", "description", "objectives", "other"):
                open_section(sec, b.text, b)
                b.section, b.section_heading = current, current_heading
                continue
        if b.type == "table":
            sec = classify_table(b)
            if sec:
                cap = _table_caption(b) or b.rows[0][0].text if b.rows and b.rows[0] else ""
                if sec != current or cap:
                    open_section(sec, cap or f"Table {b.table_index}", b)
            elif current == "institute" and _is_key_value_table(b):
                open_section("course_info", "Course information table", b)
            b.section, b.section_heading = current, current_heading
            continue
        b.section, b.section_heading = current, current_heading
    return section_map


def _short_title_line(text: str) -> bool:
    t = text.strip()
    words = t.split()
    if not (1 <= len(words) <= 6) or len(t) > 60 or t.endswith((".", ",", ";")) or re.match(r"^(module|unit|co)\s*-?\s*\w", t, re.I):
        return False
    small = {"of", "and", "the", "for", "in", "to", "&", "a"}
    return all(w[:1].isupper() or w.lower() in small or not w[:1].isalpha() for w in words)


def _is_key_value_table(b: Block) -> bool:
    if not b.rows or len(b.rows) < 3:
        return False
    two_col = sum(1 for r in b.rows if len([c for c in r if not c.merged_continue]) == 2)
    return two_col >= len(b.rows) * 0.6
