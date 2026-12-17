"""
Keyword extraction for generated questions.

The keywords of a question are the technical terms an examiner expects to see in a
good answer. They are taken from three places, in order of trust:
 1. syllabus phrases (topic, subtopics and sibling topics of the confirmed module)
    that the question actually mentions;
 2. technical tokens written in the question itself (acronyms such as CNN or ReLU,
    hyphenated terms such as max-pooling, named methods such as Otsu or Dijkstra);
 3. distinctive terms from the expected answer points (formulas, computed values).
Generic words ("advantages", "example", "limitations") are never keywords.
"""
from __future__ import annotations

import re
from typing import Iterable, List

GENERIC = set("""
advantage advantages limitation limitations example examples application applications use uses used concept
concepts working principle principles definition purpose role steps step procedure method methods approach
approaches technique techniques system systems model models process processes result results output input
problem problems solution solutions scenario case study design analysis comparison explanation answer answers
importance features feature characteristics characteristic types type basics overview introduction suitable
worked own choice data value values each two three marks diagram neat labelled figure following given
""".split())
STOP = set("""a an the of and or for to in on with by from as at is are be this that these those its it into
using which what why how when where between within under over any each your you their there such than then
also both main key one two three explain describe define state list name give write compare differentiate
distinguish discuss illustrate calculate compute find determine analyse analyze evaluate show sketch draw""".split())


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", (s or "").lower())).strip()


def _stem(w: str) -> str:
    if len(w) > 4 and w.endswith("ies"):
        w = w[:-3] + "y"
    elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        w = w[:-1]
    return w[:6]


def _stems(s: str) -> List[str]:
    return [_stem(w) for w in _norm(s).split() if len(w) > 2 and w not in STOP and w not in GENERIC]


def _mentions(text_stems: set, phrase: str) -> bool:
    ps = _stems(phrase)
    if not ps:
        return False
    hit = sum(1 for p in ps if p in text_stems)
    return hit == len(ps) or (len(ps) >= 3 and hit / len(ps) >= 0.67)


def _clean_phrase(p: str) -> str:
    p = re.sub(r"\s*\(.*?\)\s*", " ", p or "").strip(" .,:;-")
    p = re.sub(r"^(introduction to|basics of|fundamentals of|overview of|understanding)\s+", "", p, flags=re.I)
    return re.sub(r"\s+", " ", p)


TECH_TOKEN = re.compile(
    r"\b([A-Z]{2,}[a-z]?s?|[A-Z][a-z]+[A-Z][A-Za-z]*|[a-z]+-[a-z]+(?:-[a-z]+)?|"
    r"(?:Otsu|Sobel|Prewitt|Canny|Laplacian|Gaussian|Fourier|Huffman|Dijkstra|Bellman|Kruskal|Prim|Bayes|Markov|"
    r"Adam|Hebbian|Hopfield|Boltzmann|Kohonen|Xavier|Wiener|Hough|Euclidean|Jaccard|Gini|Shannon|Nyquist|Banker)(?:'s)?)\b")


def extract_keywords(question_text: str, syllabus_phrases: Iterable[str] = (), answer_points: Iterable[str] = (),
                     limit: int = 8) -> List[str]:
    text = question_text or ""
    t_stems = set(_stems(text))
    out: List[str] = []
    seen: set = set()

    def add(term: str):
        term = _clean_phrase(term)
        if not term or len(term) < 2 or len(term) > 60:
            return
        key = " ".join(sorted(_stems(term))) or term.lower()
        if key in seen or term.lower() in GENERIC:
            return
        # skip a phrase that is fully covered by one already chosen (e.g. "pooling" after "max pooling")
        st = set(_stems(term))
        for k in seen:
            if st and st <= set(k.split()):
                return
        seen.add(key)
        out.append(term)

    # 1. syllabus phrases the question mentions, longest first (more specific)
    phrases = sorted({_clean_phrase(p) for p in syllabus_phrases if p and len(_clean_phrase(p)) > 2},
                     key=lambda p: -len(_stems(p)))
    for p in phrases:
        if len(_stems(p)) <= 6 and _mentions(t_stems, p):
            add(p)

    vocab = {s for p in syllabus_phrases for s in _stems(p)}
    # 2. technical tokens in the question (acronyms, hyphenated terms, named methods) that belong to
    #    the syllabus vocabulary; scenario wording such as "CCTV" or "night-time" is not a keyword
    named = re.compile(r"^(otsu|sobel|prewitt|canny|laplacian|gaussian|fourier|huffman|dijkstra|bellman|kruskal|prim|bayes|"
                       r"markov|adam|hebbian|hopfield|boltzmann|kohonen|xavier|wiener|hough|gini|shannon|nyquist|banker)", re.I)
    for m in TECH_TOKEN.finditer(text):
        tok = m.group(1)
        if tok.lower() in GENERIC or tok.upper() in {"CO", "II", "III", "IV"} or re.fullmatch(r"[A-Z]\d*", tok):
            continue
        parts = [_stem(x) for x in re.split(r"-", tok.lower()) if x]
        if vocab and not named.match(tok) and not any(p in vocab for p in parts) and _stem(tok.lower()) not in vocab:
            continue
        add(tok)

    # 3. two-word technical phrases in the question built from syllabus vocabulary
    #    ("artificial neuron", "max pooling") when the syllabus phrases themselves were not quoted
    words = re.findall(r"[A-Za-z][A-Za-z0-9\-]+", text)
    for a, b in zip(words, words[1:]):
        if len(out) >= limit or len(out) >= 4:
            break
        la, lb = a.lower(), b.lower()
        if la in STOP or lb in STOP or la in GENERIC or lb in GENERIC:
            continue
        if _stem(lb) in vocab and (_stem(la) in vocab or len(la) > 4):
            add(f"{a} {b}" if not a[0].isupper() or a.isupper() else f"{la} {b}")

    # 4. answer points: complete formulas and named results are useful marking keywords
    for pt in answer_points or []:
        if len(out) >= limit:
            break
        pt = str(pt).strip()
        if re.search(r"diagram|figure|sketch", pt, re.I):
            continue
        m_blank = re.match(r"^[A-Z]\s*=\s*(.+)$", pt)
        if m_blank:                       # "P = Convolution + ReLU": the term, not the answer key
            add(m_blank.group(1))
            continue
        if re.search(r"[=^]|\d", pt):     # computed values and formulas are answers, not keywords
            continue
        if 2 <= len(_stems(pt)) and len(pt) <= 40:
            add(pt)
    return out[:limit]
