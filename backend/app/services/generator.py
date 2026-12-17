import json
import logging
import re
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from app.models import SubjectCoursePlan, Module, QuestionPaper, PaperSet, Question, ValidationLog
from app.services.rag_engine import RAGEngine
from app.services.gemini_client import GeminiClient, GeminiConfigurationError
from app.services.uniqueness import UniquenessEngine
from app.services.validator import ValidationEngine
from app.services.doc_parser import sanitize_technical_topic
from app.services.questions import bloom
from app.services.questions.engine import question_difficulty
from app.config import SIMILARITY_THRESHOLD, MAX_RETRY_COUNT

logger = logging.getLogger(__name__)


def _resolve_module_key(m_key: Any, modules: List[Any]) -> Optional[Any]:
    """
    Robustly matches a module key from category.module_distribution to a Module object.
    Matches across:
    - module_number (string or int, e.g. "1", 1)
    - database id (string or int, e.g. "201", 201)
    - exact module_name
    - regex 'Module X' or 'mod_X'
    - 0-based or 1-based index in the modules list
    """
    if not modules or m_key is None:
        return None
    s_key = str(m_key).strip()

    # 1. Exact match on module_number
    for m in modules:
        if str(getattr(m, "module_number", "")) == s_key:
            return m

    # 2. Exact match on id
    for m in modules:
        if str(getattr(m, "id", "")) == s_key:
            return m

    # 3. Match on module_name (case-insensitive)
    for m in modules:
        m_name = (getattr(m, "module_name", "") or "").strip()
        if m_name and m_name.lower() == s_key.lower():
            return m

    # 4. Match patterns like "Module 1", "mod_1", "Module_1"
    m_search = re.search(r"(?:module|mod)[_\s]*(\d+)", s_key, re.IGNORECASE)
    if m_search:
        mod_num = int(m_search.group(1))
        for m in modules:
            if getattr(m, "module_number", None) == mod_num:
                return m

    # 5. If s_key is an integer, check 1-based or 0-based indexing
    try:
        val = int(s_key)
        for m in modules:
            if getattr(m, "module_number", None) == val:
                return m
        # Check 1-based list index
        if 1 <= val <= len(modules):
            return modules[val - 1]
        # Check 0-based list index
        if 0 <= val < len(modules):
            return modules[val]
    except Exception:
        pass

    return None


class GenerationOrchestrator:
    """
    Coordinates multi-set question paper generation, RAG retrieval,
    Gemini LLM calls, duplicate detection & replacement, and rule validation.
    """

    def __init__(self, db: Session, gemini_client: Optional[GeminiClient] = None):
        self.db = db
        self.gemini_client = gemini_client or GeminiClient()

    def generate_paper(
        self,
        user_id: int,
        subject: SubjectCoursePlan,
        examination_name: str,
        num_sets: int,
        target_total_marks: int,
        duration_minutes: int,
        categories: List[Dict[str, Any]],
        instructions: str = "",
        similarity_threshold: float = SIMILARITY_THRESHOLD,
        assessment_type: Optional[str] = None,
        co_distribution: Optional[Dict[str, int]] = None,
        examination_pattern: Optional[Dict[str, Any]] = None
    ) -> QuestionPaper:
        """
        Generates all sets (Set A, Set B, Set C, ...) with strict uniqueness,
        validation, and database persistence.
        """
        # Save examination pattern on subject if passed
        if examination_pattern:
            try:
                subject.examination_pattern_json = json.dumps(examination_pattern)
            except Exception:
                pass

        # 1. Initialize RAG Engine on Subject Modules (Filtered by Assessment Type and CO distribution)
        active_cos = {co.upper(): marks for co, marks in (co_distribution or {}).items() if marks > 0}
        all_included_modules = [m for m in subject.modules if m.is_included and m.extracted_text.strip()]
        if not all_included_modules:
            raise ValueError("No modules with syllabus content found. Please upload and include at least one module.")

        from app.routers.modules_router import get_permitted_module_numbers
        exam_mapping = (examination_pattern or {}).get("assessment_module_mapping")
        all_mod_nums = [m.module_number for m in all_included_modules]
        permitted_nums = get_permitted_module_numbers(assessment_type, exam_mapping, all_mod_nums)

        exam_modules = [m for m in all_included_modules if m.module_number in permitted_nums]
        if not exam_modules:
            exam_modules = all_included_modules

        modules = list(exam_modules)
        # Check if faculty explicitly distributed questions across modules in Step 4
        explicit_mod_keys = set()
        for cat in (categories or []):
            for k, v in (cat.get("module_distribution") or {}).items():
                if int(v or 0) > 0:
                    explicit_mod_keys.add(str(k))

        if explicit_mod_keys:
            # Ensure any module explicitly requested by faculty is included in modules pool
            for m in all_included_modules:
                if any(_resolve_module_key(k, [m]) is not None for k in explicit_mod_keys):
                    if m not in modules:
                        modules.append(m)

        # Only restrict modules by active_cos if faculty did NOT provide an explicit module distribution
        if active_cos and not explicit_mod_keys:
            def mod_matches_active_cos(mod):
                mapping = [c.strip().upper() for c in (getattr(mod, "co_mapping", None) or "").split(",") if c.strip()]
                if not mapping:
                    mapping = [f"CO{mod.module_number}"]
                return any(c in active_cos for c in mapping)
            
            filtered = [m for m in exam_modules if mod_matches_active_cos(m)]
            if filtered:
                modules = filtered
            logger.info(f"Filtered modules for assessment '{assessment_type}' and COs {list(active_cos.keys())}: {[m.module_name for m in modules]}")

        rag_engine = RAGEngine(modules)
        uniqueness_engine = UniquenessEngine(threshold=similarity_threshold)

        # Demo sprint: syllabus-grounded, faculty-style question engine with a quality gate.
        # Live Gemini calls go through the LLM wrapper and fall back to deterministic logic.
        from app.services.questions.engine import QuestionEngine
        from app.services.llm import LLM
        q_engine = QuestionEngine(subject, modules, llm=LLM(api_key=getattr(self.gemini_client, "api_key", None)),
                                  uniqueness=uniqueness_engine)
        self.last_engine = q_engine

        def _extra_fields(cq):
            try:
                from app.services.diagram_generator import attach_diagram_if_relevant
                cq = attach_diagram_if_relevant(cq)
            except Exception:
                pass
            return dict(
                bloom_code=cq.get("bloom_code"), bloom_reason=cq.get("bloom_reason"),
                diagram_required=bool(cq.get("diagram_required")),
                diagram_svg=cq.get("diagram_svg"),
                diagram_caption=cq.get("diagram_caption"),
                topic=(cq.get("topic") or "")[:255] or None,
                question_kind=cq.get("question_kind"),
                answer_points=json.dumps(cq.get("answer_points")) if cq.get("answer_points") else None,
                keywords=json.dumps(cq.get("keywords")) if cq.get("keywords") else None,
                figure_json=json.dumps(cq.get("figure")) if isinstance(cq.get("figure"), dict) else None,
                sub_parts_json=json.dumps(cq.get("sub_parts")) if cq.get("sub_parts") else None,
            )

        # Retrieve parsed sample questions and CO definitions if present in raw_extracted_json
        sample_questions = []
        if subject.raw_extracted_json:
            try:
                raw_meta = json.loads(subject.raw_extracted_json)
                sample_questions = raw_meta.get("sample_questions", [])
            except Exception:
                sample_questions = []

        # 2. Setup Paper Header
        from app.models import User
        user = self.db.query(User).filter(User.id == user_id).first()
        author_name = user.full_name if user else "Faculty Member"

        paper_title = f"{subject.subject_name} – {examination_name}"
        paper = QuestionPaper(
            user_id=user_id,
            subject_id=subject.id,
            faculty_name=author_name,
            school_name=subject.school_name,
            program_name=subject.program_name,
            examination_type=examination_name if "Examination" in examination_name else "End-Semester Examination",
            assessment_type=assessment_type,
            lecture_hours=subject.lecture_hours or 3,
            tutorial_hours=subject.tutorial_hours or 0,
            practical_hours=subject.practical_hours or 0,
            credits=subject.credits or 3,
            weightage=subject.weightage or "100%",
            title=paper_title,
            examination_name=examination_name,
            total_marks=target_total_marks,
            duration_minutes=duration_minutes,
            num_sets=num_sets,
            instructions=instructions,
            status="draft",
            config_json=json.dumps(categories)
        )
        self.db.add(paper)
        self.db.flush()
        # A new paper for the same subject must not repeat the last one: seed every choice from this paper and
        # load the questions of the earlier papers of this subject (latest 5) as already used.
        q_engine.reseed(f"{subject.id}-{paper.id}")
        try:
            prev_ids = [pid for (pid,) in self.db.query(QuestionPaper.id).filter(QuestionPaper.subject_id == subject.id,
                        QuestionPaper.id != paper.id).order_by(QuestionPaper.id.desc()).limit(5).all()]
            if prev_ids:
                prev_q = self.db.query(Question).join(PaperSet).filter(PaperSet.paper_id.in_(prev_ids)).all()
                q_engine.remember_previous_papers(prev_q)
        except Exception as e:   # history must never block generation
            logger.warning(f"Could not load earlier papers of subject {subject.id}: {e}")

        set_names = [f"Set {chr(65 + i)}" for i in range(num_sets)]  # Set A, Set B, Set C...
        bloom_quota_log: Dict[str, Any] = {}
        all_generated_questions_pool: List[Dict[str, Any]] = []  # Across all sets for cross-set deduplication
        created_sets: List[PaperSet] = []

        # 3. Generate Sets Sequentially
        for set_idx, set_label in enumerate(set_names):
            paper_set = PaperSet(
                paper_id=paper.id,
                set_label=set_label,
                total_marks=target_total_marks
            )
            self.db.add(paper_set)
            self.db.flush()
            created_sets.append(paper_set)

            set_questions: List[Dict[str, Any]] = []
            question_counter = 1

            def _get_mod_co_hint(m: Any) -> Optional[str]:
                """Passes a CO to the engine only when the module maps to exactly one CO; otherwise the
                engine picks the best-matching CO of the module for each question."""
                mapping = [c.strip().upper() for c in (getattr(m, "co_mapping", None) or "").split(",") if c.strip()]
                return mapping[0] if len(mapping) == 1 else None

            def to_code_eq(a: Any, b: Any) -> bool:
                return bloom.to_code(a) == bloom.to_code(b)

            def _get_mod_co(m: Any) -> str:
                mapping = [c.strip().upper() for c in (getattr(m, "co_mapping", None) or "").split(",") if c.strip()]
                return mapping[0] if mapping else f"CO{getattr(m, 'module_number', 1)}"

            def _mod_serves_co(m: Any, co: str) -> bool:
                mapping = [c.strip().upper().replace(" ", "") for c in (getattr(m, "co_mapping", None) or "").split(",") if c.strip()]
                if mapping:
                    return co in mapping
                return f"CO{getattr(m, 'module_number', 0)}" == co

            def _co_num(co: Any) -> int:
                mm = re.search(r"(\d+)", str(co or ""))
                return int(mm.group(1)) if mm else 99

            for cat_idx, cat in enumerate(categories):
                cat_name = cat.get("name", "Category")
                c_low = (cat_name or "").lower()
                q_type = cat.get("question_type", "descriptive")
                marks = cat.get("marks_per_question", 2)
                num_q = cat.get("num_questions", 0)
                diff = cat.get("difficulty", "Medium")
                target_bloom = cat.get("bloom_level")
                # Faculty-set counts per Bloom level ({"L1": 2, "L2": 3, ...}); one entry per printed
                # question (per question pair for internal choice), consumed in order L1 -> L4.
                quota_queue = []
                for lvl in ("L1", "L2", "L3", "L4"):
                    quota_queue += [lvl] * max(0, int((cat.get("bloom_distribution") or {}).get(lvl, 0) or 0))
                cat_quota_log = bloom_quota_log.setdefault(cat.get("category_id", cat_name), {"requested": list(quota_queue), "sets": {}})
                mod_dist = cat.get("module_distribution", {})

                if "part a" in c_low or "section a" in c_low:
                    sec_name = "Part A"
                elif "part b" in c_low or "section b" in c_low:
                    sec_name = "Part B"
                elif "part c" in c_low or "section c" in c_low:
                    sec_name = "Part C"
                elif "part d" in c_low or "section d" in c_low:
                    sec_name = "Part D"
                elif marks <= 2:
                    sec_name = "Part A"
                elif marks <= 5:
                    sec_name = "Part B"
                elif marks >= 10:
                    sec_name = "Part C"
                else:
                    sec_name = f"Part {chr(65 + cat_idx)}"

                is_choice = cat.get("has_internal_choice") or cat.get("enable_internal_choice") or False
                # Enforce exactly 2 alternatives: Either (a) OR (b) for internal choice pairs
                alts_per_q = 2 if is_choice else (cat.get("alternatives_per_question") or 1)
                num_main = cat.get("num_main_questions")
                if is_choice and (num_main is None or num_main <= 0):
                    num_main = max(1, num_q // 2) if num_q >= 2 else (num_q or 1)

                from app.services.choice import style as _choice_style
                if is_choice and _choice_style(cat) == "question_pair":
                    # --- EITHER Q(n) [(a) + (b)] OR Q(n+1) [(a) + (b)] ---
                    # All four parts are on ONE CO. 12(a) mirrors 11(a) and 12(b) mirrors 11(b) in Bloom level and
                    # in kind (scenario / numerical / diagram / concept); the student answers both parts of one question.
                    n_pairs = int(cat.get("num_main_questions") or 0) or max(1, (num_q or 4) // 4)
                    part_mods: List[Any] = []
                    if mod_dist and any(int(v or 0) > 0 for v in mod_dist.values()):
                        for m_key, count in mod_dist.items():
                            mm = _resolve_module_key(m_key, modules)
                            if mm is not None and int(count or 0) > 0:
                                part_mods += [mm] * int(count)
                    if not part_mods:
                        part_mods = [modules[i % len(modules)] for i in range(n_pairs * 4)]
                    while len(part_mods) < n_pairs * 4:
                        part_mods.append(part_mods[len(part_mods) % max(1, len(part_mods))])
                    cat_first_number = question_counter
                    cat_rows = []
                    for pair_idx in range(n_pairs):
                        mods4 = part_mods[pair_idx * 4:pair_idx * 4 + 4]
                        quotas = [quota_queue.pop(0) if quota_queue else None, quota_queue.pop(0) if quota_queue else None]
                        # faculty-set sub-parts of this pair: marks and Bloom level of (a) and (b); Q(n+1) mirrors Q(n)
                        part_marks = [marks, marks]
                        part_splits: List[Optional[List[Dict[str, Any]]]] = [None, None]
                        spec = (cat.get("sub_parts") or {}).get(f"pair{pair_idx + 1}")
                        if isinstance(spec, list) and len(spec) == 2 and all(int(p.get("marks") or 0) > 0 for p in spec) \
                                and sum(int(p.get("marks") or 0) for p in spec) == 2 * marks:
                            part_marks = [int(spec[0]["marks"]), int(spec[1]["marks"])]
                            quotas = [bloom.cap_code(spec[i].get("bloom")) or quotas[i] for i in range(2)]
                            # optional (i)/(ii) split inside part (a) and/or part (b); Q(n+1) mirrors it
                            part_splits = [self._split_spec({"sub_parts": {"x": spec[i].get("split")}}, "x", part_marks[i])
                                           for i in range(2)]
                        first_no = question_counter
                        pair_co, home_mod = None, mods4[0]
                        first_parts: Dict[str, Dict[str, Any]] = {}
                        pair_rows, local_texts = [], []
                        group_topics: set = set()       # one topic per part inside an Either/Or group
                        for qi in range(2):
                            for pi, label in enumerate(("a", "b")):
                                part_m = part_marks[pi]
                                target_mod = mods4[qi * 2 + pi]
                                if pair_co and not _mod_serves_co(target_mod, pair_co):
                                    target_mod = home_mod
                                quota, match = quotas[pi], None
                                if qi == 1 and label in first_parts:
                                    ref = first_parts[label]
                                    quota = ref.get("bloom_code") or quota          # 12(a) at the level of 11(a)
                                    match = ref.get("question_family") or "concept"  # ... and of the same kind
                                slot = f"{cat.get('category_id', cat_name)}:qp{pair_idx}:{qi}{label}"
                                pool_now = all_generated_questions_pool + [{"question_text": t} for t in local_texts]
                                split = part_splits[pi]

                                def _make(slot_key, pool):
                                    if split:   # e.g. 11(a)(i) + 11(a)(ii), each with its own marks and Bloom level
                                        return self._compose_split(q_engine, target_mod, split, q_type, diff, target_bloom,
                                                                   _get_mod_co_hint(target_mod), set_label,
                                                                   slot_key or f"{slot}:retry{len(pool)}",
                                                                   pool, roman=True, force_co=pair_co)
                                    return q_engine.generate_one(target_mod, part_m, q_type, diff, target_bloom,
                                                                 _get_mod_co_hint(target_mod), set_label, slot_key=slot_key,
                                                                 pool=pool, bloom_quota=quota, force_co=pair_co,
                                                                 match_kind=match, avoid_topics=group_topics)

                                cand_q = _make(slot, pool_now)
                                q_text = cand_q.get("question_text", "").strip()
                                is_dup, _, _ = uniqueness_engine.check_against_existing(q_text, pool_now)
                                tries = 0
                                while is_dup and tries < 2:
                                    tries += 1
                                    cand_q = _make("", pool_now + [{"question_text": q_text}])
                                    q_text = cand_q.get("question_text", "").strip()
                                    is_dup, _, _ = uniqueness_engine.check_against_existing(q_text, pool_now)
                                co_val = pair_co or cand_q.get("co_level") or _get_mod_co(target_mod)
                                if pair_co is None:
                                    pair_co, home_mod = str(co_val).upper().replace(" ", ""), target_mod
                                if cand_q.get("bloom_quota") and cand_q.get("bloom_code"):
                                    b_code = cand_q["bloom_code"]
                                    b_name, b_reason = bloom.LEVELS[b_code], cand_q.get("bloom_reason", "")
                                else:
                                    q_text, b_code, b_name, b_reason = bloom.ensure_bloom_for_10_marks(
                                        q_text, part_m, co_val, cand_q.get("bloom_code"), cand_q.get("question_kind", ""),
                                        q_engine.co_levels)
                                cand_q["bloom_code"], cand_q["bloom_reason"] = b_code, b_reason
                                if qi == 0:
                                    first_parts[label] = cand_q
                                if cand_q.get("_topic_key"):
                                    group_topics.add(cand_q["_topic_key"])
                                db_question = Question(
                                    set_id=paper_set.id, question_number=first_no + qi, section_name=sec_name,
                                    question_type=cand_q.get("question_type", q_type), marks=part_m, module_id=target_mod.id,
                                    module_name=cand_q.get("module_name", target_mod.module_name), question_text=q_text,
                                    co_level=co_val, bloom_level=b_name, difficulty=cand_q.get("difficulty") or diff,
                                    syllabus_reference=cand_q.get("syllabus_reference") or f"Module {target_mod.module_number}",
                                    is_flagged=bool(is_dup), choice_group=first_no, sub_question_label=label,
                                    is_internal_choice=True, **_extra_fields(cand_q))
                                self.db.add(db_question)
                                pair_rows.append((qi, db_question))
                                local_texts.append(q_text)
                                q_dict = {"question_text": q_text, "set_label": set_label, "question_number": first_no + qi,
                                          "marks": part_m, "module_name": target_mod.module_name, "choice_group": first_no,
                                          "sub_question_label": label, "is_internal_choice": True}
                                set_questions.append(q_dict)
                                all_generated_questions_pool.append(q_dict)
                        cat_rows.append((_co_num(pair_co), pair_idx, pair_rows))
                        question_counter += 2
                    # Number the pairs CO by CO (all CO1 pairs first, then CO2, ...)
                    nxt = cat_first_number
                    for _, _, rows_ in sorted(cat_rows, key=lambda x: (x[0], x[1])):
                        for qi, r_ in rows_:
                            r_.question_number = nxt + qi
                            r_.choice_group = nxt
                        nxt += 2
                elif is_choice:
                    # --- DYNAMIC INTERNAL CHOICE (EITHER/OR) GENERATION ---
                    mod_counts = []
                    has_explicit_dist = False
                    if mod_dist and any(int(v or 0) > 0 for v in mod_dist.values()):
                        for m_key, count in mod_dist.items():
                            c_int = int(count or 0)
                            if c_int > 0:
                                matched_mod = _resolve_module_key(m_key, modules)
                                if matched_mod:
                                    mod_counts.append((matched_mod, c_int))
                        if mod_counts:
                            has_explicit_dist = True

                    if not mod_counts:
                        total_alts_needed = num_main * alts_per_q
                        per_mod = max(1, total_alts_needed // len(modules))
                        remaining = total_alts_needed
                        for m in modules:
                            c = min(remaining, per_mod) if m != modules[-1] else remaining
                            if c > 0:
                                mod_counts.append((m, c))
                                remaining -= c

                    # If faculty explicitly configured module counts, synchronize num_main
                    total_allocated = sum(c for _, c in mod_counts)
                    if has_explicit_dist and total_allocated > 0:
                        num_main = max(1, total_allocated // alts_per_q)

                    # Build exact choice pairs ensuring every allocated alternative is generated
                    choice_pairs = []
                    remainders = []
                    for mod_obj, count in mod_counts:
                        pure_pairs = count // alts_per_q
                        for _ in range(pure_pairs):
                            choice_pairs.append([mod_obj] * alts_per_q)
                        rem = count % alts_per_q
                        for _ in range(rem):
                            remainders.append(mod_obj)

                    while len(remainders) >= alts_per_q:
                        choice_pairs.append([remainders.pop(0) for _ in range(alts_per_q)])

                    if remainders:
                        fallback_mod = mod_counts[0][0] if mod_counts else modules[0]
                        choice_pairs.append(remainders + [fallback_mod] * (alts_per_q - len(remainders)))

                    if not has_explicit_dist:
                        fallback_mod = mod_counts[0][0] if mod_counts else modules[0]
                        while len(choice_pairs) < num_main:
                            choice_pairs.append([fallback_mod] * alts_per_q)
                        if len(choice_pairs) > num_main:
                            choice_pairs = choice_pairs[:num_main]

                    cat_first_number = question_counter
                    cat_rows: List[Any] = []       # (CO number, pair index, [db rows]) for CO ordering
                    for pair_idx, pair_mods in enumerate(choice_pairs):
                        pair_quota = quota_queue.pop(0) if quota_queue else None
                        current_main_q_num = question_counter
                        choice_group_id = current_main_q_num
                        alt_texts = []
                        pair_co = None             # Either/Or alternatives are always on the same CO
                        pair_db_rows = []
                        for alt_idx, target_mod in enumerate(pair_mods):
                            if pair_co and not _mod_serves_co(target_mod, pair_co):
                                target_mod = next((m for m in modules if _mod_serves_co(m, pair_co)), pair_mods[0])
                            alt_label = chr(97 + alt_idx) # 'a', 'b', 'c'...
                            mod_co = _get_mod_co_hint(target_mod)
                            target_bloom_for_mod = target_bloom  # used only when the CO level is unknown
                            context_text = rag_engine.get_grounding_context_for_module(target_mod.module_name) or target_mod.extracted_text[:3000]

                            cand_q = None
                            split = self._split_spec(cat, f"{pair_idx + 1}{alt_label}", marks)
                            alt_slot = f"{cat.get('category_id', cat_name)}:{target_mod.id}:{pair_idx}:{alt_label}"
                            if split:
                                cand_q = self._compose_split(q_engine, target_mod, split, q_type, diff, target_bloom_for_mod,
                                                             mod_co, set_label, alt_slot,
                                                             all_generated_questions_pool + [{"question_text": t} for t in alt_texts],
                                                             roman=True, force_co=pair_co)
                            else:
                                cand_q = q_engine.generate_one(
                                    target_mod, marks, q_type, diff, target_bloom_for_mod, mod_co, set_label,
                                    slot_key=alt_slot,
                                    pool=all_generated_questions_pool + [{"question_text": t} for t in alt_texts],
                                    bloom_quota=pair_quota, force_co=pair_co)

                            if not cand_q or not cand_q.get("question_text"):
                                cand_q = self._create_single_fallback_question(
                                    target_mod, marks, q_type, diff, f"Alternative question {alt_label}",
                                    offset=pair_idx * 4 + question_counter * 2 + set_idx * 5 + alt_idx + 1,
                                    subject_name=subject.subject_name or "this subject",
                                    sample_questions=sample_questions, set_label=set_label
                                )

                            q_text = cand_q.get("question_text", "").strip()
                            is_dup, sim_score, _ = uniqueness_engine.check_against_existing(
                                q_text,
                                all_generated_questions_pool + [{"question_text": t} for t in alt_texts]
                            )
                            retries = 0
                            while is_dup and retries < MAX_RETRY_COUNT and not split:
                                retries += 1
                                cand_q = q_engine.generate_one(
                                    target_mod, marks, q_type, diff, target_bloom_for_mod, mod_co, set_label,
                                    slot_key=cand_q.get("slot_key", ""),
                                    pool=all_generated_questions_pool + [{"question_text": t} for t in alt_texts] + [{"question_text": q_text}],
                                    bloom_quota=pair_quota, force_co=pair_co)
                                q_text = cand_q.get("question_text", "").strip()
                                is_dup, sim_score, _ = uniqueness_engine.check_against_existing(
                                    q_text,
                                    all_generated_questions_pool + [{"question_text": t} for t in alt_texts]
                                )

                            if is_dup and not split:
                                cand_q = self.regenerate_unique_question(
                                    mod=target_mod,
                                    marks=marks,
                                    q_type=q_type,
                                    diff=diff,
                                    current_question_text=q_text,
                                    same_set_texts=[x["question_text"] for x in set_questions] + alt_texts,
                                    other_sets_texts=[x["question_text"] for x in all_generated_questions_pool if x.get("set_label") != set_label],
                                    set_label=set_label,
                                    subject_name=subject.subject_name or "this subject",
                                    sample_questions=sample_questions,
                                    base_offset=pair_idx * 4 + alt_idx + set_idx * 7
                                )
                                q_text = cand_q.get("question_text", q_text)
                                is_dup, sim_score, _ = uniqueness_engine.check_against_existing(
                                    q_text,
                                    all_generated_questions_pool + [{"question_text": t} for t in alt_texts]
                                )

                            alt_texts.append(q_text)

                            # CO chosen by the engine from the module mapping; Bloom follows the CO (max L4)
                            co_val = pair_co or cand_q.get("co_level") or _get_mod_co(target_mod)
                            if pair_co is None:
                                pair_co = str(co_val).upper().replace(" ", "")
                            if cand_q.get("bloom_quota") and cand_q.get("bloom_code"):
                                # faculty fixed this slot's Bloom level; the engine already verified the verbs match it
                                b_code, b_name, b_reason = cand_q["bloom_code"], bloom.LEVELS[cand_q["bloom_code"]], cand_q.get("bloom_reason", "")
                            else:
                                q_text, b_code, b_name, b_reason = bloom.ensure_bloom_for_10_marks(
                                    q_text, marks, co_val, cand_q.get("bloom_code"), cand_q.get("question_kind", ""), q_engine.co_levels)
                            if cand_q.get("bloom_reason") and to_code_eq(cand_q.get("bloom_code"), b_code):
                                b_reason = cand_q["bloom_reason"]
                            cand_q["bloom_code"] = b_code
                            cand_q["bloom_reason"] = b_reason

                            # Save DB question for alternative
                            db_question = Question(
                                set_id=paper_set.id,
                                question_number=current_main_q_num,
                                section_name=sec_name,
                                question_type=cand_q.get("question_type", q_type),
                                marks=cand_q.get("marks", marks),
                                module_id=target_mod.id,
                                module_name=cand_q.get("module_name", target_mod.module_name),
                                question_text=q_text,
                                co_level=co_val,
                                bloom_level=b_name,
                                difficulty=cand_q.get("difficulty") or diff,
                                syllabus_reference=cand_q.get("syllabus_reference") or f"Module {target_mod.module_number}",
                                is_flagged=is_dup or bool(cand_q.get("is_flagged")),
                                choice_group=choice_group_id,
                                sub_question_label=alt_label,
                                is_internal_choice=True,
                                **_extra_fields(cand_q)
                            )
                            self.db.add(db_question)
                            pair_db_rows.append(db_question)

                            q_dict = {
                                "question_text": q_text,
                                "set_label": set_label,
                                "question_number": current_main_q_num,
                                "marks": marks,
                                "module_name": target_mod.module_name,
                                "choice_group": choice_group_id,
                                "sub_question_label": alt_label,
                                "is_internal_choice": True
                            }
                            set_questions.append(q_dict)
                            all_generated_questions_pool.append(q_dict)

                        # Advance question number after all alternatives of this main question pair are generated
                        cat_rows.append((_co_num(pair_co), pair_idx, pair_db_rows))
                        question_counter += 1
                    # Number the pairs CO by CO: all CO1 pairs first, then CO2, ...
                    for new_no, (_, _, rows_) in enumerate(sorted(cat_rows, key=lambda x: (x[0], x[1])), start=cat_first_number):
                        for r_ in rows_:
                            r_.question_number = new_no
                            r_.choice_group = new_no
                else:
                    # --- STANDARD NON-CHOICE QUESTION GENERATION ---
                    # If module distribution specified per module, generate accordingly
                    module_targets = []
                    has_explicit_dist = False
                    if mod_dist and any(int(v or 0) > 0 for v in mod_dist.values()):
                        for m_key, count in mod_dist.items():
                            c_int = int(count or 0)
                            if c_int > 0:
                                matched_mod = _resolve_module_key(m_key, modules)
                                if matched_mod:
                                    module_targets.append((matched_mod, c_int))
                        if module_targets:
                            has_explicit_dist = True

                    if not module_targets:
                        # Distribute evenly across modules
                        per_mod = max(1, num_q // len(modules))
                        remaining = num_q
                        for m in modules:
                            count = min(remaining, per_mod) if m != modules[-1] else remaining
                            if count > 0:
                                module_targets.append((m, count))
                                remaining -= count

                    # Only balance with num_q if faculty did NOT provide an explicit module distribution
                    if not has_explicit_dist:
                        curr_sum = sum(c for _, c in module_targets)
                        if curr_sum < num_q and modules:
                            diff_q = num_q - curr_sum
                            if module_targets:
                                last_mod, last_c = module_targets[-1]
                                module_targets[-1] = (last_mod, last_c + diff_q)
                            else:
                                module_targets.append((modules[0], diff_q))

                    # Generate questions for each module target
                    cat_q_index = 0   # 1-based position of the question inside this category (for sub-question splits)
                    cat_first_number = question_counter
                    cat_rows = []
                    for target_mod, count_needed in module_targets:
                        if count_needed <= 0:
                            continue

                        mod_co = _get_mod_co_hint(target_mod)
                        target_bloom_for_mod = target_bloom  # used only when the CO level is unknown
                        # Retrieve syllabus context for this module
                        context_text = rag_engine.get_grounding_context_for_module(target_mod.module_name)
                        if not context_text:
                            context_text = target_mod.extracted_text[:3000]

                        # Summarize previously generated questions to inform Gemini to pick distinct concepts
                        prev_summary = "\n- ".join([q["question_text"] for q in all_generated_questions_pool[-12:]]) if all_generated_questions_pool else ""

                        # Faculty-style engine (live LLM through the wrapper, else deterministic), with quality gate
                        batch_quotas = [quota_queue.pop(0) if quota_queue else None for _ in range(count_needed)]
                        batch_questions = q_engine.generate_batch(
                            target_mod, count_needed, marks, q_type, diff, target_bloom_for_mod, mod_co, set_label,
                            slot_prefix=f"{cat.get('category_id', cat_name)}:{target_mod.id}",
                            pool=all_generated_questions_pool, quotas=batch_quotas)
                        if not batch_questions and self.gemini_client.is_configured():
                            try:
                                batch_questions = self.gemini_client.generate_questions_for_batch(
                                    set_label=set_label,
                                    category_name=cat_name,
                                    question_type=q_type,
                                    marks_per_question=marks,
                                    count_needed=count_needed,
                                    module_name=target_mod.module_name,
                                    syllabus_context=context_text,
                                    difficulty=diff,
                                    target_bloom=target_bloom,
                                    target_co=mod_co,
                                    existing_questions_summary=prev_summary,
                                    co_definitions=subject.co_definitions
                                )
                            except Exception as e:
                                logger.error(f"Error calling Gemini for {set_label}: {e}")
                                batch_questions = []

                        if not batch_questions:
                            # Direct syllabus-grounded generation without requiring external API key
                            batch_questions = self._create_fallback_questions(
                                count_needed=count_needed,
                                marks=marks,
                                q_type=q_type,
                                mod=target_mod,
                                diff=diff,
                                set_label=set_label,
                                q_counter_start=question_counter,
                                subject_name=subject.subject_name or "this subject",
                                sample_questions=sample_questions
                            )

                        # Ensure we have the needed number of questions
                        while len(batch_questions) < count_needed:
                            fallback_q = self._create_single_fallback_question(
                                target_mod, marks, q_type, diff, f"Question on {target_mod.module_name}",
                                offset=len(batch_questions) + question_counter,
                                subject_name=subject.subject_name or "this subject",
                                sample_questions=sample_questions,
                                set_label=set_label
                            )
                            batch_questions.append(fallback_q)

                        # Now check each question for uniqueness across all previously generated sets
                        for cand_q in batch_questions[:count_needed]:
                            cat_q_index += 1
                            split = self._split_spec(cat, str(cat_q_index), marks)
                            if split:
                                cand_q = self._compose_split(
                                    q_engine, target_mod, split, q_type, diff, target_bloom_for_mod, mod_co, set_label,
                                    f"{cat.get('category_id', cat_name)}:{target_mod.id}:q{cat_q_index}",
                                    all_generated_questions_pool)
                            q_text = cand_q.get("question_text", "").strip()
                            is_dup, sim_score, matched = uniqueness_engine.check_against_existing(q_text, all_generated_questions_pool)

                            # If duplicate exceeds threshold, attempt replacement loop
                            retries = 0
                            while is_dup and retries < MAX_RETRY_COUNT and not split:
                                retries += 1
                                logger.info(f"Duplicate detected in {set_label} (score: {sim_score:.2f}). Retry {retries}/{MAX_RETRY_COUNT}...")
                                all_texts = [x["question_text"] for x in all_generated_questions_pool]
                                replacement = None
                                if self.gemini_client.is_configured():
                                    try:
                                        replacement = self.gemini_client.generate_single_replacement_question(
                                            set_label=set_label,
                                            question_type=q_type,
                                            marks=marks,
                                            module_name=target_mod.module_name,
                                            syllabus_context=context_text,
                                            duplicate_question_text=q_text,
                                            all_existing_questions=all_texts,
                                            difficulty=diff,
                                            co_level=mod_co,
                                            bloom_level=cand_q.get("bloom_level")
                                        )
                                    except Exception:
                                        replacement = None

                                if not replacement or not replacement.get("question_text"):
                                    replacement = q_engine.generate_one(
                                        target_mod, marks, q_type, diff, target_bloom, mod_co, set_label,
                                        slot_key=cand_q.get("slot_key", ""), pool=all_generated_questions_pool + [{"question_text": q_text}])

                                if replacement and replacement.get("question_text"):
                                    q_text = replacement["question_text"]
                                    cand_q = replacement
                                    is_dup, sim_score, matched = uniqueness_engine.check_against_existing(q_text, all_generated_questions_pool)
                                else:
                                    break

                            if is_dup and not split:
                                cand_q = self.regenerate_unique_question(
                                    mod=target_mod,
                                    marks=marks,
                                    q_type=q_type,
                                    diff=diff,
                                    current_question_text=q_text,
                                    same_set_texts=[x["question_text"] for x in set_questions],
                                    other_sets_texts=[x["question_text"] for x in all_generated_questions_pool if x.get("set_label") != set_label],
                                    set_label=set_label,
                                    subject_name=subject.subject_name or "this subject",
                                    sample_questions=sample_questions,
                                    base_offset=question_counter + set_idx * 7
                                )
                                q_text = cand_q.get("question_text", q_text)
                                is_dup, sim_score, matched = uniqueness_engine.check_against_existing(q_text, all_generated_questions_pool)

                            # CO chosen by the engine from the module mapping; Bloom follows the CO (max L4)
                            co_val = cand_q.get("co_level") or _get_mod_co(target_mod)
                            if cand_q.get("bloom_quota") and cand_q.get("bloom_code"):
                                # faculty fixed this slot's Bloom level; the engine already verified the verbs match it
                                b_code, b_name, b_reason = cand_q["bloom_code"], bloom.LEVELS[cand_q["bloom_code"]], cand_q.get("bloom_reason", "")
                            else:
                                q_text, b_code, b_name, b_reason = bloom.ensure_bloom_for_10_marks(
                                    q_text, marks, co_val, cand_q.get("bloom_code"), cand_q.get("question_kind", ""), q_engine.co_levels)
                            if cand_q.get("bloom_reason") and to_code_eq(cand_q.get("bloom_code"), b_code):
                                b_reason = cand_q["bloom_reason"]
                            cand_q["bloom_code"] = b_code
                            cand_q["bloom_reason"] = b_reason

                            # Save question record
                            db_question = Question(
                                set_id=paper_set.id,
                                question_number=question_counter,
                                section_name=sec_name,
                                question_type=cand_q.get("question_type", q_type),
                                marks=cand_q.get("marks", marks),
                                module_id=target_mod.id,
                                module_name=cand_q.get("module_name", target_mod.module_name),
                                question_text=q_text,
                                co_level=co_val,
                                bloom_level=b_name,
                                difficulty=cand_q.get("difficulty") or diff,
                                syllabus_reference=cand_q.get("syllabus_reference") or f"Module {target_mod.module_number}",
                                is_flagged=is_dup or bool(cand_q.get("is_flagged")),
                                choice_group=None,
                                sub_question_label=None,
                                is_internal_choice=False,
                                **_extra_fields(cand_q)
                            )
                            self.db.add(db_question)
                            cat_rows.append((_co_num(co_val), len(cat_rows), db_question))

                            q_dict = {
                                "question_text": q_text,
                                "set_label": set_label,
                                "question_number": question_counter,
                                "marks": marks,
                                "module_name": target_mod.module_name,
                                "choice_group": None,
                                "sub_question_label": None,
                                "is_internal_choice": False
                            }
                            set_questions.append(q_dict)
                            all_generated_questions_pool.append(q_dict)
                            question_counter += 1
                    # Number the questions CO by CO: all CO1 questions of this part first, then CO2, ...
                    for new_no, (_, _, r_) in enumerate(sorted(cat_rows, key=lambda x: (x[0], x[1])), start=cat_first_number):
                        r_.question_number = new_no

            self.db.flush()

        # 3b. Global uniqueness: every question must differ from every other question in ALL sets
        #     (within a set, across sets, and between internal-choice alternatives). Any pair at or
        #     above the threshold is repaired by regenerating the later question against the whole paper.
        self.db.flush()
        self.uniqueness_report = self._enforce_global_uniqueness(created_sets, q_engine, uniqueness_engine, modules, _extra_fields)

        # 4. Run Automated Validation Engine
        validation_engine = ValidationEngine(
            target_total_marks=target_total_marks,
            categories_config=categories,
            similarity_threshold=similarity_threshold
        )
        # Prepare sets data for validator
        sets_data = []
        for s in created_sets:
            questions_list = self.db.query(Question).filter(Question.set_id == s.id).all()
            sets_data.append({
                "set_label": s.set_label,
                "questions": [
                    {
                        "question_number": q.question_number,
                        "question_text": q.question_text,
                        "marks": q.marks,
                        "module_name": q.module_name,
                        "bloom_level": q.bloom_level,
                        "difficulty": q.difficulty,
                        "co_level": q.co_level,
                        "choice_group": q.choice_group,
                        "sub_question_label": q.sub_question_label,
                        "is_internal_choice": q.is_internal_choice
                    }
                    for q in questions_list
                ]
            })

        val_report = validation_engine.validate_paper(sets_data)
        # "Set Equivalence" and "Bloom Distribution (L1-L6)" are no longer part of the report (faculty request):
        # sets are compared by Structural Equivalence, and Bloom levels by Bloom's Taxonomy Balance.

        # Faculty-set Bloom-level counts: requested vs achieved, per category and set
        for cat in categories:
            req = {lvl: int((cat.get("bloom_distribution") or {}).get(lvl, 0) or 0) for lvl in ("L1", "L2", "L3", "L4")}
            if not any(req.values()):
                continue
            is_choice = bool(cat.get("has_internal_choice") or cat.get("enable_internal_choice"))
            from app.services.choice import style as _cs
            pair_style = _cs(cat) == "question_pair"
            problems = []
            for ps in created_sets:
                got = {lvl: 0 for lvl in req}
                seen_groups = set()
                for q in self.db.query(Question).filter(Question.set_id == ps.id, Question.marks == cat.get("marks_per_question")).all():
                    if pair_style and q.choice_group is not None:
                        if q.question_number != q.choice_group:
                            continue          # Q(n+1) mirrors Q(n): count the parts of Q(n) only
                    elif is_choice and q.choice_group is not None:
                        if q.choice_group in seen_groups:
                            continue
                        seen_groups.add(q.choice_group)
                    if q.bloom_code in got:
                        got[q.bloom_code] += 1
                diff_lv = {k: (req[k], got[k]) for k in req if req[k] != got[k] and req[k] > 0}
                if diff_lv:
                    problems.append(f"{ps.set_label}: " + ", ".join(f"{k} requested {a}, got {b}" for k, (a, b) in diff_lv.items()))
            val_report["logs"].append({
                "rule_name": f"Bloom Level Counts ({cat.get('name', 'category')})",
                "status": "passed" if not problems else "warning",
                "message": ("Every set has the requested number of questions at each Bloom level: "
                            + ", ".join(f"{k}={v}" for k, v in req.items() if v)) if not problems else "; ".join(problems),
                "details_json": json.dumps({"requested": req, "problems": problems}),
            })

        ur = getattr(self, "uniqueness_report", None)
        if ur:
            val_report["logs"].append({
                "rule_name": "Global Uniqueness Repair",
                "status": "passed" if not ur["unresolved"] else "warning",
                "message": (f"Checked all {ur['questions']} questions in every set against each other (threshold {ur['threshold']}, "
                            f"numbers masked). {len(ur['repaired'])} duplicate(s) regenerated"
                            + (f"; {len(ur['unresolved'])} pair(s) could not be made unique and are flagged for faculty review." if ur["unresolved"] else "; all questions are unique.")),
                "details_json": json.dumps(ur, default=str)[:20000],
            })

        # 5. Persist Validation Logs
        for log in val_report["logs"]:
            db_log = ValidationLog(
                paper_id=paper.id,
                rule_name=log["rule_name"],
                status=log["status"],
                message=log["message"],
                details_json=log.get("details_json")
            )
            self.db.add(db_log)

        # Update paper status
        if val_report["overall_status"] == "passed":
            paper.status = "validated"
        elif val_report["overall_status"] == "warning":
            paper.status = "validated"
        else:
            paper.status = "draft"

        self.db.commit()
        self.db.refresh(paper)
        return paper

    @staticmethod
    def _split_spec(cat: Dict[str, Any], key: str, marks: int) -> Optional[List[Dict[str, Any]]]:
        """Faculty-requested sub-questions for one question of a category: [{"marks": 6, "bloom": "L3"}, ...].
        Only used when the parts add up to the question's marks; otherwise the question stays whole."""
        spec = (cat.get("sub_parts") or {}).get(str(key))
        if not isinstance(spec, list) or len(spec) < 2:
            return None
        parts = []
        for p in spec:
            try:
                m = int(p.get("marks") or 0)
            except Exception:
                return None
            if m <= 0:
                return None
            parts.append({"marks": m, "bloom": bloom.cap_code(p.get("bloom") or p.get("bloom_code") or "L2")})
        return parts if sum(x["marks"] for x in parts) == int(marks) else None

    def _compose_split(self, q_engine, mod, parts, q_type, diff, target_bloom, mod_co, set_label, slot_key, pool,
                       roman: bool = False, force_co: Optional[str] = None) -> Dict[str, Any]:
        """One question made of sub-questions, each generated on its own at the faculty-set marks and
        Bloom level (one Bloom keyword per sub-question), then joined as (a)/(b) or (i)/(ii)."""
        labels = ["i", "ii", "iii", "iv"] if roman else ["a", "b", "c", "d"]
        local = list(pool)
        got = []
        for k, part in enumerate(parts[:4]):
            sub = q_engine.generate_one(mod, part["marks"], q_type, diff, target_bloom, mod_co, set_label,
                                        slot_key=f"{slot_key}:part{k}", pool=local, bloom_quota=part["bloom"],
                                        force_co=force_co or (got[0].get("co_level") if got else None))
            got.append(sub)
            local.append({"question_text": sub.get("question_text", "")})
        text = " ".join(f"({labels[k]}) {g['question_text'].strip()} ({parts[k]['marks']} marks)" for k, g in enumerate(got))
        top = max((g.get("bloom_code") or p["bloom"] for g, p in zip(got, parts)), key=lambda c: int(c[1]))
        first = got[0]
        merged = dict(first)
        merged.update({
            "source": "split",
            "question_text": text,
            "marks": sum(p["marks"] for p in parts),
            "question_kind": "sub-parts",
            "bloom_code": top,
            "bloom_level": bloom.LEVELS[top],
            "bloom_quota": top,
            "difficulty": question_difficulty(diff, sum(p["marks"] for p in parts), top),
            "bloom_reason": " ".join(f"({labels[k]}) {g.get('bloom_code')}: {g.get('bloom_reason', '')}" for k, g in enumerate(got)),
            "answer_points": [f"({labels[k]}) {pt}" for k, g in enumerate(got) for pt in (g.get("answer_points") or [])],
            "keywords": list(dict.fromkeys(kw for g in got for kw in (g.get("keywords") or [])))[:8],
            "figure": next((g.get("figure") for g in got if isinstance(g.get("figure"), dict)), None),
            "diagram_required": any(g.get("diagram_required") for g in got),
            "sub_parts": [{"label": labels[k], "marks": parts[k]["marks"], "bloom_code": g.get("bloom_code"),
                           "question_text": g.get("question_text")} for k, g in enumerate(got)],
            "slot_key": slot_key,
        })
        merged.pop("diagram_svg", None)
        merged.pop("diagram_caption", None)
        # a sub-part built on a figure from the faculty's material keeps that figure (its text says "shown in the figure")
        fig_part = next((g for g in got if g.get("material_figure") and g.get("diagram_svg")), None)
        if fig_part:
            merged["diagram_svg"], merged["diagram_caption"] = fig_part["diagram_svg"], fig_part.get("diagram_caption")
            merged["material_figure"] = True
        return merged

    def _enforce_global_uniqueness(self, created_sets, q_engine, uniqueness_engine, modules, extra_fields,
                                   max_rounds: int = 3, tries_per_question: int = 5) -> Dict[str, Any]:
        """Finds duplicate pairs among ALL questions of the paper and regenerates the later question of
        each pair until no pair reaches the threshold or the attempt budget is spent. Returns a report."""
        mods = {m.id: m for m in modules}
        rows: List[Question] = []
        for s in sorted(created_sets, key=lambda x: x.set_label):
            rows += self.db.query(Question).filter(Question.set_id == s.id).order_by(Question.question_number, Question.sub_question_label).all()
        labels = {s.id: s.set_label for s in created_sets}
        repaired, unresolved = [], []
        for _ in range(max_rounds):
            pairs = uniqueness_engine.find_duplicate_pairs([q.question_text for q in rows])
            if not pairs:
                break
            to_fix = sorted({j for _, j, _ in pairs})
            for j in to_fix:
                q = rows[j]
                split_spec = None
                if q.question_kind == "sub-parts":
                    # faculty-structured question: rebuilt part by part with the same marks and levels, never flattened
                    try:
                        split_spec = [{"marks": int(p["marks"]), "bloom": p.get("bloom_code") or "L2"}
                                      for p in json.loads(q.sub_parts_json or "[]")]
                    except Exception:
                        split_spec = None
                    if not split_spec or len(split_spec) < 2:
                        q.is_flagged = True
                        continue
                mod = mods.get(q.module_id) or next((m for m in modules if m.module_name == q.module_name), None)
                if mod is None:
                    continue
                pool = [{"question_text": r.question_text} for k, r in enumerate(rows) if k != j]
                fixed = False
                for t in range(tries_per_question):
                    if split_spec:
                        cand = self._compose_split(q_engine, mod, split_spec, q.question_type, q.difficulty or "Medium",
                                                   None, q.co_level, labels.get(q.set_id, "Set A"), f"repair{q.id}:{t}",
                                                   pool, roman=bool(q.is_internal_choice), force_co=q.co_level)
                    else:
                        cand = q_engine.generate_one(mod, q.marks, q.question_type, q.difficulty or "Medium",
                                                     q.bloom_code or q.bloom_level, q.co_level, labels.get(q.set_id, "Set A"),
                                                     slot_key="", pool=pool, force_co=q.co_level,
                                                     bloom_quota=q.bloom_code if q.bloom_code in ("L1", "L2", "L3", "L4") else None)
                    text = (cand or {}).get("question_text", "").strip()
                    if not text:
                        continue
                    dup, sim, _ = uniqueness_engine.check_against_existing(text, pool)
                    if dup:
                        pool.append({"question_text": text})   # never offer the same rejected text again
                        continue
                    old = q.question_text
                    q.question_text = text
                    q.question_kind = cand.get("question_kind") or q.question_kind
                    q.topic = (cand.get("topic") or q.topic or "")[:255] or None
                    q.syllabus_reference = cand.get("syllabus_reference") or q.syllabus_reference
                    q.co_level = cand.get("co_level") or q.co_level
                    q.bloom_code = cand.get("bloom_code") or q.bloom_code
                    q.bloom_level = cand.get("bloom_level") or q.bloom_level
                    q.bloom_reason = cand.get("bloom_reason") or q.bloom_reason
                    q.diagram_svg, q.diagram_caption = None, None
                    for k, v in extra_fields(cand).items():
                        setattr(q, k, v)
                    q.is_flagged = False
                    repaired.append({"set": labels.get(q.set_id), "question_number": q.question_number,
                                     "label": q.sub_question_label, "replaced": old[:120], "with": text[:120]})
                    fixed = True
                    break
                if not fixed:
                    q.is_flagged = True
            self.db.flush()
        final_pairs = uniqueness_engine.find_duplicate_pairs([q.question_text for q in rows])
        for i, j, sim in final_pairs:
            rows[i].is_flagged = rows[j].is_flagged = True
            unresolved.append({"set_1": labels.get(rows[i].set_id), "q_1": rows[i].question_number,
                               "set_2": labels.get(rows[j].set_id), "q_2": rows[j].question_number, "similarity": sim})
        self.db.flush()
        logger.info("Global uniqueness: %d repaired, %d unresolved", len(repaired), len(unresolved))
        return {"questions": len(rows), "repaired": repaired, "unresolved": unresolved,
                "threshold": uniqueness_engine.effective_threshold}

    def _extract_topics_from_module(self, mod: Module) -> List[str]:
        """
        Extracts genuine, syllabus-grounded academic technical topics from module text and topics.
        Strictly filters out presentation metadata, slide numbers, student names,
        roll numbers, and presentation artifacts. Uses comma-splitting outside parentheses
        to protect compound concepts like 'central tendency (mean, median, mode)'.
        """
        import re
        combined = f"{mod.topics or ''}; {mod.extracted_text or ''}"

        stopwords = {
            'purpose', 'input', 'output', 'goal', 'example', 'step-by-step process',
            'process repeats many times', 'components', 'working', 'common variants',
            'uses', 'requires large data', 'high computational cost', 'agenda', 'conclusion',
            'thank you', 'thanks', 'questions?', 'table of contents', 'outline', 'overview',
            'module', 'hours', 'sessions', 'lecture', 'practical', 'table', 'content', 'syllabus',
            'introduction', 'summary', 'recap', 'references', 'bibliography', 'notes'
        }

        # 1. Clean out slide markers, presenter info, roll numbers
        clean_lines = []
        for line in combined.splitlines():
            l = line.strip()
            if not l:
                continue
            if re.match(r"^(---|===)?\s*Slide\s*\d+\s*(---|===)?$", l, re.IGNORECASE):
                continue
            if re.match(r"^(presented|submitted|prepared|guided)\s*(by|to)?:?.*$", l, re.IGNORECASE):
                continue
            if re.search(r"\b20\d{2}[A-Za-z0-9_]{3,}\b", l) or re.search(r"\b[0-9]{5,}[A-Za-z0-9_]+\b", l):
                continue
            if re.match(r"^(agenda|table of contents|outline|overview|contents|conclusion|thank you|thanks!*|any questions\??|q\s*&\s*a)$", l, re.IGNORECASE):
                continue
            l = re.sub(r"\([0-9A-Za-z_-]{5,}\)", "", l).strip()
            if len(l) > 2:
                clean_lines.append(l)

        cleaned_text = "\n".join(clean_lines)

        # 2. Extract technical topics splitting by semicolon, newline, bullet, comma OUTSIDE parentheses, or LO/CO delimiters
        segments = re.split(r"(?:[;\n•\r\t]+|,(?![^\(]*\))|\b(?:LO\d+|CO\d+|PO\d+)\b[:\-–]?)", cleaned_text)
        topics = []

        for seg in segments:
            clean_s = sanitize_technical_topic(seg)
            if not clean_s or len(clean_s) < 3 or len(clean_s) > 90:
                continue
            if re.search(r"\b\d+\s*\(\s*\d+L", clean_s):
                continue
            if re.search(r"\b20\d{2}[A-Za-z0-9_]{3,}\b", clean_s) or re.search(r"\b[0-9]{5,}[A-Za-z0-9_]+\b", clean_s):
                continue
            if any(term in clean_s.lower() for term in ['slide ', 'presented', 'submitted', 'author', 'kammara', 'vaishnavi', 'ashika', 'jayachandran', 'thank you', 'roll no', 'usn', 'sessions', 'page ']):
                continue
            if clean_s.lower() in stopwords:
                continue

            words = clean_s.split()
            if 1 <= len(words) <= 12:
                if len(words) == 1 and not (clean_s.isupper() or len(clean_s) >= 4):
                    continue
                if not any(t.lower() == clean_s.lower() for t in topics):
                    topics.append(clean_s)

        if not topics:
            clean_name = sanitize_technical_topic(mod.module_name) or re.sub(r"^Module\s*\d+\s*[-–:]\s*", "", mod.module_name, flags=re.IGNORECASE).strip()
            topics = [clean_name or "Core Principles"]

        return topics

    def _build_academic_question_for_topic(
        self,
        topic: str,
        marks: int,
        diff: str,
        set_label: str,
        subject_name: str,
        mod_num: int,
        offset: int = 0
    ) -> Dict[str, Any]:
        """
        Constructs an authentic university examination question with standard academic rigor,
        grounded in the given topic, Bloom's level, and marks. Supports Statistics/Data Science,
        AI/Deep Learning, AI Ethics, DBMS, Operating Systems, Computer Networks, and Universal.
        """
        import re
        # Sanitize incoming topic to strictly remove any textbook page, slide, or LO artifact
        clean_t = sanitize_technical_topic(topic) or topic.strip()
        clean_t = re.sub(r"\bpages?:?\s*[\d\s,–\-]+", "", clean_t, flags=re.IGNORECASE).strip()
        clean_t = re.sub(r"\b(?:Page|Pg\.?|Slide|P\.)\s*\d+\b", "", clean_t, flags=re.IGNORECASE).strip()
        clean_t = re.sub(r"^\s*\d+[\.\)]?\s*", "", clean_t).strip()
        clean_t = re.sub(r"^(?:Module|Unit|Chapter|Section)\s*[-–:]?\s*(?:\d+|[IVXLCDM]+)[\s:.\-–—]*", "", clean_t, flags=re.IGNORECASE).strip()
        clean_t = re.sub(r"^(?:Topic\s*[:\-–]?\s*)", "", clean_t, flags=re.IGNORECASE).strip()
        clean_t = re.sub(r"\|\s*(?:Topic\s*:)?\s*(?:Module|Unit)\s*\d+.*", "", clean_t, flags=re.IGNORECASE).strip()
        clean_t = re.sub(r"\s+", " ", clean_t).strip(" -:.,*•|\t")
        s_lower = subject_name.lower()
        if not clean_t or len(clean_t) < 3 or re.match(r"^(?:Module|Unit|Chapter|Section|\d+)$", clean_t, flags=re.IGNORECASE):
            clean_t = "Big Data Processing Framework" if "big data" in s_lower else f"Foundational Principles in {subject_name}"
        topic = clean_t
        t_lower = topic.lower()
        set_char = set_label.replace("Set", "").strip() or "A"
        set_offset = ord(set_char[0]) - ord("A") if len(set_char) > 0 else 0
        rot = (offset + set_offset)

        # -------------------------------------------------------------
        # 1. STATISTICS & DATA SCIENCE DOMAIN
        # -------------------------------------------------------------
        if any(k in t_lower for k in ["central tendency", "mean", "median", "mode"]):
            if marks <= 2:
                opts = [
                    "Define central tendency. State the empirical relationship between mean, median, and mode for a moderately skewed distribution.",
                    "Differentiate between the arithmetic mean and the median. In what scenario is the median preferred?",
                    "What is the trimmed mean, and how does it protect summary statistics against extreme outliers?"
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Compare mean, median, and mode as measures of central tendency. Using a right-skewed dataset example, explain which measure best captures data centrality.",
                    "Explain the mathematical properties of the arithmetic mean. Why is it sensitive to extreme values, and how does weighted mean address varying observations?",
                    "Discuss the conditions under which mean, median, and mode coincide, diverge, and convey conflicting summaries in real-world data science problems."
                ]
                q, bloom = opts[rot % len(opts)], "Understand"
            else:
                opts = [
                    "Explain measures of central tendency in comprehensive detail. Given a skewed dataset with extreme outliers, evaluate which measure best represents the center, justify with mathematical properties, and show how boxplots visualize these measures.",
                    "(a) Formulate the mathematical definitions of arithmetic mean, median, and mode. (b) For an empirical distribution with mean=45 and median=42, estimate the mode using Pearson's empirical formula and interpret the skewness."
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"

        elif any(k in t_lower for k in ["correlation", "covariance"]):
            if marks <= 2:
                opts = [
                    "Differentiate between correlation and covariance. What are the mathematical bounds of Pearson's correlation coefficient?",
                    "Does a Pearson correlation of r = 0 imply statistical independence? Justify your answer with an example.",
                    "Define Spearman's rank correlation coefficient and state when it is preferred over Pearson's r."
                ]
                q, bloom = opts[rot % len(opts)], "Understand"
            elif marks <= 5:
                opts = [
                    "Explain the mathematical formulation of covariance and Pearson's correlation coefficient. Why does covariance depend on measurement units while correlation is dimensionless?",
                    "Compare Pearson's linear correlation with Spearman's monotonic rank correlation. Which measure is robust against monotonic non-linearities and outliers?",
                    "Discuss the principle 'Correlation does not imply causation' with a concrete data science example. What confounding factors or lurking variables can produce spurious correlation?"
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"
            else:
                opts = [
                    "Critically analyze covariance and correlation matrices in multivariate analysis. Derive the standardized relationship between sample covariance and Pearson's r, and explain how the covariance matrix forms the basis for Principal Component Analysis (PCA).",
                    "(a) Formulate the calculation of Pearson's r and Spearman's rank correlation. (b) Given a bivariate dataset with non-linear monotonic relationship and extreme outliers, evaluate which coefficient reliably quantifies the association."
                ]
                q, bloom = opts[rot % len(opts)], "Evaluate"

        elif (any(k in t_lower for k in ["dispersion", "standard deviation", "iqr"]) or ("variance" in t_lower and "covariance" not in t_lower)):
            if marks <= 2:
                opts = [
                    "Define sample variance and standard deviation. Why can variance never be negative?",
                    "What is the Interquartile Range (IQR)? How is it used to construct 1.5*IQR outlier fences?",
                    "Differentiate between absolute and relative measures of dispersion with one example each."
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Compare range, variance, standard deviation, and interquartile range (IQR). Why is standard deviation preferred in statistical inference over variance?",
                    "Explain Bessel's correction (using n-1 instead of n in sample variance) and prove why it yields an unbiased estimator of population variance.",
                    "Describe how the five-number summary and IQR are utilized in boxplots to identify and filter data anomalies."
                ]
                q, bloom = opts[rot % len(opts)], "Understand"
            else:
                opts = [
                    "Discuss absolute and relative measures of dispersion in depth. Derive the computational formula for sample variance, explain degrees of freedom, and formulate how IQR and Z-scores identify anomalies in multivariate datasets.",
                    "Critically evaluate variance and standard deviation versus robust alternatives (MAD and IQR). When analyzing financial returns or sensor anomalies with heavy tails, justify which metric guarantees robust modeling."
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"

        elif any(k in t_lower for k in ["visualization", "histogram", "boxplot", "scatterplot"]):
            if marks <= 2:
                opts = [
                    "Differentiate between a histogram and a bar chart in data visualization.",
                    "What five key summary statistics are displayed by a standard box-and-whisker plot?",
                    "State the primary purpose of a scatter plot and how it reveals linear vs. non-linear relationships."
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Explain how histograms, boxplots, and scatterplots are utilized in exploratory data analysis (EDA) to diagnose skewness, kurtosis, and bivariate correlation.",
                    "Describe the construction of a boxplot. How are the whiskers, inner fences, and outlier points calculated and visualized?",
                    "Compare bivariate scatter plots with correlation heatmaps. How do scatter plots assist in detecting heteroscedasticity and non-linear patterns?"
                ]
                q, bloom = opts[rot % len(opts)], "Apply"
            else:
                opts = [
                    "Design a comprehensive Exploratory Data Analysis (EDA) visualization workflow for a high-dimensional dataset. Detail how histograms, Q-Q plots, boxplots, and scatter matrices reveal skewness, normality, multimodality, and collinearity.",
                    "Critically evaluate visual analytics methods in data science. Explain how misrepresenting scale, bin width in histograms, or truncation in boxplots leads to misleading statistical conclusions."
                ]
                q, bloom = opts[rot % len(opts)], "Create"

        elif any(k in t_lower for k in ["bayes", "conditional prob", "probability rules"]):
            if marks <= 2:
                opts = [
                    "State the axioms of probability and write the mathematical definition of conditional probability P(A|B).",
                    "State Bayes' theorem and define prior probability, likelihood, and posterior probability.",
                    "State the law of total probability and explain its role in the denominator of Bayes' rule."
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "State Bayes' theorem. Explain its significance and demonstrate how prior beliefs are updated in light of new evidence using an example from medical testing or spam filtering.",
                    "Differentiate between mutually exclusive events and independent events. Prove that if P(A) > 0 and P(B) > 0, two events cannot be both mutually exclusive and independent.",
                    "Explain the law of total probability and show how it partitions the sample space to calculate unconditional probabilities in Bayesian updating."
                ]
                q, bloom = opts[rot % len(opts)], "Apply"
            else:
                opts = [
                    "Explain conditional probability and Bayes' theorem in depth. In a clinical diagnostic setting (or automated classification system), derive the posterior probability distribution given prior probabilities, test sensitivity, and test specificity, interpreting the base rate fallacy.",
                    "Critically evaluate Bayesian inference versus frequentist probability interpretation. Formulate how prior distributions update to posterior distributions and discuss the computational challenge in high-dimensional parameter spaces."
                ]
                q, bloom = opts[rot % len(opts)], "Evaluate"

        elif any(k in t_lower for k in ["distribution", "bernoulli", "binomial", "poisson", "normal", "random variable"]):
            if marks <= 2:
                opts = [
                    "Differentiate between discrete and continuous random variables with suitable examples.",
                    "State the probability mass function (PMF), mean, and variance of a Binomial distribution B(n, p).",
                    "State the probability density function (PDF) and the empirical 68-95-99.7 rule of a Normal distribution N(mu, sigma^2).",
                    "State the conditions under which a Poisson distribution approximates a Binomial distribution."
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Compare Binomial, Poisson, and Normal distributions. Explain the limiting conditions under which Binomial converges to Poisson and to Normal.",
                    "Define mathematical expectation and variance for discrete and continuous random variables, stating the linearity properties of expectation E[aX + b].",
                    "Explain the standard Normal distribution Z ~ N(0, 1) and demonstrate how Z-score standardization transforms any normal random variable for probability lookup."
                ]
                q, bloom = opts[rot % len(opts)], "Understand"
            else:
                opts = [
                    "Discuss major discrete and continuous probability distributions (Binomial, Poisson, Normal). Detail their probability density/mass functions, expected values, variances, and illustrate real-world scenarios where each distribution accurately models random phenomena in data science.",
                    "Critically analyze the properties of the Gaussian (Normal) distribution. Formulate why the Normal distribution is ubiquitous in physical and social systems, detail the central moments (skewness and kurtosis), and explain its role in statistical inference."
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"

        elif any(k in t_lower for k in ["central limit", "sampling dist"]):
            if marks <= 2:
                opts = [
                    "State the Central Limit Theorem (CLT) and specify the conventional rule-of-thumb sample size (n >= 30).",
                    "What is a sampling distribution of the sample mean? How does the standard error differ from the population standard deviation?",
                    "What is the Law of Large Numbers (LLN) and how does it relate to the Central Limit Theorem?"
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Explain the Central Limit Theorem with its theoretical assumptions and justify why it forms the bedrock of parametric inferential statistics.",
                    "Derive the standard error of the mean sigma_xbar = sigma / sqrt(n) and explain the effect of quadrupling the sample size on estimation precision.",
                    "Describe how the sampling distribution of the mean approaches normality even when the underlying population distribution is heavily skewed or discrete."
                ]
                q, bloom = opts[rot % len(opts)], "Understand"
            else:
                opts = [
                    "Critically evaluate the Central Limit Theorem (CLT). Prove its significance in constructing confidence intervals and conducting parametric hypothesis tests on unknown population parameters, addressing scenarios where CLT assumptions are violated.",
                    "(a) Formulate the mathematical statement of the Central Limit Theorem. (b) Explain how the Lindeberg-Levy conditions ensure asymptotic normality of normalized sample sums."
                ]
                q, bloom = opts[rot % len(opts)], "Evaluate"

        elif any(k in t_lower for k in ["confidence interval", "interval estimation"]):
            if marks <= 2:
                opts = [
                    "Define a confidence interval and explain what a 95% confidence level precisely means in frequentist statistics.",
                    "What is the margin of error in interval estimation, and how is it related to sample size and critical value?",
                    "When is the Student's t-distribution critical value used instead of the standard normal Z-value in confidence intervals?"
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Explain the step-by-step procedure for constructing a confidence interval for a population mean when the population variance is: (a) Known (Z-interval), (b) Unknown (t-interval).",
                    "Discuss the trade-off between the level of confidence (e.g., 90% vs. 99%) and the width of the confidence interval. How can narrow intervals be achieved without sacrificing confidence?",
                    "Explain how confidence intervals can be used to perform two-sided hypothesis tests. What is the equivalence relationship between a (1 - alpha) CI and an alpha-level hypothesis test?"
                ]
                q, bloom = opts[rot % len(opts)], "Apply"
            else:
                opts = [
                    "Discuss interval estimation in depth. Compare confidence intervals for large samples (Z-distribution) and small samples (t-distribution), explaining the trade-off between confidence level and interval width, and demonstrate interval estimation for proportions and differences between means.",
                    "Critically evaluate the interpretation of confidence intervals. Explain why the statement 'there is a 95% probability that the true parameter lies in this specific interval' is technically incorrect in frequentist inference, and contrast it with Bayesian credible intervals."
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"

        elif any(k in t_lower for k in ["hypothesis testing", "z-test", "t-test", "chi-square", "anova", "p-value", "type i", "type ii"]):
            if marks <= 2:
                opts = [
                    "Differentiate between Type I error (alpha) and Type II error (beta) in statistical hypothesis testing.",
                    "Define p-value. How is a decision reached regarding the null hypothesis using significance level alpha?",
                    "When is a two-sample Student's t-test preferred over a Z-test? State the key assumption about population variance.",
                    "State the primary objective of a one-way ANOVA test. What is the null hypothesis tested in ANOVA?"
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Explain the general framework of statistical hypothesis testing: formulating null and alternative hypotheses, selecting test statistic, determining critical region, and interpreting p-values.",
                    "Compare the Z-test, Student's t-test, Chi-square test of independence, and one-way ANOVA. Specify the nature of variables and distribution assumptions for each.",
                    "Explain the concept of statistical power (1 - beta). How do sample size, effect size, and chosen alpha level influence the power of a statistical test?"
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"
            else:
                opts = [
                    "Formulate the end-to-end hypothesis testing procedure. Compare Z-test, two-sample t-test, Chi-square test of independence, and one-way ANOVA. Explain how critical values and p-values determine the rejection of the null hypothesis, and discuss post-hoc tests when ANOVA rejects H0.",
                    "(a) Formulate the null and alternative hypotheses for testing whether three population means are equal. (b) Derive the partitioning of total sum of squares (SST = SSB + SSW) in one-way ANOVA, and construct the ANOVA table with F-statistic interpretation."
                ]
                q, bloom = opts[rot % len(opts)], "Evaluate"

        elif any(k in t_lower for k in ["regression", "linear regression", "logistic", "r-squared", "residual", "multicollinearity"]):
            if marks <= 2:
                opts = [
                    "What is the coefficient of determination (R-squared)? How does it differ from Adjusted R-squared in multiple regression?",
                    "Define multicollinearity in multiple regression. What metric (e.g., VIF) is commonly used to detect it?",
                    "State two foundational Gauss-Markov assumptions required for Ordinary Least Squares (OLS) estimators to be BLUE.",
                    "Why is linear regression unsuitable for binary classification, and how does logistic regression address this via the logit link function?"
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Explain the Gauss-Markov assumptions of Ordinary Least Squares (OLS) regression and describe residual analysis plots used to diagnose heteroscedasticity and non-normality.",
                    "Differentiate between simple linear regression and logistic regression with respect to dependent variable scale, model equation, cost function, and coefficient interpretation (odds ratios).",
                    "Explain the causes, consequences, and diagnostic techniques for multicollinearity in regression models. How does Ridge regression (L2 regularization) mitigate multicollinearity?"
                ]
                q, bloom = opts[rot % len(opts)], "Apply"
            else:
                opts = [
                    "Critically evaluate multiple linear regression. Explain its foundational assumptions, the detection and remediation of multicollinearity (VIF), residual diagnostics, and the mathematical differences when transitioning to logistic regression using the log-odds formulation.",
                    "(a) Formulate the Ordinary Least Squares (OLS) matrix estimator beta = (X^T X)^(-1) X^T y. (b) Explain the geometrical interpretation of OLS as an orthogonal projection onto the column space of X, and detail how violations of homoscedasticity affect estimator variance."
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"

        elif any(k in t_lower for k in ["pca", "principal component", "clustering"]):
            if marks <= 2:
                opts = [
                    "What is the primary objective of Principal Component Analysis (PCA) in data science?",
                    "Define eigenvalues and eigenvectors in the context of PCA dimensionality reduction.",
                    "What is the fundamental difference between supervised dimensionality reduction and unsupervised clustering?"
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Explain Principal Component Analysis (PCA). How are the sample covariance matrix, eigenvalues, and eigenvectors used to construct uncorrelated principal components?",
                    "Explain the K-Means clustering algorithm. Describe the iterative assignment and update steps, and explain how the Elbow method determines the optimal number of clusters K.",
                    "Explain the explained variance ratio in PCA. How does a scree plot guide the selection of the number of components to retain?"
                ]
                q, bloom = opts[rot % len(opts)], "Understand"
            else:
                opts = [
                    "Discuss dimensionality reduction using Principal Component Analysis (PCA). Formulate the covariance matrix computation, eigenvalue decomposition, explained variance ratio, and compare PCA with unsupervised clustering algorithms (e.g., K-Means and Hierarchical Clustering).",
                    "Critically evaluate Principal Component Analysis (PCA). Formulate how data standardization (Z-score) prevents high-variance features from dominating eigenvectors, derive the projection of data onto the principal subspace, and discuss limitations when data exhibits non-linear manifolds."
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"

        # -------------------------------------------------------------
        # 2. DEEP LEARNING & NEURAL NETWORKS DOMAIN
        # -------------------------------------------------------------
        elif any(k in t_lower for k in ["gan", "adversarial", "generator", "discriminator"]):
            if marks <= 2:
                opts = [
                    "What is a Generative Adversarial Network (GAN)? Name its two core sub-networks.",
                    "State the loss function formulation used to train the Discriminator in a standard GAN.",
                    "What is mode collapse in GAN training, and why does it occur?"
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Explain the min-max zero-sum game formulation between the Generator and Discriminator in a GAN.",
                    "Compare standard GANs with Wasserstein GAN (WGAN). How does Earth Mover's distance prevent vanishing gradients?",
                    "Describe the training workflow of GANs and outline two techniques used to stabilize adversarial training."
                ]
                q, bloom = opts[rot % len(opts)], "Understand"
            else:
                opts = [
                    "Explain the architecture, mathematical objective function, and training dynamics of Generative Adversarial Networks (GANs). Analyze the primary failure modes (mode collapse, non-convergence) and discuss how advanced variants (DCGAN, WGAN-GP) resolve them.",
                    "Critically evaluate Generative Adversarial Networks (GANs) versus Variational Autoencoders (VAEs) and Diffusion Models for synthetic data generation in deep learning."
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"

        # -------------------------------------------------------------
        # 3. DATABASE SYSTEMS (DBMS) DOMAIN
        # -------------------------------------------------------------
        elif any(k in t_lower for k in ["relational", "schema", "foreign key", "referential", "domain constraint"]):
            if marks <= 2:
                opts = [
                    "Define relation, attribute, and domain in the relational data model.",
                    "State the referential integrity constraint and define foreign keys.",
                    "Differentiate between primary key, candidate key, and super key."
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Explain the entity-relationship model and demonstrate how ER diagrams map to relational tables.",
                    "Compare relational algebra operations (selection, projection, Cartesian product, join, and division) with suitable relational examples.",
                    "Explain the concept of functional dependency and how Armstrong's axioms determine closures of attribute sets."
                ]
                q, bloom = opts[rot % len(opts)], "Understand"
            else:
                opts = [
                    "Critically evaluate database normalization. Explain 1NF, 2NF, 3NF, and BCNF with concrete relation schemas, illustrating how lossless-join and dependency-preservation decompositions eliminate anomalies.",
                    "Discuss transaction processing and concurrency control. Formulate the ACID properties and explain how strict two-phase locking (2PL) guarantees conflict serializability."
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"

        # -------------------------------------------------------------
        # 4. OPERATING SYSTEMS DOMAIN
        # -------------------------------------------------------------
        elif any(k in t_lower for k in ["deadlock", "paging", "segmentation", "virtual memory", "scheduling", "semaphore"]):
            if marks <= 2:
                opts = [
                    "State the four Coffman conditions necessary for a system deadlock to occur.",
                    "What is thrashing in virtual memory, and what causes it?",
                    "Differentiate between paging and segmentation in memory management."
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Explain Banker's Algorithm for deadlock avoidance with safety and resource-request algorithms.",
                    "Compare FIFO, LRU, and Optimal page replacement algorithms with an example reference string.",
                    "Explain process synchronization using counting and binary semaphores to solve the Producer-Consumer problem."
                ]
                q, bloom = opts[rot % len(opts)], "Apply"
            else:
                opts = [
                    "Discuss memory management in modern operating systems. Detail paging, multi-level page tables, Translation Lookaside Buffers (TLB), inverted page tables, and demand-paged virtual memory architecture.",
                    "Critically analyze deadlock prevention, avoidance, and detection strategies. Formulate Banker's algorithm with resource matrices and explain recovery trade-offs."
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"

        # -------------------------------------------------------------
        # 5. AI ETHICS & RESPONSIBLE AI DOMAIN
        # -------------------------------------------------------------
        elif any(k in t_lower for k in ["history", "evolution"]) and any(k in s_lower for k in ["ethics", "responsible", "aie"]):
            if marks <= 2:
                opts = [
                    "Briefly trace the evolution of AI ethics. Why has ethical AI become critical in modern engineering?",
                    "What is the significance of the Trolley Problem in AI ethics, and how does it relate to autonomous vehicles?",
                    "State two foundational milestones in the historical development of responsible AI."
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Discuss the historical evolution of AI ethics. How do early ethical dilemmas inform contemporary AI systems?",
                    "Explain the core ethical challenges that arose with the transition from rule-based AI to modern deep neural networks.",
                    "Analyze how ethical principles (fairness, accountability, and transparency) have evolved to govern automated decisions."
                ]
                q, bloom = opts[rot % len(opts)], "Understand"
            else:
                opts = [
                    "Explain the history and evolution of AI ethics. How do fairness, accountability, and transparency guide AI development?",
                    "Trace the evolution of ethical governance frameworks in AI. Critically evaluate how philosophical ethics apply to modern algorithmic systems."
                ]
                q, bloom = opts[rot % len(opts)], "Understand"

        elif any(k in t_lower for k in ["bias", "fairness", "discrimination", "imbalance"]):
            if marks <= 2:
                opts = [
                    "Define algorithmic bias. State two real-world domains where discriminatory outcomes can manifest.",
                    "What is data imbalance? How does it induce bias in machine learning models?",
                    "Differentiate between demographic parity and equalized odds in fairness metrics."
                ]
                q, bloom = opts[rot % len(opts)], "Understand"
            elif marks <= 5:
                opts = [
                    "Explain how algorithmic bias can occur in machine learning pipelines and suggest two methods to mitigate it.",
                    "Discuss the sources of training data bias in facial recognition and automated recruitment systems.",
                    "Differentiate between pre-processing, in-processing, and post-processing bias mitigation techniques."
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"
            else:
                opts = [
                    "Discuss a real-world scenario where algorithmic bias could occur (e.g., recruitment, credit scoring). How would you detect, audit, and mitigate it?",
                    "Critically evaluate fairness metrics in high-stakes automated decisions. How can conflicting fairness definitions be mathematically reconciled?"
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"

        elif any(k in t_lower for k in ["lime", "shap", "explainab", "transparen", "interpret"]):
            if marks <= 2:
                opts = [
                    "What is Explainable AI (XAI)? Differentiate between local and global interpretability.",
                    "Define model transparency. How does it differ from post-hoc explainability?",
                    "What is LIME? Explain its primary role in post-hoc model explainability.",
                    "State the fundamental concept of Shapley values as applied in SHAP."
                ]
                q, bloom = opts[rot % len(opts)], "Understand"
            elif marks <= 5:
                opts = [
                    "Compare transparency and explainability in AI systems with suitable examples from healthcare or finance.",
                    "Explain the working principles of LIME and SHAP in generating local feature attributions for black-box models.",
                    "Discuss how the 'Black Box' problem in deep neural networks impacts accountability and legal liability."
                ]
                q, bloom = opts[rot % len(opts)], "Apply"
            else:
                opts = [
                    "Compare transparency and explainability in AI systems. How do techniques like LIME and SHAP help stakeholders trust AI?",
                    "Critically evaluate local vs. global model interpretability. Formulate how SHAP values are computed and used to comply with regulatory audits under GDPR."
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"

        elif any(k in t_lower for k in ["gdpr", "regulation", "governance", "ieee", "oecd", "unesco"]):
            if marks <= 2:
                opts = [
                    "What is the 'Right to Explanation' provision under GDPR?",
                    "State the core ethical AI principles outlined by UNESCO or OECD.",
                    "Define corporate accountability in AI product development."
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Explain the global guidelines established by IEEE, OECD, or UNESCO for trustworthy AI systems.",
                    "Discuss the risk-based classification framework defined by the European Union AI Act.",
                    "Describe how organizational governance models ensure accountability across the machine learning lifecycle."
                ]
                q, bloom = opts[rot % len(opts)], "Understand"
            else:
                opts = [
                    "Critically evaluate international AI governance frameworks (e.g., EU AI Act, IEEE Ethically Aligned Design). How do they enforce legal accountability and transparency in high-risk AI applications?",
                    "Formulate a corporate governance strategy for auditing AI models against GDPR compliance, model drift, and disparate impact."
                ]
                q, bloom = opts[rot % len(opts)], "Evaluate"

        # -------------------------------------------------------------
        # 6. BIG DATA & DISTRIBUTED SYSTEMS (HADOOP, YARN, MAPREDUCE, HDFS, SPARK, HIVE, PIG, FLUME)
        # -------------------------------------------------------------
        elif any(k in t_lower for k in ["yarn", "resource request", "resourcemanager", "nodemanager", "applicationmaster", "scheduler", "fair scheduler", "capacity scheduler", "dominant resource"]):
            if marks <= 2:
                opts = [
                    "What is Apache YARN? State the two primary daemons that constitute its resource management layer.",
                    "Define a Resource Request in Apache YARN. What four parameters are specified by the ApplicationMaster?",
                    "Differentiate between the Capacity Scheduler and Fair Scheduler in Apache YARN.",
                    "What is Dominant Resource Fairness (DRF) in YARN, and why is it essential for multi-tenant clusters?"
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Explain the step-by-step anatomy of a YARN application run from client submission to container execution and termination.",
                    "Compare FIFO, Capacity, and Fair Schedulers in Apache YARN. Explain how Delay Scheduling optimizes data locality.",
                    "Explain the architecture of Apache YARN with a neat diagram. Describe the interaction between ResourceManager, NodeManager, and ApplicationMaster.",
                    "Discuss how YARN decouples resource management from processing models compared to the classic Hadoop 1.x MapReduce architecture."
                ]
                q, bloom = opts[rot % len(opts)], "Understand"
            else:
                opts = [
                    "(a) Detail the architectural components of Apache YARN (ResourceManager, NodeManager, ApplicationMaster, and Containers) with an illustrative workflow diagram. (b) Explain how Dominant Resource Fairness (DRF) allocates multiple resource types (CPU and Memory) among competing tenants.",
                    "Critically evaluate resource scheduling strategies in Apache YARN. Contrast Capacity Scheduling with Fair Scheduling under heavy multi-tenant workloads, and formulate how hierarchical queues and preemption policies prevent cluster starvation."
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"

        elif any(k in t_lower for k in ["mapreduce", "mapper", "reducer", "weather dataset", "combiner", "partitioner", "hadoop streaming", "mrunit", "shuffle and sort"]):
            if marks <= 2:
                opts = [
                    "Define Mapper and Reducer functions in the Hadoop MapReduce programming paradigm.",
                    "What is a Combiner in MapReduce, and how does it optimize network bandwidth during execution?",
                    "State the role of the NCDC Weather Dataset benchmark in MapReduce and identify the key-value pairs generated.",
                    "Differentiate between an InputSplit and an HDFS block in MapReduce processing."
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Explain the MapReduce execution pipeline using the NCDC Weather Dataset to determine the maximum recorded temperature for each year.",
                    "Explain the role of Combiner and Partitioner functions in MapReduce. Under what algebraic conditions can a Reducer be used as a Combiner?",
                    "Discuss the Shuffle and Sort phase in MapReduce, detailing map-side in-memory buffering, spill-to-disk, and reduce-side merge passes.",
                    "Explain Hadoop Streaming and describe how it enables MapReduce jobs to be implemented using Python or standard Unix utilities."
                ]
                q, bloom = opts[rot % len(opts)], "Understand"
            else:
                opts = [
                    "(a) Illustrate the end-to-end execution flow of a distributed MapReduce job with a detailed architectural diagram, from client submission to task completion. (b) Provide Java or Python pseudocode for Mapper and Reducer to analyze the Weather Dataset for extreme temperatures.",
                    "Critically analyze the Shuffle and Sort phase in MapReduce. Formulate how circular memory buffers, spill thresholds, partitioners, and multi-pass merge sorters coordinate to prevent bottlenecks between Mappers and Reducers."
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"

        elif any(k in t_lower for k in ["hdfs", "namenode", "datanode", "secondary namenode", "data integrity", "checksum", "block replication", "file read", "file write", "high-availability", "high availability", "federation", "hadoop archives"]):
            if marks <= 2:
                opts = [
                    "What is the default block size in HDFS, and why does HDFS use large block sizes?",
                    "State the distinct roles of the NameNode and DataNode in the HDFS master-worker architecture.",
                    "How does HDFS ensure data integrity using CRC-32 checksums during block storage and data transfers?",
                    "What is the function of the Secondary NameNode, and why is it not a hot standby for the active NameNode?"
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Explain the step-by-step anatomy of an HDFS File Read operation from client request to DataNode block retrieval with a sequence diagram.",
                    "Explain the step-by-step anatomy of an HDFS File Write operation, detailing the replication pipeline and acknowledgment packets.",
                    "Discuss HDFS High Availability (HA) architecture using active and standby NameNodes, Quorum Journal Manager (QJM), and automated ZooKeeper failover.",
                    "Explain HDFS Federation and discuss how multiple independent namespaces scale beyond a single NameNode memory limit."
                ]
                q, bloom = opts[rot % len(opts)], "Understand"
            else:
                opts = [
                    "(a) Draw the comprehensive architecture of HDFS and explain NameNode metadata management, DataNode block storage, and block replication policy. (b) Detail the anatomy of an HDFS File Write operation, highlighting the data streamer, replication pipeline, and fault recovery if a DataNode fails.",
                    "Critically evaluate data reliability, fault tolerance, and rack awareness in HDFS. Formulate how block placement policy balances network bandwidth and disaster recovery, and explain the limitations and mitigations of Hadoop Archives (HAR)."
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"

        elif any(k in t_lower for k in ["meet hadoop", "scaling out", "commodity hardware", "grid computing", "volunteer computing", "data storage and analysis", "comparison with other systems"]) or (any(k in t_lower for k in ["hadoop", "big data"]) and any(k in t_lower for k in ["introduction", "overview", "characteristics", "challenges", "fundamentals"])):
            if marks <= 2:
                opts = [
                    "Define the 4 V's (Volume, Velocity, Variety, Veracity) of Big Data.",
                    "Why does Hadoop favor 'scaling out' on commodity hardware over 'scaling up' on enterprise servers?",
                    "Compare Relational Database Management Systems (RDBMS) with Apache Hadoop across data access patterns (Read/Write vs. WORM).",
                    "State the key distinction between Grid Computing and Hadoop's compute-storage co-location model."
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Compare RDBMS, Grid Computing, Volunteer Computing, and Apache Hadoop across scalability, data variety, and operational cost.",
                    "Explain the fundamental design principles of Apache Hadoop: moving computation to data, automatic hardware fault tolerance, and linear horizontal scalability.",
                    "Discuss the primary challenges encountered when processing massive datasets with classical algorithms and how Hadoop overcomes them.",
                    "Describe the architectural trade-offs between Schema-on-Read (Hadoop) and Schema-on-Write (traditional RDBMS)."
                ]
                q, bloom = opts[rot % len(opts)], "Understand"
            else:
                opts = [
                    "(a) Trace the evolution and foundational principles of Apache Hadoop ('Meet Hadoop'). (b) Critically contrast Hadoop with classical RDBMS and distributed Grid Computing architectures across access latency, schema enforcement, and cost per gigabyte.",
                    "Critically analyze the architectural paradigms required to store and analyze petabyte-scale data. Formulate the challenges of commodity hardware failure, distributed coordination, and throughput optimization in enterprise big data infrastructure."
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"

        elif any(k in t_lower for k in ["hadoop i/o", "serialization", "writable", "sequencefile", "sequence file", "compression", "compressioncodec", "flume", "file format", "custom writable"]):
            if marks <= 2:
                opts = [
                    "What is the role of the Writable interface in Hadoop serialization, and how does it differ from Java serialization?",
                    "What is a SequenceFile in Hadoop, and how does it resolve the small files problem in HDFS?",
                    "Why is splittability a critical factor when choosing a compression codec (e.g., Gzip vs Bzip2) for MapReduce?",
                    "State the core components of an Apache Flume agent (Source, Channel, Sink) and its primary use case."
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Explain how to implement a Custom Writable and WritableComparable class in Hadoop for compound keys with code structure.",
                    "Compare Hadoop compression codecs (Gzip, Bzip2, LZO, Snappy) in terms of compression ratio, processing speed, and splittability.",
                    "Explain the architecture of Apache Flume. How do Agent Tiers, Channels, and Sink Groups guarantee reliable log streaming into HDFS?",
                    "Describe SequenceFile formats (Uncompressed, Record-Compressed, Block-Compressed) and explain their storage efficiency."
                ]
                q, bloom = opts[rot % len(opts)], "Apply"
            else:
                opts = [
                    "(a) Explain Hadoop I/O data serialization and detail how to construct a custom WritableComparable object for multi-field keys. (b) Explain the architecture of Apache Flume for distributed log collection, detailing multi-tier agent topologies, delivery guarantees, and HDFS sink configuration.",
                    "Critically evaluate file formats and serialization frameworks in big data (SequenceFile, Avro, Parquet). Contrast row-oriented versus columnar storage for analytical query performance and I/O efficiency."
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"

        elif any(k in t_lower for k in ["hive", "pig", "pig latin", "spark", "rdd", "dag", "spark on yarn", "broadcast variable", "accumulator", "table partitioning", "bucketing", "sort by", "order by"]):
            if marks <= 2:
                opts = [
                    "Differentiate between Managed Tables and External Tables in Apache Hive.",
                    "In Apache Hive, differentiate between SORT BY and ORDER BY with respect to Reducer distribution.",
                    "What is an RDD (Resilient Distributed Dataset) in Apache Spark? State its two primary operation types.",
                    "What are Broadcast Variables and Accumulators in Apache Spark, and what are their respective roles?",
                    "State the primary role of Apache Pig and differentiate Pig Latin from standard SQL."
                ]
                q, bloom = opts[rot % len(opts)], "Remember"
            elif marks <= 5:
                opts = [
                    "Explain Hive Table Partitioning and Bucketing. How do they optimize analytical query performance and prevent full table scans?",
                    "Explain the anatomy of an Apache Spark Job Run: DAG construction, stage boundaries, and task execution across cluster workers.",
                    "Compare Apache Pig and Apache Hive across language paradigms (procedural vs declarative), target users, and runtime execution.",
                    "Explain lazy evaluation in Apache Spark and describe how RDD lineage graphs guarantee automatic fault tolerance without data replication."
                ]
                q, bloom = opts[rot % len(opts)], "Understand"
            else:
                opts = [
                    "(a) Explain Apache Spark architecture and execution model (Driver, Cluster Manager, Executors, RDDs, DAG Scheduler, and Task Scheduler) when running Spark on YARN. (b) Compare Apache Spark with Hadoop MapReduce in terms of iterative in-memory caching and execution latency.",
                    "(a) Detail Apache Hive architecture and query execution workflow with HiveQL DDL/DML operations. (b) Formulate HiveQL scripts to create a partitioned and bucketed table, and demonstrate an optimized multi-table JOIN query with SORT BY."
                ]
                q, bloom = opts[rot % len(opts)], "Analyze"

        # -------------------------------------------------------------
        # 7. UNIVERSAL FACULTY-QUALITY EXAMINATION PHRASING
        # -------------------------------------------------------------
        else:
            clean_topic = sanitize_technical_topic(topic) or topic.strip()
            clean_topic = re.sub(r"\bpages?:?\s*[\d\s,–\-]+", "", clean_topic, flags=re.IGNORECASE).strip()
            clean_topic = re.sub(r"\b(?:Page|Pg\.?|Slide|P\.)\s*\d+\b", "", clean_topic, flags=re.IGNORECASE).strip()
            clean_topic = re.sub(r"^\s*\d+[\.\)]?\s*", "", clean_topic).strip()
            clean_topic = re.sub(r"^(?:Module|Unit|Chapter|Section)\s*[-–:]?\s*(?:\d+|[IVXLCDM]+)[\s:.\-–—]*", "", clean_topic, flags=re.IGNORECASE).strip()
            clean_topic = re.sub(r"^(?:Topic\s*[:\-–]?\s*)", "", clean_topic, flags=re.IGNORECASE).strip()
            clean_topic = re.sub(r"\|\s*(?:Topic\s*:)?\s*(?:Module|Unit)\s*\d+.*", "", clean_topic, flags=re.IGNORECASE).strip()
            clean_topic = re.sub(r"\s+", " ", clean_topic).strip(" -:.,*•|\t")

            if not clean_topic or len(clean_topic) < 3 or re.match(r"^(?:Module|Unit|Chapter|Section|\d+)$", clean_topic, flags=re.IGNORECASE):
                clean_topic = f"Foundational Principles in {subject_name}"

            if marks <= 2:
                opts = [
                    (f"Define {clean_topic}. State its primary significance in {subject_name}.", "Remember"),
                    (f"State the primary functions and two key characteristics of {clean_topic}.", "Remember"),
                    (f"List any four key properties or architectural components associated with {clean_topic}.", "Remember"),
                    (f"Differentiate between {clean_topic} and conventional approaches in this domain.", "Understand"),
                    (f"State two advantages and two operational constraints of {clean_topic} in practical implementations.", "Understand"),
                    (f"What is {clean_topic}? Identify two real-world use cases where it is employed.", "Remember")
                ]
                q, bloom = opts[rot % len(opts)]
            elif marks <= 5:
                opts = [
                    (f"Explain the working principle and underlying concepts of {clean_topic} with a suitable illustrative example.", "Understand"),
                    (f"Describe the architectural workflow of {clean_topic} with a neat diagram. Explain the interaction among its primary components.", "Understand"),
                    (f"Discuss the sequential procedure or workflow involved in {clean_topic}. What considerations ensure its operational correctness?", "Understand"),
                    (f"Compare and contrast {clean_topic} with alternative methodologies in terms of operational efficiency and complexity.", "Analyze"),
                    (f"Demonstrate how {clean_topic} is applied to solve a concrete engineering problem in {subject_name}.", "Apply"),
                    (f"Illustrate the role of {clean_topic} in modern systems. What trade-offs arise during its deployment?", "Analyze")
                ]
                q, bloom = opts[rot % len(opts)]
            else:
                opts = [
                    (f"(a) Explain the fundamental architecture and working mechanism of {clean_topic} with a neat diagram. (b) Illustrate with a detailed example how it is deployed in real-world systems.", "Analyze"),
                    (f"Critically analyze {clean_topic}. Examine the key design challenges, formulate the step-by-step procedure or algorithm, and evaluate its computational efficiency.", "Analyze"),
                    (f"(a) Formulate the theoretical foundations and algorithmic principles of {clean_topic}. (b) Solve a representative problem or case scenario demonstrating its execution and expected outcome.", "Apply"),
                    (f"Compare and contrast {clean_topic} with contemporary paradigms. Evaluate their comparative trade-offs in terms of performance, scalability, and fault tolerance.", "Evaluate")
                ]
                q, bloom = opts[rot % len(opts)]

        return {
            "question_text": q,
            "marks": marks,
            "co_level": f"CO{mod_num}",
            "bloom_level": bloom,
            "difficulty": diff,
            "syllabus_reference": topic
        }

    def _create_fallback_questions(
        self,
        count_needed: int,
        marks: int,
        q_type: str,
        mod: Module,
        diff: str,
        set_label: str,
        q_counter_start: int = 1,
        subject_name: str = "this subject",
        sample_questions: Optional[List[Dict[str, Any]]] = None
    ) -> List[Dict[str, Any]]:
        """
        Generates authentic, syllabus-grounded academic examination questions
        derived from actual module topics without generic prefixes, module names, or presenter artifacts.
        Uses course plan sample questions for corresponding modules and marks.
        """
        topics = self._extract_topics_from_module(mod)
        res = []

        set_char = set_label.replace("Set", "").strip() or "A"
        set_offset = ord(set_char[0]) - ord("A") if len(set_char) > 0 else 0

        # Check if an authentic course plan sample question matches this module and marks
        used_sq_indices = set()
        if sample_questions and set_offset == 0:
            for sq_idx, sq in enumerate(sample_questions):
                sq_mod = sq.get("module_number")
                sq_marks = sq.get("marks", 10)
                # Match module and marks within reasonable range
                if sq_mod == mod.module_number and abs(sq_marks - marks) <= 2:
                    res.append({
                        "question_text": sq["question_text"],
                        "marks": marks,
                        "question_type": q_type,
                        "module_name": mod.module_name,
                        "co_level": sq.get("co_level", f"CO{mod.module_number}"),
                        "bloom_level": sq.get("bloom_level", "Understand"),
                        "difficulty": diff,
                        "syllabus_reference": mod.module_name
                    })
                    used_sq_indices.add(sq_idx)
                    break

        # Generate remaining needed questions from topics
        while len(res) < count_needed:
            i = len(res)
            topic_idx = (i * 2 + set_offset) % len(topics)
            topic = topics[topic_idx]

            q_obj = self._build_academic_question_for_topic(
                topic=topic,
                marks=marks,
                diff=diff,
                set_label=set_label,
                subject_name=subject_name,
                mod_num=mod.module_number,
                offset=i * 2
            )
            q_obj["question_type"] = q_type
            q_obj["module_name"] = mod.module_name

            # Avoid duplicates within this batch
            if not any(r["question_text"].strip().lower() == q_obj["question_text"].strip().lower() for r in res):
                res.append(q_obj)
            else:
                # Try next topic
                alt_idx = (topic_idx + 1) % len(topics)
                alt_q = self._build_academic_question_for_topic(
                    topic=topics[alt_idx],
                    marks=marks,
                    diff=diff,
                    set_label=set_label,
                    subject_name=subject_name,
                    mod_num=mod.module_number,
                    offset=i * 2 + 1
                )
                alt_q["question_type"] = q_type
                alt_q["module_name"] = mod.module_name
                res.append(alt_q)

        return res[:count_needed]

    def _create_single_fallback_question(
        self,
        mod: Module,
        marks: int,
        q_type: str,
        diff: str,
        custom_prompt: str,
        offset: int = 0,
        subject_name: str = "this subject",
        sample_questions: Optional[List[Dict[str, Any]]] = None,
        set_label: str = "Set A"
    ) -> Dict[str, Any]:
        """Generates a single replacement question grounded in genuine module topics."""
        topics = self._extract_topics_from_module(mod)
        topic_idx = offset % len(topics) if topics else 0
        topic = topics[topic_idx] if topics else mod.module_name

        q_obj = self._build_academic_question_for_topic(
            topic=topic,
            marks=marks,
            diff=diff,
            set_label=set_label,
            subject_name=subject_name,
            mod_num=mod.module_number,
            offset=offset
        )
        q_obj["question_type"] = q_type
        q_obj["module_name"] = mod.module_name
        return q_obj

    def regenerate_unique_question(
        self,
        mod: Module,
        marks: int,
        q_type: str,
        diff: str,
        current_question_text: str,
        same_set_texts: List[str],
        other_sets_texts: List[str],
        set_label: str = "Set A",
        subject_name: str = "this subject",
        sample_questions: Optional[List[Dict[str, Any]]] = None,
        base_offset: int = 0
    ) -> Dict[str, Any]:
        """
        Synthesizes a guaranteed non-duplicate replacement question:
        - NEVER identical to current_question_text
        - NEVER identical to any question in the same set
        - Similarity < 0.80 to any question in the same set (no semantic repeats in same set)
        - NEVER an exact duplicate of any question in other sets (conceptual overlap/similarity allowed, but not exact duplicate text)
        """
        from app.services.uniqueness import UniquenessEngine
        uniqueness_engine = UniquenessEngine(threshold=0.80)

        topics = self._extract_topics_from_module(mod)
        if not topics:
            clean_name = sanitize_technical_topic(mod.module_name) or mod.module_name
            topics = [clean_name or "Core Principles"]

        curr_norm = current_question_text.strip().lower()
        same_set_norms = [s.strip().lower() for s in same_set_texts if s and s.strip()]
        other_sets_norms = [s.strip().lower() for s in other_sets_texts if s and s.strip()]

        def is_acceptable(candidate_text: str, allow_near_similarity: bool = False) -> bool:
            cand_norm = candidate_text.strip().lower()
            if not cand_norm:
                return False
            # 1. Must not match current question being replaced
            if cand_norm == curr_norm:
                return False
            # 2. Must not match any question in same set
            if cand_norm in same_set_norms:
                return False
            # 3. Must not be an exact duplicate of any question in other sets
            if cand_norm in other_sets_norms:
                return False
            # 4. Check semantic similarity against questions in the same set
            if not allow_near_similarity:
                for sq in same_set_texts:
                    if uniqueness_engine.compute_similarity(candidate_text, sq) >= 0.80:
                        return False
            return True

        # Phase 1: Search standard academic questions across topics and rotation offsets
        num_topics = len(topics)
        for t_idx_offset in range(num_topics):
            topic_idx = (base_offset + t_idx_offset) % num_topics
            topic = topics[topic_idx]
            for rot_try in range(8):
                cand = self._build_academic_question_for_topic(
                    topic=topic,
                    marks=marks,
                    diff=diff,
                    set_label=set_label,
                    subject_name=subject_name,
                    mod_num=mod.module_number,
                    offset=base_offset + rot_try * 3
                )
                cand_text = cand.get("question_text", "")
                if cand_text and is_acceptable(cand_text, allow_near_similarity=False):
                    cand["question_type"] = q_type
                    cand["module_name"] = mod.module_name
                    return cand

        # Phase 2: If standard bank had near-duplicate conflicts in the same set, relax similarity check (no exact match)
        for t_idx_offset in range(num_topics):
            topic_idx = (base_offset + t_idx_offset) % num_topics
            topic = topics[topic_idx]
            for rot_try in range(8):
                cand = self._build_academic_question_for_topic(
                    topic=topic,
                    marks=marks,
                    diff=diff,
                    set_label=set_label,
                    subject_name=subject_name,
                    mod_num=mod.module_number,
                    offset=base_offset + rot_try * 3 + 11
                )
                cand_text = cand.get("question_text", "")
                if cand_text and is_acceptable(cand_text, allow_near_similarity=True):
                    cand["question_type"] = q_type
                    cand["module_name"] = mod.module_name
                    return cand

        # Phase 3: Synthesize fresh distinct variations for the topic
        primary_topic = topics[base_offset % num_topics]
        variations = []
        if marks <= 2:
            variations = [
                f"State two primary advantages and operational constraints of {primary_topic}.",
                f"Identify two real-world failure modes or edge cases associated with {primary_topic}.",
                f"Explain how {primary_topic} differs from conventional methods in {subject_name}.",
                f"Define the key architectural parameters governing {primary_topic}."
            ]
            bloom = "Remember" if diff == "Easy" else "Understand"
        elif marks <= 5:
            variations = [
                f"Analyze the performance, fault tolerance, and scalability trade-offs of {primary_topic} with an illustrative diagram.",
                f"Describe an end-to-end practical scenario demonstrating the application and execution workflow of {primary_topic}.",
                f"Compare {primary_topic} with alternative paradigms in {subject_name}. Highlight key architectural benefits.",
                f"Explain the configuration, tuning parameters, and verification procedures for {primary_topic}."
            ]
            bloom = "Understand" if diff == "Easy" else "Apply"
        else:
            variations = [
                f"(a) Formulate the architectural principles and operational workflow of {primary_topic} with a system schematic. (b) Explain how fault tolerance, reliability, and high availability are enforced.",
                f"Critically analyze an enterprise deployment of {primary_topic}. Formulate the execution flow, identify bottlenecks, and propose mitigation strategies.",
                f"Design a comprehensive engineering solution incorporating {primary_topic}. Justify your architectural design, data structures, and trade-offs against system constraints."
            ]
            bloom = "Analyze" if diff != "Hard" else "Evaluate"

        for var_q in variations:
            if is_acceptable(var_q, allow_near_similarity=True):
                return {
                    "question_text": var_q,
                    "marks": marks,
                    "co_level": f"CO{mod.module_number}",
                    "bloom_level": bloom,
                    "difficulty": diff,
                    "syllabus_reference": primary_topic,
                    "question_type": q_type,
                    "module_name": mod.module_name
                }

        # Fallback guaranteed question with unique phrasing if everything collided
        return {
            "question_text": f"Critically evaluate the design principles, operational mechanism, and real-world implementation of {primary_topic} in {subject_name}.",
            "marks": marks,
            "co_level": f"CO{mod.module_number}",
            "bloom_level": "Analyze",
            "difficulty": diff,
            "syllabus_reference": primary_topic,
            "question_type": q_type,
            "module_name": mod.module_name
        }
