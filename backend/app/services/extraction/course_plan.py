"""
Course-plan extraction over typed, section-labelled blocks.

Produces course details (each with value, source text, location, confidence and
status), Course Outcomes from the outcomes section only, modules/topics/subtopics
from the course-content section only, lab content kept separately, references,
a section map and validation results. Missing values are "Not Found"; nothing is
invented.
"""
from __future__ import annotations

import logging
import re
from typing import List, Dict, Any, Optional, Tuple

from .blocks import Block, Cell, read_document
from .sections import classify_blocks
from .topics import split_topics, is_assessment_like, is_date_like, is_reference_like, is_noise

logger = logging.getLogger(__name__)

NOT_FOUND = "Not Found"
BLOOM_WORDS = r"(remember|understand|apply|analy[sz]e|evaluate|create|knowledge|comprehension|application|analysis|synthesis|evaluation)"
ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10, "xi": 11, "xii": 12}


def _field(value, source="", location="", confidence=0.0, status=None) -> Dict[str, Any]:
    if value in (None, "", []):
        return {"value": NOT_FOUND, "source_text": "", "source_location": "", "confidence": 0.0, "status": "not_found"}
    return {
        "value": value,
        "source_text": source,
        "source_location": location,
        "confidence": round(confidence, 2),
        "status": status or ("extracted" if confidence >= 0.8 else "needs_review"),
    }


def _num(token: str) -> Optional[int]:
    token = token.strip().lower().strip(".:")
    if token.isdigit():
        return int(token)
    return ROMAN.get(token)


# ---------------------------------------------------------------------------
# Course details
# ---------------------------------------------------------------------------
_KEY_PATTERNS = [
    ("course_code_name", r"course\s*code\s*(&|and|/)\s*(name|title)|subject\s*code\s*(&|and)\s*name"),
    ("course_code", r"^(course|subject|paper)\s*code"),
    ("course_name", r"^(course|subject|paper)\s*(name|title)|^(course|subject|paper)\s*$"),
    ("school_dept", r"school\s*/\s*department"),
    ("school", r"^school\b|name\s*of\s*(the\s*)?school"),
    ("department", r"^department\b|name\s*of\s*(the\s*)?department"),
    ("program", r"name\s*of\s*(the\s*)?program|program(me)?|degree|branch"),
    ("semester", r"semester|sem\b|year\s*/\s*sem"),
    ("academic_year", r"academic\s*year|batch"),
    ("credits", r"credit\s*structure|l\s*-\s*t\s*-\s*p\s*-\s*c|l\s*t\s*p\s*c|credits?"),
    ("contact_hours", r"contact\s*hours?|total\s*hours|teaching\s*hours"),
    ("in_charge", r"in\s*-?\s*charge|coordinator|course\s*(faculty|instructor\(s\)|instructor)|faculty\s*name"),
    ("prerequisites", r"pre\s*-?\s*requisite"),
]
_CODE = r"[A-Z]{2,6}\s?-?\d{3,4}[A-Z]?"


def _parse_code_name(value: str) -> Tuple[str, str]:
    m = re.match(rf"^\s*({_CODE})\s*[,\-–—:|/&]?\s*(.+?)\s*$", value)
    if m:
        return re.sub(r"\s+", "", m.group(1)), m.group(2).strip(" ,-–&")
    m = re.match(rf"^\s*(.+?)\s*[,\-–—:|(]\s*({_CODE})\)?\s*$", value)
    if m:
        return re.sub(r"\s+", "", m.group(2)), m.group(1).strip()
    return "", value.strip()


def _parse_credits(value: str) -> Optional[Dict[str, int]]:
    m = re.search(r"(\d+)\s*[-–:/ ]\s*(\d+)\s*[-–:/ ]\s*(\d+)\s*[-–:/ ]\s*(\d+)", value)
    if m:
        l, t, p, c = (int(x) for x in m.groups())
        return {"L": l, "T": t, "P": p, "C": c}
    return None


def _parse_contact_hours(value: str) -> Optional[int]:
    v = value.strip()
    if re.fullmatch(r"\d{1,3}", v):
        return int(v)
    paren = re.findall(r"\((\d{1,3})\)", v)
    if paren:
        return int(paren[-1])
    m = re.search(r"(?:total|overall)\D{0,15}(\d{1,3})", v, re.I)
    if m:
        return int(m.group(1))
    nums = re.findall(r"\b\d{1,3}\b", v)
    if len(nums) == 1:
        return int(nums[0])
    return None


def _kv_rows(blocks: List[Block]) -> List[Tuple[str, str, str]]:
    """(key, value, location) pairs from key-value tables and 'Key: value' paragraphs near the top."""
    out = []
    for b in blocks:
        if b.type == "table" and (b.section in ("course_info", "institute") or b.position <= 10):
            for r in b.rows:
                cells = [c for c in r if not c.merged_continue]
                if len(cells) >= 2 and cells[0].text.strip():
                    # Support 4-column key/value/key/value layouts
                    for i in range(0, len(cells) - 1, 2):
                        k, v = cells[i].text.strip(), " / ".join(cells[i + 1].paragraphs).strip()
                        if k:
                            out.append((k, v, b.location()))
        elif b.type in ("paragraph", "heading") and (b.section in ("course_info", "institute") or b.position <= 10):
            # A header line may hold several pairs: "Subject: X    Subject Code: Y    Semester: VI"
            segs = [x for x in re.split(r"\s{3,}|\t+|\s\|\s|\s+(?=(?:(?:subject|course|paper)\s*(?:code|name|title)|semester|sem|credits?|"
                                        r"department|program(?:me)?|academic\s*year|l-t-p-c)\s*[:\-–]\s)", b.text, flags=re.I) if x.strip()]
            if len(segs) < 2:
                segs = [b.text]
            for seg in segs:
                m = re.match(r"^\s*([A-Za-z][A-Za-z &/().\-]{2,40}?)\s*[:\-–]\s+(.+)$", seg)
                if m:
                    out.append((m.group(1), m.group(2), b.location()))
    return out


def extract_details(blocks: List[Block]) -> Dict[str, Dict[str, Any]]:
    d: Dict[str, Dict[str, Any]] = {}
    found: Dict[str, Tuple[str, str]] = {}
    for key, value, loc in _kv_rows(blocks):
        k = key.lower()
        for name, pat in _KEY_PATTERNS:
            if re.search(pat, k, re.I) and name not in found:
                found[name] = (value, f"{loc}: '{key}'")
                break

    # Course code and name
    code = name = ""
    src = loc = ""
    if "course_code_name" in found:
        src, loc = found["course_code_name"]
        code, name = _parse_code_name(src)
    if "course_code" in found and not code:
        src_c, loc_c = found["course_code"]
        m = re.search(_CODE, src_c)
        code = re.sub(r"\s+", "", m.group(0)) if m else src_c.strip()
        src, loc = src_c, loc_c
    if "course_name" in found and (not name or name == src):
        name = found["course_name"][0].strip()
    d["course_code"] = _field(code, src, loc, 0.97 if code else 0)
    d["course_name"] = _field(name, src if name else "", loc, 0.95 if name else 0)

    if not code or not name:  # paragraph fallback: "Course: CS301 - Data Structures"
        for b in blocks[:60]:
            if b.type in ("paragraph", "heading"):
                m = re.search(rf"\b({_CODE})\s*[-–:,]\s*([A-Z][A-Za-z ,&\-]{{3,80}})", b.text)
                if m:
                    if not code:
                        d["course_code"] = _field(re.sub(r"\s+", "", m.group(1)), b.text, b.location(), 0.75)
                    if not name:
                        d["course_name"] = _field(m.group(2).strip(), b.text, b.location(), 0.7)
                    break

    # Helpers for clean field formatting and typo normalization
    def _clean_field(s: str) -> str:
        return re.sub(r"\s+", " ", s).strip(" ,.-–—")

    def _clean_program(p: str) -> str:
        if not p:
            return ""
        # Remove trailing duplicate degree/branch codes, e.g. "-Bt.Tech. - CAI", "-B.Tech. - CAI", "- CAI"
        p = re.sub(r"\s*[-–—]\s*(?:Bt\.?\s*Tech\.?|B\.?\s*Tech\.?|M\.?\s*Tech\.?|BCA|MCA|MBA|B\.?Sc\.?|M\.?Sc\.?)\s*[-–—]?\s*[A-Za-z0-9]*\s*$", "", p, flags=re.I)
        p = re.sub(r"\s*[-–—]\s*[A-Z0-9]{2,6}\s*$", "", p)
        # Fix common syllabus document typos
        p = re.sub(r"\bEgineering\b", "Engineering", p, flags=re.I)
        p = re.sub(r"\bArtifical\b", "Artificial", p, flags=re.I)
        p = re.sub(r"\bIntellegence\b", "Intelligence", p, flags=re.I)
        p = re.sub(r"\bCompter\b", "Computer", p, flags=re.I)
        p = re.sub(r"\bSciene\b", "Science", p, flags=re.I)
        # Add preposition if missing: e.g. "B.Tech Computer Science" -> "B.Tech in Computer Science"
        p = re.sub(r"^(B\.?Tech|M\.?Tech|B\.?E\.?|M\.?E\.?|B\.?Sc|M\.?Sc)\s+(?!in\b)", r"\1 in ", p, flags=re.I)
        return _clean_field(p)

    def _to_clean_title_case(s: str) -> str:
        if not s:
            return ""
        words = s.split()
        lower_words = {'of', 'and', 'in', 'for', 'the', '&'}
        acronyms = {'ai', 'ml', 'cse', 'it', 'ece', 'eee', 'cai', 'ds', 'cs'}
        title_words = []
        for i, w in enumerate(words):
            lw = w.lower().strip("(),.-")
            if lw in acronyms:
                title_words.append(lw.upper())
            elif i > 0 and lw in lower_words:
                title_words.append(lw)
            else:
                title_words.append(w.capitalize())
        return " ".join(title_words)

    # Header paragraphs: institute / school / department / university / academic year
    header_paras = [b for b in blocks[:25] if b.type in ("paragraph", "heading")]
    kv_texts = [(v, l) for _, v, l in _kv_rows(blocks)]
    candidates = [(b.text, b.location()) for b in header_paras] + kv_texts

    def first_match(pat, flags=re.I):
        for text, l in candidates:
            for part in re.split(r"\s*/\s*|\n", text):
                m = re.search(pat, part, flags)
                if m:
                    return m, part, l
        return None, "", ""

    # 1. School & Department detection
    raw_school = found.get("school", ("", ""))[0]
    raw_dept = found.get("department", ("", ""))[0]

    # Handle combined school/department row (e.g. "School/Department of Students")
    if "school_dept" in found:
        comb_val = found["school_dept"][0].strip()
        parts = re.split(r"\s*/\s*", comb_val)
        if len(parts) >= 2:
            if not raw_school:
                raw_school = parts[0].strip()
            if not raw_dept:
                raw_dept = parts[1].strip()
        elif not raw_school:
            raw_school = comb_val

    if not raw_school:
        m, s, l = first_match(r"((?:[A-Za-z][\w&]*\s+)*School\s+of\s+[\w &,]+)")
        if m:
            raw_school = m.group(1).strip()

    if not raw_dept:
        m, s, l = first_match(r"(Department\s+of\s+[\w &,()\-]+)")
        if m:
            raw_dept = m.group(1).strip()

    clean_school = _to_clean_title_case(raw_school) if (raw_school.isupper() or not raw_school.istitle()) else raw_school
    clean_dept = _to_clean_title_case(raw_dept) if (raw_dept.isupper() or not raw_dept.istitle()) else raw_dept

    # 2. University detection
    uni_name = ""
    m_uni, s_uni, l_uni = first_match(r"([A-Za-z][\w.&,' ]*?\bUniversity\b[\w ,]*)")
    if m_uni and "linways" not in m_uni.group(1).lower() and "academic regulations" not in m_uni.group(1).lower():
        uni_name = m_uni.group(1).strip(" ,")

    if not uni_name:
        combined_text = " ".join([b.text for b in blocks[:30]])
        if re.search(r"\bpresidency\b", combined_text, re.I):
            uni_name = "Presidency University"
        else:
            for b in blocks[:40]:
                m2 = re.search(r"([A-Za-z\s&,.\-]{3,60}?\bUniversity\b)", b.text, re.I)
                if m2 and "linways" not in m2.group(1).lower() and "academic regulations" not in m2.group(1).lower():
                    uni_name = m2.group(1).strip()
                    break

    # 3. Program detection
    raw_prog = found.get("program", ("", ""))[0]
    if not raw_prog:
        # Case-sensitive: degree abbreviations are written in capitals; a case-insensitive "B.?E" matched
        # the words "be able to" in CO introductions.
        m_p, s_p, l_p = first_match(r"\b((?:B\.?\s?Tech|M\.?\s?Tech|B\.E\.?|M\.E\.?|BE|ME|BCA|MCA|B\.?Sc|M\.?Sc|MBA|Ph\.?D)\b\.?\s+(?:in\s+|-\s*)?[A-Z][\w\s\(\)&,\.\-\[\]/]+)", flags=0)
        if m_p:
            raw_prog = m_p.group(1).strip()

    clean_prog = _clean_program(raw_prog)

    d["university"] = _field(uni_name, s_uni if uni_name else "", l_uni if uni_name else "", 0.95 if uni_name else 0.0)
    d["school"] = _field(clean_school, raw_school, "", 0.95 if clean_school else 0.0)
    d["institute"] = d["school"]
    d["department"] = _field(clean_dept, raw_dept, "", 0.95 if clean_dept else 0.0)
    d["program"] = _field(clean_prog, raw_prog, "", 0.95 if clean_prog else 0.0)
    if "semester" in found:
        d["semester"] = _field(found["semester"][0].strip(), *found["semester"], 0.92)
    else:
        m, s, l = first_match(r"\b(?:semester|sem)\s*[:\-]?\s*([IVX]{1,4}|\d{1,2})\b")
        d["semester"] = _field(m.group(1) if m else "", s, l, 0.75)

    ay_src, ay_loc, ay_val = "", "", ""
    if "academic_year" in found:
        ay_src, ay_loc = found["academic_year"]
    else:
        for text, l in candidates:
            if re.search(r"academic\s+year", text, re.I):
                ay_src, ay_loc = text, l
                break
    if ay_src:
        m = re.search(r"(\d{4}\s*[-–/]\s*\d{2,4})(?:\s*\(?\s*(ODD|EVEN)\b)?", ay_src, re.I)
        if m:
            ay_val = re.sub(r"\s+", "", m.group(1)).replace("–", "-") + (f" {m.group(2).upper()}" if m.group(2) else "")
    d["academic_year"] = _field(ay_val, ay_src, ay_loc, 0.92)

    cred = _parse_credits(found["credits"][0]) if "credits" in found else None
    if cred:
        d["credits"] = _field(f"{cred['L']}-{cred['T']}-{cred['P']}-{cred['C']}", *found["credits"], 0.97)
        d["credits"]["ltpc"] = cred
    else:
        d["credits"] = _field("", "", "", 0)
    if "contact_hours" in found:
        hrs = _parse_contact_hours(found["contact_hours"][0])
        d["contact_hours"] = _field(hrs, *found["contact_hours"], 0.95 if re.fullmatch(r"\s*\d+\s*", found["contact_hours"][0]) else 0.82)
    else:
        d["contact_hours"] = _field("")
    if "in_charge" in found and found["in_charge"][0].strip():
        d["course_in_charge"] = _field(found["in_charge"][0].strip(), *found["in_charge"], 0.95)
    else:
        d["course_in_charge"] = _field("")

    # Prerequisites, description, objectives from their own sections
    def section_text(sec: str) -> Tuple[str, str]:
        parts, loc0 = [], ""
        for b in blocks:
            if b.section != sec:
                continue
            if b.type == "table":
                for r in b.rows:
                    for c in r:
                        t = c.text.strip()
                        if t and not re.search(r"^(course\s+)?(pre\s*-?\s*requisites?|description|objectives?)\s*:?$", t, re.I):
                            parts.append(t)
                loc0 = loc0 or b.location()
            elif b.type != "heading":
                parts.append(b.text)
                loc0 = loc0 or b.location()
        return "\n".join(parts).strip(), loc0

    pre, pre_loc = section_text("prerequisites")
    if not pre and "prerequisites" in found:
        pre, pre_loc = found["prerequisites"]
    d["prerequisites"] = _field(pre, pre, pre_loc, 0.9)
    if pre and re.fullmatch(r"\s*nill?\s*\.?\s*", pre, re.I) and pre.strip().upper() == "NILL":
        d["prerequisites"]["status"] = "needs_review"
        d["prerequisites"]["note"] = "Written as 'NILL'; possibly a typo for 'NIL' (no prerequisite)."
        d["prerequisites"]["confidence"] = 0.7
    desc, desc_loc = section_text("description")
    d["description"] = _field(desc, desc[:200], desc_loc, 0.9)
    obj, obj_loc = section_text("objectives")
    d["objectives"] = _field(obj, obj[:200], obj_loc, 0.9)
    return d


# ---------------------------------------------------------------------------
# Course Outcomes
# ---------------------------------------------------------------------------
_CO_ID = re.compile(r"^\s*(CO)\s*-?\s*(\d{1,2})\s*[.:)\-]?\s*$", re.I)
# "CO1: ...", "CO1 - ...", and also "CO1 Describe ..." (no separator, statement starts with a capital verb)
_CO_INLINE = re.compile(r"^\s*(CO)\s*-?\s*(\d{1,2})\s*(?:[.:)\-–]|\s+(?=[A-Z][a-z]))\s*(.{10,})$")


def extract_outcomes(blocks: List[Block]) -> Tuple[List[Dict[str, Any]], int]:
    """Returns (outcomes, source_row_count). Only the outcomes section is read."""
    cos: List[Dict[str, Any]] = []
    seen = set()
    source_rows = 0
    for b in blocks:
        if b.section != "outcomes":
            continue
        if b.type == "table":
            for r in b.rows:
                cells = [c for c in r if not c.merged_continue]
                if not cells:
                    continue
                id_idx = None
                for i, c in enumerate(cells[:2]):
                    if _CO_ID.match(c.text):
                        id_idx = i
                        break
                if id_idx is None:
                    m = _CO_INLINE.match(cells[0].text) if cells else None
                    if m:
                        source_rows += 1
                        code = f"CO{int(m.group(2))}"
                        if code not in seen:
                            seen.add(code)
                            cos.append({"code": code, "description": m.group(3).strip(), "bloom_hint": "", "source_location": b.location()})
                    continue
                source_rows += 1
                m = _CO_ID.match(cells[id_idx].text)
                code = f"CO{int(m.group(2))}"
                rest = [c.text.strip() for c in cells[id_idx + 1:] if c.text.strip()]
                desc = ""
                bloom = ""
                for t in rest:
                    if re.fullmatch(rf"\s*(L\d\s*[-:]?\s*)?{BLOOM_WORDS}(\s*\(L\d\))?\s*\.?", t, re.I) or re.fullmatch(r"\s*(L|K|BL)\s*-?\s*\d\s*", t, re.I):
                        bloom = t.strip()
                    elif not desc:
                        desc = " ".join(t.split())
                if code not in seen and desc:
                    seen.add(code)
                    cos.append({"code": code, "description": desc, "bloom_hint": bloom, "source_location": b.location()})
        elif b.type in ("paragraph", "list_item"):
            m = _CO_INLINE.match(b.text)
            if m:
                source_rows += 1
                code = f"CO{int(m.group(2))}"
                if code not in seen:
                    seen.add(code)
                    desc = m.group(3).strip()
                    bloom = ""
                    bm = re.search(rf"[\(\[]\s*({BLOOM_WORDS}|L\d)\s*[\)\]]\s*$", desc, re.I)
                    if bm:
                        bloom = bm.group(1)
                        desc = desc[:bm.start()].strip()
                    cos.append({"code": code, "description": desc, "bloom_hint": bloom, "source_location": b.location()})
    for co in cos:
        co["description"] = re.sub(r"\.{2,}$", ".", co["description"])
    return cos, source_rows


# ---------------------------------------------------------------------------
# Modules
# ---------------------------------------------------------------------------
_MOD_HEAD = re.compile(
    r"^\s*(module|unit|chapter|part|block)\s*[-–:#.]?\s*([0-9]{1,2}|[IVXivx]{1,4})\b\s*[:.\-–—)]*\s*(.*)$", re.I
)


def _strip_hours(title: str) -> Tuple[str, str]:
    m = re.search(r"\s*[\(\[]?\s*(\d{1,3})\s*(hours?|hrs?|sessions?|periods?|lectures?|l)\s*[\)\]]?\s*\.?$", title, re.I)
    if m:
        return title[:m.start()].strip(" :-–"), m.group(1)
    return title, ""


def _title_and_lines(paragraphs: List[str]) -> Tuple[str, List[str]]:
    paras = [p.strip() for p in paragraphs if p.strip()]
    if not paras:
        return "", []
    first = paras[0]
    mh = _MOD_HEAD.match(first)
    if mh:
        first = mh.group(3).strip() or (paras.pop(1) if len(paras) > 1 else "")
    if first.endswith(":"):
        return first[:-1].strip(), paras[1:]
    if ":" in first and len(paras) == 1:
        head, _, rest = first.partition(":")
        if len(head.split()) <= 10:
            return head.strip(), [rest.strip()]
    if ":" in first and len(first.split(":")[0].split()) <= 8 and len(paras) > 1 and len(first) > 80:
        head, _, rest = first.partition(":")
        return head.strip(), [rest.strip()] + paras[1:]
    return first, paras[1:]


def _pair_topics_subtopics(topic_paras: List[str], sub_paras: List[str]) -> List[str]:
    """Separate Topics and Sub-topics columns -> 'Topic: sub, sub' lines.
    Items are split on line breaks and ';'. When both columns list the same number of
    items they are paired in order; otherwise each sub-topic group goes to the topic it
    shares most words with (or the last topic), so nothing is dropped."""
    def items(paras):
        out = []
        for p in paras:
            out += [x.strip(" .") for x in re.split(r";|\n|•", p) if x.strip(" .")]
        return out
    tops, subs = items(topic_paras), items(sub_paras)
    if not tops:
        return subs
    if not subs:
        return tops
    groups: Dict[int, List[str]] = {}
    if len(tops) == len(subs):
        for i, sg in enumerate(subs):
            groups.setdefault(i, []).append(sg)
    else:
        words = lambda s: {w[:5] for w in re.findall(r"[a-z]{3,}", s.lower())}
        for sg in subs:
            best = max(range(len(tops)), key=lambda i: (len(words(tops[i]) & words(sg)), i))
            groups.setdefault(best, []).append(sg)
    lines = []
    for i, t in enumerate(tops):
        if i in groups:
            lines.append(f"{t}: {', '.join(groups[i])}")
        else:
            lines.append(t)
    return lines


def _content_table_modules(b: Block) -> List[Dict[str, Any]]:
    rows = b.rows
    if not rows:
        return []
    # find header row
    hdr_idx = 0
    for i, r in enumerate(rows[:3]):
        joined = " ".join(c.text.lower() for c in r)
        if re.search(r"module|unit|chapter|topic|content|syllabus", joined) and len(r) >= 2:
            hdr_idx = i
            break
    header = [c.text.lower() for c in rows[hdr_idx]]
    num_col = name_col = content_col = hours_col = sub_col = None
    for i, h in enumerate(header):
        if re.search(r"sub[\s\-]*topics?|sub[\s\-]*units?", h) and sub_col is None:
            sub_col = i
        elif re.search(r"session|hour|period|lecture|credit|weight", h) and hours_col is None:
            hours_col = i
        elif re.search(r"(module|unit|chapter)\s*/?\s*(no|number|#)|^s\.?\s*no|^sl|^no\.?$|^(module|unit)$", h) and num_col is None:
            num_col = i
        elif re.search(r"name|title", h) and name_col is None:
            name_col = i
        elif re.search(r"content|topics?|syllabus|description|details", h) and content_col is None:
            content_col = i
    body_rows = rows[hdr_idx + 1:]
    if name_col is None and num_col is not None:
        # A "Module" column that holds "Module 1: Process Management" carries the title as well as the number
        titled = sum(1 for r in body_rows if num_col < len(r) and (lambda m: bool(m and m.group(3).strip()))(
            _MOD_HEAD.match(r[num_col].text.strip())))
        if titled and titled >= max(1, len([r for r in body_rows if any(c.text.strip() for c in r)]) // 2):
            name_col = num_col
    if name_col is None and content_col is not None:
        name_col = content_col
        content_col = None
    if name_col is None:
        # pick the widest text column
        widths = {}
        for r in rows[hdr_idx + 1:]:
            for i, c in enumerate(r):
                widths[i] = widths.get(i, 0) + len(c.text)
        name_col = max(widths, key=widths.get) if widths else 0

    mods = []
    for r in rows[hdr_idx + 1:]:
        if name_col >= len(r):
            continue
        name_cell = r[name_col]
        if not name_cell.text.strip():
            continue
        if len([c for c in r if c.text.strip()]) == 1 and r[0].span > 1 and _MOD_HEAD.match(name_cell.text) is None:
            continue  # spanning separator row
        title, lines = _title_and_lines(name_cell.paragraphs)
        if content_col is not None and content_col < len(r):
            if sub_col is not None and sub_col < len(r) and r[sub_col].text.strip():
                lines = lines + _pair_topics_subtopics(r[content_col].paragraphs, r[sub_col].paragraphs)
            else:
                lines = lines + r[content_col].paragraphs
        elif sub_col is not None and sub_col < len(r):
            lines = lines + r[sub_col].paragraphs
        number = None
        if num_col is not None and num_col < len(r):
            mn = re.search(r"([0-9]{1,2}|\b[IVXivx]{1,4}\b)", r[num_col].text)
            if mn:
                number = _num(mn.group(1))
        mh = _MOD_HEAD.match(name_cell.paragraphs[0]) if name_cell.paragraphs else None
        if mh and number is None:
            number = _num(mh.group(2))
        title, hrs = _strip_hours(title)
        hours = ""
        if hours_col is not None and hours_col < len(r):
            hours = r[hours_col].text.strip()
        mods.append({"number": number, "title": title, "lines": lines, "hours": hours or hrs,
                     "source": f"{b.location()}, row {rows.index(r)}", "source_text": name_cell.text})
    return mods


def _paragraph_modules(blocks: List[Block]) -> List[Dict[str, Any]]:
    mods: List[Dict[str, Any]] = []
    cur = None
    for b in blocks:
        if b.type == "table":
            # tables inside a paragraph-style content section: add rows as lines
            if cur is not None:
                for r in b.rows:
                    t = " ".join(c.text for c in r if c.text.strip())
                    if t:
                        cur["lines"].append(t)
            continue
        text = b.text.strip()
        mh = _MOD_HEAD.match(text)
        if mh:
            rest = mh.group(3).strip()
            title, inline = rest, []
            if ":" in rest:
                head, _, tail = rest.partition(":")
                if tail.strip():
                    title, inline = head.strip(), [tail.strip()]
            elif re.search(r"\s[-–—]\s", rest):
                head, tail = re.split(r"\s[-–—]\s", rest, maxsplit=1)
                if len(tail.split()) > 3:
                    title, inline = head.strip(), [tail.strip()]
            title, hrs = _strip_hours(title.strip(" :.-–"))
            cur = {"number": _num(mh.group(2)), "title": title, "lines": inline, "hours": hrs,
                   "source": b.location(), "source_text": text}
            mods.append(cur)
        elif cur is not None:
            if not cur["title"] and not cur["lines"]:
                cur["title"] = _strip_hours(text.rstrip(":"))[0]
            else:
                cur["lines"].append(text)
    return mods


def _lesson_plan_titles(blocks: List[Block]) -> Dict[int, Dict[str, Any]]:
    """Cross-check only: module titles, topics and CO tags seen in the lesson plan."""
    out: Dict[int, Dict[str, Any]] = {}
    for b in blocks:
        if b.section != "lesson_plan" or b.type != "table":
            continue
        cur = None
        for r in b.rows:
            texts = [c.text.strip() for c in r]
            for t in texts:
                mh = _MOD_HEAD.match(t)
                if mh and mh.group(1).lower() in ("module", "unit"):
                    n = _num(mh.group(2))
                    if n:
                        cur = n
                        entry = out.setdefault(n, {"title": "", "topics": [], "cos": set()})
                        if mh.group(3).strip() and not entry["title"]:
                            entry["title"] = mh.group(3).strip(" :")
                    break
            if cur is None:
                continue
            if any(is_assessment_like(t) for t in texts if t):
                continue
            entry = out[cur]
            for t in texts:
                for co in re.findall(r"\bCO\s*-?\s*(\d{1,2})\b", t, re.I):
                    entry["cos"].add(f"CO{int(co)}")
            body = [t for t in texts if t and not _MOD_HEAD.match(t) and not re.fullmatch(r"(s\s*)?\d{1,3}|CO.*|[TR]\d.*|-", t, re.I)]
            entry["topics"].extend(body)
    for v in out.values():
        v["cos"] = sorted(v["cos"], key=lambda x: int(x[2:]))
    return out


def extract_modules(blocks: List[Block]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    content_blocks = [b for b in blocks if b.section == "content"]
    raw: List[Dict[str, Any]] = []
    for b in content_blocks:
        if b.type == "table":
            raw.extend(_content_table_modules(b))
    method = "content_table"
    if not raw:
        raw = _paragraph_modules(content_blocks)
        method = "content_headings"
    if not raw:
        # Some plans have no content heading: look for Module/Unit headings outside
        # lesson plan, references, assessment and mapping sections.
        allowed = [b for b in blocks if b.section in ("other", "institute", "course_info", "description", "objectives")]
        raw = _paragraph_modules(allowed)
        method = "module_headings"

    # When the content table has no separate title (the "Module Name" cell holds the syllabus text),
    # take the module title from the lesson plan and keep the whole cell as topic content.
    lp_titles = _lesson_plan_titles(blocks)
    for m in raw:
        src = m.get("source_text") or ""
        first_para = next((x for x in src.split("\n") if x.strip()), "")
        # the cell's first paragraph is itself long syllabus text, i.e. there is no title line
        content_like = len(first_para) > 90 and (first_para.count(",") >= 3 or ":" in first_para)
        lp = lp_titles.get(m.get("number")) if m.get("number") else None
        if method == "content_table" and content_like and lp and lp.get("title"):
            paras = [x for x in src.split("\n") if x.strip()]
            m["lines"] = paras + [l for l in m["lines"] if not any(l in sp for sp in paras)]
            m["title"] = re.sub(r"\s+", " ", lp["title"]).strip(" :")
        hv = str(m.get("hours") or "")
        if hv and not re.fullmatch(r"\s*\d{1,3}\s*", hv) and not re.search(r"total", hv, re.I):
            nums = re.findall(r"\b\d{1,3}\b", hv)       # "s 9" / "e 9": stray letters from the cell next to it
            if len(nums) == 1:
                m["hours"] = nums[0]
        mt = re.search(r"total\s*:?\s*(\d{1,3})", str(m.get("hours") or ""), re.I)
        if mt:
            m["hours"] = mt.group(1)

    modules = []
    notes: List[str] = []
    seen_titles = set()
    for i, m in enumerate(raw, 1):
        title = re.sub(r"\s+", " ", m["title"]).strip(" :;,.")
        if not title or is_assessment_like(title) or (is_date_like(title) and len(title) < 30) or is_reference_like(title):
            continue
        if title.lower() in seen_titles:
            continue
        seen_titles.add(title.lower())
        topic_tree, tnotes = split_topics(m["lines"])
        notes.extend(f"Module '{title}': {n}" for n in tnotes)
        modules.append({
            "number": m["number"],
            "title": title,
            "topics": topic_tree,
            "hours": m.get("hours", ""),
            "source": m["source"],
            "source_text": m.get("source_text", ""),
            "method": method,
        })
    # renumber when numbers are missing or inconsistent
    nums = [m["number"] for m in modules]
    if any(n is None for n in nums) or len(set(nums)) != len(nums):
        for i, m in enumerate(modules, 1):
            m["number"] = i

    lab = []
    lab_tables = [b for b in blocks if b.section == "lab" and b.type == "table"]
    if lab_tables:
        b = lab_tables[0]  # first lab table is the source; later ones are schedules or rubrics
        header = [c.text.lower() for c in b.rows[0]] if b.rows else []
        col = None
        for i, h in enumerate(header):
            if re.search(r"experiment|title|list|name|description|activity", h) and not re.search(r"no|number", h):
                col = i
                break
        for r in b.rows[1:]:
            cells = [c.text.strip() for c in r]
            if col is not None and col < len(cells):
                t = cells[col]
            else:
                texts = [x for x in cells if x and not re.fullmatch(r"[A-Za-z]?\d{1,3}(/\d{1,3})?|-", x)]
                t = max(texts, key=len) if texts else ""
            if t and not re.fullmatch(r"total.*", t, re.I):
                lab.append({"experiment": t, "source": b.location()})
    else:
        for b in blocks:
            if b.section == "lab" and b.type in ("paragraph", "list_item") and len(b.text) > 15:
                lab.append({"experiment": b.text, "source": b.location()})
    return modules, lab, {"method": method, "notes": notes, "lesson_plan": _lesson_plan_titles(blocks)}


# ---------------------------------------------------------------------------
# References
# ---------------------------------------------------------------------------
def extract_references(blocks: List[Block]) -> Dict[str, List[str]]:
    textbooks, refs, online = [], [], []
    bucket = refs
    for b in blocks:
        if b.section != "references":
            continue
        items = []
        if b.type == "table":
            for r in b.rows:
                for c in r:
                    items.extend(c.paragraphs)
        else:
            items = [b.text]
        for it in items:
            t = it.strip()
            low = t.lower().rstrip(":")
            if re.fullmatch(r"(text\s*books?|textbooks?)", low):
                bucket = textbooks
                continue
            if re.fullmatch(r"(reference\s*(books?|materials?)|references?)", low):
                bucket = refs
                continue
            if re.match(r"online\s+resources?|web\s+resources?", low):
                bucket = online
                rest = t.split(":", 1)[1].strip() if ":" in t else ""
                if rest:
                    online.append(rest)
                continue
            if len(t) < 6:
                continue
            target = bucket
            if re.match(r"^\s*T\d+\s*[:.]", t):
                target = textbooks
            elif re.match(r"^\s*R\d+\s*[:.]", t):
                target = refs
            target.append(t)
    return {"textbooks": textbooks, "references": refs, "online_resources": online}


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
_GENERIC_TITLE_WORDS = {
    "introduction", "intro", "basics", "basic", "fundamentals", "foundations", "foundation", "advanced", "overview",
    "image", "images", "analysis", "applications", "application", "techniques", "technique", "methods", "method",
    "models", "model", "processing", "and", "for", "of", "the", "to", "in", "with", "based", "using", "concepts",
    "principles", "systems", "system", "deep", "learning", "topics", "special", "part", "&",
}


def _kw(s: str) -> List[str]:
    return [w for w in re.findall(r"[a-z][a-z0-9\-]+", s.lower()) if w not in _GENERIC_TITLE_WORDS and len(w) > 2]


def _title_matches_topics(title: str, topics: List[Dict[str, Any]]) -> bool:
    kws = _kw(title)
    if not kws:
        return True
    body = " ".join([t["topic"] + " " + " ".join(t["subtopics"]) for t in topics]).lower()
    for k in kws:
        stem = k[:5] if len(k) > 5 else k
        if stem in body:
            return True
    return False


def validate(details, cos, co_source_rows, modules, lab, meta, blocks) -> List[Dict[str, Any]]:
    issues: List[Dict[str, Any]] = []

    def add(code, severity, message, target=""):
        issues.append({"code": code, "severity": severity, "message": message, "target": target})

    for f in ("course_code", "course_name", "semester", "credits"):
        if details.get(f, {}).get("status") == "not_found":
            add("missing_field", "warning", f"{f.replace('_', ' ').title()} was not found in the document.", f)
    if details.get("prerequisites", {}).get("note"):
        add("possible_typo", "info", details["prerequisites"]["note"], "prerequisites")

    if not cos:
        add("no_outcomes", "error", "No Course Outcomes table or list was found. Add COs manually; none were invented.", "course_outcomes")
    elif co_source_rows != len(cos):
        add("co_count_mismatch", "warning", f"{co_source_rows} CO rows in the source but {len(cos)} unique COs extracted.", "course_outcomes")
    codes = [int(c["code"][2:]) for c in cos]
    if codes and codes != list(range(1, len(codes) + 1)):
        add("co_sequence", "warning", f"CO numbering is not continuous: {', '.join(c['code'] for c in cos)}.", "course_outcomes")

    if not modules:
        add("no_modules", "error", "No course-content section with modules was found. Add modules manually.", "modules")
    names = [m["title"].lower() for m in modules]
    for m in modules:
        tgt = f"module_{m['number']}"
        if not m["topics"]:
            add("empty_module", "warning", f"Module {m['number']} '{m['title']}' has no topics.", tgt)
        if is_assessment_like(m["title"]) or is_date_like(m["title"]):
            add("suspicious_module", "error", f"Module {m['number']} title looks like an assessment or date.", tgt)
        for t in m["topics"]:
            if is_reference_like(t["topic"]):
                add("reference_like_topic", "warning", f"Topic '{t['topic']}' looks like a reference entry.", tgt)
        if not _title_matches_topics(m["title"], m["topics"]):
            add("title_content_mismatch", "warning",
                f"Module {m['number']} title '{m['title']}' does not match its listed topics "
                f"({', '.join(t['topic'] for t in m['topics'][:3])}...). The content table is kept as the authority; please review.",
                tgt)
    if len(set(names)) != len(names):
        add("duplicate_modules", "error", "Duplicate module names found.", "modules")

    lp = meta.get("lesson_plan") or {}
    if lp and modules:
        if len(lp) != len(modules):
            add("lesson_plan_module_count", "info",
                f"Lesson plan lists {len(lp)} modules; course content lists {len(modules)}. Course content is used.", "modules")
        for m in modules:
            e = lp.get(m["number"])
            if e and e["title"] and _norm_title(e["title"]) != _norm_title(m["title"]):
                add("lesson_plan_title_mismatch", "warning",
                    f"Module {m['number']}: content table says '{m['title']}', lesson plan says '{e['title']}'.", f"module_{m['number']}")
    if lab:
        add("lab_content_present", "info",
            f"{len(lab)} practical or laboratory items were found and kept separate from theory modules. "
            "Question generation uses theory modules unless lab content is selected.", "lab")
    for n in meta.get("notes", []):
        add("layout_note", "info", n, "modules")
    return issues


def _norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def extract_course_plan(path: str, filename: str = "", llm=None) -> Dict[str, Any]:
    blocks, used_ocr = read_document(path, filename)
    return extract_from_blocks(blocks, used_ocr=used_ocr, llm=llm)


def extract_from_blocks(blocks: List[Block], used_ocr: bool = False, llm=None) -> Dict[str, Any]:
    section_map = classify_blocks(blocks, llm=llm)
    details = extract_details(blocks)
    cos, co_rows = extract_outcomes(blocks)
    modules, lab, meta = extract_modules(blocks)
    refs = extract_references(blocks)
    issues = validate(details, cos, co_rows, modules, lab, meta, blocks)

    # Module -> CO mapping from the lesson plan when present (never invented)
    lp = meta.get("lesson_plan") or {}
    for m in modules:
        e = lp.get(m["number"])
        m["co_mapping"] = [c for c in (e["cos"] if e else []) if any(c == co["code"] for co in cos)]

    errors = sum(1 for i in issues if i["severity"] == "error")
    warnings = sum(1 for i in issues if i["severity"] == "warning")
    status = "failed" if errors else ("needs_review" if warnings else "passed")
    return {
        "details": details,
        "course_outcomes": cos,
        "modules": modules,
        "lab_content": lab,
        "references": refs,
        "section_map": section_map,
        "validation": {"status": status, "issues": issues, "errors": errors, "warnings": warnings},
        "used_ocr": used_ocr,
        "blocks": [b.to_dict() for b in blocks],
        "extraction_method": meta.get("method"),
    }
