"""
Moderator correction comments: drafted from a SHAP report, sent back to the faculty, applied, resubmitted.

Draft comments are derived from the same measured features the SHAP report explains (Bloom above the
CO's level, near-duplicates, demand that does not suit the marks, weak syllabus grounding, ...). Each
comment carries an ACTION that SmartQP can carry out for the faculty:
  regenerate - replace the question with a new one (same marks, CO and Bloom level, different content)
  set_bloom  - replace the question with one written at `target_bloom` (e.g. lower it to the CO's level)
  note       - advice the faculty acts on by editing the question; marked done by hand
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

ACTIONS = ("regenerate", "set_bloom", "note")


def _val(row: Dict[str, Any], feature: str) -> Optional[float]:
    for c in row.get("contributions") or []:
        if c.get("feature") == feature:
            try:
                return float(c.get("value"))
            except (TypeError, ValueError):
                return None
    return None


def draft_from_report(report: Dict[str, Any], limit: int = 15) -> Dict[str, Any]:
    """{"general": str, "comments": [...]} suggested from a SHAP report. The moderator edits, removes or adds
    comments before sending them."""
    out: List[Dict[str, Any]] = []
    for row in report.get("question_explanations") or []:
        reasons, action, target = [], "regenerate", None
        bloom, co, co_level = row.get("bloom"), row.get("co") or "its CO", row.get("co_level")
        v = lambda f: _val(row, f)
        if v("bloom_within_co") is not None and v("bloom_within_co") < 0.5 and co_level:
            reasons.append(f"It tests {bloom}, above the level of {co} ({co_level}). Rewrite it at {co_level}.")
            action, target = "set_bloom", co_level
        if v("max_sim_same_set") is not None and v("max_sim_same_set") >= 0.8:
            reasons.append(f"It is nearly the same as another question in {row.get('set')} "
                           f"(similarity {v('max_sim_same_set'):.2f}). Replace it with a question on a different topic.")
        elif v("max_sim_other_sets") is not None and v("max_sim_other_sets") >= 0.85:
            reasons.append(f"It nearly repeats a question of another set (similarity {v('max_sim_other_sets'):.2f}). "
                           f"Use a different topic or situation.")
        if v("marks_bloom_fit") is not None and v("marks_bloom_fit") < 0.5:
            reasons.append(f"What it asks does not suit {row.get('marks')} marks. Set a question whose answer fits the marks.")
        elif v("length_fit") is not None and v("length_fit") < 0.5:
            reasons.append(f"Its length does not suit {row.get('marks')} marks.")
        if v("syllabus_overlap") is not None and v("syllabus_overlap") < 0.2:
            reasons.append(f"It shares few terms with the syllabus of {row.get('module')}. Ground it in a syllabus topic.")
        if v("command_clarity") is not None and v("command_clarity") < 0.5:
            reasons.append("It has no clear command verb from the Bloom verb list.")
        if v("data_completeness") is not None and v("data_completeness") < 0.5:
            reasons.append("It is a numerical without all the data needed to solve it.")
        if v("diagram_consistency") is not None and v("diagram_consistency") < 0.5:
            reasons.append("It refers to a figure that is not attached. Add the figure or remove the reference.")
            if len(reasons) == 1:
                action = "note"
        if not reasons and (row.get("predicted_score") or 100) < 55:
            neg = [c["label"] for c in sorted(row.get("contributions") or [], key=lambda c: c["shap"]) if c["shap"] < 0][:2]
            reasons.append(f"Low quality score ({row['predicted_score']:.0f}/100), mainly from: {', '.join(neg)}.")
        if not reasons:
            continue
        out.append({
            "question_id": row.get("question_id"), "set_label": row.get("set"), "question_number": row.get("number"),
            "sub_label": row.get("label") or None, "question_excerpt": (row.get("text") or "")[:220],
            "marks": row.get("marks"), "bloom": bloom, "co": row.get("co"), "co_level": co_level,
            "action": action, "target_bloom": target, "comment": " ".join(reasons), "source": "shap",
            "score": row.get("predicted_score"),
        })
    out.sort(key=lambda c: (c["score"] if c["score"] is not None else 100))
    out = out[:limit]
    out.sort(key=lambda c: (c["set_label"] or "", c["question_number"] or 0, c["sub_label"] or ""))
    general = [f"- {r['message']}" for r in report.get("recommendations") or [] if r.get("severity") in ("high", "medium")]
    return {"general": "\n".join(general[:8]), "comments": out}


def serialize(c) -> Dict[str, Any]:
    return {k: getattr(c, k) for k in (
        "id", "paper_id", "shap_report_id", "review_round", "question_id", "set_label", "question_number", "sub_label",
        "question_excerpt", "action", "target_bloom", "comment", "source", "status", "faculty_note", "text_before",
        "text_after", "created_by_name")} | {
        "created_at": c.created_at.isoformat() if c.created_at else None,
        "resolved_at": c.resolved_at.isoformat() if c.resolved_at else None}


def apply_comment(db, comment, user) -> Dict[str, Any]:
    """Carries out the comment's action on its question and records the before/after text."""
    from app.models import Question
    if comment.status not in ("open",):
        return serialize(comment)
    if comment.action == "note" or not comment.question_id:
        raise ValueError("This comment asks for a manual change: edit the question, then mark the comment as done.")
    q = db.query(Question).filter(Question.id == comment.question_id).first()
    if q is None:
        raise ValueError("The question this comment refers to no longer exists.")
    before = q.question_text
    from app.routers.papers_router import regenerate_single_question
    target = comment.target_bloom if comment.action == "set_bloom" else None
    regenerate_single_question(q.id, user, db, target_bloom=target, hint=comment.comment)
    db.refresh(q)
    if (q.question_text or "").strip() == (before or "").strip():
        raise ValueError("SmartQP could not produce a different question for this comment; edit it by hand.")
    comment.text_before, comment.text_after = before, q.question_text
    comment.status, comment.resolved_at = "applied", datetime.utcnow()
    db.commit()
    return serialize(comment)
