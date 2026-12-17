"""
Internal-choice formats.

question_pair (default): the student answers EITHER question 11 OR question 12, and each of them has two
    parts (a) and (b). With 10 marks per part, Q11 = 11(a) + 11(b) = 20 marks. All four parts share one CO;
    12(a) mirrors 11(a) and 12(b) mirrors 11(b) in Bloom level and kind (scenario, numerical, ...).
    Stored rows: question_number 11/12, sub_question_label a/b, the same choice_group for all four.
alternatives (older papers): question 11 is "(a) OR (b)"; both rows have question_number 11.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Iterable, List


def is_choice(cat: Dict[str, Any]) -> bool:
    return bool(cat.get("has_internal_choice") or cat.get("enable_internal_choice"))


def style(cat: Dict[str, Any]) -> str:
    if not is_choice(cat):
        return "none"
    cs = cat.get("choice_style")
    if cs in ("alternatives", "question_pair"):
        return cs
    # Setups saved before the choice style existed: read it from the counts. "8 questions, 16 printed"
    # is (a) OR (b) inside each question; "4 questions, 16 printed" is EITHER Q11 (a)+(b) OR Q12 (a)+(b).
    try:
        n_main, n_q = int(cat.get("num_main_questions") or 0), int(cat.get("num_questions") or 0)
    except (TypeError, ValueError):
        n_main, n_q = 0, 0
    if n_main and n_q and n_q <= 2 * n_main:    # pair style always prints 4 per answered question
        return "alternatives"
    return "question_pair"


def num_pairs(cat: Dict[str, Any]) -> int:
    n = cat.get("num_main_questions")
    if n:
        return max(1, int(n))
    q = int(cat.get("num_questions") or 0)
    return max(1, q // (4 if style(cat) == "question_pair" else 2))


def printed_count(cat: Dict[str, Any]) -> int:
    st = style(cat)
    if st == "question_pair":
        return num_pairs(cat) * 4
    if st == "alternatives":
        return num_pairs(cat) * int(cat.get("alternatives_per_question") or 2)
    return int(cat.get("num_questions") or 0)


def answerable_marks(rows: Iterable[Any], get: Callable[[Any, str], Any] = None) -> int:
    """Maximum marks a student can score from these questions. Works for both formats: in a choice group
    whose rows all share one question number (alternatives) one row counts; when the group holds two
    question numbers (question_pair) every part of the first question counts."""
    get = get or (lambda r, k: r.get(k) if isinstance(r, dict) else getattr(r, k, None))
    total = 0
    groups: Dict[Any, List[Any]] = {}
    for r in rows:
        cg = get(r, "choice_group")
        if get(r, "is_internal_choice") and cg is not None:
            groups.setdefault(cg, []).append(r)
        else:
            total += int(get(r, "marks") or 0)
    for rs in groups.values():
        nums = sorted({get(r, "question_number") for r in rs if get(r, "question_number") is not None})
        if len(nums) <= 1:
            total += int(get(rs[0], "marks") or 0)
        else:
            total += sum(int(get(r, "marks") or 0) for r in rs if get(r, "question_number") == nums[0])
    return total
