"""
SHAP analysis of a submitted question paper.

WHAT IS EXPLAINED
-----------------
SHAP explains the predictions of two clearly defined evaluation models that run
inside SmartQP. It does NOT explain Gemini, and it does not interpret how the
questions were generated.

1. Paper Quality Model (paper level)
   Input: 13 features measured from the actual paper and its confirmed syllabus
   (module/topic/CO coverage, CO-Bloom alignment, Bloom mix, difficulty balance,
   marks, similarity, relevance, ...). Output: a quality score from 0 to 100.
2. Question Quality Model (question level)
   Input: 10 features measured for each question (syllabus overlap, Bloom level and
   CO fit, marks fit, length, similarity to other questions, ...). Output: 0 to 100.

HOW THE MODELS ARE DEFINED AND TRAINED
--------------------------------------
Each model is a scikit-learn GradientBoostingRegressor. Its training target is a
published examination rubric (RUBRIC_PAPER / RUBRIC_QUESTION below: weights and
ideal ranges per feature). Training inputs are a fixed, seeded sample of the
feature space (so the model and its explanations are reproducible), and the model
card in every report gives the held-out R^2 and MAE against the rubric. The rubric
score of the paper is reported next to the model prediction so a moderator can
see both.

HOW SHAP IS COMPUTED
--------------------
shap.TreeExplainer with interventional feature perturbation over a fixed
background sample of the training data. For every explanation SmartQP checks
additivity: base value + sum(SHAP values) must equal the model prediction (within
1e-6); the check result is stored in the report. If the `shap` package is not
installed, exact Shapley values are computed by full coalition enumeration over
the same background (identical definition, slower).
"""
from __future__ import annotations

import hashlib
import itertools
import json
import logging
import math
import os
import pickle
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from app.services.questions import bloom

logger = logging.getLogger("smartqp.shap")

MODEL_DIR = Path(__file__).resolve().parents[1] / "ml_models"
TRAIN_SAMPLES = 4000
BACKGROUND_SAMPLES = 150
SEED = 20261130

# ----------------------------------------------------------------------------- rubric
# (feature, label, weight, ideal description, scoring function value -> 0..1)
def _band(v, lo, hi, tol):
    """1 inside [lo, hi], falling linearly to 0 at distance tol outside."""
    if lo <= v <= hi:
        return 1.0
    d = lo - v if v < lo else v - hi
    return max(0.0, 1.0 - d / tol)


RUBRIC_PAPER = [
    ("module_coverage", "Module coverage", 12, "all syllabus modules examined (1.0)", lambda v: v),
    ("topic_coverage", "Topic coverage", 8, ">= 0.60 of syllabus topics touched", lambda v: min(1.0, v / 0.6)),
    ("co_coverage", "Course Outcome coverage", 10, "every CO assessed (1.0)", lambda v: v),
    ("co_bloom_alignment", "CO-Bloom alignment", 10, "every question within its CO's Bloom level (1.0)", lambda v: v),
    ("higher_order_share", "L3-L4 marks share", 10, "0.35-0.60 of marks at Apply/Analyse", lambda v: _band(v, 0.35, 0.60, 0.35)),
    ("above_l4_share", "Questions above L4", 6, "0 (papers stop at L4)", lambda v: max(0.0, 1.0 - 5 * v)),
    ("difficulty_balance", "Difficulty balance", 6, ">= 0.80 (normalised entropy of Easy/Medium/Hard)", lambda v: min(1.0, v / 0.8)),
    ("marks_total_match", "Marks total match", 6, "each set totals the paper marks (1.0)", lambda v: v),
    ("marks_bloom_fit", "Marks-Bloom fit", 8, "question demand suits its marks (1.0)", lambda v: v),
    ("max_similarity", "Highest question similarity", 6, "< 0.50 cosine", lambda v: 1.0 if v < 0.5 else max(0.0, 1 - (v - 0.5) / 0.4)),
    ("duplicate_rate", "Near-duplicate pairs", 4, "0 pairs at cosine >= 0.80", lambda v: max(0.0, 1.0 - 10 * v)),
    ("type_diversity", "Question-type diversity", 6, ">= 0.70 (normalised entropy of question kinds)", lambda v: min(1.0, v / 0.7)),
    ("syllabus_relevance", "Syllabus relevance", 8, "every question grounded in the syllabus (1.0)", lambda v: v),
]
RUBRIC_QUESTION = [
    ("syllabus_overlap", "Syllabus term overlap", 18, ">= 0.50 of distinctive terms from the module syllabus", lambda v: min(1.0, v / 0.5)),
    ("bloom_level", "Bloom level (1-6)", 6, "L2-L4", lambda v: _band(v, 2, 4, 2)),
    ("bloom_within_co", "Within CO Bloom level", 14, "1 (not above the CO's level)", lambda v: v),
    ("marks_bloom_fit", "Marks-Bloom fit", 12, "1 (demand suits marks)", lambda v: v),
    ("length_fit", "Length suits marks", 10, "1 (word count in band)", lambda v: v),
    ("command_clarity", "Clear command verb", 10, "1 (recognised Bloom verb)", lambda v: v),
    ("max_sim_same_set", "Similarity within set", 12, "< 0.50", lambda v: 1.0 if v < 0.5 else max(0.0, 1 - (v - 0.5) / 0.4)),
    ("max_sim_other_sets", "Similarity to other sets", 8, "< 0.60", lambda v: 1.0 if v < 0.6 else max(0.0, 1 - (v - 0.6) / 0.35)),
    ("data_completeness", "Numerical data given", 6, "1 (numerical questions state their data)", lambda v: v),
    ("diagram_consistency", "Figure consistency", 4, "1 (a referenced figure exists)", lambda v: v),
]
PAPER_FEATURES = [r[0] for r in RUBRIC_PAPER]
QUESTION_FEATURES = [r[0] for r in RUBRIC_QUESTION]


def rubric_score(rubric, x: Dict[str, float]) -> float:
    total = sum(r[2] for r in rubric)
    return 100.0 * sum(r[2] * float(r[4](float(x[r[0]]))) for r in rubric) / total


def _rubric_hash(rubric) -> str:
    probe = np.linspace(0, 1, 11)
    sig = json.dumps([[r[0], r[2], [round(r[4](float(v * (6 if r[0] == 'bloom_level' else 1))), 6) for v in probe]] for r in rubric])
    return hashlib.sha1(sig.encode()).hexdigest()[:10]


# ------------------------------------------------------------------ training samples
def _sample_paper_space(rng: np.random.Generator, n: int) -> np.ndarray:
    def mix(lo=0.0, hi=1.0, a=5, b=2):
        u = rng.uniform(lo, hi, n)
        bt = lo + (hi - lo) * rng.beta(a, b, n)
        return np.where(rng.random(n) < 0.5, u, bt)

    cols = {
        "module_coverage": mix(),
        "topic_coverage": mix(0, 1, 3, 3),
        "co_coverage": mix(),
        "co_bloom_alignment": mix(0, 1, 6, 1.5),
        "higher_order_share": mix(0, 1, 2.5, 3),
        "above_l4_share": np.where(rng.random(n) < 0.55, 0.0, rng.uniform(0, 0.6, n)),
        "difficulty_balance": mix(),
        "marks_total_match": np.where(rng.random(n) < 0.6, 1.0, rng.uniform(0.5, 1, n)),
        "marks_bloom_fit": mix(0, 1, 5, 2),
        "max_similarity": rng.uniform(0.05, 1.0, n),
        "duplicate_rate": np.where(rng.random(n) < 0.5, 0.0, rng.uniform(0, 0.25, n)),
        "type_diversity": mix(0, 1, 4, 2),
        "syllabus_relevance": mix(0, 1, 6, 1.5),
    }
    return np.column_stack([cols[f] for f in PAPER_FEATURES])


def _sample_question_space(rng: np.random.Generator, n: int) -> np.ndarray:
    cols = {
        "syllabus_overlap": np.where(rng.random(n) < 0.5, rng.uniform(0, 1, n), rng.beta(4, 3, n)),
        "bloom_level": rng.integers(1, 7, n).astype(float),
        "bloom_within_co": (rng.random(n) < 0.75).astype(float),
        "marks_bloom_fit": np.where(rng.random(n) < 0.7, 1.0, rng.choice([0.0, 0.5], n)),
        "length_fit": np.where(rng.random(n) < 0.7, 1.0, rng.uniform(0, 1, n)),
        "command_clarity": (rng.random(n) < 0.8).astype(float),
        "max_sim_same_set": rng.uniform(0, 1, n),
        "max_sim_other_sets": rng.uniform(0, 1, n),
        "data_completeness": (rng.random(n) < 0.85).astype(float),
        "diagram_consistency": (rng.random(n) < 0.9).astype(float),
    }
    return np.column_stack([cols[f] for f in QUESTION_FEATURES])


# ------------------------------------------------------------------------- models
class EvaluationModel:
    def __init__(self, name: str, rubric, features: List[str], sampler):
        self.name = name
        self.rubric = rubric
        self.features = features
        self.sampler = sampler
        self.version = f"{name}-v1-{_rubric_hash(rubric)}"
        self.model = None
        self.background = None
        self.metrics: Dict[str, Any] = {}

    def _label(self, X: np.ndarray) -> np.ndarray:
        return np.array([rubric_score(self.rubric, dict(zip(self.features, row))) for row in X])

    def load_or_train(self):
        if self.model is not None:
            return self
        path = MODEL_DIR / f"{self.version}.pkl"
        if path.exists():
            try:
                with open(path, "rb") as fh:
                    blob = pickle.load(fh)
                self.model, self.background, self.metrics = blob["model"], blob["background"], blob["metrics"]
                return self
            except Exception as e:  # corrupt or incompatible cache: retrain
                logger.warning("retraining %s: %s", self.version, e)
        from sklearn.ensemble import GradientBoostingRegressor
        from sklearn.metrics import mean_absolute_error, r2_score
        rng = np.random.default_rng(SEED)
        X = self.sampler(rng, TRAIN_SAMPLES)
        y = self._label(X)
        idx = rng.permutation(len(X))
        cut = int(0.8 * len(X))
        tr, te = idx[:cut], idx[cut:]
        model = GradientBoostingRegressor(n_estimators=350, max_depth=3, learning_rate=0.06, subsample=0.9,
                                          random_state=SEED)
        model.fit(X[tr], y[tr])
        pred = model.predict(X[te])
        self.metrics = {"r2_holdout": round(float(r2_score(y[te], pred)), 4),
                        "mae_holdout": round(float(mean_absolute_error(y[te], pred)), 3),
                        "train_rows": int(len(tr)), "test_rows": int(len(te)),
                        "trained_at": datetime.utcnow().isoformat(timespec="seconds") + "Z"}
        self.model = model
        self.background = X[tr][rng.choice(len(tr), BACKGROUND_SAMPLES, replace=False)]
        try:
            MODEL_DIR.mkdir(parents=True, exist_ok=True)
            with open(path, "wb") as fh:
                pickle.dump({"model": model, "background": self.background, "metrics": self.metrics}, fh)
        except Exception as e:
            logger.warning("could not cache model %s: %s", self.version, e)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        return np.clip(self.load_or_train().model.predict(X), 0, 100)

    def explain(self, X: np.ndarray) -> Tuple[np.ndarray, float, str]:
        """(shap_values [n, f], base_value, method). Raw model output (before clipping) is explained."""
        self.load_or_train()
        try:
            import shap  # noqa
            explainer = shap.TreeExplainer(self.model, data=self.background, feature_perturbation="interventional")
            sv = np.asarray(explainer.shap_values(X, check_additivity=False), dtype=float)
            base = float(np.ravel(explainer.expected_value)[0])
            method = f"shap.TreeExplainer (interventional, {len(self.background)} background rows), shap {shap.__version__}"
        except Exception as e:
            logger.info("shap package unavailable (%s); using exact enumeration", e)
            sv = np.vstack([exact_shapley(self.model.predict, x, self.background) for x in X])
            base = float(self.model.predict(self.background).mean())
            method = f"exact Shapley enumeration ({len(self.background)} background rows)"
        return sv, base, method

    def card(self) -> Dict[str, Any]:
        self.load_or_train()
        return {
            "name": self.name, "version": self.version, "algorithm": "GradientBoostingRegressor (scikit-learn), 350 trees, depth 3",
            "target": "0-100 quality score defined by the published rubric below",
            "training_data": f"{TRAIN_SAMPLES} seeded samples of the feature space (seed {SEED}), labelled by the rubric; 80/20 train/hold-out split",
            "metrics": self.metrics,
            "features": [{"name": r[0], "label": r[1], "weight": r[2], "ideal": r[3]} for r in self.rubric],
        }


def exact_shapley(f, x: np.ndarray, background: np.ndarray) -> np.ndarray:
    """Exact interventional Shapley values of f at x over a background set (2^M coalitions)."""
    M = len(x)
    cache: Dict[int, float] = {}

    def v(mask: int) -> float:
        if mask not in cache:
            Z = background.copy()
            for j in range(M):
                if mask >> j & 1:
                    Z[:, j] = x[j]
            cache[mask] = float(f(Z).mean())
        return cache[mask]

    phi = np.zeros(M)
    fact = [math.factorial(i) for i in range(M + 1)]
    for i in range(M):
        others = [j for j in range(M) if j != i]
        for r in range(M):
            w = fact[r] * fact[M - r - 1] / fact[M]
            for S in itertools.combinations(others, r):
                mask = sum(1 << j for j in S)
                phi[i] += w * (v(mask | (1 << i)) - v(mask))
    return phi


PAPER_MODEL = EvaluationModel("paper-quality", RUBRIC_PAPER, PAPER_FEATURES, _sample_paper_space)
QUESTION_MODEL = EvaluationModel("question-quality", RUBRIC_QUESTION, QUESTION_FEATURES, _sample_question_space)


# --------------------------------------------------------------- feature extraction
_STOP = set("""a an the of and or for to in on with by from as at is are be this that these those its it into using use
used which what why how when where between within under over any each your you their there such than then also both
main key one two three explain describe define state list name give write compare differentiate distinguish discuss
illustrate calculate compute find determine analyse analyze evaluate design develop justify neat labelled diagram marks
example suitable terms role purpose working show sketch draw following given apply examine identify outline consider team
question answer step steps marks""".split())


def _terms(s: str) -> set:
    out = set()
    for w in re.sub(r"[^a-z0-9 ]+", " ", (s or "").lower()).split():
        if len(w) > 2 and w not in _STOP:
            if len(w) > 4 and w.endswith("s") and not w.endswith("ss"):
                w = w[:-1]
            out.add(w[:6])
    return out


def _entropy_norm(counts: List[int], k: int) -> float:
    tot = sum(counts)
    if tot == 0 or k <= 1:
        return 0.0
    ps = [c / tot for c in counts if c]
    return float(-sum(p * math.log(p) for p in ps) / math.log(k))


def _similarity_matrix(texts: List[str]) -> np.ndarray:
    if len(texts) < 2:
        return np.zeros((len(texts), len(texts)))
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english")
    try:
        M = vec.fit_transform(texts)
    except ValueError:
        return np.zeros((len(texts), len(texts)))
    S = cosine_similarity(M)
    np.fill_diagonal(S, 0.0)
    return S


def _band_of(marks: int) -> int:
    return 2 if marks <= 3 else (5 if marks <= 7 else 10)


LENGTH_BAND = {2: (5, 40), 5: (10, 80), 10: (15, 140)}
FIT = {2: {1: 1.0, 2: 1.0, 3: 0.5, 4: 0.0, 5: 0.0, 6: 0.0},
       5: {1: 0.0, 2: 1.0, 3: 1.0, 4: 1.0, 5: 0.5, 6: 0.5},
       10: {1: 0.0, 2: 0.5, 3: 1.0, 4: 1.0, 5: 0.5, 6: 0.5}}


def _syllabus(subject) -> Dict[str, Any]:
    mods, topics = [], []
    if subject is not None:
        for m in subject.modules:
            if m.is_included is False:
                continue
            tree = []
            if m.topic_tree_json:
                try:
                    tree = [t for t in json.loads(m.topic_tree_json) if t.get("topic")]
                except Exception:
                    tree = []
            if not tree and m.topics:
                tree = [{"topic": p.strip(" ."), "subtopics": []} for p in re.split(r";|\n", m.topics) if len(p.strip()) > 2]
            vocab = _terms(m.module_name)
            for t in tree:
                vocab |= _terms(t["topic"] + " " + " ".join(t.get("subtopics") or []))
                topics.append({"module_id": m.id, "module": m.module_name, "topic": t["topic"],
                               "terms": _terms(t["topic"] + " " + " ".join(t.get("subtopics") or []))})
            mods.append({"id": m.id, "number": m.module_number, "name": m.module_name, "vocab": vocab,
                         "cos": [c.strip().upper() for c in (m.co_mapping or "").split(",") if c.strip()]})
    cos = []
    raw = getattr(subject, "co_definitions", None) if subject is not None else None
    if raw:
        try:
            data = json.loads(raw)
            cos = [{"code": str(c.get("code", "")).upper().replace(" ", ""), "description": c.get("description", "")}
                   for c in data if isinstance(c, dict) and c.get("code")]
        except Exception:
            cos = [{"code": m.group(1).upper().replace(" ", ""), "description": m.group(2)}
                   for m in re.finditer(r"(CO\s*\d+)\s*[:\-.)]\s*([^\n]+)", raw, re.I)]
    if not cos:
        codes = sorted({c for m in mods for c in m["cos"]}, key=lambda c: int(re.sub(r"\D", "", c) or 0))
        cos = [{"code": c, "description": ""} for c in codes]
    return {"modules": mods, "topics": topics, "cos": cos, "co_levels": bloom.co_levels_from_cos(cos)}


def _question_records(paper) -> List[Dict[str, Any]]:
    out = []
    for s in sorted(paper.sets, key=lambda s: s.set_label):
        for q in s.questions:
            code = bloom.to_code(q.bloom_code) or bloom.to_code(q.bloom_level) or bloom.classify(q.question_text, q.marks, q.question_kind or "")[0]
            out.append({"id": q.id, "set": s.set_label, "number": q.question_number, "label": q.sub_question_label or "",
                        "text": q.question_text or "", "marks": int(q.marks or 0), "module_id": q.module_id,
                        "module": q.module_name, "co": (q.co_level or "").upper().replace(" ", ""), "bloom": code,
                        "difficulty": (q.difficulty or "Medium").title(), "kind": (q.question_kind or q.question_type or "").lower(),
                        "has_diagram": bool(q.diagram_svg), "choice_group": q.choice_group,
                        "is_internal_choice": bool(q.is_internal_choice)})
    return out


def extract_features(paper) -> Dict[str, Any]:
    """Measures every model feature from the stored paper and its syllabus. Returns features plus evidence."""
    syl = _syllabus(paper.subject)
    qs = _question_records(paper)
    texts = [q["text"] for q in qs]
    S = _similarity_matrix(texts)
    n = len(qs)

    # --- question-level features
    qfeat = []
    for i, q in enumerate(qs):
        mod = next((m for m in syl["modules"] if m["id"] == q["module_id"]), None) or \
            next((m for m in syl["modules"] if m["name"] == q["module"]), None)
        qt = _terms(q["text"])
        vocab = mod["vocab"] if mod else set().union(*[m["vocab"] for m in syl["modules"]]) if syl["modules"] else set()
        overlap = len(qt & vocab) / len(qt) if qt else 0.0
        lvl = int(q["bloom"][1]) if q["bloom"] else 2
        within = 1.0 if bloom.is_bloom_allowed_for_co(q["bloom"], q["co"] or None, syl["co_levels"]) and lvl <= bloom.max_paper_level() else 0.0
        band = _band_of(q["marks"])
        words = len(q["text"].split())
        lo, hi = LENGTH_BAND[band]
        length_fit = 1.0 if lo <= words <= hi else max(0.0, 1 - (lo - words if words < lo else words - hi) / max(lo, 20))
        same = [j for j in range(n) if j != i and qs[j]["set"] == q["set"] and not (
            q["choice_group"] is not None and qs[j]["choice_group"] == q["choice_group"] and q["is_internal_choice"])]
        other = [j for j in range(n) if qs[j]["set"] != q["set"]]
        cls_code, _, _ = bloom.classify(q["text"], q["marks"], q["kind"])
        verb_hit = any(re.search(p, q["text"].lower()) for _, p in bloom._VERBS)
        numerical = q["kind"] == "numerical" or bool(re.search(r"\b(calculate|compute|find the value|solve)\b", q["text"], re.I))
        data_ok = 1.0 if not numerical else (1.0 if len(re.findall(r"\d+(?:\.\d+)?", q["text"])) >= 2 else 0.0)
        refers_fig = bool(re.search(r"(shown in|given in|refer to) (the )?(figure|fig\.|graph|diagram)|as plotted", q["text"], re.I))
        diag_ok = 0.0 if refers_fig and not q["has_diagram"] else 1.0
        qfeat.append({
            "syllabus_overlap": round(overlap, 4), "bloom_level": float(lvl), "bloom_within_co": within,
            "marks_bloom_fit": FIT[band].get(lvl, 0.0), "length_fit": round(length_fit, 4),
            "command_clarity": 1.0 if verb_hit else 0.0,
            "max_sim_same_set": round(float(S[i, same].max()) if same else 0.0, 4),
            "max_sim_other_sets": round(float(S[i, other].max()) if other else 0.0, 4),
            "data_completeness": data_ok, "diagram_consistency": diag_ok,
        })
        q["classified_bloom"] = cls_code
        q["co_level"] = bloom.co_max_code(q["co"] or None, syl["co_levels"])

    # --- paper-level features (averaged over sets where per-set)
    sets = sorted({q["set"] for q in qs})
    mod_ids = {m["id"] for m in syl["modules"]}
    per_set_mod_cov, per_set_marks = [], []
    for s in sets:
        sq = [q for q in qs if q["set"] == s]
        covered = {q["module_id"] for q in sq} | {m["id"] for m in syl["modules"] if m["name"] in {q["module"] for q in sq}}
        per_set_mod_cov.append(len(covered & mod_ids) / len(mod_ids) if mod_ids else 1.0)
        # internal choice: count one alternative per choice group. Two layouts exist:
        #   (a) OR (b) inside one question number -> an alternative is one sub-part;
        #   pair style, EITHER Q11 (a)+(b) OR Q12 (a)+(b) -> an alternative is a whole question number.
        group_nos = defaultdict(set)
        for q in sq:
            if q["is_internal_choice"] and q["choice_group"] is not None:
                group_nos[q["choice_group"]].add(q["number"])
        first_no, seen_g, tot = {}, set(), 0
        for q in sq:
            g = q["choice_group"] if q["is_internal_choice"] else None
            if g is not None:
                if len(group_nos[g]) > 1:
                    first_no.setdefault(g, q["number"])
                    if q["number"] != first_no[g]:
                        continue
                else:
                    if g in seen_g:
                        continue
                    seen_g.add(g)
            tot += q["marks"]
        target = paper.total_marks or tot or 1
        per_set_marks.append(max(0.0, 1 - abs(tot - target) / target))
    all_terms = [_terms(t) for t in texts]
    topics_hit = [t for t in syl["topics"] if t["terms"] and any(len(t["terms"] & at) >= max(1, min(2, len(t["terms"]))) for at in all_terms)]
    topic_cov = len(topics_hit) / len(syl["topics"]) if syl["topics"] else 1.0
    co_codes = [c["code"] for c in syl["cos"]]
    co_hit = {q["co"] for q in qs if q["co"]}
    co_cov = len(set(co_codes) & co_hit) / len(co_codes) if co_codes else (1.0 if co_hit else 0.0)
    tot_marks = sum(q["marks"] for q in qs) or 1
    hot = sum(q["marks"] for q in qs if q["bloom"] in ("L3", "L4")) / tot_marks
    above = sum(1 for q in qs if q["bloom"] and int(q["bloom"][1]) > 4) / (n or 1)
    diff = Counter(q["difficulty"] for q in qs if q["difficulty"] in ("Easy", "Medium", "Hard"))
    kinds = Counter(q["kind"] or "other" for q in qs)
    iu = np.triu_indices(n, 1)
    pair_sims = S[iu] if n > 1 else np.array([])
    dup_pairs = [(int(a), int(b), float(S[a, b])) for a, b in zip(*iu) if S[a, b] >= 0.8] if n > 1 else []
    paper_feat = {
        "module_coverage": round(float(np.mean(per_set_mod_cov)) if per_set_mod_cov else 0.0, 4),
        "topic_coverage": round(topic_cov, 4),
        "co_coverage": round(co_cov, 4),
        "co_bloom_alignment": round(float(np.mean([f["bloom_within_co"] for f in qfeat])) if qfeat else 0.0, 4),
        "higher_order_share": round(hot, 4),
        "above_l4_share": round(above, 4),
        "difficulty_balance": round(_entropy_norm(list(diff.values()), 3), 4),
        "marks_total_match": round(float(np.mean(per_set_marks)) if per_set_marks else 0.0, 4),
        "marks_bloom_fit": round(float(np.mean([f["marks_bloom_fit"] for f in qfeat])) if qfeat else 0.0, 4),
        "max_similarity": round(float(pair_sims.max()) if len(pair_sims) else 0.0, 4),
        "duplicate_rate": round(len(dup_pairs) / len(pair_sims) if len(pair_sims) else 0.0, 4),
        # normalised by the larger of the kinds present and min(5, n), so it stays within 0..1
        "type_diversity": round(min(1.0, _entropy_norm(list(kinds.values()), max(len(kinds), min(5, n), 2))), 4),
        "syllabus_relevance": round(float(np.mean([1.0 if f["syllabus_overlap"] >= 0.3 else f["syllabus_overlap"] / 0.3 for f in qfeat])) if qfeat else 0.0, 4),
    }
    evidence = {
        "syllabus": syl, "questions": qs, "question_features": qfeat, "dup_pairs": dup_pairs,
        "topics_hit": topics_hit, "difficulty_counts": dict(diff), "kind_counts": dict(kinds),
        "per_set_module_coverage": dict(zip(sets, [round(x, 3) for x in per_set_mod_cov])),
        "per_set_marks_match": dict(zip(sets, [round(x, 3) for x in per_set_marks])),
    }
    return {"paper": paper_feat, "evidence": evidence}


# ---------------------------------------------------------------- report building
def _explain(model: EvaluationModel, rows: List[Dict[str, float]]) -> Dict[str, Any]:
    X = np.array([[r[f] for f in model.features] for r in rows], dtype=float)
    raw = model.load_or_train().model.predict(X)
    sv, base, method = model.explain(X)
    gaps = np.abs(base + sv.sum(axis=1) - raw)
    return {"X": X, "raw": raw, "pred": np.clip(raw, 0, 100), "shap": sv, "base": base, "method": method,
            "additivity_max_error": float(gaps.max()) if len(gaps) else 0.0}


def _fmt_feature(name: str, v: float) -> str:
    if name == "bloom_level":
        return f"L{int(v)}"
    if name in ("bloom_within_co", "command_clarity", "data_completeness", "diagram_consistency"):
        return "yes" if v >= 0.5 else "no"
    return f"{v:.2f}"


def _recommendations(paper, feats: Dict[str, float], ev: Dict[str, Any], paper_shap: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    recs: List[Dict[str, Any]] = []
    syl, qs = ev["syllabus"], ev["questions"]

    def add(severity, area, message, detail=None):
        recs.append({"severity": severity, "area": area, "message": message, "detail": detail or []})

    # missing modules per set
    for s, cov in ev["per_set_module_coverage"].items():
        if cov < 1.0 and syl["modules"]:
            present = {q["module_id"] for q in qs if q["set"] == s} | {m["id"] for m in syl["modules"] if m["name"] in {q["module"] for q in qs if q["set"] == s}}
            missing = [f"Module {m['number']}: {m['name']}" for m in syl["modules"] if m["id"] not in present]
            if missing:
                add("high", "Syllabus coverage", f"{s} does not examine {len(missing)} module(s).", missing)
    # missing topics
    hit = {(t["module"], t["topic"]) for t in ev["topics_hit"]}
    missing_topics = [f"{t['module']}: {t['topic']}" for t in syl["topics"] if (t["module"], t["topic"]) not in hit]
    if missing_topics and feats["topic_coverage"] < 0.6:
        add("medium", "Topic coverage", f"{len(missing_topics)} of {len(syl['topics'])} syllabus topics are not touched by any question.",
            missing_topics[:15])
    # COs
    co_hit = {q["co"] for q in qs if q["co"]}
    missing_cos = [f"{c['code']}: {c['description'][:90]}" for c in syl["cos"] if c["code"] not in co_hit]
    if missing_cos:
        add("high", "Course Outcomes", f"{len(missing_cos)} Course Outcome(s) are not assessed.", missing_cos)
    # CO-Bloom alignment
    bad = [q for q, f in zip(qs, ev["question_features"]) if f["bloom_within_co"] < 0.5]
    if bad:
        add("high", "CO-Bloom alignment", f"{len(bad)} question(s) test a Bloom level above their Course Outcome's level.",
            [f"{q['set']} Q{q['number']}{q['label']}: {q['bloom']} on {q['co'] or 'no CO'} (CO level {q['co_level']})" for q in bad[:10]])
    # Bloom balance
    bc = Counter(q["bloom"] for q in qs)
    dist = ", ".join(f"{k}: {bc.get(k, 0)}" for k in ("L1", "L2", "L3", "L4", "L5", "L6") if bc.get(k))
    if feats["higher_order_share"] < 0.35:
        low_co = defaultdict(int)
        for q in qs:
            if int(q["co_level"][1]) <= 2:
                low_co[q["co"] or "unmapped"] += q["marks"]
        detail = [dist]
        if low_co:
            detail.append("Bloom levels follow the CO: " + ", ".join(f"{k} ({v} marks)" for k, v in sorted(low_co.items()))
                          + " are L1-L2 outcomes. Map more questions to Apply/Analyse COs ("
                          + ", ".join(k for k, v in syl["co_levels"].items() if v in ("L3", "L4")) + ") to raise the share.")
        add("medium", "Bloom distribution", f"Only {feats['higher_order_share'] * 100:.0f}% of marks are at L3-L4 (Apply/Analyse); aim for 35-60%.", detail)
    elif feats["higher_order_share"] > 0.6:
        add("medium", "Bloom distribution", f"{feats['higher_order_share'] * 100:.0f}% of marks are at L3-L4; recall and understanding (L1-L2) are under-represented.", [dist])
    if feats["above_l4_share"] > 0:
        add("high", "Bloom cap", "Some questions are classified above L4 (Evaluate/Create); SmartQP papers stop at L4.",
            [f"{q['set']} Q{q['number']}{q['label']}: {q['bloom']}" for q in qs if q["bloom"] and int(q["bloom"][1]) > 4][:10])
    # difficulty
    if feats["difficulty_balance"] < 0.6:
        add("medium", "Difficulty balance", "Difficulty levels are imbalanced.",
            [", ".join(f"{k}: {v}" for k, v in ev["difficulty_counts"].items()) or "no difficulty tags"])
    # marks
    for s, mm in ev["per_set_marks_match"].items():
        if mm < 0.999:
            add("high", "Marks", f"{s} does not add up to the paper's total of {paper.total_marks} marks.")
    misfit = [q for q, f in zip(qs, ev["question_features"]) if f["marks_bloom_fit"] < 0.5]
    if misfit:
        add("low", "Marks vs demand", f"{len(misfit)} question(s) ask for too little or too much for their marks.",
            [f"{q['set']} Q{q['number']}{q['label']} ({q['marks']} marks, {q['bloom']}): {q['text'][:80]}" for q in misfit[:8]])
    # repetition
    if ev["dup_pairs"]:
        add("high", "Repeated questions", f"{len(ev['dup_pairs'])} pair(s) of questions are near-duplicates (cosine >= 0.80).",
            [f"{qs[a]['set']} Q{qs[a]['number']}{qs[a]['label']} ~ {qs[b]['set']} Q{qs[b]['number']}{qs[b]['label']} ({s:.2f})"
             for a, b, s in sorted(ev["dup_pairs"], key=lambda x: -x[2])[:10]])
    # relevance
    weak = [q for q, f in zip(qs, ev["question_features"]) if f["syllabus_overlap"] < 0.2]
    if weak:
        add("medium", "Syllabus relevance", f"{len(weak)} question(s) share few terms with their module's syllabus.",
            [f"{q['set']} Q{q['number']}{q['label']}: {q['text'][:90]}" for q in weak[:8]])
    if feats["type_diversity"] < 0.5:
        add("low", "Question diversity", "Most questions are of the same kind; mix definitions, explanations, numericals, scenarios and analysis.",
            [", ".join(f"{k}: {v}" for k, v in ev["kind_counts"].items())])
    # model-driven: biggest negative contributions
    for c in sorted(paper_shap, key=lambda c: c["shap"])[:3]:
        if c["shap"] < -1.0:
            add("info", "Model explanation", f"'{c['label']}' lowers the predicted score by {abs(c['shap']):.1f} points "
                f"(value {c['display']}, ideal {c['ideal']}).")
    order = {"high": 0, "medium": 1, "low": 2, "info": 3}
    return sorted(recs, key=lambda r: order[r["severity"]])


def build_report(paper, revision=None) -> Dict[str, Any]:
    fx = extract_features(paper)
    feats, ev = fx["paper"], fx["evidence"]
    qs, qfeat = ev["questions"], ev["question_features"]

    pe = _explain(PAPER_MODEL, [feats])
    paper_contrib = []
    for j, r in enumerate(RUBRIC_PAPER):
        v = float(pe["X"][0, j])
        paper_contrib.append({"feature": r[0], "label": r[1], "value": round(v, 4), "display": _fmt_feature(r[0], v),
                              "ideal": r[3], "weight": r[2], "rubric_subscore": round(float(r[4](v)), 4),
                              "shap": round(float(pe["shap"][0, j]), 4)})
    paper_contrib.sort(key=lambda c: -abs(c["shap"]))

    question_rows = []
    summary = {f: [] for f in QUESTION_FEATURES}
    q_meta = {"base": None, "method": "", "additivity_max_error": 0.0}
    if qs:
        qe = _explain(QUESTION_MODEL, qfeat)
        q_meta = {"base": round(qe["base"], 4), "method": qe["method"], "additivity_max_error": qe["additivity_max_error"]}
        ranges = {f: (min(r[f] for r in qfeat), max(r[f] for r in qfeat)) for f in QUESTION_FEATURES}
        for i, (q, f) in enumerate(zip(qs, qfeat)):
            contribs = []
            for j, rr in enumerate(RUBRIC_QUESTION):
                sv = float(qe["shap"][i, j])
                contribs.append({"feature": rr[0], "label": rr[1], "value": f[rr[0]], "display": _fmt_feature(rr[0], f[rr[0]]),
                                 "shap": round(sv, 4)})
                lo, hi = ranges[rr[0]]
                summary[rr[0]].append({"shap": round(sv, 4), "value_norm": round((f[rr[0]] - lo) / (hi - lo), 4) if hi > lo else 0.5,
                                       "question_id": q["id"]})
            contribs.sort(key=lambda c: -abs(c["shap"]))
            question_rows.append({
                "question_id": q["id"], "set": q["set"], "number": q["number"], "label": q["label"], "text": q["text"],
                "marks": q["marks"], "module": q["module"], "co": q["co"], "co_level": q["co_level"], "bloom": q["bloom"],
                "difficulty": q["difficulty"], "kind": q["kind"],
                "predicted_score": round(float(qe["pred"][i]), 2),
                "rubric_score": round(rubric_score(RUBRIC_QUESTION, f), 2),
                "contributions": contribs,
            })
    summary_plot = [{"feature": rr[0], "label": rr[1], "mean_abs_shap": round(float(np.mean([abs(p["shap"]) for p in summary[rr[0]]])) if summary[rr[0]] else 0.0, 4),
                     "points": summary[rr[0]]} for rr in RUBRIC_QUESTION]
    summary_plot.sort(key=lambda r: -r["mean_abs_shap"])

    syl = ev["syllabus"]
    mod_counts = Counter(q["module"] for q in qs)
    co_marks = defaultdict(int)
    for q in qs:
        co_marks[q["co"] or "Unmapped"] += q["marks"]
    bloom_marks = defaultdict(int)
    for q in qs:
        bloom_marks[q["bloom"] or "?"] += q["marks"]
    marks_dist = Counter(q["marks"] for q in qs)

    report = {
        "schema": "smartqp.shap_report.v1",
        "generated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "paper": {"id": paper.id, "title": paper.title, "course": paper.subject.subject_name if paper.subject else "",
                  "course_code": paper.subject.subject_code if paper.subject else "", "total_marks": paper.total_marks,
                  "num_sets": paper.num_sets, "status": paper.current_status, "faculty": paper.faculty_name},
        "revision": {"id": revision.id if revision else None, "version_number": revision.version_number if revision else None,
                     "created_at": revision.created_at.isoformat() if revision else None,
                     "note": "Analysis of the paper content stored at the time of analysis (latest revision)."},
        "scope_statement": (
            "These SHAP values explain the predictions of SmartQP's Paper Quality Model and Question Quality Model "
            "(gradient-boosted regressors trained to reproduce a published examination rubric) from features measured "
            "on this paper. They do not explain Gemini's reasoning or how the questions were generated, and the scores "
            "are model estimates for moderator guidance, not verified measurements of paper quality."),
        "overall": {
            "predicted_score": round(float(pe["pred"][0]), 2),
            "rubric_score": round(rubric_score(RUBRIC_PAPER, feats), 2),
            "base_value": round(pe["base"], 4),
            "shap_sum": round(float(pe["shap"][0].sum()), 4),
            "additivity_max_error": pe["additivity_max_error"],
            "method": pe["method"],
            "grade": _grade(float(pe["pred"][0])),
        },
        "paper_features": paper_contrib,
        "question_explanations": question_rows,
        "question_model": q_meta,
        "summary_plot": summary_plot,
        "distributions": {
            "modules": [{"module": f"M{m['number']}: {m['name']}", "questions": mod_counts.get(m["name"], 0)} for m in syl["modules"]],
            "course_outcomes": [{"co": c, "marks": v, "level": bloom.co_max_code(c if c != "Unmapped" else None, syl["co_levels"])}
                                for c, v in sorted(co_marks.items(), key=lambda kv: (len(kv[0]), kv[0]))],
            "bloom_marks": [{"level": k, "marks": bloom_marks.get(k, 0)} for k in ("L1", "L2", "L3", "L4", "L5", "L6") if bloom_marks.get(k)],
            "difficulty": ev["difficulty_counts"],
            "question_kinds": ev["kind_counts"],
            "marks": [{"marks": k, "questions": v} for k, v in sorted(marks_dist.items())],
            "co_levels": syl["co_levels"],
        },
        "coverage": {"topics_total": len(syl["topics"]), "topics_covered": len(ev["topics_hit"]),
                     "modules_total": len(syl["modules"]), "cos_total": len(syl["cos"]),
                     "per_set_module_coverage": ev["per_set_module_coverage"]},
        "model_cards": [PAPER_MODEL.card(), QUESTION_MODEL.card()],
    }
    report["recommendations"] = _recommendations(paper, feats, ev, paper_contrib)
    return report


def _grade(score: float) -> str:
    return "Excellent" if score >= 85 else "Good" if score >= 70 else "Needs improvement" if score >= 55 else "Poor"


# ---------------------------------------------------------------------- PDF export
def report_pdf(report: Dict[str, Any]) -> bytes:
    from io import BytesIO
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.graphics.shapes import Drawing, Rect, String, Line
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
    from xml.sax.saxutils import escape

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"SHAP Analysis - Paper {report['paper']['id']}")
    ss = getSampleStyleSheet()
    H1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=16, spaceAfter=4)
    H2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=4)
    B = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9, leading=12)
    SM = ParagraphStyle("sm", parent=B, fontSize=8, leading=10, textColor=colors.HexColor("#475569"))
    POS, NEG = colors.HexColor("#2563eb"), colors.HexColor("#ea580c")  # blue raises, orange lowers (CVD-safe)
    W = A4[0] - 32 * mm
    P = lambda t, s=B: Paragraph(escape(str(t)), s)

    def shap_bars(items, width=W, label_w=150, title=""):
        rows = len(items)
        h = 18 * rows + 30
        d = Drawing(width, h)
        mx = max([abs(i["shap"]) for i in items] + [1e-6])
        x0 = label_w + (width - label_w - 60) / 2
        half = (width - label_w - 60) / 2
        d.add(Line(x0, 10, x0, h - 14, strokeColor=colors.HexColor("#94a3b8")))
        if title:
            d.add(String(0, h - 10, title, fontSize=8, fillColor=colors.HexColor("#475569")))
        for k, it in enumerate(items):
            y = h - 30 - k * 18
            w = it["shap"] / mx * half
            d.add(Rect(min(x0, x0 + w), y, abs(w), 11, fillColor=POS if it["shap"] >= 0 else NEG, strokeColor=None))
            d.add(String(0, y + 2, f"{it['label'][:34]} = {it['display']}", fontSize=7.5))
            d.add(String(x0 + w + (4 if w >= 0 else -4), y + 2, f"{it['shap']:+.2f}", fontSize=7.5,
                         textAnchor="start" if w >= 0 else "end"))
        return d

    def simple_bars(pairs, width=W / 2 - 6, color="#2563eb", title=""):
        h = 16 * len(pairs) + 24
        d = Drawing(width, h)
        mx = max([v for _, v in pairs] + [1])
        d.add(String(0, h - 10, title, fontSize=8.5, fillColor=colors.HexColor("#1e293b")))
        for k, (lab, v) in enumerate(pairs):
            y = h - 26 - k * 16
            bw = (width - 110) * v / mx
            d.add(String(0, y + 2, str(lab)[:22], fontSize=7.5))
            d.add(Rect(90, y, bw, 10, fillColor=colors.HexColor(color), strokeColor=None))
            d.add(String(94 + bw, y + 2, str(v), fontSize=7.5))
        return d

    o, p = report["overall"], report["paper"]
    story = [P("SmartQP - SHAP Analysis Report", H1),
             P(f"{p['title']}  |  {p['course_code']} {p['course']}  |  Paper ID {p['id']}  |  Revision "
               f"{report['revision']['version_number'] or '-'} (ID {report['revision']['id'] or '-'})  |  Generated {report['generated_at']}", SM),
             Spacer(1, 6), P(report["scope_statement"], SM), Spacer(1, 8)]
    t = Table([["Predicted quality (model)", "Rubric score", "Base value", "Grade"],
               [f"{o['predicted_score']:.1f} / 100", f"{o['rubric_score']:.1f} / 100", f"{o['base_value']:.2f}", o["grade"]]],
              colWidths=[W / 4] * 4)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")), ("FONTSIZE", (0, 0), (-1, -1), 9),
                           ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")), ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold")]))
    story += [t, Spacer(1, 4),
              P(f"Explanation method: {o['method']}. Additivity check: base value + sum of SHAP values = prediction "
                f"(max error {o['additivity_max_error']:.2e}).", SM)]

    story += [P("Feature importance for this paper (SHAP)", H2),
              shap_bars(report["paper_features"], title="Blue (+) raises the predicted score, orange (-) lowers it (points out of 100)")]
    rows = [["Feature", "Value", "Ideal", "Weight", "Sub-score", "SHAP"]] + [
        [P(c["label"], SM), c["display"], P(c["ideal"], SM), c["weight"], f"{c['rubric_subscore']:.2f}", f"{c['shap']:+.2f}"]
        for c in report["paper_features"]]
    ft = Table(rows, colWidths=[W * 0.25, W * 0.09, W * 0.38, W * 0.08, W * 0.1, W * 0.1], repeatRows=1)
    ft.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")), ("FONTSIZE", (0, 0), (-1, -1), 8),
                            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story += [Spacer(1, 6), ft]

    dist = report["distributions"]
    pair = Table([[simple_bars([(b["level"], b["marks"]) for b in dist["bloom_marks"]], title="Marks by Bloom level"),
                   simple_bars([(c["co"], c["marks"]) for c in dist["course_outcomes"]], color="#7c3aed", title="Marks by Course Outcome")],
                  [simple_bars([(m["module"], m["questions"]) for m in dist["modules"]], color="#0891b2", title="Questions by module"),
                   simple_bars(list(dist["difficulty"].items()) or [("none", 0)], color="#ea580c", title="Questions by difficulty")]],
                 colWidths=[W / 2, W / 2])
    story += [P("Coverage and distribution", H2), pair,
              P(f"Topics covered: {report['coverage']['topics_covered']} of {report['coverage']['topics_total']}.  "
                f"CO levels (from CO statements): {', '.join(f'{k}={v}' for k, v in dist['co_levels'].items()) or 'not available'}.", SM)]

    story += [P("Recommendations", H2)]
    for r in report["recommendations"]:
        col = {"high": "#b91c1c", "medium": "#b45309", "low": "#1d4ed8", "info": "#475569"}[r["severity"]]
        story.append(Paragraph(f'<font color="{col}"><b>[{r["severity"].upper()}] {escape(r["area"])}</b></font> - {escape(r["message"])}', B))
        for dline in r["detail"][:10]:
            story.append(Paragraph(f"&nbsp;&nbsp;&bull; {escape(str(dline))}", SM))
    if not report["recommendations"]:
        story.append(P("No issues found by the rules or the model.", B))

    story += [PageBreak(), P("Question-level summary plot (SHAP)", H2),
              P("Mean |SHAP| per feature across all questions of the paper (Question Quality Model).", SM)]
    story.append(shap_bars([{"label": r["label"], "display": "", "shap": r["mean_abs_shap"]} for r in report["summary_plot"]],
                           title="Mean absolute SHAP value (points)"))
    story += [P("Question-level explanations", H2)]
    for q in report["question_explanations"]:
        top = [c for c in q["contributions"] if abs(c["shap"]) >= 0.05][:5]
        block = [Paragraph(f"<b>{escape(q['set'])} Q{q['number']}{escape(q['label'])}</b> ({q['marks']} M, {q['bloom']}, "
                           f"{escape(q['co'] or '-')} level {q['co_level']}) - predicted {q['predicted_score']:.1f}, rubric {q['rubric_score']:.1f}", B),
                 P(q["text"][:400], SM)]
        if top:
            block.append(shap_bars(top, label_w=170))
        story.append(KeepTogether(block + [Spacer(1, 4)]))

    story += [PageBreak(), P("Model cards", H2)]
    for c in report["model_cards"]:
        story += [Paragraph(f"<b>{escape(c['name'])}</b> ({escape(c['version'])})", B),
                  P(f"Algorithm: {c['algorithm']}. Target: {c['target']}. Training: {c['training_data']}. "
                    f"Hold-out R^2 {c['metrics'].get('r2_holdout')}, MAE {c['metrics'].get('mae_holdout')} points.", SM)]
        rt = Table([["Feature", "Weight", "Ideal"]] + [[f["label"], f["weight"], P(f["ideal"], SM)] for f in c["features"]],
                   colWidths=[W * 0.35, W * 0.1, W * 0.55])
        rt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")), ("FONTSIZE", (0, 0), (-1, -1), 8),
                                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1"))]))
        story += [rt, Spacer(1, 8)]
    story.append(P(report["scope_statement"], SM))
    doc.build(story)
    return buf.getvalue()
