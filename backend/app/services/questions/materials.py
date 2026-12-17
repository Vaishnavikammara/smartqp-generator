"""
Course-material analysis.

When faculty upload notes, slides or books with a course plan, the text of each module is read
BEFORE questions are generated, and four things are taken from it:

  headings    section titles, used to sharpen the topics of the course plan (as extra subtopics)
  formulas    named formulas ("Euclidean distance: d = sqrt((x1-x2)^2 + (y1-y2)^2)")
  numericals  worked problems with their full problem statement (the solution is never copied)
  figures     figure captions ("Fig. 3.2: Architecture of HDFS"), asked as labelled-diagram questions

Every question built from these is worded with one verb from the faculty's Bloom table, and is
used only for a topic it shares a distinctive term with.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

_MATH = re.compile(r"[√∑Σ∫πλμσθαβγΔ∂±×÷^|]|\bsqrt\b|\blog\b|\bexp\b|\bmax\b|\bmin\b|[A-Za-z0-9)]\s*/\s*[A-Za-z0-9(]")
_OPERATOR = re.compile(r"[A-Za-z0-9)|]\s+[+\-*/]\s+[A-Za-z0-9(|]|[A-Za-z0-9)]\s*[+*/]\s*[A-Za-z0-9(]")
_CODEY = re.compile(r"==|!=|<=|>=|;\s*$|\bdef\b|\breturn\b|\bprint\(|https?://|www\.|\{|\}|<[/a-z]|>")
_PROBLEM_START = re.compile(r"^\s*(example|problem|exercise|numerical|illustration|worked example|q\.?|question)\s*[\d.]*\s*[:.)\-]?\s*", re.I)
_INSTRUCTION = re.compile(r"\b(find|calculate|compute|determine|obtain|what is|evaluate|estimate|solve)\b", re.I)
_SOLUTION = re.compile(r"\b(solution|sol\.|answer|ans\.?)\s*[:.\-]", re.I)
_CAPTION = re.compile(r"^\s*fig(?:ure)?\.?\s*\d+(?:[.\-]\d+)*\s*[:.)\-]?\s*(.+)$", re.I)
_HEADING_NUM = re.compile(r"^\s*\d+(?:\.\d+){0,3}\.?\s+([A-Z][^.=]{2,70})$")
_STOP = {"the", "a", "an", "of", "and", "or", "in", "on", "for", "to", "with", "by", "is", "are", "its", "their", "using",
         "introduction", "overview", "basics", "fundamentals", "concepts", "concept", "applications", "application",
         "types", "examples", "example", "model", "models", "method", "methods", "system", "systems", "data", "learning"}


@dataclass
class MaterialInsights:
    headings: List[str] = field(default_factory=list)
    formulas: List[Dict[str, str]] = field(default_factory=list)     # {"name", "formula"}
    numericals: List[str] = field(default_factory=list)              # problem statements, solution removed
    figures: List[str] = field(default_factory=list)                 # figure captions

    @property
    def empty(self) -> bool:
        return not (self.formulas or self.numericals or self.figures or self.headings)


def terms(text: str) -> set:
    """Distinctive lower-case words of a phrase (stop words and very short words removed)."""
    return {w for w in re.findall(r"[a-z][a-z0-9+\-]{2,}", (text or "").lower()) if w not in _STOP}


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("−", "-")).strip(" .:-\t")


def _formula_name(lhs: str, prev: str) -> str:
    """'Euclidean distance' from 'Euclidean distance: d = ...' or from the line above the formula."""
    m = re.match(r"^([A-Za-z][A-Za-z \-()']{3,50}?)\s*[:\-]\s*\S", lhs)
    if m and len(m.group(1).split()) <= 6:
        return _clean(m.group(1))
    p = _clean(prev)
    if p and len(p.split()) <= 7 and "=" not in p and not p.endswith("."):
        return p
    return ""


_FORMULA = re.compile(r"(?P<lhs>[A-Za-z][A-Za-z0-9_'̂̄]*(?:[ \-][A-Za-z][A-Za-z0-9_']*){0,2})\s*=\s*"
                      r"(?P<rhs>[^=;]+?)(?=\.\s+[A-Z(]|\.\s*$|;|$|,\s+(?:where|if|for|when)\b)")
_NAME_TAIL = re.compile(r"\b(the\s+)?(formula|equation|expression)?\s*(is|are|is given by|is defined as|can be written as|becomes)?\s*[:\-]?\s*$", re.I)


def _formulas_in(line: str, prev: str) -> List[Dict[str, str]]:
    """Named formulas in one line of notes. Skips table rows, arithmetic with only numbers, parameter
    settings ("K = 3"), pseudocode (":=") and prose definitions."""
    if line.count(" | ") >= 2 or ":=" in line or _CODEY.search(line) or len(line.split()) > 60:
        return []
    out = []
    for m in _FORMULA.finditer(line):
        lhs, rhs = m.group("lhs").strip(), m.group("rhs").strip()
        words = lhs.split()
        lead = ""
        if len(words) > 1 and (len(words[-1]) <= 3 or re.search(r"[_\d]", words[-1])):
            lead, lhs = " ".join(words[:-1]), words[-1]          # "formula is x_scaled" -> x_scaled
        elif len(words) > 1 and words[0].lower() in {"formula", "is", "the", "using", "so", "thus", "then", "where", "hence",
                                                     "to", "set", "we", "let", "if", "and"}:
            while len(words) > 1 and words[0].lower() in {"formula", "is", "the", "using", "so", "thus", "then", "where",
                                                          "hence", "to", "set", "we", "let", "if", "and"}:
                words = words[1:]
            lhs = " ".join(words)
        if not rhs or len(rhs) > 90 or not re.search(r"[A-Za-z]", rhs):
            continue                                   # "= 3.2 mm/s", "K = 3": results and settings, not formulas
        if len(lhs) == 1 and re.match(r"\s*\d", rhs):
            continue                                   # "j = 1 ..." is the lower limit of a sum split by the PDF
        if len(re.findall(r"\b[a-z]{3,}\b", rhs)) >= 4 and not _MATH.search(rhs):
            continue                                   # "= safe key-value storage for logs"
        if not (_MATH.search(rhs) or _OPERATOR.search(rhs)):
            continue
        if re.search(r"[+\-*/×÷]\s*[+*/×÷)]|\(\s*[+*/×÷]|[+\-*/×÷(]\s*$|\(\s*\)", rhs) or rhs.count("(") != rhs.count(")"):
            continue                                   # a term lost in the PDF text ("alpha * mu_old + * mu_batch")
        # the formula's name: a word-like left side ("Accuracy", "IQR"), else the words before it or the heading above
        name = ""
        if len(lhs) >= 3 and not re.search(r"\d|_", lhs) and lhs.lower() not in {"the", "and", "score"}:
            name = lhs
        else:
            before = _NAME_TAIL.sub("", f"{line[:m.start()]} {lead}").strip(" :-,")
            before = re.sub(r"\b(using|formula|is|as|by|of)\s*$", "", before, flags=re.I).strip(" :-,")
            before = re.sub(r"^\s*\d+(?:\.\d+)*\s*", "", before)
            before = re.sub(r"^(the|a|an)\s+", "", before, flags=re.I)
            words = before.split()
            if 1 <= len(words) <= 6 and not before.endswith("."):
                name = before
            elif not words:
                name = _formula_name("", prev)
        name = re.sub(r"^\s*\d+(?:\.\d+)*\s*", "", name).split(":")[0].strip()
        name = re.sub(r"\s+(at|in|for|of|on|with)$", "", re.sub(r"\s+", " ", name)).strip(" ,")
        if re.search(r"example|solution|step|answer|[^\x00-\x7F–—]", name, re.I) or len(name) < 3:
            name = ""                                  # not a usable formula name
        formula = _clean(f"{lhs} = {rhs}")
        if 5 <= len(formula) <= 120:
            out.append({"name": name, "formula": formula})
    return out


_CACHE: Dict[str, MaterialInsights] = {}


def analyse(text: str) -> MaterialInsights:
    """Read one module's text (course-plan description plus any uploaded material) once."""
    key = hashlib.sha1((text or "").encode("utf-8", "ignore")).hexdigest()
    if key in _CACHE:
        return _CACHE[key]
    ins = MaterialInsights()
    lines = [l.rstrip() for l in (text or "").splitlines()]
    seen_f, seen_n, seen_c, seen_h = set(), set(), set(), set()
    prev = ""
    for i, raw in enumerate(lines):
        line = _clean(raw)
        if not line:
            continue
        # figure captions
        cm = _CAPTION.match(line)
        if cm:
            cap = _clean(cm.group(1))
            if 2 <= len(cap.split()) <= 14 and cap.lower() not in seen_c:
                seen_c.add(cap.lower())
                ins.figures.append(cap)
            prev = line
            continue
        # formulas, also when written inside a sentence ("The formula is x_scaled = (x-xmin)/(xmax-xmin). Suppose ...")
        for f in _formulas_in(line, prev):
            key_f = re.sub(r"\s+", "", f["formula"].lower())
            if key_f not in seen_f:
                seen_f.add(key_f)
                ins.formulas.append(f)
            elif f["name"]:                       # same formula seen before without a name: keep the name
                for g in ins.formulas:
                    if re.sub(r"\s+", "", g["formula"].lower()) == key_f and not g["name"]:
                        g["name"] = f["name"]
        # headings (numbered, or short Title Case lines)
        hm = _HEADING_NUM.match(raw.strip())
        cand = _clean(hm.group(1)) if hm else ""
        if not cand and 2 <= len(line.split()) <= 7 and line[:1].isupper() and not line.endswith((".", ",", ":", "?")) \
                and "=" not in line and sum(w[:1].isupper() for w in line.split()) >= max(2, len(line.split()) - 1):
            cand = line
        if cand and cand.lower() not in seen_h and not re.search(r"\b(slide|page|chapter|module|unit|lecture|copyright)\b", cand, re.I):
            seen_h.add(cand.lower())
            ins.headings.append(cand)
        prev = line
    # worked numerical problems: a block that starts like "Example 3:" and carries numbers and an instruction
    blocks = re.split(r"\n\s*\n|(?=\n\s*(?:Example|Problem|Exercise|Numerical|Illustration)\s*[\d.]*\s*[:.)\-])", text or "", flags=re.I)
    for b in blocks:
        b = b.strip()
        if not _PROBLEM_START.match(b):
            continue
        body = _PROBLEM_START.sub("", b, count=1)
        body = _SOLUTION.split(body)[0]
        body = _clean(body)
        nums = re.findall(r"\d+(?:\.\d+)?", body)
        if len(nums) >= 2 and _INSTRUCTION.search(body) and 12 <= len(body.split()) <= 90 and body.lower() not in seen_n:
            seen_n.add(body.lower())
            ins.numericals.append(body)
    _CACHE[key] = ins
    return ins


def material_part(module) -> str:
    """The uploaded-material text of a module: every '--- Uploaded Document: ... ---' block; a material known
    only by its file name (older saves) is re-read from the uploaded file; a module created directly from an
    uploaded file is all material."""
    from app.services import material_store
    text = getattr(module, "extracted_text", "") or ""
    full = material_store.with_materials(text, text, getattr(module, "additional_materials", None))
    _, blocks = material_store.split(full)
    if blocks:
        return "\n\n".join(b for _, b in blocks)
    return text if getattr(module, "file_path", None) else ""


@dataclass
class TopicFacts:
    """What the notes say about one topic."""
    definition: str = ""
    steps: List[str] = field(default_factory=list)
    kinds: List[str] = field(default_factory=list)
    pros: List[str] = field(default_factory=list)
    cons: List[str] = field(default_factory=list)
    uses: List[str] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return not (self.definition or self.steps or self.kinds or self.pros or self.cons or self.uses)


_BULLET = re.compile(r"^\s*(?:[•▪●◦–—\-*➢→>]|\(?\d{1,2}[.)]|\(?[a-hivx]{1,3}\))\s+")
_LIST_KIND = [
    ("steps", re.compile(r"\b(steps?|algorithm steps|procedure|how\b.*\bworks?|stages|phases)\b", re.I)),
    ("kinds", re.compile(r"\b(types|kinds|categories|classified into|classification of|forms of|variants)\b", re.I)),
    ("cons", re.compile(r"\b(disadvantages?|limitations?|demerits?|drawbacks?|cons|weakness(es)?)\b", re.I)),
    ("pros", re.compile(r"\b(advantages?|merits?|benefits?|pros|strengths?)\b", re.I)),
    ("uses", re.compile(r"\b(applications?|use cases?)\b", re.I)),
]
_NOT_ITEM = re.compile(r"^(how|why|what|when|which|comparing|key|simple|introducing|understanding)\b|\?$|"
                       r"\b(perspectives?|arguments?|explanation|capabilities studied|"
                       r"exam focus|section|learning objectives?|definition|example|worked|problem|solution|answer|figure|fig\.|"
                       r"table|slide|chapter|module|unit|page|summary|introduction|overview|contents|references?|xml|"
                       r"january|february|march|april|may|june|july|august|september|october|november|december)\b", re.I)
_FACTS_CACHE: Dict[str, TopicFacts] = {}


def _item(line: str) -> str:
    """One list item, or '' when the line is not a clean item (fragments, numbers, file debris, headings of notes)."""
    s = _BULLET.sub("", line).strip()
    s = re.split(r"\s*[:–—]\s+|\s+-\s+|\.\s", s)[0].strip(" .;,")
    if not (1 <= len(s.split()) <= 9 and len(s) >= 3) or re.search(r"[=|\[\]{}$<>^]|\.xml|[^\x00-\x7F–—’]", s):
        return ""
    if not s[:1].isalpha() or not s[:1].isupper() and not s[:1].isdigit():
        return ""                     # a line that starts in lower case is a wrapped sentence, not an item
    letters = sum(ch.isalpha() for ch in s)
    if letters < 0.7 * len(s.replace(" ", "")) or _NOT_ITEM.search(s):
        return ""
    return s


def clean_heading(h: str) -> str:
    """A section heading of the notes fit to stand as a subtopic, or '' (PDF debris, numbering, generic labels)."""
    h = re.sub(r"^\s*\d+(?:\.\d+)*\.?\s*", "", h or "").strip(" .:-")
    # "Part 1: AI Policy Frameworks" -> "AI Policy Frameworks" (the numbering is not part of the title)
    h = re.sub(r"^(part|unit|chapter|module|lecture|lesson|session|week|section|topic)\s*([0-9]+|[ivxlc]+)\s*[:.\-–—]\s*",
               "", h, flags=re.I).strip(" .:-")
    # "Part 1", "Unit II", "Lecture 3", "Week 4 (contd.)": a position in the notes, not a topic
    if re.fullmatch(r"(part|unit|chapter|module|lecture|lesson|session|week|day|section|topic|slide|class)\s*"
                    r"([0-9]+|[ivxlc]+|[a-z])\b.*", h, re.I) and len(h.split()) <= 4:
        return ""
    # an ALL-CAPS slide title reads as shouting inside a question: write it in title case
    if len(h) > 6 and h.upper() == h and re.search(r"[A-Z]{4}", h):
        h = " ".join(w if len(w) <= 4 and w.isalpha() and w in ("AI", "ML", "DL", "NLP", "CNN", "RNN", "LSTM", "GAN", "API", "SQL", "IOT")
                     else w.capitalize() if w.lower() not in ("and", "or", "of", "in", "the", "for", "to", "with") else w.lower()
                     for w in h.split())
    return _item(h) if h else ""


_VERB_START = re.compile(r"^(select|choose|compute|calculate|find|assign|update|repeat|initiali[sz]e|initial|start|stop|merge|"
                         r"split|sort|train|predict|add|remove|check|specify|identify|define|determine|gather|use|build|"
                         r"construct|create|collect|prepare|label|propagate|clamp|iterate|evaluate|measure|mark|expand|"
                         r"pick|take|let|place|move|apply|normali[sz]e|estimate|maximi[sz]e|minimi[sz]e|form|generate|"
                         r"insert|pop|push|visit|enqueue|dequeue)\b", re.I)


def _valid(kind: str, items: List[str]) -> List[str]:
    items = list(dict.fromkeys(items))
    if kind == "steps":
        good = [x for x in items if _VERB_START.match(x) and len(x.split()) >= 2]
        return good[:8] if len(good) >= 3 and len(good) >= 0.6 * len(items) else []
    def title_like(x: str) -> bool:      # "Applications of Artificial Intelligence in Daily Life" is a section title
        main = [w for w in x.split() if len(w) > 3]
        return len(x.split()) >= 3 and len(main) >= 2 and all(w[:1].isupper() for w in main)
    labels = {"technique", "techniques", "input", "inputs", "output", "outputs", "caution", "note", "notes", "tip", "tips",
              "remember", "key points", "points"}
    items = [x for x in items if not title_like(x) and x.lower() not in labels and not x.lower().startswith("where ")]
    if kind == "kinds":
        good = [x for x in items if len(x.split()) <= 5 and not _VERB_START.match(x)
                and not re.search(r"\b(is|are|was|makes?|has|have|which|that)\b", x, re.I)]
        return good[:6] if len(good) >= 2 and len(good) >= 0.6 * len(items) else []
    good = [x for x in items if len(x.split()) >= 2]
    return good[:6] if len(good) >= 2 else []


def _is_heading_like(line: str) -> bool:
    return 1 <= len(line.split()) <= 10 and not line.endswith((".", ",", ";")) and "=" not in line


def topic_facts(material_text: str, phrases: List[str]) -> TopicFacts:
    """Read the notes for one topic (given by its name and subtopic phrases): the sections whose heading names the
    topic are scanned for a definition, ordered steps, types, advantages, limitations and applications."""
    key = hashlib.sha1(((material_text or "")[:200000] + "||" + "|".join(phrases)).encode("utf-8", "ignore")).hexdigest()
    if key in _FACTS_CACHE:
        return _FACTS_CACHE[key]
    facts = TopicFacts()
    # whitespace only: list markers ("- ", "1. ") must survive so that one-word items are not read as headings
    lines = [re.sub(r"\s+", " ", l).strip() for l in (material_text or "").splitlines()]
    lines = [l for l in lines if l]
    wanted = [terms(p) for p in phrases if terms(p)]
    if not lines or not wanted:
        _FACTS_CACHE[key] = facts
        return facts

    def names_topic(line: str) -> bool:
        lt = terms(line)
        return any(len(w & lt) >= min(2, len(w)) for w in wanted)

    def in_contents(i: int) -> bool:          # a table of contents: many heading-like lines in a row
        window = lines[max(0, i - 3):i + 5]
        return sum(_is_heading_like(x) and not _BULLET.match(x) for x in window) >= 7

    anchors = [i for i, l in enumerate(lines) if _is_heading_like(l) and names_topic(l) and not in_contents(i)][:12]
    for a in anchors:
        section = lines[a + 1:a + 70]
        # the section ends at the next heading that names a different topic
        for j, l in enumerate(section):
            if j > 3 and _is_heading_like(l) and not _BULLET.match(l) and not names_topic(l) and len(l.split()) >= 2 and \
                    not any(rx.search(l) for _, rx in _LIST_KIND) and len(l.split()) <= 6 and l[:1].isupper() \
                    and sum(w[:1].isupper() for w in l.split()) >= max(1, len(l.split()) - 1):
                section = section[:j]
                break
        if not facts.definition:
            for l in section[:12]:
                if re.search(r"\b(is|are|refers to|means)\b", l) and names_topic(l) and 8 <= len(l.split()) <= 45:
                    facts.definition = re.split(r"(?<=\.)\s", l)[0]
                    break
        # lists: a trigger line ("Steps of k-means", "Advantages:") followed by 2+ short items
        # the heading itself may title a list ("Types of hierarchical clustering", "Steps of k-means")
        kind = next((k for k, rx in _LIST_KIND if rx.search(lines[a])), None)
        items: List[str] = []

        def flush():
            if kind and not getattr(facts, kind):
                good = _valid(kind, items)
                if good:
                    setattr(facts, kind, good)

        for l in section:
            trig = next((k for k, rx in _LIST_KIND if rx.search(l) and len(l.split()) <= 12 and not _BULLET.match(l)), None)
            if trig:
                flush()
                kind, items = trig, []
                continue
            it = _item(l)
            if kind and it and (_BULLET.match(l) or len(l.split()) <= 9):
                if it.lower() not in {x.lower() for x in items}:
                    items.append(it)
            elif kind and items and (len(l.split()) > 14 or not it):
                flush()
                kind, items = None, []
        flush()
    _FACTS_CACHE[key] = facts
    return facts


def related(items: List[str], topic_text: str, min_shared: int = 1) -> List[str]:
    """The items that share at least `min_shared` distinctive term with the topic."""
    tt = terms(topic_text)
    return [x for x in items if len(terms(x) & tt) >= min_shared]


def numerical_statement(problem: str) -> Optional[str]:
    """A problem from the notes as a question with ONE instruction verb from the faculty's table
    ('Find' / 'Obtain' / 'What is' become 'Calculate'); None when it has several instructions."""
    p = _clean(problem)
    if len(_INSTRUCTION.findall(p)) != 1:
        return None
    p = re.sub(r"\b(find|obtain|evaluate|what is)\b", lambda m: "calculate" if m.group(0).islower() else "Calculate", p, count=1, flags=re.I)
    p = re.sub(r"\bcalculate\b", "Calculate", p, count=1) if p.lower().startswith("calculate") else p
    if not p.endswith((".", "?")):
        p += "."
    return p.replace("?", ".")
