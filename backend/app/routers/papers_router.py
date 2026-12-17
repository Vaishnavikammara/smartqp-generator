import json
from datetime import datetime
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc
from app.database import get_db
from app.models import (
    User, SubjectCoursePlan, Module, QuestionPaper, PaperSet, Question, ValidationLog,
    PaperRevision, PaperReview, PaperStatusHistory
)
from app.schemas import (
    GeneratePaperRequest, QuestionPaperOut, QuestionPaperListItem,
    QuestionUpdate, QuestionOut, ValidationReportOut,
    SubmitPaperRequest, ResubmitPaperRequest
)
from app.auth import get_current_user
from app.services.generator import GenerationOrchestrator
from app.services.gemini_client import GeminiClient, GeminiConfigurationError
from app.services.validator import ValidationEngine
from app.services.rag_engine import RAGEngine
from app.routers.moderator_router import serialize_paper_content

import logging
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/papers", tags=["Question Papers"])


@router.post("/generate", response_model=QuestionPaperOut)
def generate_question_paper(
    req: GeneratePaperRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # 1. Verify Subject Ownership
    subject = db.query(SubjectCoursePlan).filter(
        SubjectCoursePlan.id == req.subject_id,
        SubjectCoursePlan.user_id == current_user.id
    ).first()
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")

    # Demo sprint: an uploaded course plan must be confirmed by faculty before generation.
    # NULL means a legacy record created before the confirm step existed.
    if subject.syllabus_confirmed is False:
        raise HTTPException(
            status_code=409,
            detail="Please review and confirm the extracted syllabus (course details, COs, modules and topics) before generating questions."
        )

    included_modules = [m for m in subject.modules if m.is_included and m.extracted_text.strip()]
    if not included_modules:
        raise HTTPException(
            status_code=400,
            detail="No modules are selected or have syllabus content. Please upload or include modules before generating questions."
        )

    # 2. Assessment Pattern & Total Marks Validation
    assessment_type = req.assessment_type or req.examination_type
    pattern_data = req.examination_pattern
    if not pattern_data and subject.examination_pattern_json:
        try:
            pattern_data = json.loads(subject.examination_pattern_json)
        except Exception:
            pattern_data = None

    co_distribution = req.co_distribution or {}
    if pattern_data and isinstance(pattern_data, dict):
        cols = pattern_data.get("assessment_columns", [])
        rows = pattern_data.get("rows", [])
        # Match assessment column
        matched_col = None
        for col in cols:
            if assessment_type and (col.lower() in assessment_type.lower() or assessment_type.lower() in col.lower()):
                matched_col = col
                break
        if matched_col:
            # Calculate column marks
            col_co_marks = {}
            for r in rows:
                c_code = r.get("co_code")
                m_val = int(r.get("marks", {}).get(matched_col, 0) or 0)
                if c_code:
                    col_co_marks[c_code] = m_val
            
            col_total = sum(col_co_marks.values())
            if col_total > 0:
                if req.target_total_marks != col_total:
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            f"Total marks mismatch with Examination Pattern! Selected assessment '{matched_col}' "
                            f"has {col_total} marks allocated in the pattern matrix, but paper target marks is set to "
                            f"{req.target_total_marks} marks. Please ensure questions align with the {col_total} marks pattern allocation."
                        )
                    )
                if not req.co_distribution:
                    co_distribution = {k: v for k, v in col_co_marks.items() if v > 0}

    # 3. Validate Calculated Total Marks against Target Total Marks (Distinguish Answerable vs Printed Marks)
    from app.routers.modules_router import get_permitted_module_numbers
    exam_mapping = (pattern_data or {}).get("assessment_module_mapping")
    all_mod_nums = [m.module_number for m in included_modules]
    permitted_mod_nums = get_permitted_module_numbers(assessment_type, exam_mapping, all_mod_nums)

    from app.services.generator import _resolve_module_key
    for cat in req.categories:
        for m_key, count in (cat.module_distribution or {}).items():
            if int(count or 0) > 0:
                matched_m = _resolve_module_key(m_key, included_modules)
                if matched_m and matched_m.module_number not in permitted_mod_nums:
                    raise HTTPException(
                        status_code=400,
                        detail=(
                            f"Module mismatch! Module {matched_m.module_number} ('{matched_m.module_name}') is not permitted "
                            f"for the selected examination type '{assessment_type}'. "
                            f"Permitted modules are: {', '.join([f'Module {n}' for n in permitted_mod_nums])}."
                        )
                    )

    def calc_cat_answerable_marks(c):
        is_choice = getattr(c, 'has_internal_choice', False) or getattr(c, 'enable_internal_choice', False) or False
        if is_choice and getattr(c, 'choice_style', None) != "alternatives":
            # EITHER Q(n) [(a)+(b)] OR Q(n+1) [(a)+(b)]: per pair the student answers two parts
            pairs = getattr(c, 'num_main_questions', None) or max(1, (c.num_questions or 4) // 4)
            return pairs * 2 * c.marks_per_question
        if is_choice:
            alts = 2
            num_main = getattr(c, 'num_main_questions', None)
            if num_main is None or num_main <= 0:
                num_main = max(1, c.num_questions // 2) if c.num_questions >= 2 else (c.num_questions or 1)
            num_ans = getattr(c, 'num_answerable_questions', None)
            ans_count = num_ans if (num_ans is not None and num_ans > 0) else num_main
            return ans_count * c.marks_per_question
        return c.num_questions * c.marks_per_question

    calculated_total = sum(calc_cat_answerable_marks(cat) for cat in req.categories)
    if calculated_total != req.target_total_marks:
        discrepancy = calculated_total - req.target_total_marks
        disc_text = f"excess of +{discrepancy}M" if discrepancy > 0 else f"shortfall of {discrepancy}M"
        raise HTTPException(
            status_code=400,
            detail=(
                f"Marks configuration mismatch! Configured questions yield {calculated_total} maximum answerable marks "
                f"({disc_text}), but target paper total marks is set to {req.target_total_marks} marks. "
                f"Please adjust the number of questions or internal choice configuration so they match."
            )
        )

    # 4. Initialize Generation Engine (Gemini Flash if configured, or direct syllabus AI engine)
    gemini_client = GeminiClient()

    # 5. Orchestrate Generation
    orchestrator = GenerationOrchestrator(db, gemini_client)
    try:
        categories_dict = [cat.model_dump() for cat in req.categories]
        paper = orchestrator.generate_paper(
            user_id=current_user.id,
            subject=subject,
            examination_name=req.examination_name or "Semester Examination",
            num_sets=req.num_sets,
            target_total_marks=req.target_total_marks,
            duration_minutes=req.duration_minutes or 180,
            categories=categories_dict,
            instructions=req.instructions or "",
            similarity_threshold=req.similarity_threshold or 0.85,
            assessment_type=assessment_type,
            co_distribution=co_distribution,
            examination_pattern=pattern_data
        )
        return paper
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")


@router.get("", response_model=List[QuestionPaperListItem])
def list_papers(
    status_filter: Optional[str] = Query(None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(QuestionPaper).filter(QuestionPaper.user_id == current_user.id)
    if status_filter:
        query = query.filter(QuestionPaper.status == status_filter.lower())

    papers = query.order_by(QuestionPaper.created_at.desc()).all()
    
    result = []
    for p in papers:
        result.append(QuestionPaperListItem(
            id=p.id,
            title=p.title,
            subject_name=p.subject.subject_name if p.subject else "N/A",
            course_name=p.subject.course_name if p.subject else "N/A",
            institute_name=p.subject.institute_name if p.subject else "N/A",
            total_marks=p.total_marks,
            num_sets=p.num_sets,
            status=p.status,
            created_at=p.created_at,
            sets_count=len(p.sets)
        ))
    return result


@router.get("/my-submitted-papers", response_model=List[Dict[str, Any]])
def get_my_submitted_papers(
    status_filter: Optional[str] = Query(None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Returns papers created by the logged-in faculty with their workflow approval statuses,
    moderator comments, submission dates, and revision details.
    """
    query = db.query(QuestionPaper).filter(QuestionPaper.user_id == current_user.id)
    if status_filter:
        query = query.filter(QuestionPaper.current_status == status_filter.upper())

    papers = query.order_by(desc(QuestionPaper.updated_at)).all()
    results = []
    for p in papers:
        rev_count = db.query(PaperRevision).filter(PaperRevision.paper_id == p.id).count()
        results.append({
            "id": p.id,
            "title": p.title,
            "subject_name": p.subject.subject_name if p.subject else "N/A",
            "course_name": p.subject.course_name if p.subject else "N/A",
            "course_code": p.subject.subject_code if p.subject else "N/A",
            "semester": p.subject.semester if p.subject else "N/A",
            "examination_name": p.examination_name or "Semester Examination",
            "total_marks": p.total_marks,
            "num_sets": p.num_sets,
            "current_status": p.current_status or p.status.upper(),
            "status": p.status,
            "submitted_at": p.submitted_at.isoformat() if p.submitted_at else None,
            "approved_at": p.approved_at.isoformat() if p.approved_at else None,
            "approved_by_name": p.approved_by_name,
            "moderator_comments": p.moderator_comments,
            "rejection_reason": p.rejection_reason,
            "revision_count": rev_count,
            "created_at": p.created_at.isoformat() if p.created_at else None,
            "updated_at": p.updated_at.isoformat() if p.updated_at else None
        })
    return results


@router.post("/{paper_id}/submit")
def submit_paper_for_moderator_review(
    paper_id: int,
    req: Optional[SubmitPaperRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Faculty submits generated question paper to Moderator Portal for review.
    Creates initial PaperRevision snapshot (v1) and logs workflow history.
    """
    paper = db.query(QuestionPaper).filter(
        QuestionPaper.id == paper_id,
        QuestionPaper.user_id == current_user.id
    ).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Question paper not found")

    if paper.current_status == "APPROVED":
        raise HTTPException(
            status_code=400,
            detail="This question paper is already approved and cannot be resubmitted."
        )

    prev_status = paper.current_status or "DRAFT"
    now = datetime.utcnow()

    # Create initial revision snapshot if none exists yet
    existing_revs = db.query(PaperRevision).filter(PaperRevision.paper_id == paper.id).all()
    if not existing_revs:
        initial_rev = PaperRevision(
            paper_id=paper.id,
            version_number=1,
            content=serialize_paper_content(paper),
            created_by=current_user.id,
            created_by_role="faculty",
            created_by_name=current_user.full_name,
            revision_notes="Initial paper submission for moderator review",
            created_at=now
        )
        db.add(initial_rev)

    paper.current_status = "SUBMITTED"
    paper.status = "submitted"
    paper.submitted_at = now
    paper.updated_at = now

    notes_text = req.notes if req and req.notes else "Submitted for moderator review"
    history_entry = PaperStatusHistory(
        paper_id=paper.id,
        previous_status=prev_status,
        new_status="SUBMITTED",
        changed_by=current_user.id,
        changed_by_name=current_user.full_name,
        changed_by_role="faculty",
        changed_at=now,
        remarks=notes_text
    )
    db.add(history_entry)

    db.commit()
    db.refresh(paper)

    return {
        "message": f"Question paper '{paper.title}' successfully submitted for Moderator review.",
        "paper_id": paper.id,
        "current_status": paper.current_status,
        "submitted_at": paper.submitted_at.isoformat()
    }


@router.post("/{paper_id}/resubmit")
def resubmit_paper_after_changes(
    paper_id: int,
    req: Optional[ResubmitPaperRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Faculty resubmits revised paper after moderator requested changes.
    Creates a new numbered PaperRevision snapshot and advances workflow status to RESUBMITTED.
    """
    paper = db.query(QuestionPaper).filter(
        QuestionPaper.id == paper_id,
        QuestionPaper.user_id == current_user.id
    ).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Question paper not found")

    if paper.current_status == "APPROVED":
        raise HTTPException(
            status_code=400,
            detail="Approved question papers cannot be modified or resubmitted."
        )

    prev_status = paper.current_status or "CHANGES_REQUESTED"
    now = datetime.utcnow()

    # Determine next revision version number
    rev_versions = db.query(PaperRevision.version_number).filter(
        PaperRevision.paper_id == paper.id
    ).all()
    max_v = max([r[0] for r in rev_versions]) if rev_versions else 1
    next_v = max_v + 1

    notes_text = req.notes if req and req.notes else f"Revised submission by faculty (v{next_v})"

    new_rev = PaperRevision(
        paper_id=paper.id,
        version_number=next_v,
        content=serialize_paper_content(paper),
        created_by=current_user.id,
        created_by_role="faculty",
        created_by_name=current_user.full_name,
        revision_notes=notes_text,
        created_at=now
    )
    db.add(new_rev)

    paper.current_status = "RESUBMITTED"
    paper.status = "resubmitted"
    paper.updated_at = now

    history_entry = PaperStatusHistory(
        paper_id=paper.id,
        previous_status=prev_status,
        new_status="RESUBMITTED",
        changed_by=current_user.id,
        changed_by_name=current_user.full_name,
        changed_by_role="faculty",
        changed_at=now,
        remarks=notes_text
    )
    db.add(history_entry)

    db.commit()
    db.refresh(paper)

    return {
        "message": f"Revised question paper submitted for moderator review as revision v{next_v}.",
        "paper_id": paper.id,
        "current_status": paper.current_status,
        "version_number": next_v,
        "updated_at": paper.updated_at.isoformat()
    }


@router.get("/{paper_id}/reviews")
def get_paper_reviews_and_history(
    paper_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Returns full workflow review history, revisions list, and status timeline for faculty review.
    """
    paper = db.query(QuestionPaper).filter(
        QuestionPaper.id == paper_id,
        QuestionPaper.user_id == current_user.id
    ).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Question paper not found")

    reviews = db.query(PaperReview).filter(
        PaperReview.paper_id == paper.id
    ).order_by(desc(PaperReview.reviewed_at)).all()

    revisions = db.query(PaperRevision).filter(
        PaperRevision.paper_id == paper.id
    ).order_by(desc(PaperRevision.version_number)).all()

    history = db.query(PaperStatusHistory).filter(
        PaperStatusHistory.paper_id == paper.id
    ).order_by(desc(PaperStatusHistory.changed_at)).all()

    return {
        "paper_id": paper.id,
        "title": paper.title,
        "current_status": paper.current_status,
        "moderator_comments": paper.moderator_comments,
        "rejection_reason": paper.rejection_reason,
        "approved_by_name": paper.approved_by_name,
        "approved_at": paper.approved_at.isoformat() if paper.approved_at else None,
        "reviews": [
            {
                "id": r.id,
                "moderator_name": r.moderator_name,
                "comments": r.comments,
                "review_status": r.review_status,
                "reviewed_at": r.reviewed_at.isoformat()
            } for r in reviews
        ],
        "revisions": [
            {
                "id": rv.id,
                "version_number": rv.version_number,
                "created_by_name": rv.created_by_name,
                "created_by_role": rv.created_by_role,
                "revision_notes": rv.revision_notes,
                "created_at": rv.created_at.isoformat()
            } for rv in revisions
        ],
        "history": [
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


@router.get("/{paper_id}", response_model=QuestionPaperOut)
def get_paper(
    paper_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    paper = db.query(QuestionPaper).filter(
        QuestionPaper.id == paper_id,
        QuestionPaper.user_id == current_user.id
    ).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Question paper not found")
    return paper


@router.patch("/{paper_id}/status")
def update_paper_status(
    paper_id: int,
    status: str = Query(..., pattern="^(draft|validated|approved)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    paper = db.query(QuestionPaper).filter(
        QuestionPaper.id == paper_id,
        QuestionPaper.user_id == current_user.id
    ).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Question paper not found")

    paper.status = status
    db.commit()
    return {"message": f"Question paper status updated to '{status}'"}


@router.delete("/{paper_id}")
def delete_paper(
    paper_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    paper = db.query(QuestionPaper).filter(
        QuestionPaper.id == paper_id,
        QuestionPaper.user_id == current_user.id
    ).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Question paper not found")

    db.delete(paper)
    db.commit()
    return {"message": "Question paper deleted successfully"}


@router.put("/questions/{question_id}", response_model=QuestionOut)
def edit_question(
    question_id: int,
    q_in: QuestionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    question = db.query(Question).join(PaperSet).join(QuestionPaper).filter(
        Question.id == question_id,
        QuestionPaper.user_id == current_user.id
    ).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    question.question_text = q_in.question_text
    if q_in.marks is not None:
        question.marks = q_in.marks
    if q_in.question_type is not None:
        question.question_type = q_in.question_type
    if q_in.module_name is not None:
        question.module_name = q_in.module_name
    if q_in.co_level is not None:
        question.co_level = q_in.co_level
    from app.services.questions import bloom as _bloom
    if q_in.bloom_code is not None or q_in.bloom_level is not None:
        code = _bloom.to_code(q_in.bloom_code) or _bloom.to_code(q_in.bloom_level)
        if code:
            question.bloom_code = code
            question.bloom_level = _bloom.LEVELS[code]
            question.bloom_reason = "Set by faculty during review."
        elif q_in.bloom_level is not None:
            question.bloom_level = q_in.bloom_level
    if q_in.diagram_required is not None:
        question.diagram_required = q_in.diagram_required
    if q_in.diagram_svg is not None:
        question.diagram_svg = q_in.diagram_svg
        if q_in.diagram_svg:
            question.diagram_required = True
    if q_in.diagram_caption is not None:
        question.diagram_caption = q_in.diagram_caption
    if q_in.difficulty is not None:
        question.difficulty = q_in.difficulty

    # Reset flagged state upon manual review
    question.is_flagged = False
    db.commit()
    db.refresh(question)
    return question


@router.put("/questions/{question_id}/diagram", response_model=QuestionOut)
def update_question_diagram(
    question_id: int,
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    question = db.query(Question).join(PaperSet).join(QuestionPaper).filter(
        Question.id == question_id,
        QuestionPaper.user_id == current_user.id
    ).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    svg = payload.get("diagram_svg")
    caption = payload.get("diagram_caption")
    if svg != question.diagram_svg:
        question.figure_json = None   # a hand-made or preset SVG is no longer drawn from the figure data
    question.diagram_svg = svg
    question.diagram_caption = caption
    question.diagram_required = bool(svg)
    db.commit()
    db.refresh(question)
    return question


@router.post("/questions/{question_id}/diagram/preset", response_model=QuestionOut)
def generate_question_diagram_preset(
    question_id: int,
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    question = db.query(Question).join(PaperSet).join(QuestionPaper).filter(
        Question.id == question_id,
        QuestionPaper.user_id == current_user.id
    ).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    from app.services import diagram_generator as dg
    preset = payload.get("preset", "adam").lower()
    params = payload.get("params") or {}
    caption = payload.get("caption")

    if preset == "flowchart":
        svg = dg.generate_flowchart_diagram(
            title=params.get("title", "Algorithm Control Flowchart"),
            condition=params.get("condition", "Is N > 1?"),
            process_yes=params.get("process_yes", "Sum = Sum + N; N = N - 1"),
            process_no=params.get("process_no", "Return Sum"),
            caption=caption or "Figure: Algorithmic Decision & Iteration Control Flow"
        )
        cap = caption or "Figure: Algorithmic Decision & Iteration Control Flow"
    elif preset == "tree" or preset == "bst":
        svg = dg.generate_tree_diagram(
            root=str(params.get("root", "50")),
            left=str(params.get("left", "30")),
            right=str(params.get("right", "70")),
            ll=str(params.get("ll", "20")),
            lr=str(params.get("lr", "40")),
            rl=str(params.get("rl", "60")),
            rr=str(params.get("rr", "80")),
            caption=caption or "Figure: Binary Search Tree (BST) Node Hierarchy"
        )
        cap = caption or "Figure: Binary Search Tree (BST) Node Hierarchy"
    elif preset == "graph":
        svg = dg.generate_graph_diagram(caption=caption or "Figure: Weighted Directed Graph Topology")
        cap = caption or "Figure: Weighted Directed Graph Topology"
    elif preset == "logic_gate" or preset == "circuit":
        svg = dg.generate_logic_gate_diagram(caption=caption or "Figure: Digital Logic Full Adder Circuit Schematic")
        cap = caption or "Figure: Digital Logic Full Adder Circuit Schematic"
    elif preset == "er":
        svg = dg.generate_er_diagram(caption=caption or "Figure: Database Entity-Relationship (ER) Schema")
        cap = caption or "Figure: Database Entity-Relationship (ER) Schema"
    elif preset == "system_arch" or preset == "architecture":
        svg = dg.generate_system_arch_diagram(caption=caption or "Figure: 3-Tier Enterprise Client-Server Architecture")
        cap = caption or "Figure: 3-Tier Enterprise Client-Server Architecture"
    elif preset == "state_machine" or preset == "dfa" or preset == "nfa":
        svg = dg.generate_state_machine_diagram(caption=caption or "Figure: Deterministic Finite Automaton (DFA) State Transition")
        cap = caption or "Figure: Deterministic Finite Automaton (DFA) State Transition"
    elif preset == "curve" or preset == "plot":
        svg = dg.generate_curve_diagram(caption=caption or "Figure: Sigmoid Activation / Loss Optimization Curve")
        cap = caption or "Figure: Sigmoid Activation / Loss Optimization Curve"
    elif preset == "adam":
        w = float(params.get("w_init", 1.0))
        g1 = float(params.get("g1", 0.2))
        g2 = float(params.get("g2", 0.1))
        lr = float(params.get("lr", 0.1))
        b1 = float(params.get("beta1", 0.9))
        b2 = float(params.get("beta2", 0.999))
        svg = dg.generate_adam_diagram(w_init=w, lr=lr, beta1=b1, beta2=b2, grads=(g1, g2), caption=caption or "Adam Optimizer Computational Graph")
        cap = caption or "Figure: Adam Optimizer Momentum & Parameter Update Computational Graph"
    elif preset == "backprop":
        w1 = float(params.get("w1", 0.5))
        w2 = float(params.get("w2", -0.5))
        x = float(params.get("x", 1.0))
        t = float(params.get("t", 0.0))
        lr = float(params.get("lr", 0.5))
        svg = dg.generate_backprop_diagram(w1=w1, w2=w2, x=x, t=t, lr=lr, caption=caption or "Backpropagation Network & Signal Flow")
        cap = caption or "Figure: Forward Pass Activations and Backward Error Gradient Signal"
    elif preset == "perceptron":
        svg = dg.generate_perceptron_diagram(caption=caption or "Artificial Neuron (Perceptron) Model")
        cap = caption or "Figure: Single Layer Perceptron Architecture with Weighted Sum"
    elif preset == "cnn":
        W = int(params.get("W", 32))
        F = int(params.get("F", 5))
        S = int(params.get("S", 1))
        P = int(params.get("P", 0))
        svg = dg.generate_cnn_diagram(W=W, F=F, S=S, P=P, caption=caption or "2D Convolution Feature Map Transformation")
        cap = caption or "Figure: 2D Convolution Spatial Transformation"
    else:
        svg = dg.generate_feedforward_mlp_diagram(caption=caption or "Multi-Layer Perceptron (MLP) Topology")
        cap = caption or "Figure: Multi-Layer Perceptron Layer Topology"

    question.diagram_svg = svg
    question.diagram_caption = cap
    question.diagram_required = True
    db.commit()
    db.refresh(question)
    return question


@router.post("/figures/render")
def render_figure_preview(payload: Dict[str, Any], current_user: User = Depends(get_current_user)):
    """Live preview for the figure editor: validates a figure spec and returns its SVG (nothing is saved)."""
    from app.services.figures import validate_spec, render_figure
    try:
        spec = validate_spec(payload.get("figure") or {})
        return {"figure": spec, "svg": render_figure(spec)}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Figure cannot be drawn: {e}")


@router.put("/questions/{question_id}/figure", response_model=QuestionOut)
def save_question_figure(
    question_id: int,
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Saves an editable figure (data spec) on a question and re-renders its diagram from that data.
    Used both to edit a generated figure and to add a new figure to any question."""
    question = db.query(Question).join(PaperSet).join(QuestionPaper).filter(
        Question.id == question_id,
        QuestionPaper.user_id == current_user.id
    ).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    from app.services.figures import validate_spec, render_figure
    try:
        spec = validate_spec(payload.get("figure") or {})
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Figure cannot be drawn: {e}")
    question.figure_json = json.dumps(spec)
    question.diagram_svg = render_figure(spec)
    question.diagram_caption = (payload.get("caption") or f"Figure: {spec.get('title') or 'Question figure'}")[:255]
    question.diagram_required = True
    db.commit()
    db.refresh(question)
    return question


@router.post("/bloom/co-levels")
def co_bloom_levels(payload: Dict[str, Any], current_user: User = Depends(get_current_user)):
    """Bloom level of each Course Outcome from its action verb (faculty's reference verb table), max L4."""
    from app.services.questions import bloom as _b
    cos = [c for c in (payload.get("cos") or []) if isinstance(c, dict)]
    levels = _b.co_levels_from_cos(cos)
    out = []
    for c in cos:
        code = str(c.get("code", "")).upper().replace(" ", "")
        lvl = levels.get(code) or _b.co_max_code(code, levels)
        verbs = [v for code_, v in _b.command_verbs(str(c.get("description", "")))][:3]
        from_plan = bool(c.get("bloom_level") and _b.to_code(c.get("bloom_level")))
        out.append({"code": code, "level": lvl, "name": _b.LEVELS.get(lvl, ""), "order": _b.order_of(lvl),
                    "allowed": _b.allowed_bloom_levels_for_co(code, levels),
                    "from_verb": verbs[0] if verbs else None,
                    "source": "course_plan" if from_plan else ("verb" if verbs else "estimated")})
    return {"levels": out, "max_level": f"L{_b.max_paper_level()}",
            "verbs": {k: _b.verbs_for(k, 14) for k in ("L1", "L2", "L3", "L4")}}


@router.delete("/questions/{question_id}/diagram", response_model=QuestionOut)
def delete_question_diagram(
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    question = db.query(Question).join(PaperSet).join(QuestionPaper).filter(
        Question.id == question_id,
        QuestionPaper.user_id == current_user.id
    ).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    question.diagram_svg = None
    question.diagram_caption = None
    question.diagram_required = False
    question.figure_json = None
    db.commit()
    db.refresh(question)
    return question


@router.delete("/questions/{question_id}")
def delete_question(
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    question = db.query(Question).join(PaperSet).join(QuestionPaper).filter(
        Question.id == question_id,
        QuestionPaper.user_id == current_user.id
    ).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    set_id = question.set_id
    db.delete(question)
    db.commit()

    # Re-number remaining questions in set
    remaining = db.query(Question).filter(Question.set_id == set_id).order_by(Question.id.asc()).all()
    for idx, q in enumerate(remaining):
        q.question_number = idx + 1
    db.commit()

    return {"message": "Question deleted successfully"}


@router.post("/questions/{question_id}/move")
def move_question(
    question_id: int,
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Demo sprint (Q7): reorder within a set. Either/or alternatives share a number and move together."""
    question = db.query(Question).join(PaperSet).join(QuestionPaper).filter(
        Question.id == question_id,
        QuestionPaper.user_id == current_user.id
    ).first()
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    direction = (payload or {}).get("direction")
    if direction not in ("up", "down"):
        raise HTTPException(status_code=400, detail="direction must be 'up' or 'down'")
    siblings = db.query(Question).filter(Question.set_id == question.set_id).all()
    numbers = sorted({q.question_number for q in siblings})
    idx = numbers.index(question.question_number)
    j = idx - 1 if direction == "up" else idx + 1
    if j < 0 or j >= len(numbers):
        return {"message": "Question is already at the edge of the set", "moved": False}
    a, b = numbers[idx], numbers[j]
    for q in siblings:
        if q.question_number == a:
            q.question_number = b
        elif q.question_number == b:
            q.question_number = a
    db.commit()
    return {"message": "Question moved", "moved": True, "from": a, "to": b}


# Earlier versions of each regenerated question (this server run): regenerating again never brings one back.
_REGEN_HISTORY: Dict[int, List[Dict[str, Any]]] = {}


@router.post("/questions/{question_id}/regenerate", response_model=QuestionOut)
def regenerate_single_question(
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    target_bloom: Optional[str] = None,
    hint: Optional[str] = None,
):
    """Replaces the question with a new one on different content (same marks and CO). `target_bloom`
    (from a moderator's correction comment) sets the new question's Bloom level; otherwise it is kept."""
    import random, time

    # Allow paper owner or admin to regenerate
    q_query = db.query(Question).join(PaperSet).join(QuestionPaper).filter(Question.id == question_id)
    if current_user.role not in ("admin", "controller_of_examinations"):
        user_matched_q = q_query.filter(QuestionPaper.user_id == current_user.id).first()
        question = user_matched_q or db.query(Question).filter(Question.id == question_id).first()
    else:
        question = q_query.first() or db.query(Question).filter(Question.id == question_id).first()

    if not question:
        raise HTTPException(status_code=404, detail="Question not found")

    paper_set = question.paper_set
    paper = paper_set.paper if paper_set else None
    subject = paper.subject if paper else None

    # Retrieve syllabus context and module
    mod = None
    if question.module_id:
        mod = db.query(Module).filter(Module.id == question.module_id).first()

    if not mod and subject and subject.modules:
        for m in subject.modules:
            if m.module_name.strip().lower() == question.module_name.strip().lower():
                mod = m
                break
        if not mod:
            mod = subject.modules[0]

    syllabus_ctx = ""
    if subject and subject.modules:
        try:
            rag = RAGEngine(subject.modules)
            syllabus_ctx = rag.get_grounding_context_for_module(question.module_name)
        except Exception:
            syllabus_ctx = mod.extracted_text[:3000] if mod else ""
    elif mod:
        syllabus_ctx = mod.extracted_text[:3000]

    if not mod:
        mod = Module(
            module_number=1,
            module_name=question.module_name or "Core Principles",
            extracted_text=syllabus_ctx or question.module_name or "Syllabus Content",
            topics=question.module_name or "Core Principles"
        )

    # Separate same-set questions vs other-sets questions
    same_set_texts = [
        q.question_text for q in paper_set.questions if q.id != question.id
    ] if paper_set else []

    other_sets_texts = [
        q.question_text for s in paper.sets if s.id != paper_set.id for q in s.questions
    ] if (paper and paper_set) else []

    all_existing_texts = same_set_texts + other_sets_texts

    # Retrieve parsed sample questions from course plan if available
    sample_questions = []
    if subject and subject.raw_extracted_json:
        try:
            raw_meta = json.loads(subject.raw_extracted_json)
            sample_questions = raw_meta.get("sample_questions", [])
        except Exception:
            sample_questions = []

    from app.services.uniqueness import UniquenessEngine
    uniqueness_engine = UniquenessEngine(threshold=0.80)

    client = GeminiClient()
    new_q_data = None
    # Demo sprint: regenerate through the faculty-style engine and quality gate first
    try:
        if subject and subject.modules and mod is not None and getattr(mod, "id", None):
            from app.services.questions.engine import QuestionEngine
            from app.services.llm import LLM
            eng = QuestionEngine(subject, [m for m in subject.modules if m.is_included] or list(subject.modules),
                                 llm=LLM(), uniqueness=uniqueness_engine)
            # The engine must know the whole paper; otherwise it picks the same topic again and only rewords it.
            all_qs = [q for s_ in (paper.sets if paper else [paper_set]) for q in s_.questions]
            labels = {s_.id: s_.set_label for s_ in (paper.sets if paper else [paper_set])}
            hist = _REGEN_HISTORY.setdefault(question.id, [])
            hist.append({"text": question.question_text, "topic": question.topic, "module_id": question.module_id,
                         "marks": question.marks, "set_label": paper_set.set_label if paper_set else "Set A"})
            del hist[:-8]
            eng.seed_from_paper(all_qs, lambda q: labels.get(q.set_id, "Set A"), replacing_id=question.id, history=hist)
            eng.rng.seed(f"regen-{question.id}-{time.time_ns()}")
            pool = [{"question_text": t} for t in all_existing_texts + [h["text"] for h in hist]]
            set_lbl = paper_set.set_label if paper_set else "Set A"
            keep_level = question.bloom_code if question.bloom_code in ("L1", "L2", "L3", "L4") else None
            if target_bloom and str(target_bloom).upper() in ("L1", "L2", "L3", "L4"):
                keep_level = str(target_bloom).upper()
            parts = None
            try:
                parts = json.loads(question.sub_parts_json) if getattr(question, "sub_parts_json", None) else None
            except Exception:
                parts = None
            if parts:
                # a faculty-split question is regenerated part by part, keeping each part's marks and level
                from app.services.generator import GenerationOrchestrator as _GO
                spec = [{"marks": int(p_["marks"]), "bloom": p_.get("bloom_code") or "L2"} for p_ in parts]
                cand = _GO(db, client)._compose_split(eng, mod, spec, question.question_type, question.difficulty or "Medium",
                                                       None, question.co_level, set_lbl, f"regen{question.id}", pool,
                                                       roman=bool(question.is_internal_choice), force_co=question.co_level)
            else:
                # same marks, same CO and same Bloom level as the question it replaces: only the content changes
                cand = eng.generate_one(mod, question.marks, question.question_type, question.difficulty or "Medium",
                                        question.bloom_code or question.bloom_level, question.co_level,
                                        set_lbl, slot_key="", pool=pool, bloom_quota=keep_level,
                                        force_co=question.co_level)
            if cand and cand.get("question_text") and cand["question_text"].strip().lower() != question.question_text.strip().lower():
                new_q_data = cand
    except Exception as e:
        logger.warning(f"Engine regenerate failed, using previous fallback: {e}")
        new_q_data = None
    if not new_q_data and client.is_configured():
        try:
            candidate_gemini = client.generate_single_replacement_question(
                set_label=paper_set.set_label if paper_set else "Set A",
                question_type=question.question_type,
                marks=question.marks,
                module_name=question.module_name,
                syllabus_context=syllabus_ctx,
                duplicate_question_text=question.question_text,
                all_existing_questions=all_existing_texts,
                difficulty=question.difficulty or "Medium",
                co_level=question.co_level,
                bloom_level=question.bloom_level
            )
            if candidate_gemini and candidate_gemini.get("question_text"):
                g_text = candidate_gemini["question_text"].strip()
                g_norm = g_text.lower()
                curr_norm = question.question_text.strip().lower()
                same_set_norms = [s.strip().lower() for s in same_set_texts if s and s.strip()]
                other_sets_norms = [s.strip().lower() for s in other_sets_texts if s and s.strip()]

                # Valid if: not current, not in same set, not exact match in other sets, not similar in same set
                if (
                    g_norm != curr_norm
                    and g_norm not in same_set_norms
                    and g_norm not in other_sets_norms
                    and not any(uniqueness_engine.compute_similarity(g_text, sq) >= 0.80 for sq in same_set_texts)
                ):
                    new_q_data = candidate_gemini
        except Exception:
            new_q_data = None

    if not new_q_data or not new_q_data.get("question_text"):
        orchestrator = GenerationOrchestrator(db, client)
        subj_name = subject.subject_name if subject else "this subject"
        regen_offset = question.id + int(time.time() * 10) % 97 + random.randint(1, 19)

        new_q_data = orchestrator.regenerate_unique_question(
            mod=mod,
            marks=question.marks,
            q_type=question.question_type,
            diff=question.difficulty or "Medium",
            current_question_text=question.question_text,
            same_set_texts=same_set_texts,
            other_sets_texts=other_sets_texts,
            set_label=paper_set.set_label if paper_set else "Set A",
            subject_name=subj_name,
            sample_questions=sample_questions,
            base_offset=regen_offset
        )

    if new_q_data and new_q_data.get("question_text"):
        question.question_text = new_q_data["question_text"]
        # CO from the engine (best CO of the module for this question), else the module mapping
        if new_q_data.get("co_level"):
            question.co_level = new_q_data["co_level"]
        elif mod and getattr(mod, "module_number", None):
            mapping = [c.strip().upper() for c in (getattr(mod, "co_mapping", None) or "").split(",") if c.strip()]
            question.co_level = mapping[0] if mapping else f"CO{mod.module_number}"
        for f in ("bloom_code", "bloom_reason", "topic", "question_kind", "syllabus_reference"):
            if new_q_data.get(f):
                setattr(question, f, new_q_data[f])
        # Bloom level follows the CO (L1-L4); the text is classified, never rewritten
        from app.services.questions import bloom as _b
        _, b_code, b_name, b_reason = _b.ensure_bloom_for_10_marks(
            question.question_text, question.marks, question.co_level,
            new_q_data.get("bloom_code"), new_q_data.get("question_kind", ""), _b.co_levels_for_subject(subject))
        if new_q_data.get("bloom_quota") and new_q_data.get("bloom_code") in ("L1", "L2", "L3", "L4"):
            b_code, b_name = new_q_data["bloom_code"], _b.LEVELS[new_q_data["bloom_code"]]   # level set on purpose
        question.bloom_code, question.bloom_level = b_code, b_name
        question.bloom_reason = new_q_data.get("bloom_reason") if new_q_data.get("bloom_code") == b_code and new_q_data.get("bloom_reason") else b_reason
        if new_q_data.get("keywords"):
            question.keywords = json.dumps(new_q_data["keywords"])
        question.figure_json = json.dumps(new_q_data["figure"]) if isinstance(new_q_data.get("figure"), dict) else None
        if "diagram_required" in new_q_data:
            question.diagram_required = bool(new_q_data["diagram_required"])
        try:
            from app.services.diagram_generator import attach_diagram_if_relevant
            diag_dict = attach_diagram_if_relevant({
                "question_text": question.question_text,
                "module_name": question.module_name,
                "marks": question.marks,
                "co_level": question.co_level,
                "bloom_level": question.bloom_level,
            })
            question.diagram_svg = diag_dict.get("diagram_svg")
            question.diagram_caption = diag_dict.get("diagram_caption")
            if diag_dict.get("diagram_required"):
                question.diagram_required = True
        except Exception as e:
            logger.warning(f"Failed to attach diagram during regenerate: {e}")
        if new_q_data.get("answer_points"):
            question.answer_points = json.dumps(new_q_data["answer_points"])
        if new_q_data.get("sub_parts"):
            question.sub_parts_json = json.dumps(new_q_data["sub_parts"])
        question.is_flagged = bool(new_q_data.get("is_flagged", False))
        db.commit()
        db.refresh(question)

    return question


@router.post("/{paper_id}/revalidate", response_model=ValidationReportOut)
def revalidate_paper(
    paper_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    paper = db.query(QuestionPaper).filter(
        QuestionPaper.id == paper_id,
        QuestionPaper.user_id == current_user.id
    ).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Question paper not found")

    categories = json.loads(paper.config_json) if paper.config_json else []
    validation_engine = ValidationEngine(
        target_total_marks=paper.total_marks,
        categories_config=categories,
        similarity_threshold=0.85
    )

    sets_data = []
    for s in paper.sets:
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
                    "co_level": q.co_level
                }
                for q in s.questions
            ]
        })

    report = validation_engine.validate_paper(sets_data)

    # Clear old logs and replace
    db.query(ValidationLog).filter(ValidationLog.paper_id == paper.id).delete()
    for log in report["logs"]:
        db.add(ValidationLog(
            paper_id=paper.id,
            rule_name=log["rule_name"],
            status=log["status"],
            message=log["message"],
            details_json=log.get("details_json")
        ))

    if report["overall_status"] in ("passed", "warning") and paper.status != "approved":
        paper.status = "validated"
    elif report["overall_status"] == "failed" and paper.status != "approved":
        paper.status = "draft"

    db.commit()
    db.refresh(paper)

    return {
        "paper_id": paper.id,
        "overall_status": report["overall_status"],
        "passed_count": report["passed_count"],
        "warning_count": report["warning_count"],
        "failed_count": report["failed_count"],
        "logs": paper.validation_logs
    }



# ------------------------------------------------------------------ moderator correction comments (faculty side)
def _own_paper(db: Session, paper_id: int, user: User) -> QuestionPaper:
    paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Question paper not found")
    if paper.user_id != user.id and user.role not in ("admin", "controller_of_examinations"):
        raise HTTPException(status_code=403, detail="Not your question paper")
    return paper


@router.get("/{paper_id}/correction-comments")
def list_correction_comments(paper_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The moderator's correction comments for this paper, latest review round first."""
    from app.models import CorrectionComment
    from app.services.corrections import serialize
    _own_paper(db, paper_id, current_user)
    rows = db.query(CorrectionComment).filter(CorrectionComment.paper_id == paper_id, CorrectionComment.status != "superseded") \
        .order_by(CorrectionComment.review_round.desc(), CorrectionComment.set_label, CorrectionComment.question_number,
                  CorrectionComment.id).all()
    return [serialize(c) for c in rows]


def _comment(db: Session, paper_id: int, comment_id: int):
    from app.models import CorrectionComment
    c = db.query(CorrectionComment).filter(CorrectionComment.id == comment_id, CorrectionComment.paper_id == paper_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Comment not found")
    return c


@router.post("/{paper_id}/correction-comments/{comment_id}/apply")
def apply_correction_comment(paper_id: int, comment_id: int, current_user: User = Depends(get_current_user),
                             db: Session = Depends(get_db)):
    """SmartQP makes the change the moderator asked for (new question / question at the requested Bloom level)."""
    from app.services.corrections import apply_comment
    paper = _own_paper(db, paper_id, current_user)
    if (paper.current_status or "").upper() == "APPROVED":
        raise HTTPException(status_code=400, detail="Approved papers cannot be changed.")
    try:
        return apply_comment(db, _comment(db, paper_id, comment_id), current_user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{paper_id}/correction-comments/apply-all")
def apply_all_correction_comments(paper_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Applies every open comment that SmartQP can carry out; manual ones are left for the faculty."""
    from app.models import CorrectionComment
    from app.services.corrections import apply_comment, serialize
    paper = _own_paper(db, paper_id, current_user)
    if (paper.current_status or "").upper() == "APPROVED":
        raise HTTPException(status_code=400, detail="Approved papers cannot be changed.")
    applied, skipped = [], []
    rows = db.query(CorrectionComment).filter(CorrectionComment.paper_id == paper_id, CorrectionComment.status == "open").all()
    for c in rows:
        if c.action == "note" or not c.question_id:
            skipped.append({"id": c.id, "reason": "manual change"})
            continue
        try:
            applied.append(apply_comment(db, c, current_user))
        except ValueError as e:
            skipped.append({"id": c.id, "reason": str(e)})
    return {"applied": len(applied), "skipped": skipped, "comments": [serialize(c) for c in rows]}


@router.post("/{paper_id}/correction-comments/{comment_id}/resolve")
def resolve_correction_comment(paper_id: int, comment_id: int, payload: Dict[str, Any] = None,
                               current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The faculty marks a comment as done (after editing by hand), with an optional reply to the moderator."""
    from datetime import datetime as _dt
    from app.services.corrections import serialize
    _own_paper(db, paper_id, current_user)
    c = _comment(db, paper_id, comment_id)
    note = str((payload or {}).get("note") or "").strip()
    c.faculty_note = note or c.faculty_note
    if c.status == "open":
        c.status, c.resolved_at = "resolved", _dt.utcnow()
    db.commit()
    return serialize(c)
