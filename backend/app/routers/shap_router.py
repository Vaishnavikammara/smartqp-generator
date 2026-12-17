"""Moderator Portal: SHAP analysis of submitted question papers."""
import json
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.auth import require_moderator
from app.database import get_db
from app.models import User, QuestionPaper, PaperRevision, ShapAnalysisReport, CorrectionComment, PaperReview, PaperStatusHistory

router = APIRouter(prefix="/api/moderator", tags=["Moderator SHAP Analysis"])


def shap_enabled() -> bool:
    """SHAP analysis can be switched off without removing it: SMARTQP_ENABLE_SHAP=false in backend/.env
    (set it to true to bring it back). Correction comments to the faculty work either way."""
    import os
    return os.getenv("SMARTQP_ENABLE_SHAP", "true").strip().lower() not in ("0", "false", "no", "off")


def require_shap():
    if not shap_enabled():
        raise HTTPException(status_code=404, detail="SHAP analysis is turned off on this server.")


def _summary(r: ShapAnalysisReport) -> Dict[str, Any]:
    return {"id": r.id, "paper_id": r.paper_id, "revision_id": r.revision_id, "revision_version": r.revision_version,
            "paper_model_version": r.paper_model_version, "question_model_version": r.question_model_version,
            "predicted_score": r.predicted_score, "rubric_score": r.rubric_score,
            "created_by_name": r.created_by_name, "created_at": r.created_at.isoformat() if r.created_at else None}


def _get_report(db: Session, report_id: int) -> ShapAnalysisReport:
    r = db.query(ShapAnalysisReport).filter(ShapAnalysisReport.id == report_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="SHAP report not found.")
    return r


@router.post("/papers/{paper_id}/shap-analysis")
def generate_shap_analysis(paper_id: int, current_user: User = Depends(require_moderator), db: Session = Depends(get_db)):
    require_shap()
    """Analyses the paper's current (latest revision) content and stores a report linked to paper and revision."""
    paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    if not any(s.questions for s in paper.sets):
        raise HTTPException(status_code=400, detail="This paper has no questions to analyse.")
    revision = db.query(PaperRevision).filter(PaperRevision.paper_id == paper.id).order_by(desc(PaperRevision.version_number)).first()
    from app.services.shap_analysis import build_report
    try:
        report = build_report(paper, revision)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"SHAP analysis failed: {e}")
    row = ShapAnalysisReport(
        paper_id=paper.id, revision_id=revision.id if revision else None,
        revision_version=revision.version_number if revision else None,
        paper_model_version=report["model_cards"][0]["version"], question_model_version=report["model_cards"][1]["version"],
        predicted_score=report["overall"]["predicted_score"], rubric_score=report["overall"]["rubric_score"],
        report_json=json.dumps(report, default=str), created_by=current_user.id, created_by_name=current_user.full_name)
    db.add(row)
    db.commit()
    db.refresh(row)
    report["report_id"] = row.id
    return {"report_id": row.id, "summary": _summary(row), "report": report}


@router.get("/papers/{paper_id}/shap-analysis")
def list_shap_reports(paper_id: int, current_user: User = Depends(require_moderator), db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    require_shap()
    rows = db.query(ShapAnalysisReport).filter(ShapAnalysisReport.paper_id == paper_id).order_by(desc(ShapAnalysisReport.created_at)).all()
    return [_summary(r) for r in rows]


@router.get("/shap-reports/{report_id}")
def get_shap_report(report_id: int, current_user: User = Depends(require_moderator), db: Session = Depends(get_db)):
    require_shap()
    r = _get_report(db, report_id)
    report = json.loads(r.report_json)
    report["report_id"] = r.id
    return {"summary": _summary(r), "report": report}


@router.get("/shap-reports/{report_id}/pdf")
def download_shap_report_pdf(report_id: int, current_user: User = Depends(require_moderator), db: Session = Depends(get_db)):
    require_shap()
    r = _get_report(db, report_id)
    from app.services.shap_analysis import report_pdf
    pdf = report_pdf(json.loads(r.report_json))
    name = f"SHAP_Analysis_Paper{r.paper_id}_Rev{r.revision_version or 0}_Report{r.id}.pdf"
    return Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/shap-model")
def shap_model_card(current_user: User = Depends(require_moderator)):
    require_shap()
    from app.services.shap_analysis import PAPER_MODEL, QUESTION_MODEL
    return {"models": [PAPER_MODEL.card(), QUESTION_MODEL.card()]}


# ------------------------------------------------------------------ correction comments (moderator side)
@router.get("/shap-reports/{report_id}/draft-comments")
def draft_correction_comments(report_id: int, current_user: User = Depends(require_moderator), db: Session = Depends(get_db)):
    require_shap()
    """Suggested comments for the faculty, drafted from what this SHAP report measured. The moderator edits them."""
    from app.services.corrections import draft_from_report
    r = _get_report(db, report_id)
    return draft_from_report(json.loads(r.report_json))


@router.post("/papers/{paper_id}/send-corrections")
def send_corrections_to_faculty(paper_id: int, payload: Dict[str, Any], current_user: User = Depends(require_moderator),
                                db: Session = Depends(get_db)):
    """Sends the moderator's correction comments back to the faculty: the paper goes to CHANGES_REQUESTED and
    each comment is stored so the faculty can apply it and resubmit."""
    from datetime import datetime
    from app.services.corrections import ACTIONS, serialize
    paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    if (paper.current_status or "").upper() == "APPROVED":
        raise HTTPException(status_code=400, detail="This paper is already approved.")
    general = str(payload.get("general_comment") or "").strip()
    items = [c for c in (payload.get("comments") or []) if isinstance(c, dict) and str(c.get("comment") or "").strip()]
    if not general and not items:
        raise HTTPException(status_code=400, detail="Write at least one comment for the faculty.")
    from app.models import Question
    prev_round = db.query(CorrectionComment).filter(CorrectionComment.paper_id == paper.id) \
        .order_by(CorrectionComment.review_round.desc()).first()
    rnd = (prev_round.review_round + 1) if prev_round else 1
    # comments of earlier rounds that were never addressed are replaced by this round's
    db.query(CorrectionComment).filter(CorrectionComment.paper_id == paper.id, CorrectionComment.status == "open") \
        .update({"status": "superseded"})
    rows = []
    report_id = payload.get("report_id")
    for c in items:
        q = db.query(Question).filter(Question.id == c.get("question_id")).first() if c.get("question_id") else None
        if q is not None and q.paper_set and q.paper_set.paper_id != paper.id:
            raise HTTPException(status_code=400, detail="A comment refers to a question of another paper.")
        action = c.get("action") if c.get("action") in ACTIONS else ("regenerate" if q is not None else "note")
        target = str(c.get("target_bloom") or "").upper() or None
        if action == "set_bloom" and target not in ("L1", "L2", "L3", "L4"):
            raise HTTPException(status_code=400, detail="A 'change Bloom level' comment needs a level from L1 to L4.")
        row = CorrectionComment(
            paper_id=paper.id, shap_report_id=report_id, review_round=rnd, question_id=q.id if q else None,
            set_label=q.paper_set.set_label if q is not None and q.paper_set else None,
            question_number=q.question_number if q is not None else None,
            sub_label=q.sub_question_label if q is not None else None,
            question_excerpt=(q.question_text or "")[:220] if q is not None else None,
            action=action if q is not None else "note", target_bloom=target if action == "set_bloom" else None,
            comment=str(c["comment"]).strip(), source=c.get("source") if c.get("source") in ("shap", "moderator") else "moderator",
            created_by=current_user.id, created_by_name=current_user.full_name)
        db.add(row)
        rows.append(row)
    if general:
        db.add(CorrectionComment(paper_id=paper.id, shap_report_id=report_id, review_round=rnd, action="note",
                                 comment=general, source="moderator", created_by=current_user.id,
                                 created_by_name=current_user.full_name))
    summary = (general + "\n\n" if general else "") + f"{len(rows)} question-level correction comment(s) attached" + \
        (f" from SHAP report #{report_id}." if report_id else ".")
    old_status = paper.current_status or "UNDER_REVIEW"
    paper.current_status, paper.status = "CHANGES_REQUESTED", "changes_requested"
    paper.moderator_comments = summary
    paper.updated_at = datetime.utcnow()
    db.add(PaperReview(paper_id=paper.id, moderator_id=current_user.id, moderator_name=current_user.full_name,
                       comments=summary, review_status="CHANGES_REQUESTED", reviewed_at=datetime.utcnow()))
    db.add(PaperStatusHistory(paper_id=paper.id, previous_status=old_status, new_status="CHANGES_REQUESTED",
                              changed_by=current_user.id, changed_by_name=current_user.full_name,
                              changed_by_role="moderator", remarks=summary))
    db.commit()
    return {"status": "success", "current_status": "CHANGES_REQUESTED", "review_round": rnd,
            "comments": [serialize(r) for r in rows]}


@router.get("/papers/{paper_id}/correction-comments")
def moderator_correction_comments(paper_id: int, current_user: User = Depends(require_moderator), db: Session = Depends(get_db)):
    """All rounds of correction comments with what the faculty did about each (applied / done / open)."""
    from app.services.corrections import serialize
    rows = db.query(CorrectionComment).filter(CorrectionComment.paper_id == paper_id) \
        .order_by(CorrectionComment.review_round.desc(), CorrectionComment.set_label, CorrectionComment.question_number,
                  CorrectionComment.id).all()
    return [serialize(r) for r in rows]
