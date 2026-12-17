import functools
import re
import string
import logging
from typing import List, Dict, Any, Tuple, Optional
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from app.config import SIMILARITY_THRESHOLD

logger = logging.getLogger(__name__)

# Cached Sentence-BERT model instance and embedding cache
_SBERT_MODEL = None
_SBERT_FAILED = False
_EMBEDDING_CACHE: Dict[str, np.ndarray] = {}


def get_sbert_model():
    """Lazily load Sentence-BERT model for semantic uniqueness scoring."""
    global _SBERT_MODEL, _SBERT_FAILED
    if _SBERT_MODEL is not None:
        return _SBERT_MODEL
    if _SBERT_FAILED:
        return None
    try:
        from sentence_transformers import SentenceTransformer
        _SBERT_MODEL = SentenceTransformer("all-MiniLM-L6-v2")
        logger.info("Successfully loaded Sentence-BERT all-MiniLM-L6-v2 for semantic uniqueness")
        return _SBERT_MODEL
    except Exception as e:
        logger.warning(f"Sentence-BERT not available ({e}). Falling back to TF-IDF & Jaccard similarity.")
        _SBERT_FAILED = True
        return None


def get_text_embedding(text: str) -> Optional[np.ndarray]:
    """Retrieve or compute Sentence-BERT normalized embedding with in-memory caching."""
    if not text:
        return None
    if text in _EMBEDDING_CACHE:
        return _EMBEDDING_CACHE[text]
    model = get_sbert_model()
    if model is None:
        return None
    try:
        emb = model.encode(text, convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False)
        _EMBEDDING_CACHE[text] = emb
        return emb
    except Exception as e:
        logger.debug(f"Failed to encode text: {e}")
        return None


def precompute_embeddings(texts: List[str]) -> None:
    """Batch-compute Sentence-BERT embeddings for any texts not yet in cache."""
    model = get_sbert_model()
    if model is None:
        return
    missing = [t for t in texts if t and t not in _EMBEDDING_CACHE]
    if not missing:
        return
    try:
        embs = model.encode(missing, convert_to_numpy=True, normalize_embeddings=True, show_progress_bar=False, batch_size=64)
        for t, emb in zip(missing, embs):
            _EMBEDDING_CACHE[t] = emb
    except Exception as e:
        logger.debug(f"Failed batch encoding: {e}")


_NUMBER = re.compile(r"\d+(?:\.\d+)?")
_PUNCT_TABLE = str.maketrans("", "", string.punctuation.replace("#", ""))
_FILLERS = frozenset({
    "explain", "what", "is", "are", "define", "describe", "discuss",
    "illustrate", "with", "neat", "sketch", "diagram", "suitable",
    "example", "examples", "briefly", "short", "note", "on", "differentiate",
    "between", "write", "a", "an", "the", "in", "of", "and", "or", "for", "to",
    "how", "state", "list", "give", "outline", "compare"
})


@functools.lru_cache(maxsize=100_000)
def normalize_question_text(text: str) -> str:
    """
    Normalizes question text by lowercasing, stripping punctuation,
    removing common exam filler prompt words (e.g., 'explain', 'what is', 'discuss', 'define'),
    and collapsing whitespace. Cached: the same texts are compared many times per paper.
    """
    if not text:
        return ""
    text = text.lower()
    # numbers are masked so that a numerical repeated with only different values counts as the same question
    text = _NUMBER.sub(" # ", text)
    text = text.translate(_PUNCT_TABLE)
    return " ".join(t for t in text.split() if t not in _FILLERS)


# Words that exam questions use interchangeably for the same request. Mapping them to one form lets the
# lexical scorer see "advantages of X" / "why X is necessary" or "working of X" / "how X operates" as one concept.
PARAPHRASE_GROUPS = {
    "benefit": ("advantage", "advantages", "benefits", "merit", "merits", "necessary", "necessity", "need", "needed",
                "importance", "important", "significance", "significant", "why", "purpose"),
    "work": ("working", "works", "operates", "operate", "operation", "functions", "functioning", "principle", "mechanism"),
    "ensure": ("ensures", "guarantees", "guarantee", "achieves", "achieve"),
    "drawback": ("disadvantage", "disadvantages", "limitation", "limitations", "drawbacks", "demerit", "demerits"),
    "type": ("types", "kinds", "kind", "categories", "forms"),
}
_PARAPHRASE = {w: head for head, words in PARAPHRASE_GROUPS.items() for w in words}

# Instruction words and connectives that carry no subject content.
_CONCEPT_FILLERS = {
    "explain", "what", "is", "are", "define", "describe", "discuss", "illustrate", "with", "neat", "sketch", "diagram",
    "suitable", "example", "examples", "briefly", "brief", "short", "note", "notes", "on", "differentiate", "between",
    "write", "a", "an", "the", "in", "of", "and", "or", "for", "to", "how", "state", "list", "give", "outline", "compare",
    "demonstrate", "consider", "each", "their", "its", "it", "this", "that", "these", "those", "by", "using", "use",
    "key", "real", "world", "associated", "relevant", "appropriate", "detail", "details", "significant", "terms",
}


def _stem(word: str) -> str:
    """Light suffix stripping so that 'normalization' / 'normal', 'transactions' / 'transaction' match."""
    for suf in ("ization", "isation", "ations", "ation", "ments", "ment", "ities", "ity", "ness", "ings", "ing",
                "ies", "es", "ed", "s"):
        if len(word) > len(suf) + 3 and word.endswith(suf):
            return word[: -len(suf)]
    return word


def concept_tokens(text: str) -> List[str]:
    """Content words of a question: lower-cased, numbers and punctuation removed, paraphrases unified,
    instruction words dropped and lightly stemmed."""
    if not text:
        return []
    text = re.sub(r"\d+(?:\.\d+)?", " ", text.lower())
    text = text.translate(str.maketrans("", "", string.punctuation))
    out = []
    for w in text.split():
        w = _PARAPHRASE.get(w, w)
        if w in _CONCEPT_FILLERS or len(w) < 2:
            continue
        out.append(_stem(w))
    return out


def token_jaccard_similarity(text1: str, text2: str) -> float:
    """Calculate token-level Jaccard similarity between two normalized strings."""
    tokens1 = set(normalize_question_text(text1).split())
    tokens2 = set(normalize_question_text(text2).split())
    if not tokens1 or not tokens2:
        return 0.0
    intersection = tokens1.intersection(tokens2)
    union = tokens1.union(tokens2)
    return len(intersection) / len(union)


class UniquenessEngine:
    """
    Evaluates semantic and syntactic uniqueness across questions in different sets.
    Combines:
    1. Sentence-BERT dense embeddings (all-MiniLM-L6-v2) for semantic paraphrase detection.
    2. Character & word N-gram TF-IDF cosine similarity for lexical overlap.
    3. Token Jaccard similarity on core concept tokens.
    """

    def __init__(self, threshold: float = SIMILARITY_THRESHOLD):
        self.threshold = threshold

    def compute_similarity(self, q1: str, q2: str) -> float:
        """
        Computes composite similarity score between two questions.
        Returns a float between 0.0 and 1.0.
        """
        if not q1 or not q2:
            return 0.0

        # Exact or near-exact match
        norm1 = normalize_question_text(q1)
        norm2 = normalize_question_text(q2)
        if norm1 == norm2 and len(norm1) > 0:
            return 1.0

        # 1. Dense Sentence-BERT Embedding Cosine Similarity (cached)
        emb1 = get_text_embedding(q1)
        emb2 = get_text_embedding(q2)
        if emb1 is not None and emb2 is not None:
            sbert_score = float(np.dot(emb1, emb2))
            sbert_score = max(0.0, min(1.0, sbert_score))
            return round(sbert_score, 4)

        # 2. Fallback: lexical score on concept tokens (cosine + Dice)
        return round(float(self._lexical_matrix([q1, q2])[0, 1]), 4)

    def check_against_existing(
        self,
        candidate_question: str,
        existing_questions: List[Dict[str, Any]]
    ) -> Tuple[bool, float, Optional[Dict[str, Any]]]:
        """
        Checks a candidate question against a pool of already accepted questions across all sets.
        Returns:
            is_duplicate (bool): True if similarity >= threshold
            max_sim (float): Highest similarity found
            matched_question (dict): Details of the question that exceeded threshold
        """
        if not existing_questions or not candidate_question:
            return False, 0.0, None

        valid_qs = [eq for eq in existing_questions if eq.get("question_text")]
        if not valid_qs:
            return False, 0.0, None

        # 1. Exact string match or normalized token match is an immediate 100% duplicate
        cand_norm = normalize_question_text(candidate_question)
        cand_clean = candidate_question.strip().lower()
        for eq in valid_qs:
            eq_text = eq.get("question_text", "").strip()
            if not eq_text:
                continue
            if cand_clean == eq_text.lower():
                return True, 1.0, eq
            if cand_norm and cand_norm == normalize_question_text(eq_text):
                return True, 1.0, eq

        threshold_limit = min(self.threshold, 0.78)

        cand_emb = get_text_embedding(candidate_question)
        if cand_emb is not None:
            # Vectorized fast path using cached Sentence-BERT embeddings
            texts = [eq["question_text"] for eq in valid_qs]
            precompute_embeddings(texts)
            embs = [get_text_embedding(t) for t in texts]
            if all(e is not None for e in embs):
                matrix = np.vstack(embs)
                scores = np.dot(matrix, cand_emb)
                best_idx = int(np.argmax(scores))
                max_sim = round(float(np.clip(scores[best_idx], 0.0, 1.0)), 4)
                most_similar_q = valid_qs[best_idx]
                return (max_sim >= threshold_limit), max_sim, most_similar_q

        # Fallback: TF-IDF fitted on the candidate plus the whole pool (meaningful IDF) + token Jaccard
        texts = [eq["question_text"] for eq in valid_qs]
        sims = self._lexical_matrix([candidate_question] + texts)[0, 1:]
        best = int(np.argmax(sims))
        max_sim = round(float(sims[best]), 4)
        return (max_sim >= threshold_limit), max_sim, valid_qs[best]

    @property
    def effective_threshold(self) -> float:
        """The single duplicate threshold used during generation, auditing and repair."""
        return min(self.threshold, 0.78)

    @staticmethod
    def _lexical_matrix(texts: List[str]) -> np.ndarray:
        """Pairwise lexical similarity on concept tokens: 0.5 x TF-IDF cosine + 0.5 x Dice overlap.
        IDF is learned from all texts being compared (the question pool), so words shared by many questions
        weigh less; for a single pair, plain term frequency is used because two documents give no useful IDF."""
        n = len(texts)
        if n < 2:
            return np.zeros((n, n))
        toks_list = [concept_tokens(t) or (normalize_question_text(t) or t.lower()).split() for t in texts]
        docs = [" ".join(t) for t in toks_list]
        try:
            vec = TfidfVectorizer(ngram_range=(1, 2), analyzer="word", sublinear_tf=True, use_idf=n >= 3,
                                  token_pattern=r"(?u)\b\w+\b")
            cos = cosine_similarity(vec.fit_transform(docs))
        except ValueError:
            cos = np.zeros((n, n))
        toks = [set(t) for t in toks_list]
        dice = np.zeros((n, n))
        for i in range(n):
            for j in range(i + 1, n):
                tot = len(toks[i]) + len(toks[j])
                dice[i, j] = dice[j, i] = (2 * len(toks[i] & toks[j]) / tot) if tot else 0.0
        return 0.5 * cos + 0.5 * dice

    def similarity_matrix(self, texts: List[str]) -> np.ndarray:
        """Pairwise similarity of all texts (SBERT when available, else corpus TF-IDF + Jaccard);
        normalised exact matches (numbers masked) are 1.0."""
        n = len(texts)
        S = None
        if get_sbert_model() is not None and n:
            precompute_embeddings(texts)
            embs = [get_text_embedding(t) for t in texts]
            if all(e is not None for e in embs):
                M = np.vstack(embs)
                S = np.clip(M @ M.T, 0.0, 1.0)
        if S is None:
            S = self._lexical_matrix(texts)
        norm = [normalize_question_text(t) for t in texts]
        for i in range(n):
            for j in range(i + 1, n):
                if norm[i] and norm[i] == norm[j]:
                    S[i, j] = S[j, i] = 1.0
        np.fill_diagonal(S, 0.0)
        return S

    def find_duplicate_pairs(self, texts: List[str]) -> List[Tuple[int, int, float]]:
        """All (i, j, similarity) pairs with i < j at or above the effective threshold, across AND within sets."""
        S = self.similarity_matrix(texts)
        thr = self.effective_threshold
        return [(i, j, round(float(S[i, j]), 4)) for i in range(len(texts)) for j in range(i + 1, len(texts)) if S[i, j] >= thr]

    def audit_all_sets(self, sets_questions: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
        """
        Compares every question with every other question, across sets AND within each set,
        at the same threshold used during generation. Returns one record per duplicate pair.
        """
        flat = [(label, q) for label, qs in sets_questions.items() for q in qs if q.get("question_text")]
        pairs = self.find_duplicate_pairs([q["question_text"] for _, q in flat])
        out = []
        for i, j, sim in pairs:
            (s1, q1), (s2, q2) = flat[i], flat[j]
            out.append({"set_1": s1, "q_number_1": q1.get("question_number"), "question_1": q1["question_text"],
                        "set_2": s2, "q_number_2": q2.get("question_number"), "question_2": q2["question_text"],
                        "similarity": sim, "threshold": self.effective_threshold,
                        "scope": "same set" if s1 == s2 else "across sets", "status": "duplicate"})
        return out
