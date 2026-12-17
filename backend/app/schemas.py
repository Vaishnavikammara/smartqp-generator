from typing import List, Optional, Dict, Any
from pydantic import BaseModel, EmailStr, Field, field_validator

# Checks no longer shown in the validation report (removed at the faculty's request). Papers generated before
# the change still have these entries stored; they are left in the database and simply not sent to the browser.
REMOVED_VALIDATION_RULES = {"Set Equivalence", "Bloom Distribution (L1-L6)"}


def _visible_logs(logs):
    return [l for l in (logs or []) if getattr(l, "rule_name", None) not in REMOVED_VALIDATION_RULES
            and not (isinstance(l, dict) and l.get("rule_name") in REMOVED_VALIDATION_RULES)]
from datetime import datetime

# --- Authentication Schemas ---
class UserLoginStep1Request(BaseModel):
    user_id_or_email: str = Field(..., min_length=2)
    password: str = Field(..., min_length=1)
    portal: str = Field("faculty", pattern="^(admin|faculty|moderator)$")

class LoginStep1Response(BaseModel):
    status: str # "requires_otp", "success", "requires_first_login_password_change"
    access_token: Optional[str] = None
    token_type: Optional[str] = "bearer"
    user: Optional[Dict[str, Any]] = None
    temp_token: Optional[str] = None
    masked_email: Optional[str] = None
    masked_mobile: Optional[str] = None
    user_id: Optional[str] = None
    full_name: Optional[str] = None
    role: Optional[str] = None
    roles: Optional[str] = None
    moderator_enabled: Optional[bool] = True
    is_primary_admin: Optional[bool] = False
    is_first_login: Optional[bool] = False
    dev_otp: Optional[str] = None

class SendOtpRequest(BaseModel):
    temp_token: str
    mobile_number: Optional[str] = None
    email: Optional[str] = None
    purpose: str = "login"

class ResendOtpRequest(BaseModel):
    temp_token: str
    purpose: Optional[str] = "login"

class VerifyOtpRequest(BaseModel):
    temp_token: str
    otp_code: str = Field(..., min_length=6, max_length=6)
    purpose: str = "login"

class FirstLoginChangePasswordRequest(BaseModel):
    temp_token: str
    new_password: str = Field(..., min_length=6)
    confirm_password: str = Field(..., min_length=6)

class InitialAdminSetupRequest(BaseModel):
    user_id: str = Field(..., min_length=3)
    full_name: str = Field(..., min_length=2)
    email: EmailStr
    mobile_number: str = Field(..., min_length=10)
    institute_name: str = Field(..., min_length=2)
    department: Optional[str] = "Academic Administration"
    password: str = Field(..., min_length=6)

class CreateFacultyAccountRequest(BaseModel):
    faculty_name: str = Field(..., min_length=2)
    faculty_id: str = Field(..., min_length=2) # Faculty ID / User ID
    email: EmailStr
    mobile_number: str = Field(..., min_length=10)
    department: str = Field(..., min_length=2)
    initial_password: str = Field(..., min_length=6)

class UpdateFacultyAccountRequest(BaseModel):
    full_name: Optional[str] = None
    email: Optional[EmailStr] = None
    mobile_number: Optional[str] = None
    department: Optional[str] = None
    user_id: Optional[str] = None

class ResetFacultyPasswordRequest(BaseModel):
    new_password: str = Field(..., min_length=6)

class UpdateAdminAccountRequest(BaseModel):
    full_name: Optional[str] = None
    email: Optional[EmailStr] = None
    mobile_number: Optional[str] = None
    department: Optional[str] = None
    user_id: Optional[str] = None

class AdminBulkActionRequest(BaseModel):
    admin_ids: List[int]
    action: str = Field(..., description="activate, deactivate, or delete")

class FacultyBulkRow(BaseModel):
    faculty_name: str
    faculty_id: str
    email: str
    mobile_number: str
    department: Optional[str] = "Computer Science & Engineering"
    initial_password: Optional[str] = "Password@123"

# Legacy simple login/register schemas (retained for backward compatibility)
class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=255)
    institute_name: str = Field(..., min_length=2, max_length=255)
    department: Optional[str] = None
    password: str = Field(..., min_length=6)
    mobile_number: Optional[str] = None
    user_id: Optional[str] = None

class UserLogin(BaseModel):
    email: str
    password: str

class ForgotPasswordRequest(BaseModel):
    email: EmailStr
    new_password: str = Field(..., min_length=6)

class ForgotPasswordOtpRequest(BaseModel):
    user_id_or_email: str = Field(..., min_length=3, max_length=255)

class ForgotPasswordVerifyRequest(BaseModel):
    reset_token: str
    otp_code: str = Field(..., min_length=6, max_length=6)

class ForgotPasswordResetRequest(BaseModel):
    reset_session: str
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)

class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)

class ApiKeyUpdateRequest(BaseModel):
    gemini_api_key: str
    gemini_model: Optional[str] = None

class UserOut(BaseModel):
    id: int
    user_id: Optional[str] = None
    email: str
    full_name: str
    institute_name: str
    department: Optional[str] = None
    role: str = "faculty"
    roles: Optional[str] = "faculty"
    moderator_enabled: Optional[bool] = True
    is_primary_admin: bool = False
    mobile_number: Optional[str] = None
    is_active: bool = True
    is_first_login: bool = False
    created_at: datetime

    class Config:
        from_attributes = True

class FacultyBulkUploadResponse(BaseModel):
    success: bool
    created_count: int
    skipped_count: int
    errors: List[str] = []
    created_users: List[UserOut] = []

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut

# --- Module & Subject Schemas ---
class ModuleCreate(BaseModel):
    module_number: int
    module_name: str
    extracted_text: Optional[str] = ""
    topics: Optional[str] = None
    is_included: bool = True

class ModuleUpdate(BaseModel):
    module_name: Optional[str] = None
    extracted_text: Optional[str] = None
    topics: Optional[str] = None
    is_included: Optional[bool] = None

class ModuleOut(BaseModel):
    id: int
    subject_id: int
    module_number: int
    module_name: str
    original_filename: Optional[str] = None
    file_path: Optional[str] = None
    extracted_text: str
    topics: Optional[str] = None
    additional_materials: Optional[str] = None
    is_included: bool
    created_at: datetime
    topic_tree_json: Optional[str] = None
    co_mapping: Optional[str] = None

    class Config:
        from_attributes = True

class SubjectCreate(BaseModel):
    institute_name: str
    school_name: Optional[str] = None
    department_name: str
    program_name: Optional[str] = None
    course_name: str
    subject_name: str
    subject_code: Optional[str] = None
    semester: Optional[str] = None
    academic_year: Optional[str] = None
    examination_name: Optional[str] = None
    lecture_hours: Optional[int] = 3
    tutorial_hours: Optional[int] = 0
    practical_hours: Optional[int] = 0
    credits: Optional[int] = 3
    weightage: Optional[str] = "100%"
    co_definitions: Optional[str] = None
    raw_extracted_json: Optional[str] = None
    examination_pattern_json: Optional[str] = None

class SubjectOut(BaseModel):
    id: int
    institute_name: str
    school_name: Optional[str] = None
    department_name: str
    program_name: Optional[str] = None
    course_name: str
    subject_name: str
    subject_code: Optional[str] = None
    semester: Optional[str] = None
    academic_year: Optional[str] = None
    examination_name: Optional[str] = None
    lecture_hours: Optional[int] = 3
    tutorial_hours: Optional[int] = 0
    practical_hours: Optional[int] = 0
    credits: Optional[int] = 3
    weightage: Optional[str] = "100%"
    co_definitions: Optional[str] = None
    examination_pattern_json: Optional[str] = None
    created_at: datetime
    modules: List[ModuleOut] = []
    syllabus_confirmed: Optional[bool] = None
    confirmed_at: Optional[datetime] = None

    class Config:
        from_attributes = True

# --- Question & Paper Configuration Schemas ---
class MarksCategoryConfig(BaseModel):
    category_id: str
    name: str = "2-Mark Questions"
    question_type: str = "short answer"
    marks_per_question: int = Field(..., gt=0)
    num_questions: int = Field(..., ge=0)
    module_distribution: Dict[str, int] = {}
    difficulty: Optional[str] = "Medium"
    bloom_level: Optional[str] = None
    co_level: Optional[str] = None
    # Dynamic internal choice configuration
    has_internal_choice: Optional[bool] = False
    enable_internal_choice: Optional[bool] = None
    num_main_questions: Optional[int] = None
    alternatives_per_question: Optional[int] = 2
    num_answerable_questions: Optional[int] = None
    # Faculty-set number of questions per Bloom level, e.g. {"L1": 2, "L2": 3}; empty = follow CO levels
    bloom_distribution: Optional[Dict[str, int]] = None
    # optional sub-questions per question: {"1": [{"marks": 6, "bloom": "L3"}, {"marks": 4, "bloom": "L2"}], "2a": [...]}
    sub_parts: Optional[Dict[str, List[Dict[str, Any]]]] = None
    # internal-choice format: "question_pair" (EITHER Q11 (a)+(b) OR Q12 (a)+(b), default) or "alternatives" (11 (a) OR (b))
    choice_style: Optional[str] = None

class GeneratePaperRequest(BaseModel):
    subject_id: int
    examination_name: Optional[str] = "End Semester Examination"
    examination_type: Optional[str] = "End-Semester Examination"
    assessment_type: Optional[str] = None
    examination_pattern: Optional[Dict[str, Any]] = None
    duration_minutes: Optional[int] = 180
    num_sets: int = Field(..., ge=1, le=4)   # Set A to Set D
    target_total_marks: int = Field(..., gt=0)
    categories: List[MarksCategoryConfig]
    instructions: Optional[str] = "1. Answer all questions. 2. Figures to the right indicate full marks."
    similarity_threshold: Optional[float] = 0.85
    co_distribution: Optional[Dict[str, int]] = None
    bloom_distribution: Optional[Dict[str, int]] = None
    # optional sub-questions per question: {"1": [{"marks": 6, "bloom": "L3"}, {"marks": 4, "bloom": "L2"}], "2a": [...]}
    sub_parts: Optional[Dict[str, List[Dict[str, Any]]]] = None
    # internal-choice format: "question_pair" (EITHER Q11 (a)+(b) OR Q12 (a)+(b), default) or "alternatives" (11 (a) OR (b))
    choice_style: Optional[str] = None

class QuestionUpdate(BaseModel):
    question_text: str
    marks: Optional[int] = None
    question_type: Optional[str] = None
    module_name: Optional[str] = None
    co_level: Optional[str] = None
    bloom_level: Optional[str] = None
    difficulty: Optional[str] = None
    choice_group: Optional[int] = None
    sub_question_label: Optional[str] = None
    is_internal_choice: Optional[bool] = None
    bloom_code: Optional[str] = None
    diagram_required: Optional[bool] = None
    diagram_svg: Optional[str] = None
    diagram_caption: Optional[str] = None

class QuestionOut(BaseModel):
    id: int
    set_id: int
    question_number: int
    question_type: str
    marks: int
    module_id: Optional[int] = None
    module_name: str
    question_text: str
    co_level: Optional[str] = None
    bloom_level: Optional[str] = None
    difficulty: Optional[str] = None
    syllabus_reference: Optional[str] = None
    is_flagged: bool = False
    created_at: datetime
    choice_group: Optional[int] = None
    sub_question_label: Optional[str] = None
    is_internal_choice: Optional[bool] = False
    bloom_code: Optional[str] = None
    bloom_reason: Optional[str] = None
    diagram_required: Optional[bool] = False
    diagram_svg: Optional[str] = None
    diagram_caption: Optional[str] = None
    topic: Optional[str] = None
    section_name: Optional[str] = None
    question_kind: Optional[str] = None
    answer_points: Optional[str] = None
    keywords: Optional[str] = None
    figure_json: Optional[str] = None
    sub_parts_json: Optional[str] = None

    class Config:
        from_attributes = True

class PaperSetOut(BaseModel):
    id: int
    paper_id: int
    set_label: str
    total_marks: int
    created_at: datetime
    questions: List[QuestionOut] = []

    class Config:
        from_attributes = True

class ValidationLogOut(BaseModel):
    id: int
    paper_id: int
    rule_name: str
    status: str
    message: str
    details_json: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class ValidationReportOut(BaseModel):
    paper_id: int
    overall_status: str
    passed_count: int
    warning_count: int
    failed_count: int
    logs: List[ValidationLogOut]

    @field_validator("logs", mode="before")
    @classmethod
    def _hide_removed_rules(cls, v):
        return _visible_logs(v)

class QuestionPaperOut(BaseModel):
    id: int
    user_id: Optional[int] = None
    subject_id: int
    faculty_name: Optional[str] = None
    school_name: Optional[str] = None
    program_name: Optional[str] = None
    title: str
    examination_name: Optional[str] = None
    examination_type: Optional[str] = "End-Semester Examination"
    lecture_hours: Optional[int] = 3
    tutorial_hours: Optional[int] = 0
    practical_hours: Optional[int] = 0
    credits: Optional[int] = 3
    weightage: Optional[str] = "100%"
    total_marks: int
    duration_minutes: Optional[int] = 180
    num_sets: int
    instructions: Optional[str] = None
    status: str
    current_status: Optional[str] = "DRAFT"
    submitted_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    approved_by: Optional[int] = None
    approved_by_name: Optional[str] = None
    moderator_comments: Optional[str] = None
    rejection_reason: Optional[str] = None
    config_json: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    subject: Optional[SubjectOut] = None
    sets: List[PaperSetOut] = []
    validation_logs: List[ValidationLogOut] = []

    @field_validator("validation_logs", mode="before")
    @classmethod
    def _hide_removed_rules(cls, v):
        return _visible_logs(v)

    class Config:
        from_attributes = True

class QuestionPaperListItem(BaseModel):
    id: int
    title: str
    subject_name: str
    course_name: str
    institute_name: str
    department_name: Optional[str] = None
    program_name: Optional[str] = None
    faculty_name: Optional[str] = None
    semester: Optional[str] = None
    academic_year: Optional[str] = None
    examination_type: Optional[str] = None
    total_marks: int
    num_sets: int
    status: str
    current_status: Optional[str] = "DRAFT"
    submitted_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    approved_by_name: Optional[str] = None
    moderator_comments: Optional[str] = None
    rejection_reason: Optional[str] = None
    created_at: datetime
    sets_count: int

    class Config:
        from_attributes = True


# --- Moderator & Approval Workflow Schemas ---
class PaperRevisionOut(BaseModel):
    id: int
    paper_id: int
    version_number: int
    content: str
    created_by: Optional[int] = None
    created_by_role: Optional[str] = "faculty"
    created_by_name: Optional[str] = None
    revision_notes: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class PaperReviewOut(BaseModel):
    id: int
    paper_id: int
    moderator_id: Optional[int] = None
    moderator_name: Optional[str] = None
    comments: str
    review_status: str
    reviewed_at: datetime

    class Config:
        from_attributes = True


class PaperStatusHistoryOut(BaseModel):
    id: int
    paper_id: int
    previous_status: Optional[str] = None
    new_status: str
    changed_by: Optional[int] = None
    changed_by_name: Optional[str] = None
    changed_by_role: Optional[str] = None
    changed_at: datetime
    remarks: Optional[str] = None

    class Config:
        from_attributes = True


class UserRolesUpdateRequest(BaseModel):
    roles: List[str] # ["admin", "faculty", "moderator"]
    primary_role: Optional[str] = None


class ModeratorAccessToggleRequest(BaseModel):
    enabled: bool


class AccountStatusToggleRequest(BaseModel):
    is_active: bool


class SubmitPaperRequest(BaseModel):
    notes: Optional[str] = None


class ResubmitPaperRequest(BaseModel):
    notes: Optional[str] = None
    content_json: Optional[str] = None


class ModeratorRequestChangesRequest(BaseModel):
    comments: str = Field(..., min_length=5, description="Specific feedback and change requests for faculty")


class ModeratorRejectRequest(BaseModel):
    reason: str = Field(..., min_length=5, description="Clear justification for paper rejection")


class ApprovalOtpVerifyRequest(BaseModel):
    otp_code: str = Field(..., min_length=6, max_length=6)


class ModeratorEditPaperRequest(BaseModel):
    title: Optional[str] = None
    instructions: Optional[str] = None
    questions: Optional[List[Dict[str, Any]]] = None
    revision_notes: Optional[str] = "Moderator editorial adjustments"


class ModeratorDashboardStats(BaseModel):
    total_received: int
    pending_reviews: int
    under_review: int
    changes_requested: int
    resubmitted: int
    approved: int
    rejected: int


# --- Structured Course Plan Extraction & Confirmation Schemas (Priority 1) ---
class CourseOutcomeItem(BaseModel):
    code: str
    description: str
    bloom_level: Optional[str] = "Understand"


class UniversalHierarchyItem(BaseModel):
    """
    Universal Adaptive Syllabus Item Schema (supporting Course -> Module/Unit -> Topic -> Subtopic)
    with source traceability and confidence scores.
    """
    item_id: str
    parent_id: Optional[str] = None
    hierarchy_level: int = 2  # 1: Course, 2: Module/Unit/Section, 3: Topic, 4: Subtopic, 5: Concept
    original_label: Optional[str] = None  # e.g., "Unit I", "Module 2", "Chapter 3"
    normalized_type: str = "module"  # "course", "module", "unit", "section", "topic", "subtopic", "concept"
    original_text: str = ""
    normalized_text: str = ""
    module_or_unit_identifier: Optional[str] = None
    topic: Optional[str] = None
    subtopic: Optional[str] = None
    detailed_content: Optional[str] = None
    page_number: Optional[int] = None
    source_table_or_section: Optional[str] = None
    source_row_or_location: Optional[str] = None
    extraction_method: str = "deterministic_parser"  # "table_parser", "heading_parser", "ocr", "llm_interpretation"
    confidence_score: float = 1.0  # 0.0 to 1.0
    faculty_approval_status: str = "pending"  # "pending", "approved", "modified", "rejected"


class ExtractedModuleItem(BaseModel):
    module_number: int
    module_name: str
    topic: Optional[str] = None
    extracted_text: str = ""
    topics: Optional[str] = None
    subtopics: Optional[List[str]] = []
    sub_topics: Optional[List[str]] = []
    teaching_hours: Optional[int] = None
    course_outcomes: Optional[List[str]] = []
    is_included: bool = True
    page_number: Optional[int] = None
    source_reference: Optional[str] = None
    confidence_score: Optional[float] = 1.0
    extraction_method: Optional[str] = "deterministic_parser"


class ExtractedCoursePlan(BaseModel):
    university_name: Optional[str] = None
    institute_name: Optional[str] = None
    school_name: Optional[str] = None
    department_name: Optional[str] = None
    program_name: Optional[str] = None
    course_name: Optional[str] = None
    course_code: Optional[str] = None
    semester: Optional[str] = None
    academic_year: Optional[str] = None
    course_objectives: Optional[List[str]] = []
    course_outcomes: Optional[List[CourseOutcomeItem]] = []
    lecture_hours: Optional[int] = 3
    tutorial_hours: Optional[int] = 0
    practical_hours: Optional[int] = 0
    credits: Optional[int] = 3
    weightage: Optional[str] = "100%"
    examination_name: Optional[str] = None
    textbooks: Optional[List[str]] = []
    references: Optional[List[str]] = []
    modules: List[ExtractedModuleItem] = []
    hierarchy_items: Optional[List[UniversalHierarchyItem]] = []
    low_confidence_items: Optional[List[Dict[str, Any]]] = []
    document_type_detected: Optional[str] = "text_pdf"
    total_pages: Optional[int] = 1
    sample_questions: Optional[List[Dict[str, Any]]] = []
    missing_fields: Optional[List[str]] = []
    filename: Optional[str] = None
    used_ocr: Optional[bool] = False
    word_count: Optional[int] = 0
    raw_text: Optional[str] = None


class ConfirmCoursePlanRequest(BaseModel):
    id: Optional[int] = None
    subject_id: Optional[int] = None
    institute_name: Optional[str] = None
    school_name: Optional[str] = None
    department_name: Optional[str] = None
    program_name: Optional[str] = None
    course_name: str
    subject_name: Optional[str] = None
    course_code: Optional[str] = None
    subject_code: Optional[str] = None
    semester: Optional[str] = None
    academic_year: Optional[str] = None
    examination_name: Optional[str] = None
    lecture_hours: Optional[int] = 3
    tutorial_hours: Optional[int] = 0
    practical_hours: Optional[int] = 0
    credits: Optional[int] = 3
    weightage: Optional[str] = "100%"
    course_outcomes: Optional[List[Any]] = []
    course_objectives: Optional[List[str]] = []
    textbooks: Optional[List[str]] = []
    references: Optional[List[str]] = []
    modules: List[ExtractedModuleItem]
    filename: Optional[str] = None
