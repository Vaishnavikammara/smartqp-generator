"""
Splits module content into topics and subtopics while preserving wording.

Rules (general, not tied to one university):
* Strong delimiters separate topics: line/paragraph breaks, ';', bullets,
  a comma preceded by whitespace (" ,") and a comma followed by 2+ spaces.
* "Topic: a, b, c" gives a topic with subtopics a, b, c. A later comma item that
  itself contains a colon starts a new topic ("X: a, b, Y: c").
* A bare "Label:" line (nothing after the colon) makes the following lines in the
  same cell its subtopics.
* A segment without a colon is one topic, unless every comma piece starts with a
  capital letter and has 2+ words (then each piece is a topic).
* Subtopics "smoothing and sharpening filters" expand to "smoothing filters",
  "sharpening filters". A leading "and " is dropped.
"""
from __future__ import annotations

import re
from typing import List, Dict, Any, Tuple

_ASSESSMENT = re.compile(
    r"^(continuous\s+assessment|cia\b|ca\s*[-–]?\s*\d|mid\s*-?\s*term|end\s*-?\s*term|end\s+sem|semester\s+end|"
    r"internal\s+(test|assessment)|quiz\b|assignment\s*\d*$|written\s+assessment|lab\s+(exam|test|evaluation)|"
    r"see\b|cie\b|examination$|exam$|revision$|test\s*\d*$|presentation$)",
    re.I,
)
_DATE = re.compile(r"\b\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}\b|\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\s+\d{1,2}\b", re.I)
_REFERENCE = re.compile(
    r"\b(ch\.|chapter\s+\d|pp\.|isbn|edition|publisher|pearson|wiley|springer|elsevier|mcgraw|prentice|o'reilly|manning|"
    r"cengage|press\b|\(\d{4}\)|https?://|www\.)",
    re.I,
)
_SESSIONS = re.compile(r"^\s*(\d{1,3}|s\d{1,3}|session\s*\d+|\d+\s*(hours?|hrs?|sessions?|periods?|lectures?))\s*$", re.I)
_CREDIT = re.compile(r"^\s*(credits?|l\s*-\s*t\s*-\s*p\s*-\s*c|contact\s+hours?)\b", re.I)


def is_assessment_like(text: str) -> bool:
    return bool(_ASSESSMENT.match(text.strip()))


def is_date_like(text: str) -> bool:
    return bool(_DATE.search(text))


def is_reference_like(text: str) -> bool:
    return bool(_REFERENCE.search(text)) or bool(re.match(r"^\s*[TR]\d+\s*[:.]", text))


def is_noise(text: str) -> bool:
    t = text.strip(" .,:;-–")
    if len(t) < 2:
        return True
    return bool(_SESSIONS.match(t) or _CREDIT.match(t) or is_assessment_like(t) or (is_date_like(t) and len(t) < 30))


def _split_outside_parens(s: str, sep: str = ",") -> List[str]:
    out, depth, cur = [], 0, []
    for ch in s:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        if ch == sep and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur))
    return out


# A hyphen joins word parts ("Semi-Structured", "Pre-Processing") but some course plans also use it to
# separate list items ("... in AI Systems- Taxonomy of ...", "...Noise Reduction-Data Manipulation").
_HYPHEN_PREFIXES = {"semi", "non", "pre", "post", "multi", "self", "co", "re", "sub", "inter", "intra", "real", "cross",
                    "anti", "auto", "meta", "micro", "macro", "mid", "over", "under", "end", "high", "low", "long", "short",
                    "well", "one", "two", "three", "first", "second", "third", "state", "k"}
# second halves of real compounds: "Breadth-First", "Rule-Based", "Data-Driven", "Real-Time", "Fine-Tuning"
_COMPOUND_TAILS = {"first", "based", "driven", "level", "time", "scale", "order", "wise", "aware", "free", "like",
                   "specific", "oriented", "end", "off", "in", "out", "up", "on", "to", "box", "step", "shot", "class",
                   "label", "layer", "head", "valued", "dimensional", "means", "nearest", "fold", "norm", "value", "world",
                   "making", "tuning", "training", "learning", "supervised", "structured", "processing", "trained",
                   "attention", "encoder", "decoder", "propagation", "type", "term", "memory", "sided", "way", "point"}


def _separator_hyphens(s: str) -> str:
    # "Systems- Taxonomy": a hyphen followed by a space before a capitalised word separates items
    s = re.sub(r"(?<=[A-Za-z\)])-\s+(?=[A-Z])", "; ", s)
    # "Reduction-Data Manipulation": hyphen between a long word and a Title-case phrase (not a known prefix)
    def _join(m):
        if m.group(1).lower() in _HYPHEN_PREFIXES or m.group(2).lower() in _COMPOUND_TAILS:
            return m.group(0)
        return f"{m.group(1)}; "
    s = re.sub(r"\b([A-Za-z]{4,})-(?=([A-Z][a-z]+)\s+[A-Z][a-z])", _join, s)
    # "... fairness AI. AI and ML in Healthcare": a full stop between items
    s = re.sub(r"(?<=[A-Za-z\)]{2})\.\s+(?=[A-Z])", "; ", s)
    return s


def _strong_segments(line: str) -> List[str]:
    # protect commas inside parentheses by temporarily replacing them
    protected, depth = [], 0
    for ch in line:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        protected.append("\u0001" if ch == "," and depth > 0 else ch)
    s = "".join(protected)
    s = _separator_hyphens(s)
    parts = re.split(r"\s+,|,\s{2,}|;|•|\s[–—]\s(?=[A-Z])", s)
    return [p.replace("\u0001", ",").strip(" ,") for p in parts if p and p.strip(" ,")]


def _clean(s: str) -> str:
    s = re.sub(r"\s+", " ", s).strip(" ,;.\t")
    s = re.sub(r"^(and|&)\s+", "", s, flags=re.I)
    s = re.sub(r"^[•\-\*•●▪]+\s*", "", s)
    s = re.sub(r"^\(?[a-z0-9ivx]{1,4}[\.\)]\s+", "", s, flags=re.I) if re.match(r"^\(?[a-z0-9ivx]{1,4}[\.\)]\s+\w", s, re.I) else s
    return s.strip(" ,;.")


def _expand_shared_head(sub: str) -> List[str]:
    m = re.fullmatch(r"([a-z][\w-]*) and ([a-z][\w-]*) ([a-z][\w-]*[^s\W]s)", sub.strip())
    if m:
        return [f"{m.group(1)} {m.group(3)}", f"{m.group(2)} {m.group(3)}"]
    return [sub]


_MERGED_LINE = re.compile(r"^(.*?[a-z0-9\)])\s+([A-Z][a-z]{2,}(?:\s+[a-z][\w-]*)+)$")


def _split_merged(item: str) -> Tuple[str, str]:
    """'color models Image acquisition' -> ('color models', 'Image acquisition')."""
    m = _MERGED_LINE.match(item)
    if m and not re.search(r"\b(and|of|for|in|on|to|with|using|vs\.?)$", m.group(1), re.I):
        head = m.group(1)
        if len(head.split()) >= 1 and head[0].islower():
            return head, m.group(2)
    return item, ""


def _parse_colon_segment(seg: str, topics: List[Dict[str, Any]], notes: List[str]):
    pieces = [p.strip() for p in _split_outside_parens(seg) if p.strip()]
    current = None
    carry = []
    for idx, piece in enumerate(pieces):
        if ":" in piece and not re.match(r"^https?:", piece):
            for c in carry:              # keep source order: plain items before this head come first
                _parse_plain_segment(c, topics)
            carry = []
            head, _, rest = piece.partition(":")
            current = {"topic": _clean(head), "subtopics": []}
            topics.append(current)
            rest = rest.strip()
            if rest:
                piece = rest
            else:
                continue
        if current is None:
            carry.append(piece)
            continue
        sub, overflow = _split_merged(_clean(piece))
        if overflow:
            notes.append(f"Possible missing line break before '{overflow}'")
            for s in _expand_shared_head(sub):
                if s:
                    current["subtopics"].append(s)
            remainder = ", ".join([overflow] + [p.strip() for p in pieces[idx + 1:]])
            # the rest of this segment is a new topic in the source wording
            _parse_plain_segment(remainder, topics)
            return
        for s in _expand_shared_head(sub):
            if s:
                current["subtopics"].append(s)
    for c in carry:
        _parse_plain_segment(c, topics)


def _parse_plain_segment(seg: str, topics: List[Dict[str, Any]]):
    pieces = [p.strip() for p in _split_outside_parens(seg) if p.strip()]
    if len(pieces) > 1 and all(p[0].isupper() and (len(p.split()) >= 2 or (p.isupper() and len(p) >= 2)) for p in pieces):
        for p in pieces:
            topics.append({"topic": _clean(p), "subtopics": []})
    else:
        topics.append({"topic": _clean(seg), "subtopics": []})


def split_topics(lines: List[str]) -> Tuple[List[Dict[str, Any]], List[str]]:
    """lines: the content lines of one module (title already removed)."""
    topics: List[Dict[str, Any]] = []
    notes: List[str] = []
    bare_label = None
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if re.fullmatch(r"[^:]{2,60}:", line):
            bare_label = {"topic": _clean(line[:-1]), "subtopics": []}
            topics.append(bare_label)
            continue
        if bare_label is not None:
            for seg in _strong_segments(line):
                c = _clean(seg)
                if c:
                    bare_label["subtopics"].append(c)
            continue
        for seg in _strong_segments(line):
            # "Error detection - CRC, Hamming code": a short head, a spaced dash, then a list is
            # the same as "Error detection: CRC, Hamming code"
            seg = re.sub(r"(^|,\s*)([A-Za-z][\w/()' ]{1,40}?)\s+[-–—]\s+(?=[A-Za-z0-9])", lambda m: f"{m.group(1)}{m.group(2)}: ", seg) \
                if ":" not in seg and re.search(r"\s[-–—]\s", seg) else seg
            if ":" in seg:
                _parse_colon_segment(seg, topics, notes)
            else:
                _parse_plain_segment(seg, topics)

    # filter noise and duplicates
    out: List[Dict[str, Any]] = []
    seen = set()
    for t in topics:
        name = t["topic"]
        if not name or is_noise(name) or is_reference_like(name):
            continue
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        subs, sseen = [], set()
        for s in t["subtopics"]:
            if s and not is_noise(s) and s.lower() not in sseen:
                sseen.add(s.lower())
                subs.append(s)
        out.append({"topic": name, "subtopics": subs})
    return out, notes
