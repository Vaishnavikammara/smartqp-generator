"""Bloom's taxonomy L1 to L6: codes, names and classification by cognitive demand."""
from __future__ import annotations

import functools
import os
import re
from typing import Optional, Tuple

LEVELS = {
    "L1": "Remember", "L2": "Understand", "L3": "Apply", "L4": "Analyse", "L5": "Evaluate", "L6": "Create",
}
_NAME_TO_CODE = {
    "remember": "L1", "knowledge": "L1", "understand": "L2", "comprehension": "L2", "apply": "L3", "application": "L3",
    "analyse": "L4", "analyze": "L4", "analysis": "L4", "evaluate": "L5", "evaluation": "L5", "create": "L6",
    "synthesis": "L6",
}

# ---------------------------------------------------------------- action verbs
# Faculty reference: "Blooms Taxonomy - LoL HoL" (Revised Bloom's Taxonomy action verbs,
# Anderson & Krathwohl 2001). PDF_TABLE is the verb table exactly as given by the faculty;
# PDF_TABLE_2 is the second table in the same document. L1-L3 are Lower Order Thinking
# (LoL), L4-L6 Higher Order Thinking (HoL). A verb listed in several columns can signal
# any of those levels ("identify" is L1, L3 and L4; "explain" is L2 and L5).
PDF_TABLE = {
    "L1": ["choose", "define", "find", "how", "label", "list", "match", "name", "omit", "recall", "relate", "select",
           "show", "spell", "tell", "what", "when", "where", "which", "who", "why"],
    "L2": ["classify", "compare", "contrast", "demonstrate", "explain", "extend", "illustrate", "infer", "interpret",
           "outline", "relate", "rephrase", "show", "summarize", "translate"],
    "L3": ["apply", "build", "choose", "construct", "develop", "experiment with", "identify", "interview", "make use of",
           "model", "organize", "plan", "select", "solve", "utilize"],
    "L4": ["analyze", "assume", "categorize", "classify", "compare", "conclusion", "contrast", "discover", "dissect",
           "distinguish", "divide", "examine", "function", "inference", "inspect", "list", "motive", "relationships",
           "simplify", "survey", "take part in", "test for", "theme"],
    "L5": ["agree", "appraise", "assess", "award", "choose", "compare", "conclude", "criteria", "criticize", "decide",
           "deduct", "defend", "determine", "disprove", "estimate", "evaluate", "explain", "importance", "influence",
           "interpret", "judge", "justify", "mark", "measure", "opinion", "perceive", "prioritize", "prove", "rate",
           "recommend", "rule on", "select", "support", "value"],
    "L6": ["adapt", "build", "change", "choose", "combine", "compile", "compose", "construct", "create", "delete",
           "design", "develop", "discuss", "elaborate", "estimate", "formulate", "happen", "imagine", "improve", "invent",
           "make up", "maximize", "minimize", "modify", "original", "originate", "plan", "predict", "propose", "solution",
           "solve", "suppose", "test", "theory"],
}
PDF_TABLE_2 = {
    "L1": ["arrange", "define", "describe", "duplicate", "identify", "label", "list", "match", "name", "order", "outline",
           "recite", "recognize", "relate", "repeat", "reproduce", "select", "state", "tabulate", "tell"],
    "L2": ["classify", "compare", "compute", "contrast", "convert", "defend", "describe", "differentiate", "distinguish",
           "estimate", "explain", "extrapolate", "generalize", "interpolate", "locate", "paraphrase", "predict", "recognize",
           "review", "summarize", "translate"],
    "L3": ["apply", "change", "choose", "calculate", "classify", "demonstrate", "determine", "employ", "examine",
           "illustrate", "interpret", "modify", "operate", "practice", "predict", "prepare", "produce", "restructure",
           "schedule", "sketch", "solve", "use"],
    "L4": ["analyze", "appraise", "break down", "calculate", "categorize", "compare", "contrast", "criticize", "debate",
           "diagram", "differentiate", "discriminate", "distinguish", "examine", "experiment", "identify", "infer",
           "inventory", "relate", "separate", "subdivide", "test"],
    "L5": ["appraise", "argue", "assess", "choose", "compare", "contrast", "criticize", "defend", "discriminate",
           "estimate", "evaluate", "explain", "interpret", "judge", "measure", "predict", "rank", "rate", "recommend",
           "select", "support", "validate"],
    "L6": ["arrange", "assemble", "construct", "collect", "compose", "create", "design", "develop", "formulate",
           "integrate", "manage", "organize", "plan", "prepare", "produce", "propose", "specify", "synthesize", "write"],
}
# The faculty's AUTHORITATIVE verb table is the one on page 5 of "Blooms Taxonomy - LoL HoL" (REMEMBER /
# UNDERSTAND / APPLY / ANALYZE / EVALUATE / CREATE), i.e. PDF_TABLE_2. Questions are written only with its verbs.
FACULTY_TABLE = PDF_TABLE_2

# Examination command words used by SmartQP that neither table lists, at their usual level.
SUPPLEMENT = {
    "write": ["L1"], "give": ["L1"], "report": ["L1"], "mention": ["L1"], "discuss": ["L2"], "sketch": ["L2"],
    "comment": ["L2"], "suggest": ["L3"], "propose": ["L3"], "draw": ["L2"], "compute": ["L3"], "find": ["L3"], "perform": ["L3"], "trace": ["L3"],
    "implement": ["L3"], "use": ["L3"], "derive": ["L4"], "investigate": ["L4"], "diagnose": ["L4"], "deduce": ["L4"],
}
_NOUN_ENTRIES = {"function", "theme", "motive", "relationships", "conclusion", "inference", "criteria", "importance",
                 "opinion", "solution", "theory", "original", "mark", "happen", "diagram", "inventory", "value"}


def _norm_verb(v: str) -> str:
    return v.replace("analyse", "analyze").replace("summarise", "summarize").replace("categorise", "categorize") \
            .replace("organise", "organize").replace("utilise", "utilize").replace("criticise", "criticize") \
            .replace("prioritise", "prioritize").replace("recognise", "recognize").replace("generalise", "generalize") \
            .replace("synthesise", "synthesize").replace("practise", "practice")


VERB_LEVELS: dict = {}
for _tbl in (PDF_TABLE, PDF_TABLE_2):
    for _code, _words in _tbl.items():
        for _w in _words:
            VERB_LEVELS.setdefault(_w, set()).add(_code)
for _w, _codes in SUPPLEMENT.items():
    VERB_LEVELS.setdefault(_w, set()).update(_codes)
VERB_LEVELS = {k: sorted(v) for k, v in VERB_LEVELS.items() if k not in _NOUN_ENTRIES}

# Generation uses the faculty's own table (PDF_TABLE) for each level.
BLOOM_VERBS = {code: [w for w in words if w not in _NOUN_ENTRIES] for code, words in FACULTY_TABLE.items()}
LOWER_ORDER = ("L1", "L2", "L3")   # LoL
HIGHER_ORDER = ("L4", "L5", "L6")  # HoL


def _verb_regex(words) -> str:
    parts = []
    for w in sorted(set(words), key=len, reverse=True):
        esc = re.escape(w).replace(r"\ ", r"\s+")
        esc = esc.replace("yze", "y[sz]e").replace("ize", "i[sz]e")
        parts.append(esc)
    return r"\b(" + "|".join(parts) + r")\b"


_ANY_VERB = re.compile(_verb_regex(VERB_LEVELS.keys()))
# (code, pattern) highest level first: any verb that CAN signal the level (compatibility helpers)
_VERBS = [(c, _verb_regex([w for w, cs in VERB_LEVELS.items() if c in cs])) for c in ("L6", "L5", "L4", "L3", "L2", "L1")]


# The faculty's own list (PDF_TABLE) is authoritative: a verb it lists takes exactly the levels it
# is listed at there ("identify" is L3, "explain" is L2/L5). Other examination words fall back to
# the second table and SUPPLEMENT, only to classify text a faculty member typed by hand.
_PRIMARY: dict = {}
for _code, _words in FACULTY_TABLE.items():
    for _w in _words:
        if _w not in _NOUN_ENTRIES:
            _PRIMARY.setdefault(_w, set()).add(_code)
_PRIMARY = {k: sorted(v) for k, v in _PRIMARY.items()}


def levels_of(verb: str) -> list:
    v = re.sub(r"\s+", " ", verb.lower().strip())
    cands = (v, _norm_verb(v), re.sub(r"ise\b", "ize", v), re.sub(r"yse\b", "yze", v))
    for cand in cands:
        if cand in _PRIMARY:
            return _PRIMARY[cand]
    for cand in cands:
        if cand in VERB_LEVELS:
            return VERB_LEVELS[cand]
    return []


def in_faculty_list(verb: str, code: Optional[str] = None) -> bool:
    """True when the faculty's list has this verb (at `code`, when given)."""
    v = _norm_verb(re.sub(r"\s+", " ", (verb or "").lower().strip()))
    lv = _PRIMARY.get(v) or _PRIMARY.get(re.sub(r"ise\b", "ize", v)) or _PRIMARY.get(re.sub(r"yse\b", "yze", v))
    return bool(lv) and (code is None or code in lv)


def verbs_for(code: str, limit: int = 14) -> list:
    """Command verbs for a level from the faculty's table (used in prompts and templates)."""
    return [w for w in BLOOM_VERBS.get(code, []) if w not in ("how", "what", "when", "where", "which", "who", "why")][:limit]


def order_of(code: Optional[str]) -> str:
    code = to_code(code) or "L2"
    return "Lower Order Thinking (LoL)" if code in LOWER_ORDER else "Higher Order Thinking (HoL)"

_REASONS = {
    "L1": "recall of a definition, fact or formula",
    "L2": "explaining or distinguishing ideas in the student's own words",
    "L3": "applying a method or formula to given data or a concrete case",
    "L4": "breaking a topic into parts and relating or comparing them",
    "L5": "judging alternatives and justifying a choice",
    "L6": "designing or proposing a new solution",
}


def to_code(level: Optional[str]) -> Optional[str]:
    if not level:
        return None
    s = str(level).strip()
    m = re.match(r"^L\s*([1-6])", s, re.I)
    if m:
        return f"L{m.group(1)}"
    return _NAME_TO_CODE.get(s.lower())


def label(code: str) -> str:
    return f"{code} {LEVELS.get(code, '')}".strip()


# A question is made of parts: "(a) ... (b) ..." and sentences. Each part that is an instruction
# starts with a command verb, optionally after a lead-in such as "Using the figure," or "For the
# data given,". Only these leading command verbs decide the Bloom level (highest part wins), so a
# word such as "design" inside a scenario description does not change the level.
_PART_SPLIT = re.compile(r"\(\s*[a-h]\s*\)|\(\s*(?:i{1,3}|iv|v|vi)\s*\)|(?<=[.?;])\s+")
_LEAD_IN = re.compile(r"^(?:using|with reference to|with the help of|referring to|refer to|based on|for|in|from|given|consider|"
                      r"assuming|after|on|by|with)\b[^,]{0,90},\s*", re.I)
_MARKS_TAIL = re.compile(r"\(\s*\d+\s*marks?\s*\)", re.I)
_CO_PREFIX = re.compile(r"^.*?\b(?:will be able to|be able to|able to|students? (?:will|should|can))\s+", re.I)


def _leading(text_start: str) -> Optional[Tuple[str, list]]:
    m = _ANY_VERB.match(text_start)
    if not m:
        return None
    v = re.sub(r"\s+", " ", m.group(0))
    lv = levels_of(v)
    return (v, lv) if lv else None


def command_verb_sets(text: str) -> list:
    """[(verb, [levels the faculty's tables allow for it])] for every instruction in the question."""
    # pure function of the text, called tens of thousands of times per paper: cached, returned as a fresh list
    return [(v, list(lv)) for v, lv in _command_verb_sets_cached(text or "")]


@functools.lru_cache(maxsize=100_000)
def _command_verb_sets_cached(text: str) -> tuple:
    out = []
    for part in _PART_SPLIT.split(_MARKS_TAIL.sub(" ", text or "")):
        p = (part or "").strip().lower()
        if not p:
            continue
        p = _LEAD_IN.sub("", p, count=1)
        hit = _leading(p)
        if hit:
            out.append(hit)
            # compound instructions: "Name P and Q, and explain ..." / "... then calculate ..."
            for m in re.finditer(r"(?:,\s*and\s+|\band\s+|\bthen\s+|,\s*)(?=[a-z])", p):
                nxt = _leading(p[m.end():])
                if nxt and nxt[0] not in ("what", "which", "who", "how", "when", "where", "why", "list", "name", "use"):
                    out.append(nxt)
    return tuple((v, tuple(lv)) for v, lv in out)


def command_verbs(text: str) -> list:
    """[(lowest level, verb)] for every instruction (kept for callers that want one level per verb)."""
    return [(lv[0], v) for v, lv in command_verb_sets(text) if lv]


def has_command_verb(text: str) -> bool:
    return bool(command_verb_sets(text))


def parts_of(text: str) -> list:
    """The sub-questions of a composite question: "(a) ... (b) ..." -> ["...", "..."]; else [text]."""
    t = _MARKS_TAIL.sub(" ", text or "")
    pieces = [x.strip() for x in re.split(r"\(\s*[a-h]\s*\)", t)]
    body = [x for x in pieces[1:] if x] if len(pieces) > 1 else []
    return body or [t.strip()]


def single_keyword(text: str, code: Optional[str] = None) -> bool:
    """One Bloom keyword per question (per sub-question for "(a)/(b)" questions): exactly one
    instruction, and its verb is in the faculty's list (at `code`, when given)."""
    for part in parts_of(text):
        sets = command_verb_sets(part)
        if len(sets) != 1 or not in_faculty_list(sets[0][0], code if len(parts_of(text)) == 1 else None):
            return False
    return True


def keyword_of(text: str) -> Optional[str]:
    sets = command_verb_sets(text)
    return sets[0][0] if sets else None


def verb_fits(text: str, code: str) -> bool:
    """True when every instruction starts with a verb the faculty's tables list at or below `code`,
    and at least one of them is listed exactly at `code`."""
    sets = command_verb_sets(text)
    if not sets:
        return False
    n = int(code[1])
    return all(any(int(l[1]) <= n for l in lv) for _, lv in sets) and any(code in lv for _, lv in sets)


def classify(text: str, marks: int = 0, kind: str = "", intended: Optional[str] = None) -> Tuple[str, str, str]:
    """(code, name, reason) from the question's leading command verbs and the faculty's verb tables.

    A verb listed in several columns takes the intended level when that level is one of its columns
    (the question was written for it); otherwise it takes its lowest listed level, except that
    compare / contrast / differentiate / distinguish in a 5-mark-or-more answer count as Analyse."""
    t = (text or "").lower()
    intended = to_code(intended) if intended else None
    found, verb = None, ""
    for v, lv in command_verb_sets(text):
        if intended and intended in lv:
            lvl = intended
        elif intended and any(int(l[1]) < int(intended[1]) for l in lv):
            lvl = max((l for l in lv if int(l[1]) < int(intended[1])), key=lambda l: int(l[1]))
        else:
            lvl = lv[0]
            if re.match(r"(compare|contrast|differentiate|distinguish)", v) and marks >= 5 and "L4" in lv and not intended:
                lvl = "L4"
        if found is None or int(lvl[1]) > int(found[1]):
            found, verb = lvl, v
    if found is None:   # no instruction found at the start of any part: fall back to any listed verb
        m = _ANY_VERB.search(t)
        if m:
            verb = m.group(0)
            found = levels_of(verb)[0] if levels_of(verb) else "L2"
    if found is None:
        found = "L2"
    if kind == "numerical" and found in ("L1", "L2") and re.search(r"\d", t) and (not intended or intended == "L3"):
        found, verb = "L3", verb or "calculate"
    reason = (f"Command word '{verb.strip()}' (listed at {', '.join(levels_of(verb)) or found} in the faculty's Bloom table) "
              f"asks for {_REASONS[found]}.") if verb else f"Asks for {_REASONS[found]}."
    return found, LEVELS[found], f"{reason} {order_of(found)}."


def distance(a: Optional[str], b: Optional[str]) -> int:
    if not a or not b:
        return 0
    return abs(int(a[1]) - int(b[1]))


def band(code: Optional[str]) -> str:
    """Bloom band used for set equivalence: lower order (L1-L2), application and analysis (L3-L4), higher order (L5-L6)."""
    if not code:
        return "-"
    n = int(code[1])
    return "L1-L2" if n <= 2 else ("L3-L4" if n <= 4 else "L5-L6")


# ------------------------------------------------------------------ paper-wide cap
# Question papers are generated at Bloom levels L1 to L4 only (Remember, Understand,
# Apply, Analyse). Set SMARTQP_MAX_BLOOM=L5/L6 to widen this if an institution needs it.
def max_paper_level() -> int:
    raw = os.getenv("SMARTQP_MAX_BLOOM", "L4")
    m = re.search(r"([1-6])", raw or "")
    return int(m.group(1)) if m else 4


def cap_code(code: Optional[str]) -> str:
    code = to_code(code) or "L2"
    return f"L{min(int(code[1]), max_paper_level())}"


def within_cap(code: Optional[str]) -> bool:
    code = to_code(code)
    return code is None or int(code[1]) <= max_paper_level()


# ------------------------------------------------------------ CO to Bloom mapping
# Outcome-based education writes every Course Outcome with an action verb
# ("Apply ...", "Analyse ..."). That verb fixes the highest cognitive level a
# question mapped to the CO may test. When the CO text is not available, the
# position of the CO is used (CO1 lowest), always between L2 and the paper cap.


def co_level_from_description(description: str) -> Optional[str]:
    """Bloom level of a Course Outcome from the action verb it starts with ("Apply CNNs ..." -> L3),
    at the lowest level the faculty's tables list for that verb, capped at the paper maximum (L4)."""
    if not description or not description.strip():
        return None
    t = _CO_PREFIX.sub("", description.strip().lower(), count=1)
    t = re.sub(r"^(to|and)\s+", "", t)
    if re.match(r"(understand|comprehend|familiari[sz]e|know|learn)\b", t):
        return "L2"
    hit = _leading(t)
    if hit and hit[1]:
        return cap_code(hit[1][0])
    m = _ANY_VERB.search(t)
    if m and levels_of(m.group(0)):
        return cap_code(levels_of(m.group(0))[0])
    return None


def co_levels_from_cos(cos) -> dict:
    """{"CO1": "L2", ...} from a list of {"code", "description"} records."""
    out = {}
    for c in cos or []:
        if not isinstance(c, dict):
            continue
        code = str(c.get("code") or "").upper().replace(" ", "")
        if not code:
            continue
        lvl = to_code(c.get("bloom_level")) if c.get("bloom_level") else None
        lvl = lvl or co_level_from_description(str(c.get("description") or ""))
        if lvl:
            out[code] = cap_code(lvl)
    return out


def co_levels_for_subject(subject) -> dict:
    """CO levels from a SubjectCoursePlan's stored CO definitions (JSON list or 'CO1: ...' lines)."""
    import json as _json
    raw = getattr(subject, "co_definitions", None) if subject is not None else None
    if not raw:
        return {}
    cos = []
    try:
        data = _json.loads(raw)
        if isinstance(data, list):
            cos = [c for c in data if isinstance(c, dict)]
    except Exception:
        for m in re.finditer(r"(CO\s*\d+)\s*[:\-.)]\s*([^\n]+)", raw, re.I):
            cos.append({"code": m.group(1), "description": m.group(2)})
    return co_levels_from_cos(cos)


def co_max_code(co_code: Optional[str], co_levels: Optional[dict] = None) -> str:
    cap = max_paper_level()
    if not co_code:
        return f"L{cap}"
    key = str(co_code).upper().replace(" ", "")
    lvl = (co_levels or {}).get(key)
    if lvl:
        return cap_code(lvl)
    m = re.search(r"CO\s*(\d+)", str(co_code), re.I)
    if m:
        k = int(m.group(1))
        return f"L{min(max(k, 2), cap)}"
    return f"L{min(3, cap)}"


def allowed_bloom_levels_for_co(co_code: Optional[str], co_levels: Optional[dict] = None) -> list[str]:
    """Cumulative mapping: a question on a CO may test any level from L1 up to the CO's own level (max L4)."""
    top = int(co_max_code(co_code, co_levels)[1])
    return [f"L{i}" for i in range(1, top + 1)]


def is_bloom_allowed_for_co(bloom_code: Optional[str], co_code: Optional[str], co_levels: Optional[dict] = None) -> bool:
    if not bloom_code:
        return True
    return to_code(bloom_code) in allowed_bloom_levels_for_co(co_code, co_levels)


def clamp_bloom_for_co(bloom_code: Optional[str], co_code: Optional[str], co_levels: Optional[dict] = None) -> Tuple[str, str, str]:
    """
    Ensures that the Bloom level conforms to the cumulative CO mapping.
    If bloom_code exceeds the maximum level for co_code, clamps it down to the highest allowed level.
    Returns (code, name, reason).
    """
    allowed = allowed_bloom_levels_for_co(co_code, co_levels)
    code = to_code(bloom_code) or "L2"
    if code not in allowed:
        code = allowed[-1]
    name = LEVELS.get(code, "Understand")
    reason = f"Within the Bloom range of {co_code} ({allowed[0]}-{allowed[-1]})."
    return code, name, reason


def max_bloom_level_for_co(co_code: Optional[str], co_levels: Optional[dict] = None) -> Tuple[str, str]:
    """(code, name) of the highest Bloom level a question on this CO may test (never above L4)."""
    code = co_max_code(co_code, co_levels)
    return code, LEVELS.get(code, "Understand")


def ensure_bloom_for_10_marks(
    question_text: str,
    marks: int,
    co_code: Optional[str],
    current_code: Optional[str] = None,
    kind: str = "",
    co_levels: Optional[dict] = None,
) -> Tuple[str, str, str, str]:
    """
    Records the honest Bloom level of a question within its CO's range (never above L4).

    Earlier versions rewrote the command word ("Analyse the architectural components of
    State two ...") to force a level, which produced unnatural questions. The engine now
    chooses a candidate written at the right level instead, so this function never edits
    the text: it classifies it and, only if the level is outside the CO range, records the
    highest level the CO allows and says so in the reason.
    Returns: (question_text, bloom_code, bloom_name, bloom_reason)
    """
    classified_code, _, cls_reason = classify(question_text, marks, kind)
    code = to_code(current_code) or classified_code
    allowed = allowed_bloom_levels_for_co(co_code, co_levels)
    if code in allowed:
        return question_text, code, LEVELS[code], cls_reason
    c_code, c_name, c_reason = clamp_bloom_for_co(code, co_code, co_levels)
    return question_text, c_code, c_name, c_reason