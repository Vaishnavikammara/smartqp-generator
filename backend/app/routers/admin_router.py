import csv
import io
import re
from typing import List, Optional, Dict, Any
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query, status, UploadFile, File
from fastapi.responses import Response, PlainTextResponse
from sqlalchemy.orm import Session
from sqlalchemy import or_, desc, func
from app.database import get_db
from app.models import User, QuestionPaper, PaperSet, SubjectCoursePlan, Question
from app.schemas import (
    UserOut, CreateFacultyAccountRequest, UpdateFacultyAccountRequest,
    ResetFacultyPasswordRequest, QuestionPaperOut, InitialAdminSetupRequest,
    UpdateAdminAccountRequest, AdminBulkActionRequest, FacultyBulkUploadResponse,
    UserRolesUpdateRequest, ModeratorAccessToggleRequest, AccountStatusToggleRequest
)
from app.auth import get_password_hash, require_admin

router = APIRouter(prefix="/api/admin", tags=["Administrator Management"])


@router.get("/stats")
def get_admin_dashboard_stats(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Summary cards for Admin Dashboard:
    - Total faculty members
    - Active faculty accounts
    - Disabled faculty accounts
    - Total question papers generated
    - Total examination sets generated
    - Recent question paper generation activity
    """
    faculty_query = db.query(User).filter(
        or_(
            User.role == "faculty",
            User.roles.ilike("%faculty%")
        )
    )
    total_faculty = faculty_query.count()
    active_faculty = faculty_query.filter(User.is_active == True).count()
    disabled_faculty = faculty_query.filter(User.is_active == False).count()

    admin_query = db.query(User).filter(User.role == "admin")
    total_admins = admin_query.count()
    active_admins = admin_query.filter(User.is_active == True).count()

    total_papers = db.query(QuestionPaper).count()
    total_sets = db.query(PaperSet).count()
    approved_papers = db.query(QuestionPaper).filter(QuestionPaper.current_status == "APPROVED").count()
    pending_papers = db.query(QuestionPaper).filter(
        QuestionPaper.current_status.in_(["SUBMITTED", "RESUBMITTED", "UNDER_REVIEW"])
    ).count()

    # Moderator stats
    moderator_query = db.query(User).filter(
        or_(
            User.role == "moderator",
            User.roles.ilike("%moderator%")
        )
    )
    total_moderators = moderator_query.count()
    active_moderators = moderator_query.filter(User.is_active == True, User.moderator_enabled == True).count()
    disabled_moderators = moderator_query.filter(or_(User.is_active == False, User.moderator_enabled == False)).count()

    recent_papers = db.query(QuestionPaper).order_by(desc(QuestionPaper.created_at)).limit(8).all()
    recent_activity = []
    for p in recent_papers:
        author_name = p.faculty_name or (p.user.full_name if p.user else "Faculty Member")
        subj_name = p.subject.subject_name if p.subject else p.title
        recent_activity.append({
            "id": p.id,
            "title": p.title,
            "subject_name": subj_name,
            "faculty_name": author_name,
            "examination_name": p.examination_name or "Semester Exam",
            "examination_type": p.examination_type or "End-Semester Examination",
            "total_marks": p.total_marks,
            "num_sets": p.num_sets,
            "status": p.status,
            "created_at": p.created_at.isoformat() if p.created_at else None
        })

    return {
        "total_faculty": total_faculty,
        "active_faculty": active_faculty,
        "disabled_faculty": disabled_faculty,
        "total_admins": total_admins,
        "active_admins": active_admins,
        "total_moderators": total_moderators,
        "active_moderators": active_moderators,
        "disabled_moderators": disabled_moderators,
        "total_papers": total_papers,
        "total_sets": total_sets,
        "approved_papers": approved_papers,
        "pending_papers": pending_papers,
        "recent_activity": recent_activity
    }


@router.get("/faculty", response_model=List[UserOut])
def list_faculty_members(
    search: Optional[str] = None,
    department: Optional[str] = None,
    status_filter: Optional[str] = None, # 'active', 'disabled'
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Faculty Management Table:
    S. No., Faculty Name, Faculty ID, User ID, Department, Mobile Number, Status, Actions.
    """
    query = db.query(User).filter(
        or_(
            User.role == "faculty",
            User.roles.ilike("%faculty%")
        )
    )

    if search:
        s = f"%{search.strip()}%"
        query = query.filter(
            or_(
                User.full_name.ilike(s),
                User.user_id.ilike(s),
                User.email.ilike(s),
                User.department.ilike(s),
                User.mobile_number.ilike(s)
            )
        )

    if department:
        query = query.filter(User.department.ilike(f"%{department.strip()}%"))

    if status_filter == "active":
        query = query.filter(User.is_active == True)
    elif status_filter == "disabled":
        query = query.filter(User.is_active == False)

    return query.order_by(User.full_name.asc()).all()


@router.post("/faculty", response_model=UserOut)
def create_faculty_account(
    req: CreateFacultyAccountRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    The admin creates a faculty account from the Admin Dashboard.
    Enters faculty member's name, faculty ID/User ID, registered mobile number, email, department, initial password.
    Requires first-login password change and OTP verification.
    """
    # Check duplicate email case-insensitively
    if db.query(User).filter(func.lower(User.email) == req.email.strip().lower()).first():
        raise HTTPException(status_code=400, detail="A user with this email address already exists.")

    # Check duplicate User ID case-insensitively
    if db.query(User).filter(func.lower(User.user_id) == req.faculty_id.strip().lower()).first():
        raise HTTPException(status_code=400, detail="This Faculty / User ID is already assigned to another user.")

    faculty_user = User(
        user_id=req.faculty_id.strip(),
        email=req.email.strip(),
        full_name=req.faculty_name.strip(),
        institute_name=admin.institute_name,
        department=req.department.strip(),
        role="faculty",
        mobile_number=req.mobile_number.strip(),
        is_active=True,
        is_first_login=True, # Must change initial password on first login
        hashed_password=get_password_hash(req.initial_password)
    )
    db.add(faculty_user)
    db.commit()
    db.refresh(faculty_user)
    return faculty_user


@router.get("/faculty/csv-template")
def download_faculty_csv_template():
    """Provides a sample CSV template for faculty bulk creation."""
    csv_content = (
        "faculty_name,faculty_id,email,mobile_number,department,initial_password\n"
        "Dr. Ramesh Sharma,FAC101,ramesh.sharma@presidencyuniversity.in,9876543210,Computer Science & Engineering,Password@123\n"
        "Prof. Anita Desai,FAC102,anita.desai@presidencyuniversity.in,9876543211,Information Science & Engineering,Password@123\n"
        "Dr. Vikram Rao,FAC103,vikram.rao@presidencyuniversity.in,9876543212,Data Science & AI,Password@123\n"
    )
    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=faculty_bulk_upload_sample.csv"}
    )


@router.post("/faculty/bulk-upload", response_model=FacultyBulkUploadResponse)
async def bulk_upload_faculty(
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Bulk creation for faculty accounts by uploading a CSV file.
    Validates required fields, checks for duplicate emails and IDs,
    hashes passwords, and batches account creations with full feedback.
    """
    if not file.filename.lower().endswith((".csv", ".txt")):
        raise HTTPException(status_code=400, detail="Invalid file format. Please upload a valid .csv file.")

    contents = await file.read()
    try:
        text = contents.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = contents.decode("latin-1")
        except Exception:
            raise HTTPException(status_code=400, detail="Could not read file encoding. Please save CSV as UTF-8.")

    reader = csv.reader(io.StringIO(text))
    rows = list(reader)
    if not rows:
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty.")

    # Normalize header row
    raw_headers = [h.strip().lower().replace(" ", "_").replace("-", "_") for h in rows[0]]
    
    col_map = {}
    for idx, h in enumerate(raw_headers):
        if h in ["faculty_name", "name", "full_name", "faculty_full_name", "teacher_name"]:
            col_map["name"] = idx
        elif h in ["faculty_id", "user_id", "id", "faculty_code", "employee_id", "emp_id"]:
            col_map["id"] = idx
        elif h in ["email", "email_address", "official_email", "mail"]:
            col_map["email"] = idx
        elif h in ["mobile_number", "mobile", "phone", "phone_number", "contact"]:
            col_map["mobile"] = idx
        elif h in ["department", "dept", "department_name", "branch"]:
            col_map["department"] = idx
        elif h in ["initial_password", "password", "temp_password", "pwd"]:
            col_map["password"] = idx

    required_cols = ["name", "id", "email", "mobile"]
    missing = [c for c in required_cols if c not in col_map]
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"Missing required columns in CSV: {', '.join(missing)}. Headers must include: faculty_name, faculty_id, email, mobile_number, department, initial_password."
        )

    created_users = []
    errors = []
    skipped_count = 0

    existing_emails = set(e[0].lower() for e in db.query(User.email).all())
    existing_ids = set(u[0] for u in db.query(User.user_id).filter(User.user_id.isnot(None)).all())

    for row_idx, row in enumerate(rows[1:], start=2):
        if not row or all(not cell.strip() for cell in row):
            continue

        def get_val(key, default=""):
            pos = col_map.get(key)
            if pos is not None and pos < len(row):
                return row[pos].strip()
            return default

        name = get_val("name")
        f_id = get_val("id")
        email = get_val("email")
        email_clean = email.lower()
        mobile = get_val("mobile")
        dept = get_val("department", "Computer Science & Engineering")
        pwd = get_val("password", "Password@123")

        if not name:
            errors.append(f"Row {row_idx}: Faculty name is required.")
            skipped_count += 1
            continue
        if not f_id:
            errors.append(f"Row {row_idx}: Faculty ID is required.")
            skipped_count += 1
            continue
        if not email or "@" not in email or "." not in email:
            errors.append(f"Row {row_idx} ({name}): Invalid email format '{email}'.")
            skipped_count += 1
            continue
        if len(mobile) < 7:
            errors.append(f"Row {row_idx} ({name}): Mobile number is too short.")
            skipped_count += 1
            continue

        if email_clean in existing_emails:
            errors.append(f"Row {row_idx} ({name}): Email '{email}' is already registered.")
            skipped_count += 1
            continue
        if f_id in existing_ids:
            errors.append(f"Row {row_idx} ({name}): Faculty ID '{f_id}' already exists.")
            skipped_count += 1
            continue

        existing_emails.add(email_clean)
        existing_ids.add(f_id)

        new_faculty = User(
            user_id=f_id,
            email=email,
            full_name=name,
            institute_name=admin.institute_name,
            department=dept,
            role="faculty",
            mobile_number=mobile,
            is_active=True,
            is_first_login=True,
            hashed_password=get_password_hash(pwd if len(pwd) >= 6 else "Password@123")
        )
        db.add(new_faculty)
        created_users.append(new_faculty)

    db.commit()
    for u in created_users:
        db.refresh(u)

    return {
        "success": len(created_users) > 0,
        "created_count": len(created_users),
        "skipped_count": skipped_count,
        "errors": errors,
        "created_users": created_users
    }


@router.get("/faculty/{faculty_id}", response_model=UserOut)
def get_faculty_details(
    faculty_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    faculty = db.query(User).filter(User.id == faculty_id, User.role == "faculty").first()
    if not faculty:
        raise HTTPException(status_code=404, detail="Faculty member not found.")
    return faculty


@router.put("/faculty/{faculty_id}", response_model=UserOut)
def update_faculty_account(
    faculty_id: int,
    req: UpdateFacultyAccountRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    faculty = db.query(User).filter(User.id == faculty_id, User.role == "faculty").first()
    if not faculty:
        raise HTTPException(status_code=404, detail="Faculty member not found.")

    if req.full_name:
        faculty.full_name = req.full_name.strip()
    if req.email:
        # Check uniqueness if changed case-insensitively
        existing = db.query(User).filter(func.lower(User.email) == req.email.strip().lower(), User.id != faculty_id).first()
        if existing:
            raise HTTPException(status_code=400, detail="This email is already in use.")
        faculty.email = req.email.strip()
    if req.user_id:
        existing = db.query(User).filter(func.lower(User.user_id) == req.user_id.strip().lower(), User.id != faculty_id).first()
        if existing:
            raise HTTPException(status_code=400, detail="This User ID is already in use.")
        faculty.user_id = req.user_id.strip()
    if req.mobile_number:
        faculty.mobile_number = req.mobile_number.strip()
    if req.department:
        faculty.department = req.department.strip()

    db.commit()
    db.refresh(faculty)
    return faculty


@router.patch("/faculty/{faculty_id}/status")
def toggle_faculty_status(
    faculty_id: int,
    is_active: bool = Query(...),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Enable or disable a faculty account."""
    faculty = db.query(User).filter(User.id == faculty_id, User.role == "faculty").first()
    if not faculty:
        raise HTTPException(status_code=404, detail="Faculty member not found.")

    faculty.is_active = is_active
    db.commit()
    status_str = "activated" if is_active else "disabled"
    return {"message": f"Faculty account {faculty.full_name} ({faculty.user_id}) has been {status_str}.", "is_active": is_active}


@router.post("/faculty/{faculty_id}/reset-password")
def reset_faculty_password(
    faculty_id: int,
    req: ResetFacultyPasswordRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Securely issue a password reset or temporary credential."""
    faculty = db.query(User).filter(User.id == faculty_id, User.role == "faculty").first()
    if not faculty:
        raise HTTPException(status_code=404, detail="Faculty member not found.")

    faculty.hashed_password = get_password_hash(req.new_password)
    faculty.is_first_login = True # Require them to update it upon sign in
    db.commit()
    return {"message": f"Password reset successfully for {faculty.full_name}. They will be prompted to change it upon next login."}


@router.delete("/faculty/{faculty_id}")
def delete_faculty_account(
    faculty_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Remove faculty account with historical preservation:
    Preserves historical question paper and course plan records under administrative custody,
    stamping the faculty's original name so paper authorship is never lost.
    """
    faculty = db.query(User).filter(User.id == faculty_id).first()
    if not faculty:
        raise HTTPException(status_code=404, detail="Faculty member not found.")

    if faculty.id == admin.id:
        raise HTTPException(status_code=400, detail="Cannot delete your own active administrator account.")

    # 1. Preserve historical papers: stamp faculty_name and reassign user_id to admin
    papers = db.query(QuestionPaper).filter(QuestionPaper.user_id == faculty.id).all()
    for p in papers:
        if not p.faculty_name:
            p.faculty_name = faculty.full_name
        p.user_id = admin.id

    # 2. Preserve historical course plans: reassign user_id to admin
    subjects = db.query(SubjectCoursePlan).filter(SubjectCoursePlan.user_id == faculty.id).all()
    for s in subjects:
        s.user_id = admin.id

    # 3. Clean up OTP verifications
    from app.models import OTPVerification
    db.query(OTPVerification).filter(OTPVerification.user_id == faculty.id).delete()

    db.flush()

    # 4. Remove the faculty user account
    faculty_name = faculty.full_name
    db.delete(faculty)
    db.commit()

    return {
        "message": f"Faculty account {faculty_name} was removed successfully. Historical question papers and course plans have been preserved."
    }


@router.get("/papers")
def list_all_institution_papers(
    search: Optional[str] = None,
    semester: Optional[str] = None,
    academic_year: Optional[str] = None,
    department: Optional[str] = None,
    examination_type: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Centralized table containing all question papers generated across the institution.
    Columns:
    S. No., Faculty Name, Semester, Academic Year, School/Institute, Department, Program,
    Course/Subject Name, Course/Subject Code, Examination Type, L, T, P, C, Weightage,
    Examination Marks, Time Duration, Set Number (sets count / labels), Generated Date, Actions.
    """
    query = db.query(QuestionPaper).join(
        SubjectCoursePlan, QuestionPaper.subject_id == SubjectCoursePlan.id
    )

    if search:
        s = f"%{search.strip()}%"
        query = query.filter(
            or_(
                QuestionPaper.faculty_name.ilike(s),
                QuestionPaper.title.ilike(s),
                SubjectCoursePlan.subject_name.ilike(s),
                SubjectCoursePlan.course_name.ilike(s),
                SubjectCoursePlan.subject_code.ilike(s),
                SubjectCoursePlan.department_name.ilike(s),
                QuestionPaper.examination_name.ilike(s)
            )
        )

    if semester:
        query = query.filter(SubjectCoursePlan.semester.ilike(f"%{semester.strip()}%"))
    if academic_year:
        query = query.filter(SubjectCoursePlan.academic_year.ilike(f"%{academic_year.strip()}%"))
    if department:
        query = query.filter(SubjectCoursePlan.department_name.ilike(f"%{department.strip()}%"))
    if examination_type:
        query = query.filter(QuestionPaper.examination_type.ilike(f"%{examination_type.strip()}%"))

    papers = query.order_by(desc(QuestionPaper.created_at)).all()

    result = []
    for idx, p in enumerate(papers, start=1):
        subj = p.subject
        author_name = p.faculty_name or (p.user.full_name if p.user else "Faculty Member")
        set_labels = ", ".join([s.set_label for s in p.sets]) if p.sets else f"{p.num_sets} Sets"

        result.append({
            "s_no": idx,
            "id": p.id,
            "faculty_name": author_name,
            "semester": subj.semester or "N/A",
            "academic_year": subj.academic_year or "2025-2026",
            "school_name": p.school_name or subj.school_name or subj.institute_name,
            "department": subj.department_name,
            "program_name": p.program_name or subj.program_name or subj.course_name,
            "course_name": subj.subject_name,
            "course_code": subj.subject_code or "N/A",
            "examination_type": p.examination_type or "End-Semester Examination",
            "examination_name": p.examination_name or p.title,
            "l": p.lecture_hours or subj.lecture_hours or 3,
            "t": p.tutorial_hours or subj.tutorial_hours or 0,
            "p": p.practical_hours or subj.practical_hours or 0,
            "c": p.credits or subj.credits or 3,
            "weightage": p.weightage or subj.weightage or "100%",
            "examination_marks": p.total_marks,
            "time_duration": p.duration_minutes or 180,
            "set_number": set_labels,
            "num_sets": p.num_sets,
            "generated_date": p.created_at.strftime("%Y-%m-%d %H:%M") if p.created_at else "N/A",
            "sets": [{"id": s.id, "label": s.set_label, "marks": s.total_marks} for s in p.sets]
        })

    return result


@router.get("/administrators", response_model=List[UserOut])
def list_administrators(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """List all administrators in the system (accessible only by authenticated administrators)."""
    return db.query(User).filter(User.role == "admin").order_by(User.full_name.asc()).all()


@router.post("/administrators", response_model=UserOut)
def create_administrator(
    req: InitialAdminSetupRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Creates a new administrator account. Only an authenticated administrator inside
    the Admin Portal can perform this action.
    """
    # Check duplicate email case-insensitively
    if db.query(User).filter(func.lower(User.email) == req.email.strip().lower()).first():
        raise HTTPException(status_code=400, detail="An account with this email address already exists.")

    # Check duplicate User ID case-insensitively
    if db.query(User).filter(func.lower(User.user_id) == req.user_id.strip().lower()).first():
        raise HTTPException(status_code=400, detail="This Admin User ID is already taken. Please choose another ID.")

    new_admin = User(
        user_id=req.user_id.strip(),
        email=req.email.strip(),
        full_name=req.full_name.strip(),
        institute_name=req.institute_name.strip() or admin.institute_name,
        department=req.department.strip() if req.department else "Examination Cell",
        role="admin",
        is_primary_admin=False,
        mobile_number=req.mobile_number.strip(),
        is_active=True,
        is_first_login=True,
        hashed_password=get_password_hash(req.password)
    )
    db.add(new_admin)
    db.commit()
    db.refresh(new_admin)
    return new_admin


@router.put("/administrators/{admin_id}", response_model=UserOut)
def update_administrator(
    admin_id: int,
    req: UpdateAdminAccountRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Update administrator details."""
    target_admin = db.query(User).filter(User.id == admin_id, User.role == "admin").first()
    if not target_admin:
        raise HTTPException(status_code=404, detail="Administrator account not found.")

    if req.full_name:
        target_admin.full_name = req.full_name.strip()
    if req.email:
        existing = db.query(User).filter(func.lower(User.email) == req.email.strip().lower(), User.id != admin_id).first()
        if existing:
            raise HTTPException(status_code=400, detail="This email is already registered to another user.")
        target_admin.email = req.email.strip()
    if req.user_id:
        existing = db.query(User).filter(func.lower(User.user_id) == req.user_id.strip().lower(), User.id != admin_id).first()
        if existing:
            raise HTTPException(status_code=400, detail="This User ID is already assigned to another user.")
        target_admin.user_id = req.user_id.strip()
    if req.mobile_number:
        target_admin.mobile_number = req.mobile_number.strip()
    if req.department:
        target_admin.department = req.department.strip()

    db.commit()
    db.refresh(target_admin)
    return target_admin


@router.patch("/administrators/{admin_id}/status")
def toggle_administrator_status(
    admin_id: int,
    is_active: bool = Query(...),
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Enable or disable an administrator account with safety checks."""
    target_admin = db.query(User).filter(User.id == admin_id, User.role == "admin").first()
    if not target_admin:
        raise HTTPException(status_code=404, detail="Administrator account not found.")

    if target_admin.id == current_admin.id and not is_active:
        raise HTTPException(status_code=400, detail="Security violation: You cannot disable your own active administrator account.")

    if (target_admin.is_primary_admin or target_admin.user_id == "ADM001") and not is_active:
        raise HTTPException(status_code=400, detail="Security violation: The Primary University Administrator account cannot be disabled.")

    target_admin.is_active = is_active
    db.commit()
    status_str = "activated and enabled" if is_active else "disabled"
    return {"message": f"Administrator account {target_admin.full_name} ({target_admin.user_id}) has been {status_str}.", "is_active": is_active}


@router.post("/administrators/{admin_id}/reset-password")
def reset_administrator_password(
    admin_id: int,
    req: ResetFacultyPasswordRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Reset administrator password."""
    target_admin = db.query(User).filter(User.id == admin_id, User.role == "admin").first()
    if not target_admin:
        raise HTTPException(status_code=404, detail="Administrator account not found.")

    target_admin.hashed_password = get_password_hash(req.new_password)
    target_admin.is_first_login = True
    db.commit()
    return {"message": f"Password reset successfully for administrator {target_admin.full_name}."}


@router.delete("/administrators/{admin_id}")
def delete_administrator_account(
    admin_id: int,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Delete an administrator account with protection for primary admin and self."""
    target_admin = db.query(User).filter(User.id == admin_id, User.role == "admin").first()
    if not target_admin:
        raise HTTPException(status_code=404, detail="Administrator account not found.")

    if target_admin.id == current_admin.id:
        raise HTTPException(status_code=400, detail="Security violation: You cannot delete your own active administrator account.")

    if target_admin.is_primary_admin or target_admin.user_id == "ADM001":
        raise HTTPException(status_code=400, detail="Security violation: The Primary University Administrator account cannot be deleted.")

    admin_name = target_admin.full_name
    db.delete(target_admin)
    db.commit()
    return {"message": f"Administrator account {admin_name} was removed successfully."}


@router.post("/administrators/bulk-action")
def bulk_administrator_action(
    req: AdminBulkActionRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Bulk activate, enable/disable, or delete selected administrator accounts.
    Automatically excludes self and primary admin for safety.
    """
    if not req.admin_ids:
        raise HTTPException(status_code=400, detail="No administrators selected.")

    target_admins = db.query(User).filter(User.id.in_(req.admin_ids), User.role == "admin").all()
    affected_count = 0
    skipped_reasons = []

    for adm in target_admins:
        if adm.id == current_admin.id:
            skipped_reasons.append(f"{adm.full_name}: Skipped (cannot alter your own active account)")
            continue
        if adm.is_primary_admin or adm.user_id == "ADM001":
            skipped_reasons.append(f"{adm.full_name}: Skipped (primary admin protected)")
            continue

        if req.action == "activate":
            adm.is_active = True
            affected_count += 1
        elif req.action in ["deactivate", "disable"]:
            adm.is_active = False
            affected_count += 1
        elif req.action == "delete":
            db.delete(adm)
            affected_count += 1

    db.commit()
    action_label = {
        "activate": "activated",
        "deactivate": "disabled",
        "disable": "disabled",
        "delete": "deleted"
    }.get(req.action, req.action)

    return {
        "message": f"Bulk action completed: {affected_count} administrator account(s) {action_label}.",
        "affected_count": affected_count,
        "skipped_reasons": skipped_reasons
    }


# =========================================================================
# ROLE MANAGEMENT & THREE-LEVEL WORKFLOW (Admin / Faculty / Moderator)
# =========================================================================

@router.get("/users")
def list_all_users_for_role_management(
    search: Optional[str] = None,
    role_filter: Optional[str] = None, # 'admin', 'faculty', 'moderator'
    status_filter: Optional[str] = None, # 'active', 'disabled'
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Returns all registered users with their assigned roles (Admin, Faculty, Moderator),
    moderator access status, and account activity status for admin role configuration.
    """
    query = db.query(User)

    if search:
        s = f"%{search.strip()}%"
        query = query.filter(
            or_(
                User.full_name.ilike(s),
                User.user_id.ilike(s),
                User.email.ilike(s),
                User.department.ilike(s)
            )
        )

    if role_filter:
        rf = role_filter.strip().lower()
        query = query.filter(
            or_(
                User.role == rf,
                User.roles.ilike(f"%{rf}%")
            )
        )

    if status_filter == "active":
        query = query.filter(User.is_active == True)
    elif status_filter == "disabled":
        query = query.filter(User.is_active == False)

    users = query.order_by(User.full_name.asc()).all()

    results = []
    for u in users:
        role_list = [r.strip().lower() for r in (u.roles or u.role or "faculty").split(",") if r.strip()]
        if not role_list:
            role_list = [u.role or "faculty"]
        results.append({
            "id": u.id,
            "user_id": u.user_id,
            "full_name": u.full_name,
            "email": u.email,
            "department": u.department or "N/A",
            "mobile_number": u.mobile_number,
            "institute_name": u.institute_name,
            "role": u.role,
            "roles": role_list,
            "moderator_enabled": bool(u.moderator_enabled),
            "is_active": bool(u.is_active),
            "is_primary_admin": bool(u.is_primary_admin),
            "created_at": u.created_at.isoformat() if u.created_at else None
        })
    return results


@router.post("/users/{user_id}/roles")
def update_user_roles(
    user_id: int,
    req: UserRolesUpdateRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Assigns one or multiple roles (Admin, Faculty, Moderator) to a user account.
    Validates security constraints to protect primary admin and active session.
    """
    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="User account not found.")

    if not req.roles:
        raise HTTPException(status_code=400, detail="At least one role must be selected.")

    normalized_roles = list(set([r.strip().lower() for r in req.roles if r.strip()]))
    for r in normalized_roles:
        if r not in ["admin", "faculty", "moderator"]:
            raise HTTPException(status_code=400, detail=f"Invalid role: '{r}'. Supported: admin, faculty, moderator.")

    # Guard primary admin and self
    if (target_user.is_primary_admin or target_user.user_id == "ADM001") and "admin" not in normalized_roles:
        raise HTTPException(
            status_code=400,
            detail="Security violation: The Primary University Administrator must retain the Administrator role."
        )

    if target_user.id == current_admin.id and "admin" not in normalized_roles:
        raise HTTPException(
            status_code=400,
            detail="Security violation: You cannot revoke your own active Administrator role."
        )

    # Set roles string
    target_user.roles = ",".join(sorted(normalized_roles))

    # Set primary role
    if req.primary_role and req.primary_role.lower() in normalized_roles:
        target_user.role = req.primary_role.lower()
    else:
        if "admin" in normalized_roles:
            target_user.role = "admin"
        elif "moderator" in normalized_roles:
            target_user.role = "moderator"
        else:
            target_user.role = "faculty"

    db.commit()
    db.refresh(target_user)

    return {
        "message": f"Roles successfully updated for user {target_user.full_name}.",
        "user_id": target_user.id,
        "roles": target_user.roles.split(","),
        "primary_role": target_user.role
    }


@router.patch("/users/{user_id}/moderator-access")
def toggle_moderator_access(
    user_id: int,
    req: ModeratorAccessToggleRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Enables or disables Moderator Portal access for a specific user.
    When disabled, any attempt by this moderator to access moderator endpoints or log into
    the Moderator portal is immediately rejected with HTTP 403.
    """
    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="User account not found.")

    target_user.moderator_enabled = req.enabled
    db.commit()
    db.refresh(target_user)

    state_str = "enabled" if req.enabled else "disabled"
    return {
        "message": f"Moderator access {state_str} for user {target_user.full_name}.",
        "user_id": target_user.id,
        "moderator_enabled": target_user.moderator_enabled
    }


@router.patch("/users/{user_id}/status")
def toggle_user_account_status(
    user_id: int,
    req: AccountStatusToggleRequest,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Activates or deactivates a user account.
    """
    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="User account not found.")

    if target_user.id == current_admin.id and not req.is_active:
        raise HTTPException(
            status_code=400,
            detail="Security violation: You cannot deactivate your own active account."
        )

    if (target_user.is_primary_admin or target_user.user_id == "ADM001") and not req.is_active:
        raise HTTPException(
            status_code=400,
            detail="Security violation: The Primary University Administrator account cannot be deactivated."
        )

    target_user.is_active = req.is_active
    db.commit()
    db.refresh(target_user)

    status_str = "activated" if req.is_active else "deactivated"
    return {
        "message": f"User account {target_user.full_name} has been {status_str}.",
        "user_id": target_user.id,
        "is_active": target_user.is_active
    }


@router.get("/moderators")
def list_moderator_accounts(
    search: Optional[str] = None,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Moderator Management Section in Admin Portal:
    Displays list of all moderators, their department, contact info,
    enable/disable moderator status, and active paper counts.
    """
    query = db.query(User).filter(
        or_(
            User.role == "moderator",
            User.roles.ilike("%moderator%")
        )
    )

    if search:
        s = f"%{search.strip()}%"
        query = query.filter(
            or_(
                User.full_name.ilike(s),
                User.user_id.ilike(s),
                User.email.ilike(s),
                User.department.ilike(s)
            )
        )

    moderators = query.order_by(User.full_name.asc()).all()
    results = []
    for mod in moderators:
        approved_count = db.query(QuestionPaper).filter(
            QuestionPaper.approved_by == mod.id,
            QuestionPaper.current_status == "APPROVED"
        ).count()

        results.append({
            "id": mod.id,
            "user_id": mod.user_id,
            "full_name": mod.full_name,
            "email": mod.email,
            "mobile_number": mod.mobile_number,
            "department": mod.department or "N/A",
            "moderator_enabled": bool(mod.moderator_enabled),
            "is_active": bool(mod.is_active),
            "approved_papers_count": approved_count,
            "created_at": mod.created_at.isoformat() if mod.created_at else None
        })
    return results


@router.get("/approved-papers")
def list_approved_question_papers(
    search: Optional[str] = None,
    department: Optional[str] = None,
    current_admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Admin View of Approved Question Papers:
    STRICTLY displays ONLY papers whose current_status == 'APPROVED'.
    Never displays draft, unreviewed, or rejected papers.
    """
    query = db.query(QuestionPaper).filter(QuestionPaper.current_status == "APPROVED")

    if search:
        s = f"%{search.strip()}%"
        query = query.filter(
            or_(
                QuestionPaper.title.ilike(s),
                QuestionPaper.faculty_name.ilike(s),
                QuestionPaper.approved_by_name.ilike(s)
            )
        )

    papers = query.order_by(desc(QuestionPaper.approved_at), desc(QuestionPaper.updated_at)).all()

    results = []
    for p in papers:
        dept = p.subject.department_name if p.subject else (p.user.department if p.user else "N/A")
        if department and department.strip().lower() not in dept.lower():
            continue

        results.append({
            "id": p.id,
            "title": p.title,
            "subject_name": p.subject.subject_name if p.subject else p.title,
            "course_name": p.subject.course_name if p.subject else "N/A",
            "course_code": p.subject.subject_code if p.subject else "N/A",
            "semester": p.subject.semester if p.subject else "N/A",
            "department": dept,
            "faculty_name": p.faculty_name or (p.user.full_name if p.user else "Faculty"),
            "faculty_email": p.user.email if p.user else "",
            "approved_by_name": p.approved_by_name or "Moderator",
            "approved_at": p.approved_at.isoformat() if p.approved_at else (p.updated_at.isoformat() if p.updated_at else None),
            "moderator_comments": p.moderator_comments,
            "examination_name": p.examination_name or "Semester Examination",
            "examination_type": p.examination_type or "End-Semester Examination",
            "total_marks": p.total_marks,
            "num_sets": p.num_sets,
            "sets_count": len(p.sets),
            "status": "APPROVED",
            "current_status": "APPROVED",
            "created_at": p.created_at.isoformat() if p.created_at else None
        })

    return results


