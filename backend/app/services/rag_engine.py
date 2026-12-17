import re
import logging
from typing import List, Dict, Any, Optional
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from app.models import Module, ModuleChunk

logger = logging.getLogger(__name__)

# Global cached embedding model instance
_EMBEDDING_MODEL = None
_EMBEDDING_MODEL_FAILED = False


def get_embedding_model():
    """The Sentence-BERT model (all-MiniLM-L6-v2, 384-d). Shared with the uniqueness engine, so the
    model is loaded into memory once instead of twice."""
    global _EMBEDDING_MODEL, _EMBEDDING_MODEL_FAILED
    if _EMBEDDING_MODEL is not None:
        return _EMBEDDING_MODEL
    if _EMBEDDING_MODEL_FAILED:
        return None
    from app.services.uniqueness import get_sbert_model
    _EMBEDDING_MODEL = get_sbert_model()
    if _EMBEDDING_MODEL is None:
        logger.warning("SentenceTransformer not available. Using robust TF-IDF retrieval.")
        _EMBEDDING_MODEL_FAILED = True
    return _EMBEDDING_MODEL


# Chunk embeddings depend only on the chunk text, so they are computed once and reused by every later
# generation (kept in memory and in a small on-disk cache, so a server restart does not lose them).
_CHUNK_EMB: Dict[str, np.ndarray] = {}
_CHUNK_EMB_LOADED = False


def _chunk_cache_file():
    from pathlib import Path
    d = Path(__file__).resolve().parents[2] / "cache"
    d.mkdir(exist_ok=True)
    return d / "rag_chunk_embeddings.npz"


def _text_key(text: str) -> str:
    import hashlib
    return hashlib.sha1(text.encode("utf-8", "ignore")).hexdigest()


def _load_chunk_cache():
    global _CHUNK_EMB_LOADED
    if _CHUNK_EMB_LOADED:
        return
    _CHUNK_EMB_LOADED = True
    try:
        f = _chunk_cache_file()
        if f.exists():
            with np.load(f) as z:
                for k in z.files:
                    _CHUNK_EMB[k] = z[k].astype(np.float32)
    except Exception as e:
        logger.debug(f"RAG embedding cache not loaded: {e}")


def _save_chunk_cache():
    try:
        f = _chunk_cache_file()
        tmp = f.with_name(f.stem + ".tmp.npz")
        np.savez(tmp, **{k: v.astype(np.float16) for k, v in _CHUNK_EMB.items()})
        tmp.replace(f)
    except Exception as e:
        logger.debug(f"RAG embedding cache not saved: {e}")


def embed_texts(model, texts: List[str]) -> np.ndarray:
    """Normalised embeddings for texts, encoding only those not seen before."""
    _load_chunk_cache()
    keys = [_text_key(t) for t in texts]
    missing = [i for i, k in enumerate(keys) if k not in _CHUNK_EMB]
    if missing:
        embs = model.encode([texts[i] for i in missing], convert_to_numpy=True, normalize_embeddings=True,
                            show_progress_bar=False, batch_size=64)
        for i, e in zip(missing, embs):
            _CHUNK_EMB[keys[i]] = np.asarray(e, dtype=np.float32)
        _save_chunk_cache()
    out = np.vstack([_CHUNK_EMB[k] for k in keys]).astype(np.float32)
    # stored as float16 on disk: re-normalise so cosine scores stay accurate
    return out / np.clip(np.linalg.norm(out, axis=1, keepdims=True), 1e-12, None)


def chunk_module_content(mod: Module) -> List[Dict[str, Any]]:
    """
    Structure-aware chunking: splits syllabus content based on module,
    topic, subtopics, and logical units while preserving headings, metadata,
    and hierarchical relationships.
    """
    chunks: List[Dict[str, Any]] = []
    mod_id = getattr(mod, "id", None)
    mod_num = getattr(mod, "module_number", 1)
    mod_name = getattr(mod, "module_name", f"Module {mod_num}")
    topics_raw = getattr(mod, "topics", "") or ""
    full_text = getattr(mod, "extracted_text", "") or ""

    # Parse individual topics from topics string if available
    topic_list: List[str] = []
    if topics_raw:
        for t in re.split(r"[;\n•\r\t]+|,(?![^\(]*\))", str(topics_raw)):
            t_clean = t.strip()
            if t_clean and len(t_clean) > 2 and t_clean not in topic_list:
                topic_list.append(t_clean)

    # Split body into natural paragraphs or units
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n|(?<=[.;])\s*\n", full_text) if p.strip()]
    if not paragraphs and full_text.strip():
        paragraphs = [full_text.strip()]

    # If structured chunks already exist in DB
    existing_chunks = getattr(mod, "chunks", None)
    if existing_chunks and len(existing_chunks) > 0:
        for c_idx, ch in enumerate(existing_chunks, 1):
            ch_text = getattr(ch, "chunk_text", "").strip()
            if ch_text:
                chunks.append({
                    "chunk_id": f"mod_{mod_num}_chunk_{c_idx}",
                    "module_id": mod_id or mod_num,
                    "module_number": mod_num,
                    "module_name": mod_name,
                    "topic": topic_list[c_idx - 1] if c_idx - 1 < len(topic_list) else mod_name,
                    "subtopics": topic_list,
                    "text": ch_text,
                    "source_reference": f"Module {mod_num} ({mod_name}) - Section {c_idx}"
                })

    # If topics list is extracted, associate topic with relevant paragraphs
    if not chunks and topic_list:
        for t_idx, topic in enumerate(topic_list, 1):
            sub_matches = []
            topic_words = [w.lower() for w in topic.split() if len(w) > 3]
            for p in paragraphs:
                p_lower = p.lower()
                if any(w in p_lower for w in topic_words):
                    sub_matches.append(p)

            if sub_matches:
                combined_body = "\n".join(sub_matches[:3])
            elif full_text.strip():
                combined_body = f"{topic}: {full_text.strip()[:400]}"
            else:
                combined_body = f"Syllabus coverage: {topic}"

            chunk_text = f"Module {mod_num}: {mod_name}\nTopic: {topic}\nSyllabus Content:\n{combined_body}"
            chunks.append({
                "chunk_id": f"mod_{mod_num}_t_{t_idx}",
                "module_id": mod_id or mod_num,
                "module_number": mod_num,
                "module_name": mod_name,
                "topic": topic,
                "subtopics": [topic],
                "text": chunk_text,
                "source_reference": f"Module {mod_num} ({mod_name}) - Topic: {topic}"
            })

    # If no topic list, chunk by paragraphs while keeping module metadata
    if not chunks:
        for p_idx, p in enumerate(paragraphs, 1):
            if len(p) < 25 and len(paragraphs) > 1:
                continue
            chunk_text = f"Module {mod_num}: {mod_name}\nContent:\n{p}"
            chunks.append({
                "chunk_id": f"mod_{mod_num}_p_{p_idx}",
                "module_id": mod_id or mod_num,
                "module_number": mod_num,
                "module_name": mod_name,
                "topic": f"{mod_name} - Part {p_idx}",
                "subtopics": [],
                "text": chunk_text,
                "source_reference": f"Module {mod_num} ({mod_name}) - Unit {p_idx}"
            })

    # Fallback: single module overview chunk
    if not chunks and full_text.strip():
        chunks.append({
            "chunk_id": f"mod_{mod_num}_full",
            "module_id": mod_id or mod_num,
            "module_number": mod_num,
            "module_name": mod_name,
            "topic": mod_name,
            "subtopics": topic_list,
            "text": f"Module {mod_num}: {mod_name}\n{full_text.strip()}",
            "source_reference": f"Module {mod_num} ({mod_name})"
        })

    return chunks


class RAGEngine:
    """
    Intelligent Hybrid RAG engine combining:
    1. Structure-aware topic and subtopic chunking.
    2. Dense semantic embeddings via Sentence-BERT.
    3. Lexical TF-IDF N-gram indexing.
    4. Module-grounded candidate filtering to prevent out-of-syllabus retrieval.
    """

    def __init__(self, modules: List[Module]):
        self.modules = [m for m in modules if getattr(m, "is_included", True) and getattr(m, "extracted_text", "").strip()]
        self.chunks_data: List[Dict[str, Any]] = []
        self.dense_embeddings: Optional[np.ndarray] = None
        self.vectorizer: Optional[TfidfVectorizer] = None
        self.tfidf_matrix = None
        self._build_index()

    def _build_index(self):
        """Construct structure-aware chunks and build hybrid retrieval indices."""
        self.chunks_data = []
        for mod in self.modules:
            mod_chunks = chunk_module_content(mod)
            self.chunks_data.extend(mod_chunks)

        if not self.chunks_data:
            return

        corpus = [c["text"] for c in self.chunks_data]

        # 1. Lexical TF-IDF index
        try:
            self.vectorizer = TfidfVectorizer(
                ngram_range=(1, 3),
                analyzer="word",
                stop_words="english",
                max_df=0.98,
                sublinear_tf=True
            )
            self.tfidf_matrix = self.vectorizer.fit_transform(corpus)
        except Exception as e:
            logger.warning(f"Error initializing TF-IDF for RAG: {e}")
            self.tfidf_matrix = None

        # 2. Dense semantic index
        model = get_embedding_model()
        if model is not None:
            try:
                self.dense_embeddings = embed_texts(model, corpus)
            except Exception as e:
                logger.warning(f"Error computing dense embeddings for RAG: {e}")
                self.dense_embeddings = None

    def retrieve_chunks(
        self,
        query: str,
        module_id: Optional[int] = None,
        module_name: Optional[str] = None,
        module_number: Optional[int] = None,
        top_k: int = 3
    ) -> List[Dict[str, Any]]:
        """
        Retrieves the most semantically and lexically relevant syllabus chunks.
        Strictly isolates candidate chunks by module to avoid mixing unrelated topics.
        """
        if not self.chunks_data:
            return []

        # Filter candidates strictly by target module
        candidates: List[Dict[str, Any]] = []
        candidate_indices: List[int] = []

        target_name_clean = module_name.lower().strip() if module_name else ""

        for idx, item in enumerate(self.chunks_data):
            # Check module_id
            if module_id is not None and item.get("module_id") != module_id:
                continue
            # Check module_number
            if module_number is not None and item.get("module_number") != module_number:
                continue
            # Check module_name
            if target_name_clean:
                item_mod_name = item.get("module_name", "").lower()
                # Match by substring or by module number inside name (e.g. "module 1")
                if target_name_clean not in item_mod_name and item_mod_name not in target_name_clean:
                    # Check if "module X" matches
                    m_num_match = re.search(r"module\s*(\d+)", target_name_clean)
                    item_num_match = re.search(r"module\s*(\d+)", item_mod_name)
                    if m_num_match and item_num_match:
                        if m_num_match.group(1) != item_num_match.group(1):
                            continue
                    else:
                        continue
            candidates.append(item)
            candidate_indices.append(idx)

        # Fallback to all chunks if strict module filter yielded no candidates
        if not candidates:
            candidates = self.chunks_data
            candidate_indices = list(range(len(self.chunks_data)))

        if not query or not candidates:
            return candidates[:top_k]

        candidate_scores = np.zeros(len(candidates))

        # 1. Lexical TF-IDF score
        if self.vectorizer is not None and self.tfidf_matrix is not None:
            try:
                q_vec = self.vectorizer.transform([query])
                sub_tfidf = self.tfidf_matrix[candidate_indices]
                tfidf_sims = cosine_similarity(q_vec, sub_tfidf).flatten()
                candidate_scores += 0.35 * tfidf_sims
            except Exception as e:
                logger.debug(f"TF-IDF scoring exception: {e}")

        # 2. Dense semantic score via Sentence-BERT
        model = get_embedding_model()
        if model is not None and self.dense_embeddings is not None:
            try:
                from app.services.uniqueness import get_text_embedding   # cached per text
                q_emb = get_text_embedding(query).reshape(1, -1)
                sub_emb = self.dense_embeddings[candidate_indices]
                dense_sims = np.dot(sub_emb, q_emb.T).flatten()
                candidate_scores += 0.65 * dense_sims
            except Exception as e:
                logger.debug(f"Dense embedding scoring exception: {e}")

        # Rank candidates
        ranked_order = np.argsort(-candidate_scores)
        results: List[Dict[str, Any]] = []
        for r_idx in ranked_order[:top_k]:
            c = candidates[r_idx]
            results.append({
                **c,
                "similarity_score": round(float(candidate_scores[r_idx]), 4)
            })

        return results

    def get_grounding_context_for_module(
        self,
        module_name: str,
        topic_query: Optional[str] = None,
        module_number: Optional[int] = None,
        top_k: int = 4
    ) -> str:
        """
        Retrieves grounded syllabus content and formats it with source citations
        for injection into the Gemini LLM prompt.
        """
        search_query = f"{module_name} {topic_query}" if topic_query else module_name
        chunks = self.retrieve_chunks(
            query=search_query,
            module_name=module_name,
            module_number=module_number,
            top_k=top_k
        )
        if not chunks:
            matched_mod = None
            for m in self.modules:
                if (module_name and module_name.lower() in m.module_name.lower()) or (module_number and getattr(m, "module_number", None) == module_number):
                    matched_mod = m
                    break
            if matched_mod and getattr(matched_mod, "extracted_text", "").strip():
                return f"--- [Source: Module {getattr(matched_mod, 'module_number', '')} ({matched_mod.module_name})] ---\n{matched_mod.extracted_text[:1500]}"
            return f"Module: {module_name}\nSyllabus Outline: {topic_query or module_name}"

        context_blocks = []
        for c in chunks:
            src = c.get("source_reference", c.get("module_name", ""))
            txt = c.get("text", "")
            if len(txt) > 1200:
                txt = txt[:1200] + "... [truncated]"
            context_blocks.append(f"--- [Source: {src}] ---\n{txt}")

        return "\n\n".join(context_blocks)
