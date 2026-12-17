"""
Syllabus-grounded, faculty-style question engine.

Flow for each question slot (module, marks, type, difficulty, target Bloom, set):
 1. Pick a topic from the faculty-confirmed syllabus of that module, preferring
    topics and concepts not yet used in this set or any other set.
 2. Build candidates: live LLM (if configured), examiner library questions for the
    topic, Python-verified numericals, and careful generic templates.
 3. Pass each candidate through the quality gate (banned stems, length for marks,
    on-module vocabulary, similarity, concept repetition, numerical verification).
 4. Classify Bloom L1..L6 by cognitive demand and record the reason.
Set equivalence: the first set fixes a signature (Bloom level and kind) for every
slot; later sets aim for the same signature with different concepts.
"""
from __future__ import annotations

import functools
import hashlib
import json
import logging
import random
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import bloom
from .library import LIBRARY
from .numericals import numericals_for, verify_numerical
from .keywords import extract_keywords
from .scenarios import scenario_candidates
from . import diagram_questions
from . import materials
from . import templates as qtemplates
from .scenarios import pick_task

logger = logging.getLogger("smartqp.questions")

BANNED_STEMS = [
    r"^explain the importance of", r"^explain the working principle and underlying concepts",
    r"state its primary significance", r"^critically analy[sz]e", r"^describe the architectural workflow",
    r"^write a (short )?note on", r"^discuss in detail", r"deployed in real-world systems",
    r"^state the primary functions and two key characteristics", r"^explain the fundamental architecture and working mechanism",
    r"^what do you mean by", r"in today'?s world", r"^elaborate on",
]
LENGTH_BY_BAND = {2: (3, 26), 5: (10, 75), 10: (18, 130)}   # 2 marks short and simple; 10 marks a substantial task
# Recall-only verbs are too shallow for a 10-mark answer.
SHALLOW_FOR_10 = {"list", "recall", "name", "define", "tell", "match", "spell", "label", "omit"}
GENERIC_LABELS = {"ai perspective", "introduction", "overview", "basics", "applications", "miscellaneous", "others",
                  "case studies", "case study", "hands-on", "practical"}
STOP = set("""a an the of and or for to in on with by from as at is are be this that these those its it into using use
used which what why how when where between within under over any each your you their there such than then
explain describe define state list name give write compare differentiate distinguish discuss illustrate calculate
compute find determine analyse analyze evaluate design develop justify neat labelled diagram marks example suitable
one two three four five terms role purpose working show sketch help also both main key""".split())
GROUNDING_GENERIC = {"image", "images", "neural", "networ", "deep", "learni", "model", "models", "layer", "layers",
                     "data", "method", "techni", "based", "system", "proces", "functi", "using", "introd", "applic"}
DIAGRAM_HINT = re.compile(r"architecture|network|model|pipeline|algorithm|cell|block|layer|structure|flow|system|filter|transform", re.I)


def band_for(marks: int) -> int:
    return 2 if marks <= 3 else (5 if marks <= 7 else 10)


def question_difficulty(part_difficulty: Optional[str], marks: int, code: Optional[str]) -> str:
    """Difficulty of one question from what it actually asks (Bloom level) and how much it asks for (marks).
    The part's setting ("Easy" Part A, "Hard" Part B) is only the anchor: a 10-mark "Explain ..." (L2) is a
    Medium question even in a Hard part, and a 2-mark "Apply ..." (L3) is not Easy."""
    part = (part_difficulty or "Medium").strip().title()
    lvl = int(code[1]) if code and len(code) > 1 and code[1].isdigit() else 2
    band = band_for(marks)
    if lvl <= 1:
        return "Easy" if band <= 5 else "Medium"
    if lvl == 2:
        return "Easy" if band == 2 else "Medium"
    if lvl == 3:
        return "Medium" if band <= 5 or part != "Hard" else "Hard"
    return "Hard"


_NON_ALNUM = re.compile(r"[^a-z0-9 ]+")
_SPACES = re.compile(r"\s+")


@functools.lru_cache(maxsize=200_000)
def _norm(s: str) -> str:
    # pure function of its text and called hundreds of thousands of times per paper: cache it
    return _SPACES.sub(" ", _NON_ALNUM.sub(" ", s.lower())).strip()


@functools.lru_cache(maxsize=200_000)
def _terms_cached(s: str) -> frozenset:
    return frozenset(w[:6] for w in _norm(s).split() if len(w) > 2 and w not in STOP)


def _terms(s: str) -> set:
    return set(_terms_cached(s))


def _template_stems() -> set:
    from . import templates as _t
    from .scenarios import scenario_candidates as _sc
    words = set()
    for bank in (_t.CONCEPT, _t.APPLICATION):
        for row in bank:
            words |= _terms(re.sub(r"\{\w+\}", " ", row[5]))
    for kind, text, _d, _p, _id in _sc("machine learning", "zzqq", "zzqq", ["zzqa", "zzqb"], 5, "L3", random.Random(0), "zzqo") + \
            _sc("machine learning", "zzqq", "zzqq", ["zzqa", "zzqb"], 10, "L4", random.Random(0), "zzqo") + \
            _sc("machine learning", "zzqq", "zzqq", ["zzqa", "zzqb"], 10, "L3", random.Random(0), "zzqo"):
        words |= _terms(text)
    from .scenarios import _frames
    words |= _terms(" ".join(_frames("zzqq")))
    return words | {"team", "case", "situation", "problem", "result", "results", "output", "input", "example", "steps"}


_TEMPLATE_STEMS: Optional[set] = None


def story_stems(text: str, topic_text: str) -> set:
    """The 'story' of a question (its situation or task: support tickets, taxi GPS points, retail customers),
    i.e. its content words minus template wording and minus its own topic."""
    return set(_story_stems_cached(text or "", topic_text or ""))


@functools.lru_cache(maxsize=200_000)
def _story_stems_cached(text: str, topic_text: str) -> frozenset:
    global _TEMPLATE_STEMS
    if _TEMPLATE_STEMS is None:
        _TEMPLATE_STEMS = {w[:6] for w in _template_stems()}
    raw = {w for w in _terms_cached(text) if not w.isdigit()} - _TEMPLATE_STEMS - _terms_cached(topic_text)
    return frozenset(w.rstrip("s") for w in raw if len(w.rstrip("s")) > 2)   # "mail" and "mails" are the same story


def instruction_head(text: str) -> str:
    """First words of the instruction itself ("develop a step by step"), skipping any scenario sentence."""
    for sent in re.split(r"(?<=[.?])\s+", text or ""):
        if bloom.command_verb_sets(sent):
            return " ".join(_norm(sent).split()[:4])
    return " ".join(_norm(text).split()[:4])


_PHRASE_SPLIT = re.compile(r"\s*[—–:;,()]\s*|\s+-\s+|\s+(?:using|such as|including|like|via|into|with|and|or|for)\s+", re.I)
_PHRASE_DROP = re.compile(r"^(how|what|why|when|where|which|introducing|understanding|learning|the role|role|based on|in|of|to|from)\b"
                          r"|^\w+ing\s", re.I)


def concept_phrases(text: str, max_words: int = 5) -> List[str]:
    """Concepts named inside a descriptive syllabus sentence: "Uninformed search strategies - how computers search
    blindly using BFS and DFS" -> ["Uninformed search strategies", "BFS", "DFS"]."""
    out: List[str] = []
    for part in _PHRASE_SPLIT.split(text or ""):
        p = re.sub(r"^(a|an|the)\s+", "", (part or "").strip(" .\"'"), flags=re.I)
        # a fragment cut out of a sentence can start with a joining word ("and Depth-First Search",
        # "through A* Search"): the concept is what follows it
        p = re.sub(r"^(?:(?:and|or|through|via|using|with|by|of|into|from|for|to)\s+)+", "", p, flags=re.I)
        p = re.sub(r"^(a|an|the)\s+", "", p.replace('"', "").replace("“", "").replace("”", ""), flags=re.I).strip()
        if not p or _PHRASE_DROP.search(p):
            continue
        words = p.split()
        if len(words) == 1 and p.islower() and not re.search(r"[\d+\-]", p):
            continue     # a bare common word ("trees") is not a concept on its own
        if 1 <= len(words) <= max_words and (len(p) >= 3 or p.isupper()) and p.lower() not in GENERIC_SUBTOPIC_WORDS:
            if p.lower() not in {x.lower() for x in out}:
                out.append(p)
    return out


def _shingles(s: str, n: int = 5) -> set:
    """Runs of n consecutive words (numbers and short words ignored) for spotting a repeated phrase."""
    w = [x for x in _norm(s).split() if len(x) > 2 and not x.isdigit()]
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def _sentence_case(s: str) -> str:
    return s[:1].upper() + s[1:] if s else s


PROPER = {"boltzmann", "hopfield", "kohonen", "fourier", "wiener", "otsu", "otsu's", "xavier", "he", "adam", "sobel",
          "prewitt", "canny", "gaussian", "laplacian", "bayes", "markov", "python", "numpy", "opencv", "pytorch",
          "tensorflow", "keras", "imagenet", "glorot", "hebbian", "huffman", "hough", "euclidean", "google", "colab"}


def _lower_first(s: str) -> str:
    """Puts a syllabus phrase into running-text case: ordinary words lower-case, acronyms
    (CNN, ReLU, LeNet) and proper nouns (Boltzmann, Fourier) unchanged."""
    if not s:
        return s
    if re.search(r"\([A-Z][A-Za-z0-9+\-]*\)", s):
        return s   # a named method with its acronym, "K-Nearest Neighbors (KNN)": keep the course plan's casing
    out = []
    for w in s.split():
        core = re.sub(r"[^A-Za-z']", "", w)
        parts = [x for x in re.split(r"[-/]", w) if x]
        if len(parts) > 1 and all(re.fullmatch(r"[A-Z][a-z']+[^A-Za-z]*", x) for x in parts):
            out.append(w.lower())               # Time-Series -> time-series
        elif not core:
            out.append(w)
        elif core.isupper() and len(core) > 1:
            out.append(w)                       # CNN, RNNs (letters mostly upper)
        elif any(c.isupper() for c in core[1:]):
            out.append(w)                       # ReLU, LeNet, AdaGrad, RMSprop
        elif core.lower() in PROPER:
            out.append(w)
        else:
            out.append(w[:1].lower() + w[1:] if w[:1].isupper() else w)
    return " ".join(out)


def _clean_topic_phrase(s: str) -> str:
    """Turns a syllabus heading into a phrase that reads well inside a question:
    drops framing words ('Concept of', 'Introduction to'), bracketed lists of examples and
    stray punctuation, and writes '&' as 'and'."""
    s = (s or "").strip()
    s = re.sub(r"^(?:(?:and|or|through|via|using)\s+)+", "", s, flags=re.I)   # "and depth-first search"
    s = s.replace('"', "").replace("“", "").replace("”", "")               # 'a clean "State-Space" map'
    s = re.sub(r"\s*[\(\[][^)\]]*[,/][^)\]]*[\)\]]", "", s)            # "(Windows/Mac, Git, ...)"
    s = re.sub(r"^(the\s+)?(concepts? of|understanding( of)?|introduction to|an introduction to|basics of|"
               r"fundamentals of|overview of|principles of|elements of|examples? of|an example of|case stud(y|ies) of|"
               r"defining|selecting|choosing)\s+", "", s, flags=re.I)
    s = re.sub(r"^(the\s+)?different (approaches|types|methods|kinds) (to|of)\s+", r"approaches to ", s, flags=re.I)
    s = re.sub(r"\s+(basics|overview|fundamentals|concepts|introduction)$", "", s, flags=re.I)
    s = s.replace("&", " and ")
    s = re.sub(r"\s+", " ", s).strip(" .,:;-")
    if re.fullmatch(r"(multi|single)[- ]?agents?", s, re.I):
        s = s + " systems"          # an adjective on its own is not a topic
    return s


GENERIC_SUBTOPICS = {"introduction", "overview", "architecture", "basics", "applications", "summary", "conclusion",
                     "case studies", "examples", "discussion", "review", "single agent", "multiple agent"}
GENERIC_SUBTOPIC_WORDS = {"concepts", "concept", "mitigation", "challenges", "issues", "advantages", "disadvantages",
                          "limitations", "types", "examples", "basics", "overview", "introduction", "applications",
                          "considerations", "aspects", "features", "properties", "impact", "impacts",
                          "mechanism", "mechanisms", "significance", "importance", "need", "uses"}
ADJECTIVE_SUBTOPICS = {"denoising", "vanilla", "sparse", "stacked", "deep", "shallow", "convolutional", "recurrent", "variational",
                       "contractive", "bidirectional", "residual", "conditional", "supervised", "unsupervised", "static", "dynamic"}
APPLICATION_TOPIC = re.compile(r"^(applications?|case stud(y|ies)|use cases?|real[- ]world|industry applications?)\b", re.I)


_CONNECTOR = re.compile(r"^(based on|using|with|via|including|such as|for|in|of|e\.g\.?)\s+", re.I)
_ADJ_END = re.compile(r"(al|ic|ive|ous|ary|ent|ant|ible|able|ful|less|ish|ar)$", re.I)


def _coordinated_phrase(parts: List[str]) -> bool:
    """"Social, Ethical, and Economic Effects of AI": adjectives sharing one noun, NOT a list of topics.
    Earlier parts are single adjective-like words and the last part is "and/or <adjective> <noun phrase>"."""
    if len(parts) < 2 or not re.match(r"^(and|or)\s+", parts[-1], re.I):
        return False
    head = parts[:-1]
    last = re.sub(r"^(and|or)\s+", "", parts[-1], flags=re.I).split()
    return all(len(p.split()) == 1 and "-" not in p and _ADJ_END.search(p) for p in head) and len(last) >= 2


def _split_commas(text: str) -> List[str]:
    """Splits on commas that are not inside brackets."""
    out, depth, cur = [], 0, ""
    for ch in text:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return [x.strip(" .;") for x in out if x.strip(" .;")]


def split_topic_list(topic: str, subs: List[str]) -> List[Tuple[str, List[str]]]:
    """A module whose whole syllabus was stored as ONE topic ("KNN, based on k-d trees and ball trees, K-means
    and K-means++, DBSCAN, ...") becomes one topic per item. A piece that continues the previous item
    ("based on k-d trees and ball trees") becomes that item's subtopics."""
    t = re.sub(r"(\w)\(", r"\1 (", topic or "")
    parts = _split_commas(t)
    if (len(parts) < 3 and len(t) <= 90) or _coordinated_phrase(parts):
        return [(t, subs)]
    out: List[Tuple[str, List[str]]] = []
    for part in parts:
        part = re.sub(r"^(and|or)\s+", "", part, flags=re.I)      # "..., and responsible use of AI" is its own item
        m = _CONNECTOR.match(part)
        if out and m:
            rest = _CONNECTOR.sub("", part, count=1)
            extra = [x.strip() for x in re.split(r"\s+and\s+|\s*&\s*", rest) if x.strip()]
            out[-1] = (out[-1][0], out[-1][1] + extra)
        else:
            out.append((part, []))
    if subs and out:
        out[-1] = (out[-1][0], out[-1][1] + list(subs))
    return out


def _sanitize_tree(parsed: List[Tuple[str, List[str]]]) -> List[Tuple[str, List[str]]]:
    """Repairs common extraction artefacts: a whole module stored as one comma-separated topic becomes one
    topic per item; 'multiple agent. MCP' (two items merged at a full stop) becomes a subtopic of the
    previous topic and a new topic 'MCP'."""
    expanded: List[Tuple[str, List[str]]] = []
    for t, subs in parsed:
        # two headings run together: "Fundamentals and Applications of AI Introduction to AI"
        pieces = [x.strip() for x in re.split(r"\s+(?=(?:Introduction to|Overview of|Fundamentals of)\s+[A-Z])", t or "") if x.strip()]
        if len(pieces) > 1:
            for x in pieces[:-1]:
                expanded += split_topic_list(x, [])
            t = pieces[-1]
        expanded += split_topic_list(t, list(subs or []))
    parsed = expanded
    out: List[Tuple[str, List[str]]] = []
    for t, subs in parsed:
        parts = [x.strip(" .") for x in re.split(r"\.\s+(?=[A-Z])", t or "") if x.strip(" .")]
        if len(parts) > 1 and out:
            prev_t, prev_s = out[-1]
            out[-1] = (prev_t, prev_s + parts[:-1])
            out.append((parts[-1], list(subs)))
        else:
            out.append(((parts[0] if parts else t), list(subs)))
    return out


def described_concept(sentence: str) -> Optional[str]:
    """The concept a descriptive sentence names: the clause before a dash, colon or "how/using/through/
    introducing" ("Uninformed search strategies—how computers ..." -> "Uninformed search strategies";
    "Translating a real-world problem into a clean "State-Space" map (e.g. ...)" -> that activity)."""
    s = re.sub(r"\s*\((e\.g\.|eg|i\.e\.|for example)[^)]*\)", "", sentence, flags=re.I)
    s = s.replace('"', "").replace("“", "").replace("”", "")
    head = re.split(r"\s*[—–:]\s*|\s+-\s+|,\s*(?:how|using|through|introducing|which|where)\b|\s+(?:using|through|by means of)\s+",
                    s, maxsplit=1)[0].strip(" .,;")
    words = head.split()
    if 2 <= len(words) <= 12:
        return head
    return None


_ASPECT_WORDS = (r"fundamentals|definition|history|evolution|goals?|scope|types|kinds|forms|applications|opportunities|challenges|"
                 r"impacts?|effects|issues|role|roles|foundations|uses|use|advantages|disadvantages|limitations|features|"
                 r"characteristics|benefits|risks|principles|stages|methodologies|taxonomy|significance|importance|"
                 r"implications|trends|concerns|considerations|technologies|ethics")
_ASPECT = re.compile(r"^(?:the\s+)?(?:[a-z][\w-]*,?\s+(?:and\s+|or\s+)?){0,4}?(?:" + _ASPECT_WORDS + r")\b", re.I)
# words ending in -ing that are names of fields or methods, not activities
_NOUN_ING = {"learning", "computing", "processing", "engineering", "clustering", "mining", "training", "programming",
             "networking", "modeling", "modelling", "testing", "scheduling", "searching", "sampling", "encoding",
             "reasoning", "planning", "forecasting", "parsing", "pooling", "padding", "tuning", "scaling", "hashing",
             "indexing", "caching", "routing", "filtering", "smoothing", "thresholding", "labelling", "labeling"}


def is_aspect_topic(phrase: str) -> bool:
    """"Evolution of AI", "Definition and History of AI", "Ethical issues in AI", "Social, Ethical, and Economic
    Effects of AI": an aspect of something, asked about with "Explain the ...", never "Define ..." or "Build ..."."""
    return bool(_ASPECT.match((phrase or "").strip()))


def is_activity_topic(phrase: str) -> bool:
    """"Translating a real-world problem into ...", "Setting up environments": an activity, not a thing."""
    w = (phrase or "").strip().split()
    return bool(w) and w[0].lower().endswith("ing") and w[0].lower() not in _NOUN_ING and len(w) >= 2


class SyllabusTopic:
    def __init__(self, module_id, module_number, module_name, topic: str, subtopics: List[str], index: int):
        self.module_id = module_id
        self.module_number = module_number
        self.module_name = module_name
        self.topic = topic.strip()
        self.subtopics = [s.strip() for s in subtopics if s.strip()]
        self.index = index
        self.key = f"{module_id}:{_norm(topic)}"

    @property
    def focus_items(self) -> List[str]:
        """Concept phrases this topic offers; generic labels such as 'AI Perspective' defer to their subtopics.
        A catchy heading explained by one sentence ("Blind Searching: Uninformed search strategies - how computers
        search blindly using BFS and DFS") is asked about through what the sentence names ("uninformed search
        strategies"), not through the label."""
        if self.topic.lower() in GENERIC_LABELS and self.subtopics:
            return self.subtopics
        if len(self.subtopics) == 1 and len(self.subtopics[0].split()) >= 6:
            head = described_concept(self.subtopics[0])
            if head:
                return [head]
        return [self.topic]

    @property
    def text(self) -> str:
        return f"{self.topic} {' '.join(self.subtopics)}"


def parse_topics_from_module(mod) -> List[Tuple[str, List[str]]]:
    tree = None
    raw = getattr(mod, "topic_tree_json", None)
    if raw:
        try:
            tree = json.loads(raw)
        except Exception:
            tree = None
    if tree:
        return [(t.get("topic", ""), t.get("subtopics") or []) for t in tree if t.get("topic")]
    out = []
    src = (getattr(mod, "topics", None) or "").strip()
    if not src:
        src = "; ".join(l.strip("-• ") for l in (mod.extracted_text or "").splitlines()[1:12] if l.strip())
    for part in re.split(r";|\n", src):
        part = part.strip(" .")
        if not part or len(part) < 3:
            continue
        if ":" in part:
            h, _, rest = part.partition(":")
            out.append((h.strip(), [x.strip() for x in rest.split(",") if x.strip()]))
        else:
            out.append((part, []))
    if not out:
        out = [(mod.module_name, [])]
    return out[:40]


def load_faculty_examples(root: Optional[Path] = None) -> List[str]:
    """Question-like lines from sample faculty papers, if the client supplied any."""
    root = root or Path(__file__).resolve().parents[4] / "tests" / "fixtures" / "faculty_papers"
    out: List[str] = []
    if not root.exists():
        return out
    for p in sorted(root.iterdir()):
        try:
            if p.suffix.lower() == ".txt":
                text = p.read_text(encoding="utf-8", errors="ignore")
            elif p.suffix.lower() == ".docx":
                from docx import Document
                text = "\n".join(par.text for par in Document(str(p)).paragraphs)
            else:
                continue
        except Exception:
            continue
        for line in text.splitlines():
            line = line.strip()
            if 25 < len(line) < 400 and re.match(r"^(\d+|Q\d+|\(?[a-z]\))[\.\)]?\s+[A-Z]", line):
                out.append(re.sub(r"^(\d+|Q\d+|\(?[a-z]\))[\.\)]?\s+", "", line))
    return out[:200]


class QuestionEngine:
    def __init__(self, subject, modules, llm=None, uniqueness=None, course_outcomes: Optional[List[Dict[str, Any]]] = None,
                 seed: Optional[int] = None):
        self.subject = subject
        self.modules = modules
        self.llm = llm
        self.uniqueness = uniqueness
        self.course_name = getattr(subject, "subject_name", None) or getattr(subject, "course_name", "") or "the course"
        self.cos = course_outcomes if course_outcomes is not None else self._load_cos(subject)
        # Highest Bloom level each CO allows, read from the CO's action verb (never above L4).
        self.co_levels: Dict[str, str] = bloom.co_levels_from_cos(self.cos)
        self.co_text: Dict[str, str] = {str(c.get("code", "")).upper().replace(" ", ""): str(c.get("description", ""))
                                        for c in self.cos if isinstance(c, dict)}
        self.topics: Dict[Any, List[SyllabusTopic]] = {}
        self.vocab: Dict[Any, set] = {}
        for m in modules:
            parsed = _sanitize_tree(parse_topics_from_module(m))
            self.topics[m.id] = [SyllabusTopic(m.id, m.module_number, m.module_name, t, s, i) for i, (t, s) in enumerate(parsed)]
            v = _terms(m.module_name)
            for t in self.topics[m.id]:
                v |= _terms(t.text)
            self.vocab[m.id] = v
        # Uploaded course material is read BEFORE generation: its section headings sharpen course-plan topics
        # that have no subtopics, and its formulas, worked problems and figure captions become questions.
        self.material: Dict[Any, Any] = {}
        self.material_text: Dict[Any, str] = {}
        # figures (diagrams, plots, tables) taken from the uploaded slides / notes, captioned by their slide title
        self.material_images: Dict[Any, list] = {}
        for m in modules:
            try:
                from . import material_images as _mi
                self.material_images[m.id] = _mi.images_for_module(m)
            except Exception as e:     # figures are an extra: never block generation
                logger.debug("material figures skipped for %s: %s", getattr(m, "module_name", m), e)
                self.material_images[m.id] = []
        for m in modules:
            mat_text = materials.material_part(m)
            self.material_text[m.id] = mat_text
            self.material[m.id] = materials.analyse(f"{getattr(m, 'extracted_text', '') or ''}\n\n{mat_text}")
            heads = materials.analyse(mat_text).headings if mat_text.strip() else []
            for t in self.topics[m.id]:
                if not heads:
                    continue
                # topics without subtopics take up to 4 headings of the notes; topics with subtopics take up to 2
                # more, so questions also reach what the faculty actually taught under that topic
                limit = 2 if t.subtopics else 4
                extra, seen_terms = [], set(materials.terms(t.topic)) | set(materials.terms(" ".join(t.subtopics)))
                ms = 2 if t.subtopics and len(materials.terms(t.topic)) >= 2 else 1
                for h in materials.related(heads, t.topic, min_shared=ms):
                    h = materials.clean_heading(h)
                    new = materials.terms(h) - seen_terms
                    if h and len(h.split()) <= 6 and new:          # a clean heading that adds something new
                        extra.append(h)
                        seen_terms |= materials.terms(h)
                    if len(extra) == limit:
                        break
                if extra:
                    t.subtopics = list(t.subtopics) + extra
                    self.vocab[m.id] |= _terms(" ".join(extra))
        self.topic_use: Dict[str, int] = {}
        self.used_concepts: set = set()          # normalised focus phrases already asked anywhere
        self.used_texts: set = set()             # library/numerical ids already used
        self.used_families: set = set()          # numerical problem types already used in ANY set
        self.template_use: Dict[str, int] = {}    # template id -> times used in the paper
        self.used_situations: set = set()         # scenario situations already used
        self.set_templates: Dict[str, Dict[str, int]] = {}  # set label -> template id -> times
        self.used_template_topics: set = set()
        self.recent_tasks: List[str] = []
        self.scenario_frames: Dict[str, int] = {}   # set label -> scenario questions so far (rotates the framing)
        self._current_set = "Set A"
        self.topic_band_use: Dict[Tuple[str, int], int] = {}   # (topic key, marks band) -> questions in the paper         # tasks/situations of recent questions, to vary them   # (template id, topic key) pairs already used anywhere
        self.set_focus: Dict[str, set] = {}       # set label -> topic keys asked in that set
        self.set_topics: Dict[str, set] = {}     # set label -> topic keys used in that set
        self.signatures: Dict[str, Dict[str, Any]] = {}
        self.records: List[Dict[str, Any]] = []  # every accepted question, for reports
        self.rejections: List[Dict[str, Any]] = []
        seed_src = f"{getattr(subject, 'id', 0)}-{self.course_name}" if seed is None else str(seed)
        self.salt = seed_src
        self.rng = random.Random(int(hashlib.md5(seed_src.encode()).hexdigest()[:8], 16))
        self.faculty_examples = load_faculty_examples()

    # ----------------------------------------------------------------- helpers
    @staticmethod
    def _load_cos(subject) -> List[Dict[str, Any]]:
        raw = getattr(subject, "co_definitions", None)
        if not raw:
            return []
        try:
            data = json.loads(raw)
            if isinstance(data, list):
                return [c for c in data if isinstance(c, dict) and c.get("code")]
        except Exception:
            pass
        out = []
        for m in re.finditer(r"(CO\s*\d+)\s*[:\-.)]\s*([^\n]+)", raw, re.I):
            out.append({"code": m.group(1).upper().replace(" ", ""), "description": m.group(2)})
        return out

    def co_ceiling(self, co: Optional[str]) -> str:
        """Highest Bloom code a question mapped to this CO may test (L1-L4)."""
        return bloom.co_max_code(co, self.co_levels)

    def slot_target(self, marks: int, target: Optional[str], co: Optional[str], alt: int = 1) -> str:
        """Bloom level for a slot, decided by the Course Outcome the question is mapped to.

        The CO's action verb (e.g. "Apply ..." -> L3, "Analyse ..." -> L4) fixes its level, and a
        5- or 10-mark question on that CO is set at exactly that level. A 2-mark question cannot
        show application or analysis, so it is set at min(CO level, L2). The faculty's per-section
        Bloom choice is used only when the CO level is unknown. Never above L4."""
        if co and (str(co).upper().replace(" ", "") in self.co_levels or re.search(r"CO\s*\d+", str(co), re.I)):
            want = int(self.co_ceiling(co)[1])
        elif target:
            want = int(bloom.cap_code(target)[1])
        else:
            want = {2: 2, 5: 3, 10: 4}[band_for(marks)]
        if band_for(marks) == 2:
            want = min(want, 2)
            if want == 2 and alt % 2 == 0:
                want = 1      # without faculty counts, short questions alternate between L1 and L2
        return f"L{max(1, min(want, bloom.max_paper_level()))}"

    def co_for(self, mod, topic: SyllabusTopic, target_co: Optional[str], min_level: Optional[str] = None) -> str:
        # 1. The module's own co_mapping is authoritative
        mapping = [c.strip().upper() for c in (getattr(mod, "co_mapping", None) or "").split(",") if c.strip()]
        if mapping and min_level:
            # Faculty asked for a Bloom level: map the question to a CO of this module whose level covers it
            need = int(bloom.cap_code(min_level)[1])
            ok = [c for c in mapping if int(self.co_ceiling(c)[1]) >= need]
            pool = ok or mapping
            if target_co and target_co.upper() in pool:
                return target_co.upper()
            return max(pool, key=lambda c: (self._co_overlap(c, topic), -abs(int(self.co_ceiling(c)[1]) - need)))
        if mapping:
            if len(mapping) == 1:
                return mapping[0]
            if target_co and target_co.upper() in mapping:
                return target_co.upper()
            return max(mapping, key=lambda c: self._co_overlap(c, topic))
        # 2. Use target_co only if mod doesn't specify co_mapping
        if target_co and target_co.upper().startswith("CO"):
            return target_co.upper()
        if self.cos:
            best = max(self.cos, key=lambda c: len(_terms(c.get("description", "")) & _terms(topic.text + " " + mod.module_name)))
            if len(_terms(best.get("description", "")) & _terms(topic.text + " " + mod.module_name)) > 0:
                return best["code"]
        return f"CO{mod.module_number}"

    def _co_overlap(self, code: str, topic: SyllabusTopic) -> int:
        co = next((c for c in self.cos if c.get("code") == code), None)
        return len(_terms(co.get("description", "")) & _terms(topic.text)) if co else 0

    def _ordered_topics(self, mod, set_label: str) -> List[SyllabusTopic]:
        tops = self.topics.get(mod.id) or []
        used_here = self.set_topics.get(set_label, set())
        ch = re.sub(r"[^a-zA-Z]", "", set_label.replace("Set", "").strip()) if set_label else "A"
        set_offset = max(0, ord(ch.upper()[0]) - ord("A")) if ch else 0
        n_tops = max(1, len(tops))
        # a different starting point for every paper (salt), so generating again gives a different paper
        shift = int(hashlib.md5(f"{self.salt}-{mod.id}".encode()).hexdigest()[:6], 16) % n_tops
        return sorted(tops, key=lambda t: (
            t.key in used_here,
            self.topic_use.get(t.key, 0),
            (t.index + set_offset * 3 + shift) % n_tops
        ))

    # -------------------------------------------------------------- candidates
    def _library_candidates(self, topic: SyllabusTopic, band: int) -> List[Dict[str, Any]]:
        out = []
        head = topic.topic.lower()
        full = topic.text.lower()
        for e_idx, entry in enumerate(LIBRARY):
            head_hit = any(re.search(k, head) for k in entry["keys"])
            full_hit = head_hit or any(re.search(k, full) for k in entry["keys"])
            if not full_hit:
                continue
            for q_idx, (b, kind, diag, text, points) in enumerate(entry["q"]):
                if b != band:
                    continue
                qid = f"lib:{e_idx}:{q_idx}"
                if qid in self.used_texts:
                    continue
                out.append({"id": qid, "question_text": text, "kind": kind, "diagram_required": diag,
                            "answer_points": points, "source": "library", "priority": 0 if head_hit else 1})
        return out

    def _numerical_candidates(self, topic: SyllabusTopic, band: int, salt: str) -> List[Dict[str, Any]]:
        rng = random.Random(f"{self.salt}-{salt}-{topic.key}-{band}")
        out = []
        if is_aspect_topic(_clean_topic_phrase(topic.topic)):
            return out
        # the method must be named in the topic itself (not only in a subtopic such as "Noise Reduction")
        for q in numericals_for(topic.topic, band, rng):
            qid = f"num:{_norm(q['question_text'])[:60]}"
            if qid in self.used_texts or q.get("family") in self.used_families:
                continue   # never repeat a numerical with only the values changed
            q.update({"id": qid, "source": "numerical", "priority": 0})
            out.append(q)
        return out

    def _ctx(self, topic: SyllabusTopic, focus: Optional[str] = None) -> Dict[str, str]:
        """Placeholder values for the template bank, from the confirmed syllabus."""
        T = _clean_topic_phrase(focus or topic.topic)
        activity = bool(re.match(r"^(designing|building|setting up|creating|implementing|developing|using|training|deploying|"
                                 r"configuring|installing|writing)\b", T, re.I)) or is_activity_topic(T)
        aspect = is_aspect_topic(T)
        subs = []
        head_noun = (_norm(T).split() or [""])[-1]
        for x in topic.subtopics:
            c = _clean_topic_phrase(x)
            words = _norm(c).split()
            if len(words) > 7:
                continue          # a descriptive sentence, not a concept name
            if not c or c.lower() in GENERIC_SUBTOPICS or len(c) <= 2 or _norm(c) == _norm(T):
                continue
            if words and words[-1] in GENERIC_SUBTOPIC_WORDS:
                continue          # "training challenges", "concepts", "mitigation": not a concept to ask about
            if len(words) == 1 and (words[0] in ADJECTIVE_SUBTOPICS or re.search(r"(ured|ised|ized|al|ic|ive)$", words[0])) \
                    and head_noun and head_noun not in ("cnns", "cnn") and words[0] != head_noun:
                c = f"{c} {head_noun}"   # "vanilla" under "Autoencoders" -> "vanilla autoencoders"
            subs.append(_lower_first(c))
        sibs = [x for x in self.topics.get(topic.module_id, []) if x.key != topic.key and not APPLICATION_TOPIC.match(x.topic)
                and x.topic.lower() not in GENERIC_LABELS
                and not re.match(r"^(designing|building|setting up|creating|implementing|developing|using|training|deploying|"
                                 r"configuring|installing|writing)\b", _clean_topic_phrase(x.topic), re.I)]
        # a sibling topic for "contrast / distinguish X with Y" only when both are the same kind of thing
        # (same head noun: "max pooling" vs "average pooling", "LSTM networks" vs "GRU networks")
        head = lambda x: re.sub(r"s$", "", (_norm(x).split() or [""])[-1])
        sibs = [x for x in sibs if x.key not in getattr(self, "_avoid_now", set())
                and head(_clean_topic_phrase(x.topic)) == head(T) and len(head(T)) > 2
                and _norm(T) not in _norm(x.topic) and _norm(_clean_topic_phrase(x.topic)) not in _norm(T)]
        other = _lower_first(_clean_topic_phrase(sibs[(topic.index + len(self.records)) % len(sibs)].topic)) if sibs else ""
        rng = random.Random(f"{self.salt}-task-{topic.key}-{len(self.records)}")
        # avoid tasks used recently AND tasks telling a story already present in this set
        from .scenarios import TASKS as _TASKS
        here = [set(r.get("_story") or []) for r in self.records
                if r.get("set_label") == self._current_set and band_for(r.get("marks", 0)) >= 5]
        clash = {t for _, items in _TASKS for t, _tags in items
                 if any(len(story_stems(t, topic.text) & h) >= 2 for h in here)}
        task = pick_task(self.course_name, topic.text, rng, topic.topic, avoid=set(self.recent_tasks[-6:]), forbid=clash) or ""
        tl = _lower_first(T)
        ctx = {"t": tl, "o": other, "m": self.course_name, "task": task, "activity": "1" if activity else "",
               "aspect": "1" if aspect else "", "Tn": tl, "T": tl if re.match(r"^the\s", tl, re.I) else "the " + tl,
               # "Outline the steps of X" only for processes; "Classify the types of X" only for families of things
               "process": "1" if re.search(r"algorithm|process|procedure|pipeline|training|propagation|method|workflow|steps|"
                                          r"cycle|protocol|scheduling|search|sort|descent|filtering|transform|coding|"
                                          r"compression|segmentation|optimi[sz]ation|encoding|decoding|recognition|"
                                          r"detection|classification|clustering|regression|mapreduce|map reduce", T, re.I) else "",
               "problem": "1" if re.search(r"underfitting|overfitting|vanishing|exploding|\bbias\b|noise|errors?$|attacks?$|"
                                          r"failures?$|problems?$|drift|leakage|deadlock|starvation|bottleneck", T, re.I) else "",
               "family": "1" if re.search(r"(types|forms|methods|techniques|functions|architectures|models|networks|"
                                         r"strategies|algorithms|filters|layers|operators|schedulers|formats)$", T, re.I) else ""}
        for k, v in zip(("s1", "s2", "s3"), subs):
            ctx[k] = v
        return ctx

    def _generic_candidates(self, topic: SyllabusTopic, band: int, target: Optional[str]) -> List[Dict[str, Any]]:
        """Template questions for every Bloom level, written with the faculty's verb table.
        Application / case-study topics give application questions for each listed area."""
        out: List[Dict[str, Any]] = []
        in_area = re.match(r"^(?:applications?|use cases?|case stud(?:y|ies))\s+(?:in|of|for)\s+(.+)$", topic.topic.strip(), re.I)
        if APPLICATION_TOPIC.match(topic.topic) and (topic.subtopics or in_area):
            areas = [_lower_first(_clean_topic_phrase(x)) for x in topic.subtopics if _clean_topic_phrase(x)]
            if not areas and in_area:
                areas = [_lower_first(_clean_topic_phrase(in_area.group(1)))]
            if areas:
                k = (topic.index + len(self.records)) % len(areas)
                ctx = {"m": self.course_name, "d": areas[k], "d2": areas[(k + 1) % len(areas)] if len(areas) > 1 else ""}
                for c in qtemplates.candidates(ctx, band, target, application=True):
                    out.append(c)
        else:
            focus = topic.focus_items
            pick = focus[0] if len(focus) == 1 else focus[(topic.index + len(self.records)) % len(focus)]
            for c in qtemplates.candidates(self._ctx(topic, pick), band, target):
                out.append(c)
        res = []
        for c in out:
            res.append({"id": f"tpl:{c['template']}:{_norm(c['question_text'])[:60]}", "question_text": c["question_text"],
                        "kind": c["kind"], "diagram_required": c["diagram_required"], "answer_points": c["answer_points"],
                        "template": c["template"], "template_level": c["level"], "source": "template", "priority": 2})
        return res

    def _diagram_candidates(self, mod, topic: SyllabusTopic, band: int, target: Optional[str]) -> List[Dict[str, Any]]:
        """Diagram-based questions: a generated figure (with blanked blocks P, Q) that the student must use."""
        """The diagram is CHOSEN from what the topic is: a procedure in the notes -> a flowchart of its real steps; a
        standard architecture or pipeline -> that figure; types listed in the notes -> a classification figure;
        subtopics in the course plan -> an 'elements of' figure; ethics / history / impact topics -> no diagram.
        The question form varies: label a given figure (blanks P, Q) or draw the labelled diagram."""
        if is_aspect_topic(topic.topic) or band < 5:
            return []
        used = {f.split(":", 1)[1] for f in self.used_families if f.startswith("diagram:")}
        rng = random.Random(f"{self.salt}-dgm-{topic.key}-{band}-{len(self.records)}")
        lvl = target or "L2"
        draw_form = rng.random() < 0.4          # vary the form of diagram question across the paper
        facts = self.facts_for(mod, topic)
        t = _clean_topic_phrase(topic.topic)
        steps = [s for s in facts.steps if len(s.split()) <= 7]
        tpl = None
        if len(steps) >= 4 and f"notes:{topic.key}" not in used:
            tpl = {"id": f"notes:{topic.key}", "title": f"Steps of {_lower_first(t)}", "type": "flow", "steps": steps[:7],
                   "example": "an example of your own"}
        if tpl is None:
            tpl = diagram_questions.match_template(f"{topic.text} {mod.module_name}", used)
        if tpl is not None:
            if draw_form:
                q = diagram_questions.build_drawn(tpl["title"], band, lvl, f"diagram:{tpl['id']}")
            else:
                q = diagram_questions.build(tpl, band, lvl, rng)
                if q:
                    q["family"] = f"diagram:{tpl['id']}"
            if not q:
                return []
            q.update({"id": f"dgm:{tpl['id']}:{_norm(q['question_text'])[:50]}", "source": "diagram", "priority": 0.5})
            return [q]
        kinds = [k for k in facts.kinds if len(k.split()) <= 4]
        if len(kinds) >= 3:
            q = diagram_questions.build_components(f"Types of {_lower_first(t)}", kinds, band, lvl, rng, noun="types")
        else:
            # any course plan: a figure of the topic and the elements listed under it (no standard template needed)
            q = diagram_questions.build_components(t, topic.subtopics, band, lvl, rng)
        if not q or q["family"].split(":", 1)[1] in used:
            return []
        q.update({"id": f"dgm:cmp:{_norm(q['question_text'])[:50]}", "source": "diagram", "priority": 0.6})
        return [q]

    def _material_candidates(self, mod, topic: SyllabusTopic, band: int, target: Optional[str]) -> List[Dict[str, Any]]:
        """Questions built from the uploaded course material of this module: its formulas, worked numerical
        problems and figure captions, used only for a topic they share a distinctive term with."""
        ins = self.material.get(mod.id)
        if not ins or ins.empty:
            return []
        lvl = target or "L2"
        topic_words = f"{topic.text} {mod.module_name}"
        out: List[Dict[str, Any]] = []

        def add(key: str, text: str, kind: str, level: str, diagram: bool = False, pts: Optional[List[str]] = None):
            fam = "material:" + hashlib.md5(key.encode("utf-8")).hexdigest()[:10]
            if fam in self.used_families or level != lvl:
                return
            out.append({"id": f"mat:{fam}:{_norm(text)[:40]}", "question_text": text, "kind": kind, "diagram_required": diagram,
                        "answer_points": pts or [], "source": "material", "priority": 0.3, "family": fam,
                        "template_level": level})

        for f in ins.formulas:
            if not materials.related([f"{f['name']} {f['formula']}"], topic_words):
                continue
            fx, name = f["formula"], f["name"]          # name exactly as written in the notes ('' when there is none)
            if name and name.lower() == fx.split("=")[0].strip().lower():
                name = ""                                # "observed = ... for observed" says nothing new
            of = f" for {name}" if name else ""
            pts = [fx, "meaning of each term"]
            if band == 2:
                if name:
                    add(fx, f"State the formula for {name}.", "definition", "L1", pts=[fx])
                add(fx, f"Explain each term in the formula {fx}.", "explanation", "L2", pts=pts)
            elif band == 5:
                if name:
                    add(fx, f"State the formula for {name}, with the meaning of each term.", "definition", "L1", pts=pts)
                add(fx, f"Explain the formula {fx}{of}, with the meaning of each term and one example of its use.",
                    "explanation", "L2", pts=pts + ["example"])
                add(fx, f"Apply the formula {fx} to a numerical example of your own, showing each step of the calculation.",
                    "numerical", "L3", pts=["values chosen", "substitution", "result"])
                add(fx, f"Examine how the result of {fx} changes when each term increases, with a reason for each case.",
                    "analysis", "L4", pts=["effect of each term"])
            else:
                add(fx, f"Explain the formula {fx}{of} in detail, with the meaning of each term, where it is used and two "
                        f"examples of its use.", "explanation", "L2", pts=pts + ["uses", "examples"])
                add(fx, f"Apply the formula {fx}{of} to two numerical examples of your own, showing every step and "
                        f"interpreting each result.", "numerical", "L3", pts=["two examples", "steps", "interpretation"])
                add(fx, f"Examine how the result of {fx} behaves as each term grows or shrinks, with the reason and a "
                        f"numerical illustration for each case.", "analysis", "L4", pts=["effect of each term", "illustrations"])
        if band >= 5:
            for prob in materials.related(ins.numericals, topic_words):
                stmt = materials.numerical_statement(prob)
                if stmt:
                    add(prob, stmt, "numerical", "L3", pts=["given data", "method", "result"])
            for cap in materials.related(ins.figures, topic_words):
                c = cap if (cap.split()[0].isupper() and len(cap.split()[0]) > 1) else _lower_first(cap)
                if band == 5:
                    add(cap, f"Describe the {c} with a neat labelled diagram.", "explanation", "L1", True, ["diagram", "labels"])
                    add(cap, f"Explain the {c} with a neat labelled diagram, covering the role of each part.", "explanation", "L2", True,
                        ["diagram", "role of each part"])
                    add(cap, f"Sketch a neat labelled diagram of the {c}, with the role of each labelled part.", "application", "L3",
                        True, ["diagram", "roles"])
                else:
                    add(cap, f"Describe the {c} in detail with a neat labelled diagram, covering the purpose of every part.",
                        "explanation", "L1", True, ["diagram", "purpose of each part"])
                    add(cap, f"Explain the {c} with a neat labelled diagram, covering the role of each part and how the parts work "
                             f"together.", "explanation", "L2", True, ["diagram", "roles", "interaction"])
                    add(cap, f"Sketch a neat labelled diagram of the {c}, with the role of each labelled part and one example of how "
                             f"it is used.", "application", "L3", True, ["diagram", "roles", "example"])
                    add(cap, f"Examine the {c} with a neat labelled diagram, covering how each part depends on the others and what "
                             f"fails if one part is missing.", "analysis", "L4", True, ["diagram", "dependencies", "failure"])
        return out

    def _material_image_candidates(self, mod, topic: SyllabusTopic, band: int, target: Optional[str]) -> List[Dict[str, Any]]:
        """Questions on a figure from the faculty's own uploaded material (a diagram, plot or table from their
        slides or notes), shown with the question. Only for a topic the figure's caption shares a term with;
        each figure is used once per paper."""
        imgs = self.material_images.get(mod.id) or []
        if band < 5 or not imgs:
            return []
        lvl = target or "L2"
        topic_words = f"{topic.text} {mod.module_name}"
        out: List[Dict[str, Any]] = []
        for img in imgs:
            if not materials.related([img.caption], topic_words):
                continue
            fam = f"matimg:{img.key}"
            if fam in self.used_families:
                continue
            cap = re.sub(r"\s*[–—-]\s*\d+\s+steps?$", "", img.caption).strip(" :")
            c = cap if (cap.split()[0].isupper() and len(cap.split()[0]) > 1) else _lower_first(cap)
            # "Apply" fits a procedure (algorithm, pipeline, steps); any other figure is illustrated with an example
            procedure = bool(re.search(r"algorithm|procedure|process|pipeline|steps?\b|workflow|flow|propagation|walk|"
                                       r"search|training|learning|augmentation|method|technique|clustering|spreading|cycle",
                                       cap, re.I))
            if band == 5:
                l3 = (f"Apply the {c} shown in the figure to a small example of your own, showing the result of each step."
                      if procedure else
                      f"Illustrate the {c} shown in the figure with a small example of your own, showing how each part is used.")
                texts = {"L1": f"Describe the {c} shown in the figure, naming each labelled part.",
                         "L2": f"Explain the {c} shown in the figure, covering the role of each part.",
                         "L3": l3,
                         "L4": f"Examine the {c} shown in the figure, relating each part to the result it produces."}
            else:
                l3 = (f"Apply the {c} shown in the figure to a worked example of your own, showing every step "
                      f"and interpreting the result." if procedure else
                      f"Illustrate the {c} shown in the figure with a worked example of your own, showing how each part "
                      f"is used and what it contributes to the result.")
                texts = {"L1": f"Describe the {c} shown in the figure in detail, naming every part and its purpose.",
                         "L2": f"Explain the {c} shown in the figure, covering the role of each part, how the parts work "
                               f"together and one example of its use.",
                         "L3": l3,
                         "L4": f"Examine the {c} shown in the figure, relating each part to the result it produces and "
                               f"explaining what changes when one part is altered."}
            text = texts.get(lvl)
            if not text:
                continue
            out.append({"id": f"{fam}:{lvl}:{band}", "question_text": text, "kind": "explanation" if lvl in ("L1", "L2") else
                        ("application" if lvl == "L3" else "analysis"), "diagram_required": False,
                        "answer_points": [f"parts of the {c}", "role of each part"], "source": "material", "priority": 0.2,
                        "family": fam, "template_level": lvl, "material_figure": True,
                        "diagram_svg": img.svg(), "diagram_caption": f"Figure: {cap}"})
        return out

    def _material_context(self, mod, topic: SyllabusTopic, max_chars: int = 1800) -> Dict[str, Any]:
        """What the uploaded material says about a topic, for the Gemini prompt: the most relevant passages and the
        facts, formulas, worked problems and figures read from it."""
        text = self.material_text.get(mod.id, "") if hasattr(self, "material_text") else ""
        if not text.strip():
            return {}
        tt = materials.terms(f"{topic.topic} {' '.join(topic.subtopics)}")
        paras = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n\s*\n", text)]
        scored = sorted(((len(materials.terms(p) & tt), -i, p) for i, p in enumerate(paras) if 8 <= len(p.split()) <= 220),
                        reverse=True)
        excerpts, size = [], 0
        for score, _, p in scored:
            if score < 1 or size + len(p) > max_chars:
                continue
            excerpts.append(p)
            size += len(p)
            if len(excerpts) == 4:
                break
        f = self.facts_for(mod, topic)
        ins = self.material.get(mod.id)
        topic_words = f"{topic.text} {mod.module_name}"
        ctx = {
            "excerpts_from_faculty_notes": excerpts,
            "definition": f.definition or None, "steps": f.steps or None, "types": f.kinds or None,
            "advantages": f.pros or None, "limitations": f.cons or None, "applications": f.uses or None,
            "formulas": [x for x in (ins.formulas if ins else []) if materials.related([f"{x['name']} {x['formula']}"], topic_words)][:4],
            "worked_problems": materials.related(ins.numericals, topic_words)[:2] if ins else [],
            "figures_in_notes": [i.caption for i in (self.material_images.get(mod.id) or [])
                                 if materials.related([i.caption], topic_words)][:4],
        }
        return {k: v for k, v in ctx.items() if v}

    def facts_for(self, mod, topic: SyllabusTopic):
        """What the uploaded notes say about this topic (definition, steps, types, advantages, limitations, uses)."""
        cache = self.__dict__.setdefault("_facts", {})
        if topic.key not in cache:
            text = self.material_text.get(mod.id, "") if hasattr(self, "material_text") else ""
            cache[topic.key] = materials.topic_facts(text, [topic.topic] + list(topic.subtopics)) if text else materials.TopicFacts()
        return cache[topic.key]

    def _fact_candidates(self, mod, topic: SyllabusTopic, band: int, target: Optional[str]) -> List[Dict[str, Any]]:
        """Questions framed from what the notes actually say about the topic: its real steps, types, advantages and
        limitations become the subject of the question and its answer points."""
        f = self.facts_for(mod, topic)
        if f.empty:
            return []
        lvl = target or "L2"
        t = _lower_first(_clean_topic_phrase(topic.topic))
        out: List[Dict[str, Any]] = []

        def add(fam: str, text: str, kind: str, level: str, pts: List[str]):
            fam = "facts:" + hashlib.md5(f"{topic.key}:{fam}:{band}:{level}".encode()).hexdigest()[:10]
            if level == lvl and fam not in self.used_families:
                out.append({"id": f"fact:{fam}", "question_text": text, "kind": kind, "diagram_required": False,
                            "answer_points": pts, "source": "material", "priority": 0.3, "family": fam, "template_level": level})

        # "Define" needs one concept: not a compound topic ("gradient descent and variants") or a section label
        # ("definition and history of AI", "introduction to ...")
        definable = not re.search(r"\b(and|&|vs\.?|versus)\b|^(definition|definitions|introduction|history|overview|basics|"
                                  r"fundamentals|foundations|types|role|need|importance|applications?)\b", t, re.I)
        if f.definition and definable:
            add("def", f"Define {t}." if band == 2 else f"Define {t}, with one example from practice.", "definition", "L1",
                [f.definition[:160]])
        s = f.steps
        if len(s) >= 3:
            first, last, n = s[0], s[-1], len(s)
            if band == 2:
                add("steps", f"List the steps of {t}.", "listing", "L1", s)
            elif band == 5:
                add("steps", f"Outline the {n} steps of {t} in order.", "listing", "L1", s)
                add("steps", f"Explain the steps of {t}, from '{first}' to '{last}', with the purpose of each step.", "explanation", "L2", s)
                add("steps", f"Apply the steps of {t} to a small example of your own, showing the result of each step.", "application", "L3", s)
                add("steps", f"Examine what happens to {t} if the step '{s[min(1, n - 1)]}' is skipped, with a reason.", "analysis", "L4", s)
            else:
                add("steps", f"Explain each of the {n} steps of {t}, from '{first}' to '{last}', with an example for each step.",
                    "explanation", "L2", s)
                add("steps", f"Demonstrate the {n} steps of {t} on an example of your own, showing the output of every step.",
                    "application", "L3", s)
                add("steps", f"Analyze how each step of {t} depends on the one before it, and the effect on the result if "
                             f"'{s[min(2, n - 1)]}' is done poorly.", "analysis", "L4", s)
        k = f.kinds
        if len(k) >= 2:
            ks = ", ".join(k[:-1]) + f" and {k[-1]}" if len(k) > 2 else f"{k[0]} and {k[1]}"
            if band == 2:
                add("kinds", f"Name the types of {t}.", "listing", "L1", k)
                add("kinds", f"Differentiate between {k[0]} and {k[1]}.", "comparison", "L2", [k[0], k[1]])
            elif band == 5:
                add("kinds", f"Classify {t} into {ks}, with an example of each.", "explanation", "L2", k)
                add("kinds", f"Distinguish between {k[0]} and {k[1]}, with one situation where each is preferred.", "analysis", "L4", k[:2])
            else:
                add("kinds", f"Compare {ks} with respect to their working, strengths and limitations, with an example of each.",
                    "comparison", "L2", k)
                add("kinds", f"Choose between {k[0]} and {k[1]} for a real problem of your own, with the reasons for the choice "
                             f"and the result you expect.", "application", "L3", k[:2])
                add("kinds", f"Distinguish between {k[0]} and {k[1]} with respect to working, cost and accuracy, concluding which "
                             f"suits a large dataset better.", "analysis", "L4", k[:2])
        if f.pros and f.cons:
            pts = f.pros[:2] + f.cons[:2]
            if band == 2:
                add("proscons", f"State two advantages of {t}.", "listing", "L1", f.pros[:2])
            elif band == 5:
                add("proscons", f"Explain two advantages and two limitations of {t}.", "explanation", "L2", pts)
            else:
                add("proscons", f"Appraise {t} by weighing its advantages against its limitations, with an example of each.",
                    "analysis", "L4", pts)
        elif f.cons:
            if band == 2:
                add("cons", f"State two limitations of {t}.", "listing", "L1", f.cons[:2])
            elif band >= 5:
                add("cons", f"Examine two limitations of {t}, with how each one can be reduced in practice.", "analysis", "L4", f.cons[:2])
        if f.uses and band >= 5:
            add("uses", f"Illustrate two applications of {t}, with how it is used in each.", "application", "L3", f.uses[:3])
        return out

    def _scenario_candidates(self, topic: SyllabusTopic, band: int, target: Optional[str]) -> List[Dict[str, Any]]:
        """Scenario-based L3/L4 questions set in a realistic situation that fits the course and topic."""
        if band == 2 or target in ("L1", "L2"):
            return []
        if is_aspect_topic(_clean_topic_phrase(topic.topic)) or any(is_activity_topic(_clean_topic_phrase(f)) for f in topic.focus_items):
            return []     # "Analyze how the ethical issues in AI would behave" / "Apply translating ..." make no sense
        focus = topic.focus_items
        T = _clean_topic_phrase(focus[0] if len(focus) == 1 else self.rng.choice(focus))
        if re.match(r"^(use cases?|applications?|building|hands-on|introduction|case stud)", T, re.I):
            return []
        siblings = [x for x in self.topics.get(topic.module_id, []) if x.key != topic.key and x.topic.lower() not in GENERIC_LABELS
                    and not re.match(r"^(use cases?|applications?|building|hands-on|introduction)", x.topic, re.I)]
        other = _lower_first(_clean_topic_phrase(siblings[(topic.index + band) % len(siblings)].topic)) if siblings else None
        rng = random.Random(f"{self.salt}-scn-{topic.key}-{band}-{len(self.records)}")
        out = []
        subs = [_lower_first(_clean_topic_phrase(x)) for x in topic.subtopics
                if _clean_topic_phrase(x) and _clean_topic_phrase(x).lower() not in GENERIC_SUBTOPICS]
        mod_name = next((m.module_name for m in self.modules if m.id == topic.module_id), "")
        frame = self.scenario_frames.get(self._current_set, 0)
        for kind, text, d, pts, pid in scenario_candidates(self.course_name, _lower_first(T), topic.text, subs, band, target,
                                                           rng, other, avoid=self.used_situations | self._clashing_situations(topic),
                                                           frame=frame,
                                                           context=mod_name):
            out.append({"id": f"scn:{_norm(text)[:70]}", "question_text": _sentence_case(text), "kind": kind,
                        "diagram_required": d, "answer_points": pts, "source": "scenario", "priority": 1,
                        "template": pid, "template_level": "L3" if kind == "application" else "L4"})
        return out

    def reseed(self, salt: str) -> None:
        """Seeds every random choice from this paper, so generating again for the same subject differs."""
        self.salt = salt
        self.rng = random.Random(int(hashlib.md5(salt.encode()).hexdigest()[:8], 16))

    def remember_previous_papers(self, questions) -> None:
        """Questions of EARLIER papers for the same subject: never repeated word for word, and their topics count
        as used (once per question), so a new paper prefers other topics and other questions."""
        for q in questions:
            self.used_concepts.add(_norm(q.question_text or ""))
            top = self.topic_for(q.module_id, q.topic, q.question_text or "")
            if top is not None:
                self.topic_use[top.key] = self.topic_use.get(top.key, 0) + 1
                tb = (top.key, band_for(q.marks or 0))
                self.topic_band_use[tb] = self.topic_band_use.get(tb, 0) + 1

    def topic_for(self, module_id, topic_label: Optional[str], text: str = "") -> Optional["SyllabusTopic"]:
        """The syllabus topic a stored question was written on (by its saved topic label, else by its text)."""
        tops = self.topics.get(module_id) or []
        if topic_label:
            n = _norm(topic_label.split(":")[0])
            for t in tops:
                if _norm(t.topic) == n:
                    return t
            for t in tops:
                if n and (n in _norm(t.topic) or _norm(t.topic) in n):
                    return t
        low = _norm(text)
        hits = [t for t in tops if _norm(_clean_topic_phrase(t.topic)) and _norm(_clean_topic_phrase(t.topic)) in low]
        return max(hits, key=lambda t: len(t.topic)) if hits else None

    def seed_from_paper(self, questions, set_label_of, replacing_id=None, history=None):
        """Loads an existing paper so a single-question regeneration knows what is already asked:
        topics (per set and per marks size), stories, verbs and exact texts. The question being replaced
        counts heavily against its own topic, so the new question is on a DIFFERENT topic where possible."""
        for q in questions:
            label = set_label_of(q)
            top = self.topic_for(q.module_id, q.topic, q.question_text)
            band = band_for(q.marks or 0)
            self.used_concepts.add(_norm(q.question_text or ""))
            rec = {"set_label": label, "marks": q.marks, "question_text": q.question_text or "",
                   "generation_source": "seed", "_story": sorted(story_stems(q.question_text or "", top.text if top else ""))}
            if q.id == replacing_id:
                rec["question_text"] = ""        # the old text is being replaced: it does not count as a used verb
                rec["_story"] = []
            self.records.append(rec)
            if top is None:
                continue
            weight = 3 if q.id == replacing_id else 1
            self.topic_use[top.key] = self.topic_use.get(top.key, 0) + weight
            self.set_topics.setdefault(label, set()).add(top.key)
            self.topic_band_use[(top.key, band)] = self.topic_band_use.get((top.key, band), 0) + weight
        # earlier versions of the question being replaced: never offered again, and their topics count as used
        for old in history or []:
            self.used_concepts.add(_norm(old.get("text", "")))
            top = self.topic_for(old.get("module_id"), old.get("topic"), old.get("text", ""))
            if old.get("set_label"):
                # its situation/story counts as already told, so the next version uses a different one
                self.records.append({"set_label": old["set_label"], "marks": old.get("marks"), "question_text": "",
                                     "generation_source": "seed",
                                     "_story": sorted(story_stems(old.get("text", ""), top.text if top else ""))})
            if top is not None:
                b = band_for(old.get("marks") or 0)
                self.topic_use[top.key] = self.topic_use.get(top.key, 0) + 2
                self.topic_band_use[(top.key, b)] = self.topic_band_use.get((top.key, b), 0) + 2

    def _clashing_situations(self, topic: "SyllabusTopic") -> set:
        """Situations whose story is already told by a question of this set (spam e-mails, support tickets)."""
        here = [set(r.get("_story") or []) for r in self.records
                if r.get("set_label") == self._current_set and band_for(r.get("marks", 0)) >= 5]
        if not here:
            return set()
        return {sit for sit in self._all_situations() if any(len(story_stems(sit, topic.text) & h) >= 2 for h in here)}

    @staticmethod
    def _all_situations() -> List[str]:
        from .scenarios import SCENARIOS
        return [sit for _, items in SCENARIOS for sit, _ in items]

    def _llm_candidates(self, mod, topic: SyllabusTopic, marks: int, q_type: str, difficulty: str,
                        target: Optional[str], co: str, avoid: List[str]) -> List[Dict[str, Any]]:
        if self.llm is None or not self.llm.available():
            return []
        system, user = build_prompt(self.course_name, mod.module_name, topic, marks, q_type, difficulty, target, co,
                                    avoid, self._few_shots(topic, band_for(marks)),
                                    co_desc=self.co_text.get(str(co).upper().replace(" ", ""), ""),
                                    material=self._material_context(mod, topic))
        data = self.llm.complete_json(system, user, purpose="question")
        items = data if isinstance(data, list) else ([data] if isinstance(data, dict) else [])
        out = []
        for it in items[:3]:
            if not isinstance(it, dict) or not str(it.get("question", "")).strip():
                continue
            out.append({"id": f"llm:{_norm(str(it['question']))[:70]}", "question_text": str(it["question"]).strip(),
                        "kind": str(it.get("type") or "explanation").lower(), "diagram_required": bool(it.get("diagram_required")),
                        "answer_points": [str(x) for x in (it.get("expected_answer_points") or [])][:8],
                        "llm_keywords": [str(k) for k in (it.get("keywords") or [])][:6],
                        "figure": it.get("figure") if isinstance(it.get("figure"), dict) else None,
                        "source": "llm", "priority": -1, "llm_bloom": it.get("bloom_level")})
        return out

    def _few_shots(self, topic: SyllabusTopic, band: int) -> List[str]:
        shots = [c["question_text"] for c in self._library_candidates(topic, band)][:2]
        if self.faculty_examples:
            tt = _terms(topic.text)
            ranked = sorted(self.faculty_examples, key=lambda q: -len(_terms(q) & tt))
            shots = ranked[:2] + shots
        return shots[:4]

    # -------------------------------------------------------------------- gate
    def gate(self, cand: Dict[str, Any], mod, marks: int, pool: List[Dict[str, Any]],
             topic: Optional["SyllabusTopic"] = None, relaxed: bool = False) -> Tuple[bool, str]:
        """relaxed=True lifts only the two variety rules about re-using a question pattern; every rule about
        level, CO, marks, repetition and similarity still applies."""
        ok, why = self._cheap_checks(cand, mod, marks, pool, topic, relaxed)
        if not ok:
            return ok, why
        text = cand["question_text"].strip()
        if self.uniqueness is not None and pool:
            try:
                self._prefetch_embeddings(cand, mod, marks, pool, relaxed)
                is_dup, score, _ = self.uniqueness.check_against_existing(text, pool)
                if is_dup:
                    return False, f"too similar to an existing question ({score:.2f})"
            except Exception as e:  # never let the checker crash generation
                logger.debug("uniqueness check failed: %s", e)
        # concept check: same technical terms asked again in different words
        qt = _terms(text) & self.vocab.get(mod.id, set())
        for p in pool:
            pt = _terms(p.get("question_text", "")) & self.vocab.get(mod.id, set())
            if qt and pt and len(qt & pt) / len(qt | pt) >= 0.75 and len(qt) >= 2:
                return False, "same concept as an existing question"
        return True, ""

    # Candidates the selection loop will try next, as [(cand, topic)], so that Sentence-BERT can encode the
    # ones that pass the rule checks in one batch instead of one forward pass per candidate (the main cost
    # of generating a paper on a CPU).
    _upcoming: List[Tuple[Dict[str, Any], Any]] = []
    PREFETCH = 6       # measured: 6 beats 1 (one pass per text) and 12/24 (encodes texts never checked)

    def _prefetch_embeddings(self, cand, mod, marks, pool, relaxed):
        from app.services.uniqueness import _EMBEDDING_CACHE, precompute_embeddings
        text = cand["question_text"].strip()
        if text in _EMBEDDING_CACHE:
            return
        batch = [text]
        after = False
        for c, tp in self._upcoming:
            if c is cand:
                after = True
                continue
            if not after:
                continue
            t = (c.get("question_text") or "").strip()
            if t and t not in _EMBEDDING_CACHE and t not in batch:
                try:
                    if self._cheap_checks(c, mod, marks, pool, tp, relaxed)[0]:
                        batch.append(t)
                except Exception:
                    pass
            if len(batch) >= self.PREFETCH:
                break
        precompute_embeddings(batch)

    def _cheap_checks(self, cand: Dict[str, Any], mod, marks: int, pool: List[Dict[str, Any]],
                      topic: Optional["SyllabusTopic"] = None, relaxed: bool = False) -> Tuple[bool, str]:
        """Every rule of the gate except the Sentence-BERT similarity and concept-overlap checks."""
        text = cand["question_text"].strip()
        low = text.lower()
        code, _, _ = bloom.classify(text, marks, cand.get("kind", ""), intended=cand.get("_quota") or cand.get("_target"))
        if not bloom.within_cap(code):
            return False, f"Bloom level {code} is above the paper cap L{bloom.max_paper_level()}"
        if not bloom.has_command_verb(text):
            return False, "no command verb from the Bloom verb table at the start of an instruction"
        if len(bloom.parts_of(text)) > 1 and cand.get("source") != "split":
            return False, "has (a)/(b) parts: questions are split only when the faculty asks for sub-parts"
        if not bloom.single_keyword(text):
            return False, "must use exactly one Bloom keyword from the faculty's list (one instruction, no sub-parts)"
        if band_for(marks) == 10 and (bloom.keyword_of(text) or "") in SHALLOW_FOR_10:
            return False, f"'{bloom.keyword_of(text)}' asks only for recall: not suitable for 10 marks"
        # never repeat a question already in the paper (this set or any other set)
        if _norm(text) in self.used_concepts or any(_norm(p.get("question_text", "")) == _norm(text) for p in pool):
            return False, "exact repeat of a question already in the paper"
        if not relaxed and cand.get("template") and topic is not None and (cand["template"], topic.key) in self.used_template_topics:
            return False, "same question pattern on the same topic already used in the paper"
        if not relaxed and cand.get("_set") and topic is not None and cand.get("template") and \
                self.set_templates.get(cand["_set"], {}).get(cand["template"], 0) >= 1 and cand.get("_alt_templates"):
            return False, "question pattern already used in this set"
        co = cand.get("_co")
        if cand.get("_quota"):
            if code != cand["_quota"]:
                return False, f"Bloom level {code} differs from the faculty-set level {cand['_quota']} for this slot"
        elif co and not bloom.is_bloom_allowed_for_co(code, co, self.co_levels):
            return False, f"Bloom level {code} is above the level of {co} ({self.co_ceiling(co)})"
        if topic is not None and cand.get("source") in ("library", "llm", "numerical", "scenario", "diagram", "material"):
            if not ((_terms(text) - GROUNDING_GENERIC) & (_terms(topic.text) - GROUNDING_GENERIC)):
                return False, "off-topic: shares no distinctive term with the confirmed syllabus topic"
        for pat in BANNED_STEMS:
            if re.search(pat, low):
                return False, f"banned stem '{pat}'"
        n = len(text.split())
        lo, hi = LENGTH_BY_BAND[band_for(marks)]
        if n < lo or n > hi:
            return False, f"length {n} words not suitable for {marks} marks"
        if not (_terms(text) & self.vocab.get(mod.id, set())):
            return False, "off-module: no syllabus term from this module"
        if cand.get("kind") == "numerical" and "verify" in cand and not verify_numerical(cand):
            return False, "numerical data inconsistent on recomputation"
        return True, ""

    # --------------------------------------------------------------- generate
    def generate_one(self, mod, marks: int, q_type: str = "descriptive", difficulty: str = "Medium",
                     target_bloom: Optional[str] = None, target_co: Optional[str] = None, set_label: str = "Set A",
                     slot_key: str = "", pool: Optional[List[Dict[str, Any]]] = None,
                     bloom_quota: Optional[str] = None, force_co: Optional[str] = None,
                     match_kind: Optional[str] = None, avoid_topics: Optional[set] = None) -> Dict[str, Any]:
        """match_kind: "scenario" / "numerical" / "diagram" / "concept" - the kind of the question this one mirrors
        (12(a) mirrors 11(a) in an Either/Or question pair); other kinds are used only if none fits.
        force_co: map the question to exactly this CO (both alternatives of an Either/Or pair share a CO).
        bloom_quota: a Bloom level the faculty fixed for this slot (per-level question counts).
        Without it the level follows the CO the question maps to."""
        pool = pool or []
        band = band_for(marks)
        self._current_set = set_label
        self._avoid_now = set(avoid_topics or [])
        quota = bloom.cap_code(bloom_quota) if bloom_quota else None
        sig = self.signatures.get(slot_key) if slot_key else None
        target = quota or (sig or {}).get("bloom_code") or bloom.to_code(target_bloom)
        want_kind = (sig or {}).get("kind")
        want_numerical = "numer" in (q_type or "").lower() or want_kind == "numerical"
        used_here = self.set_topics.setdefault(set_label, set())
        avoid_texts = [p.get("question_text", "") for p in pool[-15:]]

        best_fallback = None
        ordered = self._ordered_topics(mod, set_label)
        # Look at the few least-used topics together so that an examiner-library question on a
        # slightly more used topic beats a generic template on the least-used one.
        window = ordered   # all topics are scored; reuse is penalised below
        pooled: List[Tuple[float, Dict[str, Any], SyllabusTopic, str]] = []
        stem_counts: Dict[str, int] = {}
        for p in pool:
            st = " ".join(_norm(p.get("question_text", "")).split()[:4])
            stem_counts[st] = stem_counts.get(st, 0) + 1
        set_heads = {instruction_head(r.get("question_text", "")) for r in self.records if r.get("set_label") == set_label}
        set_verbs = [bloom.keyword_of(r.get("question_text", "").split(". ")[-1]) or bloom.keyword_of(r.get("question_text", ""))
                     for r in self.records if r.get("set_label") == set_label and band_for(r.get("marks", 0)) == band]
        set_shingles: set = set()
        set_stories: List[set] = []
        for r in self.records:
            if r.get("set_label") == set_label:
                set_shingles |= _shingles(r.get("question_text", ""))
                if band_for(r.get("marks", 0)) >= 5:
                    set_stories.append(set(r.get("_story") or []))
        for rank, topic in enumerate(window):
            co = str(force_co).upper().replace(" ", "") if force_co else self.co_for(mod, topic, target_co, quota)
            # Bloom level: the faculty's per-level count when given, otherwise the CO's level (capped at L4)
            n_short = sum(1 for r in self.records if r.get("set_label") == set_label and band_for(r.get("marks", 0)) == 2)
            topic_target = quota or ((sig or {}).get("bloom_code") if sig else None) or self.slot_target(marks, target, co, n_short)

            cands: List[Dict[str, Any]] = []
            if rank == 0:
                cands += self._llm_candidates(mod, topic, marks, q_type, difficulty, topic_target, co, avoid_texts)
            if band != 2 or want_numerical:     # 2-mark questions stay simple unless a numerical was asked for
                cands += self._numerical_candidates(topic, band, f"{set_label}-{slot_key}")
            cands += self._library_candidates(topic, band)
            cands += self._scenario_candidates(topic, band, topic_target)
            if band != 2:
                cands += self._diagram_candidates(mod, topic, band, topic_target)
            cands += self._material_candidates(mod, topic, band, topic_target)
            cands += self._material_image_candidates(mod, topic, band, topic_target)
            cands += self._fact_candidates(mod, topic, band, topic_target)
            gen = self._generic_candidates(topic, band, topic_target)
            cands += gen
            if best_fallback is None and gen:
                best_fallback = (gen[0], topic, co)
            set_tpl = self.set_templates.get(set_label, {})
            for c in cands:
                code, _, _ = bloom.classify(c["question_text"], marks, c.get("kind", ""), intended=topic_target)
                c["_target"], c["_co"], c["_quota"] = topic_target, co, quota
                c["_set"] = set_label
                c["_alt_templates"] = sum(1 for x in gen if self.set_templates.get(set_label, {}).get(x.get("template"), 0) == 0) > 0
                d = bloom.distance(code, topic_target) if topic_target else 0
                # the right Bloom level outweighs everything except hard rules; then variety
                sc = c["priority"] * 2 + d * 120 + rank * 0.5 + self.topic_use.get(topic.key, 0) * 2
                if c.get("template_level") and c["template_level"] != topic_target:
                    sc += 8   # written for another level, even if its verbs are also listed at this one
                # Bloom must stay inside the CO's range and the L4 cap (the gate also rejects these)
                if not bloom.within_cap(code) or (not quota and not bloom.is_bloom_allowed_for_co(code, co, self.co_levels)):
                    sc += 100
                if quota and code != quota:
                    sc += 100
                # vary the question structure: a template already used is strongly discouraged
                if c.get("template"):
                    sc += 9 * self.template_use.get(c["template"], 0) + 30 * set_tpl.get(c["template"], 0)
                # 10-mark slots: prefer scenario, numerical-with-figure and diagram-based questions, but mix the kinds:
                # each question of the same kind already in this set makes the next one less likely
                kind_key = c.get("source") if c.get("source") in ("scenario", "diagram", "numerical") else "concept"
                same_kind_here = sum(1 for r in self.records if r.get("set_label") == set_label and band_for(r.get("marks", 0)) == band
                                     and (r.get("generation_source") if r.get("generation_source") in ("scenario", "diagram", "numerical") else "concept") == kind_key)
                sc += 7 * same_kind_here
                if match_kind:
                    sc += 0 if kind_key == match_kind else 150
                if avoid_topics and topic.key in avoid_topics:
                    sc += 200     # another part of the same Either/Or group is already on this topic
                if c.get("source") == "material":
                    sc -= 3 if band >= 5 else 1.5     # the faculty's own notes (formulas, problems, figures) come first
                if c.get("material_figure"):
                    # a figure from the faculty's own slides: at most one per set and band, so the paper stays varied
                    figs_here = sum(1 for r in self.records if r.get("set_label") == set_label and r.get("material_figure")
                                    and band_for(r.get("marks", 0)) == band)
                    sc += -2.5 if figs_here == 0 else 12 * figs_here
                if band == 10 and (c.get("figure") or c.get("source") in ("scenario", "diagram")):
                    sc -= 2.5
                elif band == 5 and c.get("source") == "diagram":
                    sc -= 1
                if sig and bloom.band(code) != bloom.band(sig.get("bloom_code")):
                    sc += 6
                if target == "L3" and band == 10 and c.get("kind") == "numerical":
                    sc -= 3
                if topic.key in used_here:
                    sc += 25  # the same topic again in this set reads as a similar question: only as a last resort
                if want_kind and c.get("kind") == want_kind:
                    sc -= 1.5
                if want_numerical and c.get("kind") == "numerical":
                    sc -= 8
                elif c.get("kind") == "numerical":
                    sc += 1.5  # numericals only where they suit the slot
                if re.search(r"hands-on|\blabs?\b|projects and datasets", topic.topic, re.I):
                    sc += 4    # lab activity is not a theory question topic
                if _norm(c["question_text"]) in self.used_concepts:
                    sc += 50
                # diagram questions share a fixed lead ("The figure shows the ... with two blocks marked P and Q") and
                # differ in the figure itself; their number is already limited by the kind-mix rule above
                is_diagram = c.get("source") == "diagram"
                if not is_diagram:
                    sc += 4 * stem_counts.get(" ".join(_norm(c["question_text"]).split()[:4]), 0)  # vary openings
                # the same long phrase (a task or situation) already in this set reads as a repeated question
                if not is_diagram and set_shingles and (_shingles(c["question_text"]) & set_shingles):
                    sc += 14
                # the same story (support tickets, taxi GPS data, ...) twice in one set reads as the same question
                if band >= 5 and set_stories:
                    st_ = story_stems(c["question_text"], topic.text)
                    if any(len(st_ & x) >= 2 for x in set_stories):
                        sc += 90
                # the same instruction ("Develop a step-by-step plan ...") twice in one set reads as the same question
                if not is_diagram and instruction_head(c["question_text"]) in set_heads:
                    sc += 25
                # vary the command verb among questions of the same size in a set (Apply, Construct, Model, Develop ...)
                kw = None
                for sent in re.split(r"(?<=[.?])\s+", c["question_text"]):
                    kw = bloom.keyword_of(sent)
                    if kw:
                        break
                sc += 20 * set_verbs.count(kw)
                # a topic already used for a question of this size anywhere in the paper (any set)
                sc += 40 * self.topic_band_use.get((topic.key, band), 0)
                pooled.append((sc, c, topic, co))
        ranked = sorted(pooled, key=lambda x: x[0])
        if sig:
            # Set equivalence: try candidates in the first set's Bloom band before anything else
            want_band = bloom.band(sig.get("bloom_code"))
            in_band = [x for x in ranked if bloom.band(bloom.classify(x[1]["question_text"], marks, x[1].get("kind", ""))[0]) == want_band]
            ranked = in_band + [x for x in ranked if x not in in_band]
        def _off_level(c_):
            tgt = c_.get("_quota") or c_.get("_target")
            if not tgt:
                return False
            got = bloom.classify(c_["question_text"], marks, c_.get("kind", ""), intended=tgt)[0]
            return got != tgt
        self._upcoming = [(c_, t_) for _, c_, t_, _ in ranked if not _off_level(c_)]
        for sc, cand, topic, co in ranked:
            if _off_level(cand):
                continue      # tried only after the relaxed pass below
            ok, why = self.gate(cand, mod, marks, pool, topic)
            if not ok:
                self.rejections.append({"module": mod.module_name, "topic": topic.topic, "text": cand["question_text"][:120],
                                        "reason": why, "source": cand["source"]})
                continue
            return self._accept(cand, mod, topic, marks, q_type, difficulty, target, co, set_label, slot_key, quota)
        # second pass: allow a question pattern to be reused rather than fall back to a weaker question
        for strict_level in (True,):   # off-level candidates never win here: the level-first search below goes first
            for sc, cand, topic, co in ranked:
                if strict_level and _off_level(cand):
                    continue
                if self.gate(cand, mod, marks, pool, topic, relaxed=True)[0]:
                    return self._accept(cand, mod, topic, marks, q_type, difficulty, target, co, set_label, slot_key, quota)
        # bounded: every candidate failed the gate; synthesize guaranteed distinct phrasing avoiding pool
        existing_texts = [p.get("question_text", "").strip().lower() for p in pool if p.get("question_text")]
        ch = re.sub(r"[^a-zA-Z]", "", set_label.replace("Set", "").strip()) if set_label else "A"
        set_offset = max(0, ord(ch.upper()[0]) - ord("A")) if ch else 0

        # Try alternative topics and candidate templates to find a distinct question
        found_distinct = None
        # the level this slot should have: the faculty's quota, else what the question's CO asks for
        want_lv = int((quota or self.slot_target(marks, target, force_co or target_co))[1])
        pooled_alts = []
        for offset_try in range(len(ordered)):
            rot_topic = ordered[(offset_try + set_offset) % len(ordered)]
            for ac in self._generic_candidates(rot_topic, band, target):
                pooled_alts.append((abs(int(ac.get("template_level", "L2")[1]) - want_lv), offset_try, ac, rot_topic))
        # When the faculty fixed this slot's level, the course plan's subtopics are tried as question subjects too
        # (after every topic), so later sets still find a new question AT that level instead of switching level.
        # The same holds for a 5/10-mark slot whose CO asks for Apply/Analyse: a subtopic at that level beats
        # dropping to an "Explain ..." (L2) question, which is too little for the marks.
        sub_level = quota
        if not sub_level and band >= 5:
            lv = self.slot_target(marks, target, force_co or target_co)
            sub_level = lv if int(lv[1]) >= 3 else None
        if sub_level:
            for offset_try, base in enumerate(ordered):
                subjects: List[str] = []
                for sub in base.subtopics[:6]:
                    # a long descriptive subtopic is read for the concepts it names
                    subjects += [sub] if len(sub.split()) <= 7 else concept_phrases(sub)
                if not base.subtopics and len(base.topic.split()) > 7:
                    subjects += concept_phrases(base.topic)
                for si, sub in enumerate(subjects[:8]):
                    if len(sub) < 3 or _norm(sub) == _norm(base.topic):
                        continue
                    sub_topic = SyllabusTopic(base.module_id, base.module_number, base.module_name, sub, [], 100 + si)
                    for ac in self._generic_candidates(sub_topic, band, sub_level):
                        if ac.get("template_level") == sub_level:
                            pooled_alts.append((0 if quota else abs(int(sub_level[1]) - want_lv),
                                                len(ordered) + offset_try, ac, sub_topic))
        # closest Bloom level first across ALL topics (a 10-mark Apply slot must not fall back to a Remember
        # question while another topic still offers an Apply one), then the usual topic rotation
        stories_here = [set(r.get("_story") or []) for r in self.records
                        if r.get("set_label") == set_label and band_for(r.get("marks", 0)) >= 5]
        def _story_clash(ac, tp):
            st_ = story_stems(ac["question_text"], tp.text)
            return int(any(len(st_ & x) >= 2 for x in stories_here))
        # a template already used in this set (e.g. "Describe X in detail ..." for 11(a) AND 11(b)) reads as the
        # same question twice: prefer another template at the same level first
        set_tpl_now = self.set_templates.get(set_label, {})
        pooled_alts.sort(key=lambda x: (x[0], set_tpl_now.get(x[2].get("template"), 0), _story_clash(x[2], x[3]),
                                        self.topic_band_use.get((x[3].key, band), 0), x[1]))
        # first pass: the full (relaxed) quality gate and the group's topics; second pass: uniqueness only
        first_pass = [(dict(ac, _co=force_co, _quota=quota, _target=quota or target, _set=set_label), rot_topic)
                      for _, _, ac, rot_topic in pooled_alts if not (avoid_topics and rot_topic.key in avoid_topics)]
        self._upcoming = first_pass
        for ac, rot_topic in first_pass:
            if self.gate(ac, mod, marks, pool, rot_topic, relaxed=True)[0]:
                found_distinct = (ac, rot_topic, str(force_co).upper().replace(" ", "") if force_co else self.co_for(mod, rot_topic, target_co))
                break
        second_pass = [] if found_distinct else [
            (ac, rot_topic) for _, _, ac, rot_topic in pooled_alts
            if ac["question_text"].strip().lower() not in existing_texts and _norm(ac["question_text"].strip()) not in self.used_concepts]
        for k_, (ac, rot_topic) in enumerate(second_pass):
            ac_txt = ac["question_text"].strip()
            if self.uniqueness and k_ % self.PREFETCH == 0:   # encode the next candidates in one batch
                from app.services.uniqueness import precompute_embeddings
                precompute_embeddings([a_["question_text"].strip() for a_, _ in second_pass[k_:k_ + self.PREFETCH]])
            is_d, _, _ = self.uniqueness.check_against_existing(ac_txt, pool) if self.uniqueness else (False, 0, None)
            if not is_d:
                found_distinct = (ac, rot_topic, str(force_co).upper().replace(" ", "") if force_co else self.co_for(mod, rot_topic, target_co))
                break

        if found_distinct:
            cand, topic, co = found_distinct
        else:
            # Generate variation with topic + set label to strictly avoid duplicate
            var_topic = ordered[set_offset % len(ordered)] if ordered else SyllabusTopic(mod.id, mod.module_number, mod.module_name, mod.module_name, [], 0)
            tp = _lower_first(_clean_topic_phrase(var_topic.topic))
            fb = {2: [f"What is {tp}?", f"Define {tp}.", f"Explain {tp} briefly."],
                  5: [f"Explain {tp} with a suitable example.", f"Illustrate {tp} with an example from {self.course_name}."],
                  10: [f"Explain {tp} with a neat labelled diagram, covering how it works and where it is used in {self.course_name}.",
                       f"Illustrate {tp} with a worked example, covering each stage and its limitations in practice."]}[band]
            fb_text = next((x for x in fb if _norm(x) not in self.used_concepts and x.strip().lower() not in existing_texts), fb[0])
            cand = {
                "id": f"gen:unique:{set_label}:{var_topic.key}",
                "question_text": fb_text,
                "kind": "explanation",
                "diagram_required": False,
                "answer_points": [var_topic.topic, "constraints", "applications"],
                "source": "template",
                "priority": 3
            }
            topic = var_topic
            co = (str(force_co).upper().replace(" ", "") if force_co else None) or target_co or f"CO{mod.module_number}"

        if quota:
            cand["_target"] = quota
        q = self._accept(cand, mod, topic, marks, q_type, difficulty, target, co, set_label, slot_key, quota)
        q["is_flagged"] = False
        return q

    def _accept(self, cand, mod, topic: SyllabusTopic, marks, q_type, difficulty, target, co, set_label, slot_key, quota=None):
        # Honest classification from the question's own command verbs (reference verb table);
        # the text is never rewritten to force a level.
        code, name, reason = bloom.classify(cand["question_text"], marks, cand.get("kind", ""),
                                            intended=quota or cand.get("_target"))
        co_level = self.co_ceiling(co)
        if not quota and (not bloom.is_bloom_allowed_for_co(code, co, self.co_levels) or not bloom.within_cap(code)):
            code, name, _ = bloom.clamp_bloom_for_co(code, co, self.co_levels)   # fallback path only
        co_desc = self.co_text.get(str(co).upper().replace(" ", ""), "")
        reason = (f"{reason} Mapped to {co} (CO level {co_level}"
                  + (f": \"{co_desc[:80]}\"" if co_desc else "") + ")."
                  + (f" Level {quota} set by faculty for this slot." if quota else ""))
        target = quota or self.slot_target(marks, target, co)
        self.used_texts.add(cand["id"])
        if cand.get("source") == "scenario":
            self.scenario_frames[set_label] = self.scenario_frames.get(set_label, 0) + 1
            for sit in [x for x in self._all_situations() if x in cand["question_text"]]:
                self.used_situations.add(sit)
        from .scenarios import TASKS as _TASKS
        for _, items in _TASKS:
            for task_text, _tags in items:
                if task_text in cand["question_text"]:
                    self.recent_tasks.append(task_text)
        if cand.get("template"):
            self.used_template_topics.add((cand["template"], topic.key))
            self.template_use[cand["template"]] = self.template_use.get(cand["template"], 0) + 1
            st = self.set_templates.setdefault(set_label, {})
            st[cand["template"]] = st.get(cand["template"], 0) + 1
        if cand.get("family"):
            self.used_families.add(cand["family"])
        self.used_concepts.add(_norm(cand["question_text"]))
        self.topic_use[topic.key] = self.topic_use.get(topic.key, 0) + 1
        tb = (topic.key, band_for(marks))
        self.topic_band_use[tb] = self.topic_band_use.get(tb, 0) + 1
        self.set_topics.setdefault(set_label, set()).add(topic.key)
        if slot_key and slot_key not in self.signatures:
            self.signatures[slot_key] = {"bloom_code": code, "kind": cand.get("kind")}
        q = {
            "question_text": cand["question_text"],
            "question_type": "numerical" if cand.get("kind") == "numerical" else q_type,
            "question_kind": cand.get("kind", "explanation"),
            "marks": marks,
            "module_name": mod.module_name,
            "topic": topic.topic if topic.topic.lower() not in GENERIC_LABELS else f"{topic.topic}: {topic.subtopics[0] if topic.subtopics else ''}".strip(": "),
            "co_level": co,
            "bloom_level": name,
            "bloom_code": code,
            "bloom_reason": reason,
            "target_bloom_code": target,
            "bloom_quota": quota,
            "difficulty": question_difficulty(difficulty, marks, code),
            "diagram_required": bool(cand.get("diagram_required")) or bool(re.search(r"diagram|\bsketch\b|\bdraw\b", cand["question_text"].lower())),
            "answer_points": cand.get("answer_points") or [],
            "keywords": list(dict.fromkeys((cand.get("llm_keywords") or []) + extract_keywords(
                cand["question_text"],
                [topic.topic] + topic.subtopics + [p for t in self.topics.get(mod.id, []) for p in [t.topic] + t.subtopics],
                cand.get("answer_points") or [])))[:8],
            "figure": cand.get("figure") if isinstance(cand.get("figure"), dict) else None,
            "co_level_code": co_level,
            "syllabus_reference": f"Module {mod.module_number}: {topic.topic}",
            "generation_source": cand.get("source"),
            "question_family": "diagram" if cand.get("material_figure") else
                               (cand.get("source") if cand.get("source") in ("scenario", "diagram", "numerical") else "concept"),
            # a figure from the faculty's uploaded material travels with the question (review page, PDF, DOCX)
            "diagram_svg": cand.get("diagram_svg"),
            "diagram_caption": cand.get("diagram_caption"),
            "material_figure": bool(cand.get("material_figure")),
            "set_label": set_label,
            "slot_key": slot_key,
            "_story": sorted(story_stems(cand["question_text"], topic.text)),
            "_topic_key": topic.key,
        }
        try:
            from app.services.diagram_generator import attach_diagram_if_relevant
            q = attach_diagram_if_relevant(q)
        except Exception:
            pass
        self.records.append(q)
        return q

    def generate_batch(self, mod, count: int, marks: int, q_type: str, difficulty: str, target_bloom, target_co,
                       set_label: str, slot_prefix: str, pool: List[Dict[str, Any]],
                       quotas: Optional[List[Optional[str]]] = None) -> List[Dict[str, Any]]:
        out = []
        local_pool = list(pool)
        for i in range(count):
            q = self.generate_one(mod, marks, q_type, difficulty, target_bloom, target_co, set_label,
                                  slot_key=f"{slot_prefix}:{i}", pool=local_pool,
                                  bloom_quota=(quotas[i] if quotas and i < len(quotas) else None))
            out.append(q)
            local_pool.append({"question_text": q["question_text"]})
        return out


def build_prompt(course, module_name, topic: SyllabusTopic, marks, q_type, difficulty, target_code, co, avoid, shots,
                 co_desc: str = "", material: Optional[Dict[str, Any]] = None):
    band = band_for(marks)
    guide = {
        2: "2 marks: define, state, list, or differentiate briefly. One focused question answerable in 3 to 4 lines.",
        5: "5 marks: explain, illustrate with an example, compare, or a short numerical. Answerable in about one page.",
        10: "10 marks: one substantial task (scenario, numerical with full working, diagram-based, or explanation with a neat labelled diagram). No parts (a)/(b).",
    }[band]
    system = (
        "You are an experienced university examiner in India setting an end-semester question paper. "
        "Write questions the way a senior faculty member would: precise, technical, grounded only in the given syllabus topic, "
        "answerable within the marks, using varied command words. Use British English. Never use the stems "
        "'Explain the importance of', 'Write a note on', 'Discuss in detail' or generic filler. Reply with JSON only."
    )
    user = {
        "course": course, "module": module_name, "topic": topic.topic, "subtopics": topic.subtopics,
        "marks": marks, "question_type": q_type, "difficulty": difficulty,
        "target_bloom_level": f"{target_code} {bloom.LEVELS.get(target_code, '')}" if target_code else "any suitable",
        "bloom_command_verbs_to_use": bloom.verbs_for(target_code or "L2"),
        "bloom_command_verbs_forbidden": bloom.verbs_for("L5", 10) + bloom.verbs_for("L6", 10),
        "course_outcome": co, "course_outcome_statement": co_desc or "", "marks_guidance": guide,
        "rules": [
            "Use only concepts from the topic and subtopics given; nothing outside the syllabus.",
            f"The question tests the course outcome given and must be at Bloom level {target_code or 'L2'} exactly: "
            "start with one of 'bloom_command_verbs_to_use'. Never use a forbidden verb (papers stop at L4 Analyse).",
            "Use exactly ONE command verb (Bloom keyword) in the whole question: a single instruction, no second "
            "sentence such as 'Give an example' or 'Justify', and no parts (a)/(b). Extra deliverables are phrased "
            "with 'with ...', 'including ...' or a gerund ('showing ...').",
            "Prefer a concrete situation (a realistic scenario, a small case, a dataset or system with given values) "
            "over a bare 'Explain X' when the marks are 5 or more.",
            "Set a numerical only when the topic is quantitative; give every value needed, keep numbers consistent "
            "and solvable by hand, and state what must be calculated.",
            "If the student must draw, say 'with a neat labelled diagram' and set diagram_required true. If the question "
            "gives a figure (graph, network, matrix, plot), describe it in 'figure' as structured data.",
            "keywords: 3 to 6 technical terms a correct answer must contain, taken from the topic and subtopics.",
            "Do not repeat or paraphrase any question in 'avoid'.",
        ] + ([
            "'course_material' is what the faculty taught for this topic (their own notes and slides). Read it first and "
            "ground the question in it: use its terminology, definitions, steps, types, examples and figures, so a "
            "student who studied these notes can answer. Nothing beyond the syllabus topic.",
            "When 'course_material' has a formula or a worked problem that fits the marks, build the question on it "
            "(new values for a numerical, never a copy of the solved example). When it lists steps, types, advantages or "
            "limitations, ask about those exact items rather than generic ones.",
            "When 'figures_in_notes' names a figure that fits, you may ask the student to draw and explain that figure "
            "('with a neat labelled diagram').",
            "Never quote the notes word for word and never mention 'the notes' or 'the slides' in the question.",
        ] if material else []),
        "avoid": avoid[-10:],
        "examples_of_good_style": shots,
        # the faculty's uploaded notes / slides for this topic, read before the question is written
        "course_material": material or None,
        "output_format": [{"question": "...", "type": "definition|explanation|comparison|application|numerical|scenario|derivation|algorithm|analysis",
                           "marks": marks, "module": module_name, "topic": topic.topic, "co": co,
                           "bloom_level": target_code or "L1..L4", "difficulty": difficulty, "diagram_required": False,
                           "figure": None, "keywords": ["..."], "expected_answer_points": ["..."]}],
        "return": "A JSON array with exactly 2 alternative questions.",
    }
    return system, json.dumps(user, ensure_ascii=False)
