import json
from datetime import datetime
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import desc, func

from app.database import get_db
from app.models import (
    User, QuestionPaper, PaperSet, Question,
    PaperRevision, PaperReview, PaperStatusHistory, ShapAnalysisReport
)
from app.schemas import (
    QuestionPaperOut, QuestionPaperListItem,
    ModeratorRequestChangesRequest, ModeratorRejectRequest,
    ApprovalOtpVerifyRequest, ModeratorEditPaperRequest,
    ModeratorDashboardStats, PaperRevisionOut, PaperReviewOut, PaperStatusHistoryOut
)
from app.auth import get_current_user, require_moderator
from app.services.otp_service import (
    create_and_store_paper_approval_otp, verify_paper_approval_otp
)

router = APIRouter(prefix="/api/moderator", tags=["Moderator Portal"])


def serialize_paper_content(paper: QuestionPaper) -> str:
    """Serializes complete paper questions, sets, and instructions to JSON for revisions."""
    sets_data = []
    for s in paper.sets:
        q_data = []
        for q in s.questions:
            q_data.append({
                "id": q.id,
                "question_number": q.question_number,
                "question_text": q.question_text,
                "marks": q.marks,
                "question_type": q.question_type,
                "module_name": q.module_name,
                "co_level": q.co_level,
                "bloom_level": q.bloom_level,
                "difficulty": q.difficulty,
                "choice_group": q.choice_group,
                "sub_question_label": q.sub_question_label,
                "is_internal_choice": q.is_internal_choice,
                "syllabus_reference": q.syllabus_reference
            })
        sets_data.append({
            "id": s.id,
            "set_label": s.set_label,
            "total_marks": s.total_marks,
            "questions": q_data
        })
    content = {
        "title": paper.title,
        "instructions": paper.instructions,
        "total_marks": paper.total_marks,
        "duration_minutes": paper.duration_minutes,
        "examination_name": paper.examination_name,
        "examination_type": paper.examination_type,
        "num_sets": paper.num_sets,
        "sets": sets_data
    }
    return json.dumps(content, default=str)


@router.get("/dashboard", response_model=Dict[str, Any])
def get_moderator_dashboard(
    current_user: User = Depends(require_moderator),
    db: Session = Depends(get_db)
):
    """
    Returns dashboard counts and statistics for Moderator Portal.
    """
    total_received = db.query(QuestionPaper).filter(
        QuestionPaper.current_status.in_([
            "SUBMITTED", "UNDER_REVIEW", "CHANGES_REQUESTED", "RESUBMITTED", "APPROVED", "REJECTED"
        ])
    ).count()

    pending_reviews = db.query(QuestionPaper).filter(
        QuestionPaper.current_status.in_(["SUBMITTED", "RESUBMITTED"])
    ).count()

    under_review = db.query(QuestionPaper).filter(
        QuestionPaper.current_status == "UNDER_REVIEW"
    ).count()

    changes_requested = db.query(QuestionPaper).filter(
        QuestionPaper.current_status == "CHANGES_REQUESTED"
    ).count()

    resubmitted = db.query(QuestionPaper).filter(
        QuestionPaper.current_status == "RESUBMITTED"
    ).count()

    approved = db.query(QuestionPaper).filter(
        QuestionPaper.current_status == "APPROVED"
    ).count()

    rejected = db.query(QuestionPaper).filter(
        QuestionPaper.current_status == "REJECTED"
    ).count()

    # Recent submissions
    recent_query = db.query(QuestionPaper).filter(
        QuestionPaper.current_status.in_([
            "SUBMITTED", "UNDER_REVIEW", "CHANGES_REQUESTED", "RESUBMITTED", "APPROVED", "REJECTED"
        ])
    ).order_by(desc(QuestionPaper.updated_at)).limit(10).all()

    recent_papers = []
    for p in recent_query:
        recent_papers.append({
            "id": p.id,
            "title": p.title,
            "subject_name": p.subject.subject_name if p.subject else "N/A",
            "course_name": p.subject.course_name if p.subject else "N/A",
            "faculty_name": p.faculty_name or (p.user.full_name if p.user else "Faculty"),
            "current_status": p.current_status or p.status.upper(),
            "submitted_at": p.submitted_at.isoformat() if p.submitted_at else p.created_at.isoformat(),
            "updated_at": p.updated_at.isoformat() if p.updated_at else p.created_at.isoformat(),
            "total_marks": p.total_marks,
            "num_sets": p.num_sets
        })

    return {
        "stats": {
            "total_received": total_received,
            "pending_reviews": pending_reviews,
            "under_review": under_review,
            "changes_requested": changes_requested,
            "resubmitted": resubmitted,
            "approved": approved,
            "rejected": rejected
        },
        "recent_papers": recent_papers,
        "moderator_name": current_user.full_name
    }


@router.get("/pending-papers", response_model=List[Dict[str, Any]])
def get_pending_papers(
    status_filter: Optional[str] = None,
    current_user: User = Depends(require_moderator),
    db: Session = Depends(get_db)
):
    """
    Returns list of question papers submitted by faculty awaiting review.
    """
    valid_statuses = ["SUBMITTED", "UNDER_REVIEW", "RESUBMITTED", "CHANGES_REQUESTED"]
    query = db.query(QuestionPaper)

    if status_filter and status_filter.upper() in ["SUBMITTED", "UNDER_REVIEW", "RESUBMITTED", "CHANGES_REQUESTED", "APPROVED", "REJECTED"]:
        query = query.filter(QuestionPaper.current_status == status_filter.upper())
    else:
        query = query.filter(QuestionPaper.current_status.in_(valid_statuses))

    papers = query.order_by(desc(QuestionPaper.submitted_at), desc(QuestionPaper.updated_at)).all()

    results = []
    for p in papers:
        rev_count = db.query(PaperRevision).filter(PaperRevision.paper_id == p.id).count()
        latest_rev = db.query(PaperRevision).filter(PaperRevision.paper_id == p.id).order_by(desc(PaperRevision.version_number)).first()
        latest_shap = db.query(ShapAnalysisReport).filter(ShapAnalysisReport.paper_id == p.id).order_by(desc(ShapAnalysisReport.created_at)).first()
        results.append({
            "latest_revision_id": latest_rev.id if latest_rev else None,
            "latest_revision_version": latest_rev.version_number if latest_rev else None,
            "latest_shap_report": {
                "id": latest_shap.id, "predicted_score": latest_shap.predicted_score,
                "revision_id": latest_shap.revision_id, "revision_version": latest_shap.revision_version,
                "is_current": (latest_shap.revision_id == (latest_rev.id if latest_rev else None)),
                "created_at": latest_shap.created_at.isoformat() if latest_shap.created_at else None,
            } if latest_shap else None,
            "id": p.id,
            "title": p.title,
            "subject_name": p.subject.subject_name if p.subject else "N/A",
            "course_name": p.subject.course_name if p.subject else "N/A",
            "course_code": p.subject.subject_code if p.subject else "N/A",
            "semester": p.subject.semester if p.subject else "N/A",
            "faculty_name": p.faculty_name or (p.user.full_name if p.user else "Faculty"),
            "faculty_email": p.user.email if p.user else "",
            "department": p.subject.department_name if p.subject else (p.user.department if p.user else "N/A"),
            "current_status": p.current_status or p.status.upper(),
            "submitted_at": p.submitted_at.isoformat() if p.submitted_at else p.created_at.isoformat(),
            "updated_at": p.updated_at.isoformat() if p.updated_at else p.created_at.isoformat(),
            "total_marks": p.total_marks,
            "num_sets": p.num_sets,
            "revision_count": rev_count,
            "moderator_comments": p.moderator_comments,
            "rejection_reason": p.rejection_reason
        })

    return results


@router.get("/papers/{paper_id}", response_model=Dict[str, Any])
def get_paper_details_for_moderator(
    paper_id: int,
    current_user: User = Depends(require_moderator),
    db: Session = Depends(get_db)
):
    """
    Returns full question paper details, complete sets, questions, syllabus info,
    revisions, and review logs for the moderator review page.
    """
    paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Question paper not found.")

    # Revisions
    revisions = db.query(PaperRevision).filter(
        PaperRevision.paper_id == paper.id
    ).order_by(desc(PaperRevision.version_number)).all()

    # Reviews
    reviews = db.query(PaperReview).filter(
        PaperReview.paper_id == paper.id
    ).order_by(desc(PaperReview.reviewed_at)).all()

    # Status History
    history = db.query(PaperStatusHistory).filter(
        PaperStatusHistory.paper_id == paper.id
    ).order_by(desc(PaperStatusHistory.changed_at)).all()

    # Sets & Questions
    sets_data = []
    for s in paper.sets:
        q_data = []
        for q in s.questions:
            q_data.append({
                "id": q.id,
                "question_number": q.question_number,
                "question_text": q.question_text,
                "marks": q.marks,
                "question_type": q.question_type,
                "module_id": q.module_id,
                "module_name": q.module_name,
                "co_level": q.co_level,
                "bloom_level": q.bloom_level,
                "difficulty": q.difficulty,
                "choice_group": q.choice_group,
                "sub_question_label": q.sub_question_label,
                "is_internal_choice": q.is_internal_choice,
                "syllabus_reference": q.syllabus_reference,
                "bloom_code": q.bloom_code,
                "bloom_reason": q.bloom_reason,
                "keywords": q.keywords,
                "diagram_svg": q.diagram_svg,
                "diagram_caption": q.diagram_caption,
                "figure_json": q.figure_json,
            })
        sets_data.append({
            "id": s.id,
            "set_label": s.set_label,
            "total_marks": s.total_marks,
            "questions": q_data
        })

    return {
        "id": paper.id,
        "title": paper.title,
        "subject_id": paper.subject_id,
        "subject_name": paper.subject.subject_name if paper.subject else "N/A",
        "course_name": paper.subject.course_name if paper.subject else "N/A",
        "course_code": paper.subject.subject_code if paper.subject else "N/A",
        "semester": paper.subject.semester if paper.subject else "N/A",
        "academic_year": paper.subject.academic_year if paper.subject else "N/A",
        "department_name": paper.subject.department_name if paper.subject else "N/A",
        "school_name": paper.school_name or (paper.subject.school_name if paper.subject else "N/A"),
        "program_name": paper.program_name or (paper.subject.program_name if paper.subject else "N/A"),
        "faculty_name": paper.faculty_name or (paper.user.full_name if paper.user else "Faculty"),
        "faculty_email": paper.user.email if paper.user else "",
        "current_status": paper.current_status or paper.status.upper(),
        "status": paper.status,
        "total_marks": paper.total_marks,
        "duration_minutes": paper.duration_minutes,
        "examination_name": paper.examination_name,
        "examination_type": paper.examination_type,
        "num_sets": paper.num_sets,
        "instructions": paper.instructions,
        "submitted_at": paper.submitted_at.isoformat() if paper.submitted_at else None,
        "approved_at": paper.approved_at.isoformat() if paper.approved_at else None,
        "approved_by_name": paper.approved_by_name,
        "moderator_comments": paper.moderator_comments,
        "rejection_reason": paper.rejection_reason,
        "created_at": paper.created_at.isoformat(),
        "updated_at": paper.updated_at.isoformat(),
        "sets": sets_data,
        "revisions": [
            {
                "id": r.id,
                "version_number": r.version_number,
                "created_by_role": r.created_by_role,
                "created_by_name": r.created_by_name,
                "revision_notes": r.revision_notes,
                "created_at": r.created_at.isoformat()
            } for r in revisions
        ],
        "reviews": [
            {
                "id": rv.id,
                "moderator_name": rv.moderator_name,
                "comments": rv.comments,
                "review_status": rv.review_status,
                "reviewed_at": rv.reviewed_at.isoformat()
            } for rv in reviews
        ],
        "status_history": [
            {
                "id": h.id,
                "previous_status": h.previous_status,
                "new_status": h.new_status,
                "changed_by_name": h.changed_by_name,
                "changed_by_role": h.changed_by_role,
                "changed_at": h.changed_at.isoformat(),
                "remarks": h.remarks
            } for h in history
        ]
    }


@router.post("/papers/{paper_id}/start-review")
def start_paper_review(
    paper_id: int,
    current_user: User = Depends(require_moderator),
    db: Session = Depends(get_db)
):
    """
    Transitions paper status from SUBMITTED or RESUBMITTED to UNDER_REVIEW.
    """
    paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Question paper not found.")

    old_status = paper.current_status or "SUBMITTED"
    if old_status in ["SUBMITTED", "RESUBMITTED"]:
        paper.current_status = "UNDER_REVIEW"
        paper.status = "under_review"
        paper.updated_at = datetime.utcnow()

        history = PaperStatusHistory(
            paper_id=paper.id,
            previous_status=old_status,
            new_status="UNDER_REVIEW",
            changed_by=current_user.id,
            changed_by_name=current_user.full_name,
            changed_by_role="moderator",
            remarks="Moderator began formal review process"
        )
        db.add(history)
        db.commit()

    return {
        "status": "success",
        "message": f"Paper #{paper_id} status updated to UNDER_REVIEW",
        "current_status": paper.current_status
    }


@router.post("/papers/{paper_id}/request-changes")
def request_changes_from_faculty(
    paper_id: int,
    req: ModeratorRequestChangesRequest,
    current_user: User = Depends(require_moderator),
    db: Session = Depends(get_db)
):
    """
    Moderator requests modifications from faculty. Requires specific comments.
    Sets status to CHANGES_REQUESTED and makes feedback visible to faculty.
    """
    paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Question paper not found.")

    old_status = paper.current_status or "UNDER_REVIEW"
    paper.current_status = "CHANGES_REQUESTED"
    paper.status = "changes_requested"
    paper.moderator_comments = req.comments.strip()
    paper.updated_at = datetime.utcnow()

    # Record Review
    review = PaperReview(
        paper_id=paper.id,
        moderator_id=current_user.id,
        moderator_name=current_user.full_name,
        comments=req.comments.strip(),
        review_status="CHANGES_REQUESTED",
        reviewed_at=datetime.utcnow()
    )
    db.add(review)

    # Record Status History
    history = PaperStatusHistory(
        paper_id=paper.id,
        previous_status=old_status,
        new_status="CHANGES_REQUESTED",
        changed_by=current_user.id,
        changed_by_name=current_user.full_name,
        changed_by_role="moderator",
        remarks=req.comments.strip()
    )
    db.add(history)

    db.commit()
    return {
        "status": "success",
        "message": f"Changes requested from faculty for Paper #{paper_id}. Feedback has been communicated.",
        "current_status": "CHANGES_REQUESTED"
    }


@router.post("/papers/{paper_id}/edit")
def edit_paper_as_moderator(
    paper_id: int,
    req: ModeratorEditPaperRequest,
    current_user: User = Depends(require_moderator),
    db: Session = Depends(get_db)
):
    """
    Moderator saves editorial adjustments to question text, marks, instructions, or order.
    Preserves original faculty submission by recording a new PaperRevision entry.
    """
    paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Question paper not found.")

    # Calculate next revision number
    latest_rev = db.query(PaperRevision).filter(
        PaperRevision.paper_id == paper.id
    ).order_by(desc(PaperRevision.version_number)).first()
    next_v = (latest_rev.version_number + 1) if latest_rev else 1

    # Update metadata if provided
    if req.title:
        paper.title = req.title.strip()
    if req.instructions:
        paper.instructions = req.instructions.strip()

    # Update individual questions if provided
    if req.questions:
        for q_edit in req.questions:
            q_id = q_edit.get("id")
            if q_id:
                db_q = db.query(Question).filter(Question.id == q_id).first()
                if db_q:
                    if "question_text" in q_edit:
                        db_q.question_text = q_edit["question_text"]
                    if "marks" in q_edit:
                        db_q.marks = int(q_edit["marks"])
                    if "bloom_level" in q_edit:
                        db_q.bloom_level = q_edit["bloom_level"]
                    if "co_level" in q_edit:
                        db_q.co_level = q_edit["co_level"]
                    if "question_number" in q_edit:
                        db_q.question_number = int(q_edit["question_number"])

    paper.updated_at = datetime.utcnow()
    serialized = serialize_paper_content(paper)

    revision = PaperRevision(
        paper_id=paper.id,
        version_number=next_v,
        content=serialized,
        created_by=current_user.id,
        created_by_role="moderator",
        created_by_name=current_user.full_name,
        revision_notes=req.revision_notes or "Moderator editorial adjustments",
        created_at=datetime.utcnow()
    )
    db.add(revision)

    history = PaperStatusHistory(
        paper_id=paper.id,
        previous_status=paper.current_status,
        new_status=paper.current_status,
        changed_by=current_user.id,
        changed_by_name=current_user.full_name,
        changed_by_role="moderator",
        remarks=f"Moderator saved revision v{next_v}: {req.revision_notes}"
    )
    db.add(history)

    db.commit()
    return {
        "status": "success",
        "message": f"Moderator revisions saved as revision v{next_v} without overwriting previous versions.",
        "version_number": next_v
    }


@router.post("/papers/{paper_id}/request-approval-otp")
def request_paper_approval_otp(
    paper_id: int,
    current_user: User = Depends(require_moderator),
    db: Session = Depends(get_db)
):
    """
    Step 1 of Approval: Moderator requests 6-digit OTP to authorize paper approval.
    Dispatches OTP to moderator's registered email address.
    """
    paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Question paper not found.")

    if not current_user.email:
        raise HTTPException(status_code=400, detail="No registered email address found for this moderator account.")

    ok, msg, dev_otp = create_and_store_paper_approval_otp(
        db=db,
        user=current_user,
        paper_id=paper.id,
        expiry_minutes=5
    )

    if not ok:
        raise HTTPException(status_code=500, detail=msg)

    return {
        "status": "otp_sent",
        "message": msg,
        "paper_id": paper.id,
        "dev_otp": dev_otp
    }


@router.post("/papers/{paper_id}/verify-approval-otp")
def verify_approval_otp_and_approve(
    paper_id: int,
    req: ApprovalOtpVerifyRequest,
    current_user: User = Depends(require_moderator),
    db: Session = Depends(get_db)
):
    """
    Step 2 of Approval: Moderator submits 6-digit OTP.
    Verifies OTP strictly associated with this paper and moderator.
    Upon successful verification, sets status to APPROVED, records moderator ID and timestamp.
    Paper now becomes officially visible in Admin Portal.
    """
    paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Question paper not found.")

    # Recheck moderator permissions at moment of approval
    if not getattr(current_user, 'moderator_enabled', True) or not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Moderator Access Disabled: Your Moderator account access has been revoked. Approval denied."
        )

    # Verify OTP
    ok, msg = verify_paper_approval_otp(
        db=db,
        user_id=current_user.id,
        paper_id=paper.id,
        entered_otp=req.otp_code.strip()
    )

    if not ok:
        raise HTTPException(status_code=400, detail=msg)

    old_status = paper.current_status or "UNDER_REVIEW"
    now = datetime.utcnow()
    paper.current_status = "APPROVED"
    paper.status = "approved"
    paper.approved_at = now
    paper.approved_by = current_user.id
    paper.approved_by_name = current_user.full_name
    paper.updated_at = now

    # Save final approved revision
    latest_rev = db.query(PaperRevision).filter(
        PaperRevision.paper_id == paper.id
    ).order_by(desc(PaperRevision.version_number)).first()
    next_v = (latest_rev.version_number + 1) if latest_rev else 1

    revision = PaperRevision(
        paper_id=paper.id,
        version_number=next_v,
        content=serialize_paper_content(paper),
        created_by=current_user.id,
        created_by_role="moderator",
        created_by_name=current_user.full_name,
        revision_notes=f"Final Approved Version authorized by Moderator {current_user.full_name} via OTP",
        created_at=now
    )
    db.add(revision)

    # Record Review
    review = PaperReview(
        paper_id=paper.id,
        moderator_id=current_user.id,
        moderator_name=current_user.full_name,
        comments="Approved after rigorous syllabus verification and OTP authorization.",
        review_status="APPROVED",
        reviewed_at=now
    )
    db.add(review)

    # Record Status History
    history = PaperStatusHistory(
        paper_id=paper.id,
        previous_status=old_status,
        new_status="APPROVED",
        changed_by=current_user.id,
        changed_by_name=current_user.full_name,
        changed_by_role="moderator",
        remarks=f"Paper approved and verified via OTP by Moderator {current_user.full_name}"
    )
    db.add(history)

    db.commit()

    return {
        "status": "success",
        "message": f"Question Paper #{paper_id} approved successfully! It is now available in the Admin Portal for download.",
        "current_status": "APPROVED",
        "approved_at": now.isoformat(),
        "approved_by": current_user.id,
        "approved_by_name": current_user.full_name
    }


@router.post("/papers/{paper_id}/reject")
def reject_paper_as_moderator(
    paper_id: int,
    req: ModeratorRejectRequest,
    current_user: User = Depends(require_moderator),
    db: Session = Depends(get_db)
):
    """
    Moderator rejects paper with clear required justification.
    Sets status to REJECTED.
    """
    paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Question paper not found.")

    old_status = paper.current_status or "UNDER_REVIEW"
    now = datetime.utcnow()
    paper.current_status = "REJECTED"
    paper.status = "rejected"
    paper.rejection_reason = req.reason.strip()
    paper.updated_at = now

    review = PaperReview(
        paper_id=paper.id,
        moderator_id=current_user.id,
        moderator_name=current_user.full_name,
        comments=f"REJECTED: {req.reason.strip()}",
        review_status="REJECTED",
        reviewed_at=now
    )
    db.add(review)

    history = PaperStatusHistory(
        paper_id=paper.id,
        previous_status=old_status,
        new_status="REJECTED",
        changed_by=current_user.id,
        changed_by_name=current_user.full_name,
        changed_by_role="moderator",
        remarks=f"Paper rejected: {req.reason.strip()}"
    )
    db.add(history)

    db.commit()
    return {
        "status": "success",
        "message": f"Paper #{paper_id} has been marked as REJECTED.",
        "current_status": "REJECTED",
        "rejection_reason": req.reason.strip()
    }


@router.get("/history", response_model=List[Dict[str, Any]])
def get_moderator_history(
    current_user: User = Depends(require_moderator),
    db: Session = Depends(get_db)
):
    """
    Returns history of all papers reviewed, approved, or rejected.
    """
    papers = db.query(QuestionPaper).filter(
        QuestionPaper.current_status.in_(["APPROVED", "REJECTED", "CHANGES_REQUESTED", "UNDER_REVIEW"])
    ).order_by(desc(QuestionPaper.updated_at)).all()

    results = []
    for p in papers:
        results.append({
            "id": p.id,
            "title": p.title,
            "subject_name": p.subject.subject_name if p.subject else "N/A",
            "course_name": p.subject.course_name if p.subject else "N/A",
            "faculty_name": p.faculty_name or (p.user.full_name if p.user else "Faculty"),
            "current_status": p.current_status or p.status.upper(),
            "submitted_at": p.submitted_at.isoformat() if p.submitted_at else None,
            "approved_at": p.approved_at.isoformat() if p.approved_at else None,
            "approved_by_name": p.approved_by_name,
            "moderator_comments": p.moderator_comments,
            "rejection_reason": p.rejection_reason,
            "updated_at": p.updated_at.isoformat()
        })
    return results
