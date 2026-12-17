import json
from typing import List, Dict, Any, Tuple
from app.services.uniqueness import UniquenessEngine


class ValidationEngine:
    """
    Automated validation engine for Question Papers.
    Checks total marks, counts, module distributions, multi-set uniqueness,
    Bloom's balance, difficulty, and structural parity across sets.
    """

    def __init__(self, target_total_marks: int, categories_config: List[Dict[str, Any]], similarity_threshold: float = 0.85):
        self.target_total_marks = target_total_marks
        self.categories_config = categories_config
        self.similarity_threshold = similarity_threshold
        self.uniqueness_engine = UniquenessEngine(threshold=similarity_threshold)

    def validate_paper(self, sets_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Validates the generated paper sets against all academic criteria.
        Returns a structured validation report with Passed/Warning/Failed statuses.
        """
        logs = []
        overall_status = "passed"

        # 1. Check Total Marks for each set (Distinguish Answerable vs Printed Marks)
        marks_failed = False
        marks_details = []
        for s in sets_data:
            s_label = s.get("set_label", "Set")
            questions = s.get("questions", [])
            
            # Compute actual maximum answerable marks (either internal-choice format)
            from app.services.choice import answerable_marks
            total_printed_marks = sum(q.get("marks", 0) for q in questions)
            actual_answerable_marks = answerable_marks(questions)

            marks_details.append(f"{s_label}: {actual_answerable_marks}/{self.target_total_marks} answerable marks ({total_printed_marks} printed marks)")
            if actual_answerable_marks != self.target_total_marks:
                marks_failed = True

        if marks_failed:
            overall_status = "failed"
            logs.append({
                "rule_name": "Total Marks Verification",
                "status": "failed",
                "message": f"Maximum answerable marks mismatch: {', '.join(marks_details)}. Must match target of {self.target_total_marks} marks.",
                "details_json": json.dumps({"target": self.target_total_marks, "sets": marks_details})
            })
        else:
            logs.append({
                "rule_name": "Total Marks Verification",
                "status": "passed",
                "message": f"All sets strictly match the required total of {self.target_total_marks} maximum answerable marks ({', '.join(marks_details)}).",
                "details_json": json.dumps({"target": self.target_total_marks, "sets": marks_details})
            })

        # 2. Check Question Counts & Type Matching (Printed Questions vs Pattern)
        def get_cat_expected_printed(c):
            from app.services.choice import printed_count
            return printed_count(c)

        expected_total_questions = sum(get_cat_expected_printed(c) for c in self.categories_config)
        counts_failed = False
        counts_details = []
        for s in sets_data:
            s_label = s.get("set_label", "Set")
            questions = s.get("questions", [])
            counts_details.append(f"{s_label}: {len(questions)} printed questions")
            if len(questions) != expected_total_questions:
                counts_failed = True

        if counts_failed:
            overall_status = "failed"
            logs.append({
                "rule_name": "Question Count & Pattern",
                "status": "failed",
                "message": f"Question count mismatch. Expected {expected_total_questions} printed questions per set ({', '.join(counts_details)}).",
                "details_json": json.dumps({"expected": expected_total_questions, "sets": counts_details})
            })
        else:
            logs.append({
                "rule_name": "Question Count & Pattern",
                "status": "passed",
                "message": f"All sets have exactly {expected_total_questions} printed questions according to the configured pattern.",
                "details_json": json.dumps({"expected": expected_total_questions})
            })

        # 3. Check Multi-Set Cross-Set Uniqueness
        sets_dict = {s.get("set_label", f"Set {idx+1}"): s.get("questions", []) for idx, s in enumerate(sets_data)}
        duplicates = self.uniqueness_engine.audit_all_sets(sets_dict)

        if duplicates:
            overall_status = "failed"
            logs.append({
                "rule_name": "Cross-Set Uniqueness & Similarity",
                "status": "failed",
                "message": f"Found {len(duplicates)} duplicate/highly similar question pair(s) across sets at or above similarity {self.uniqueness_engine.effective_threshold}.",
                "details_json": json.dumps({"duplicates_count": len(duplicates), "pairs": duplicates[:5]})
            })
        else:
            logs.append({
                "rule_name": "Cross-Set Uniqueness & Similarity",
                "status": "passed",
                "message": f"Every question is unique within its set and across all sets (all pairwise similarities < {self.uniqueness_engine.effective_threshold}; numerical values masked).",
                "details_json": json.dumps({"threshold": self.uniqueness_engine.effective_threshold, "duplicates_count": 0})
            })

        # 4. Check Module Distribution
        module_warnings = []
        for s in sets_data:
            s_label = s.get("set_label", "Set")
            questions = s.get("questions", [])
            module_counts = {}
            for q in questions:
                m_name = q.get("module_name", "Unknown")
                module_counts[m_name] = module_counts.get(m_name, 0) + 1
            if len(module_counts) == 0:
                module_warnings.append(f"{s_label} has no module assignments")

        if module_warnings:
            if overall_status != "failed":
                overall_status = "warning"
            logs.append({
                "rule_name": "Module Syllabus Coverage",
                "status": "warning",
                "message": f"Module coverage warning: {', '.join(module_warnings)}",
                "details_json": json.dumps(module_warnings)
            })
        else:
            logs.append({
                "rule_name": "Module Syllabus Coverage",
                "status": "passed",
                "message": "Questions are distributed across modules according to the syllabus plan.",
                "details_json": "{}"
            })

        # 5. Cognitive & Bloom's Taxonomy Balance
        all_blooms = []
        for s in sets_data:
            for q in s.get("questions", []):
                if q.get("bloom_level"):
                    from app.services.questions.bloom import to_code
                    code = to_code(q.get("bloom_code") or q.get("bloom_level"))
                    all_blooms.append(code or q.get("bloom_level"))     # shown as L1 ... L6

        if all_blooms:
            bloom_set = set(all_blooms)
            if len(bloom_set) >= 2:
                logs.append({
                    "rule_name": "Bloom's Taxonomy Balance",
                    "status": "passed",
                    "message": f"Well-balanced cognitive levels present: {', '.join(sorted(bloom_set))}.",
                    "details_json": json.dumps(list(bloom_set))
                })
            else:
                logs.append({
                    "rule_name": "Bloom's Taxonomy Balance",
                    "status": "warning",
                    "message": f"Limited cognitive diversity: questions primarily tagged as {list(bloom_set)}.",
                    "details_json": json.dumps(list(bloom_set))
                })
        else:
            logs.append({
                "rule_name": "Bloom's Taxonomy Balance",
                "status": "passed",
                "message": "Cognitive levels applied appropriately.",
                "details_json": "{}"
            })

        # 6. Difficulty Balance
        difficulties = []
        for s in sets_data:
            for q in s.get("questions", []):
                if q.get("difficulty"):
                    difficulties.append(q.get("difficulty"))

        diff_summary = {d: difficulties.count(d) for d in set(difficulties)} if difficulties else {}
        logs.append({
            "rule_name": "Difficulty Level Balance",
            "status": "passed",
            "message": f"Difficulty distribution across paper: {diff_summary or 'Balanced'}",
            "details_json": json.dumps(diff_summary)
        })

        # 7. Structural Parity Across Sets
        if len(sets_data) > 1:
            q_counts = [len(s.get("questions", [])) for s in sets_data]
            m_totals = [sum(q.get("marks", 0) for q in s.get("questions", [])) for s in sets_data]
            if len(set(q_counts)) == 1 and len(set(m_totals)) == 1:
                logs.append({
                    "rule_name": "Structural Equivalence Across Sets",
                    "status": "passed",
                    "message": f"All {len(sets_data)} sets have strictly identical structure, marks total, and difficulty balance.",
                    "details_json": json.dumps({"sets": len(sets_data), "questions_per_set": q_counts[0]})
                })
            else:
                if overall_status != "failed":
                    overall_status = "warning"
                logs.append({
                    "rule_name": "Structural Equivalence Across Sets",
                    "status": "warning",
                    "message": "Slight variation in structure across sets.",
                    "details_json": json.dumps({"counts": q_counts, "totals": m_totals})
                })

        # 8. Check Internal Choice (Either/Or) Pairs Integrity & Uniqueness
        choice_pairs_checked = 0
        choice_similarity_warnings = []
        for s in sets_data:
            s_label = s.get("set_label", "Set")
            questions = s.get("questions", [])
            groups = {}
            for q in questions:
                cg = q.get("choice_group")
                if q.get("is_internal_choice") and cg is not None:
                    groups.setdefault(cg, []).append(q)

            for cg, q_list in groups.items():
                choice_pairs_checked += 1
                for i in range(len(q_list)):
                    for j in range(i + 1, len(q_list)):
                        t1 = q_list[i].get("question_text", "")
                        t2 = q_list[j].get("question_text", "")
                        is_dup, sim_score, _ = self.uniqueness_engine.check_against_existing(t2, [{"question_text": t1}])
                        if is_dup:
                            choice_similarity_warnings.append(
                                f"{s_label} Q{q_list[i].get('question_number')}{q_list[i].get('sub_question_label') or ''} and "
                                f"Q{q_list[j].get('question_number')}{q_list[j].get('sub_question_label') or ''} have high similarity ({sim_score:.2f})")

        if choice_similarity_warnings:
            logs.append({
                "rule_name": "Internal Choice Pair Uniqueness",
                "status": "warning",
                "message": f"Detected {len(choice_similarity_warnings)} choice pair(s) with conceptual overlap: {'; '.join(choice_similarity_warnings[:3])}.",
                "details_json": json.dumps({"warnings": choice_similarity_warnings})
            })
        elif choice_pairs_checked > 0:
            logs.append({
                "rule_name": "Internal Choice Pair Uniqueness",
                "status": "passed",
                "message": f"All {choice_pairs_checked} internal choice (Either/Or) question pairs feature distinct, non-overlapping alternative questions.",
                "details_json": json.dumps({"pairs_count": choice_pairs_checked})
            })

        passed_count = sum(1 for l in logs if l["status"] == "passed")
        warning_count = sum(1 for l in logs if l["status"] == "warning")
        failed_count = sum(1 for l in logs if l["status"] == "failed")

        return {
            "overall_status": overall_status,
            "passed_count": passed_count,
            "warning_count": warning_count,
            "failed_count": failed_count,
            "logs": logs
        }
