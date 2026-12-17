from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Text, Boolean, DateTime, ForeignKey, Float
)
from sqlalchemy.orm import relationship
from app.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(100), unique=True, index=True, nullable=True) # e.g. "ADM001", "FAC2026AIE", "MOD001"
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    institute_name = Column(String(255), nullable=False)
    department = Column(String(255), nullable=True)
    role = Column(String(50), default="faculty", nullable=False) # "admin", "faculty", or "moderator"
    roles = Column(String(255), default="faculty", nullable=True) # comma-separated: "admin", "faculty", "moderator", etc.
    moderator_enabled = Column(Boolean, default=True, nullable=False) # Admin toggle for moderator portal access
    is_primary_admin = Column(Boolean, default=False, nullable=False) # True only for initial primary administrator
    mobile_number = Column(String(50), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    is_first_login = Column(Boolean, default=False, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    subjects = relationship("SubjectCoursePlan", back_populates="user", cascade="all, delete-orphan")
    papers = relationship("QuestionPaper", back_populates="user", cascade="all, delete-orphan", foreign_keys="QuestionPaper.user_id")
    otps = relationship("OTPVerification", back_populates="user", cascade="all, delete-orphan")


class OTPVerification(Base):
    __tablename__ = "otp_verifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    mobile_number = Column(String(50), nullable=True)
    email = Column(String(255), nullable=True)
    otp_code = Column(String(10), nullable=False)
    otp_hash = Column(String(255), nullable=True) # SHA-256 hash of OTP for security
    purpose = Column(String(50), default="login") # "login", "first_login_verify", "admin_login", "password_reset", "paper_approval"
    related_resource_id = Column(String(100), nullable=True) # e.g. paper_id for paper approval OTP
    expires_at = Column(DateTime, nullable=False)
    attempts = Column(Integer, default=0)
    is_used = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="otps")


class SubjectCoursePlan(Base):
    __tablename__ = "subject_course_plans"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    institute_name = Column(String(255), nullable=False)
    school_name = Column(String(255), nullable=True)
    department_name = Column(String(255), nullable=False)
    program_name = Column(String(255), nullable=True)
    course_name = Column(String(255), nullable=False)
    subject_name = Column(String(255), nullable=False)
    subject_code = Column(String(100), nullable=True)
    semester = Column(String(100), nullable=True)
    academic_year = Column(String(100), nullable=True)
    examination_name = Column(String(255), nullable=True)
    lecture_hours = Column(Integer, default=3)   # L
    tutorial_hours = Column(Integer, default=0)  # T
    practical_hours = Column(Integer, default=0) # P
    credits = Column(Integer, default=3)         # C
    weightage = Column(String(50), default="100%")
    co_definitions = Column(Text, nullable=True)  # JSON or newline-separated CO definitions
    raw_extracted_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    # Demo sprint (additive): faculty confirmation of the extracted syllabus.
    # NULL = legacy record created before the confirm step existed (treated as confirmed).
    syllabus_confirmed = Column(Boolean, nullable=True)
    confirmed_at = Column(DateTime, nullable=True)
    confirmed_structure_json = Column(Text, nullable=True)  # authoritative syllabus used for generation
    extraction_report_json = Column(Text, nullable=True)    # validation issues, section map, confidence
    examination_pattern_json = Column(Text, nullable=True)  # Serialized Examination Pattern Matrix (COs x Assessments)

    # Relationships
    user = relationship("User", back_populates="subjects")
    modules = relationship("Module", back_populates="subject", cascade="all, delete-orphan", order_by="Module.module_number")
    papers = relationship("QuestionPaper", back_populates="subject", cascade="all, delete-orphan")


class Module(Base):
    __tablename__ = "modules"

    id = Column(Integer, primary_key=True, index=True)
    subject_id = Column(Integer, ForeignKey("subject_course_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    module_number = Column(Integer, nullable=False)
    module_name = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=True)
    file_path = Column(String(500), nullable=True)
    extracted_text = Column(Text, nullable=False, default="")
    topics = Column(Text, nullable=True) # Extracted topics and subtopics
    additional_materials = Column(Text, nullable=True) # JSON list of uploaded module material files
    is_included = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    topic_tree_json = Column(Text, nullable=True)  # [{"topic": str, "subtopics": [str]}] confirmed by faculty
    co_mapping = Column(String(255), nullable=True)  # comma-separated CO codes

    # Relationships
    subject = relationship("SubjectCoursePlan", back_populates="modules")
    chunks = relationship("ModuleChunk", back_populates="module", cascade="all, delete-orphan")


class ModuleChunk(Base):
    __tablename__ = "module_chunks"

    id = Column(Integer, primary_key=True, index=True)
    module_id = Column(Integer, ForeignKey("modules.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_index = Column(Integer, nullable=False)
    chunk_text = Column(Text, nullable=False)
    token_count = Column(Integer, default=0)

    module = relationship("Module", back_populates="chunks")


class QuestionPaper(Base):
    __tablename__ = "question_papers"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    subject_id = Column(Integer, ForeignKey("subject_course_plans.id", ondelete="CASCADE"), nullable=False, index=True)
    faculty_name = Column(String(255), nullable=True) # Retained even if faculty account is deleted
    school_name = Column(String(255), nullable=True)
    program_name = Column(String(255), nullable=True)
    title = Column(String(255), nullable=False)
    examination_name = Column(String(255), nullable=True)
    examination_type = Column(String(100), default="End-Semester Examination")
    assessment_type = Column(String(100), nullable=True) # CA1, Mid Term, CA2, CA3, End Term
    lecture_hours = Column(Integer, default=3)   # L
    tutorial_hours = Column(Integer, default=0)  # T
    practical_hours = Column(Integer, default=0) # P
    credits = Column(Integer, default=3)         # C
    weightage = Column(String(50), default="100%")
    total_marks = Column(Integer, nullable=False)
    duration_minutes = Column(Integer, nullable=True, default=180)
    num_sets = Column(Integer, nullable=False, default=1)
    instructions = Column(Text, nullable=True)
    status = Column(String(50), default="draft")  # draft, validated, approved
    current_status = Column(String(50), default="DRAFT", nullable=False)  # DRAFT, SUBMITTED, UNDER_REVIEW, CHANGES_REQUESTED, RESUBMITTED, APPROVED, REJECTED
    submitted_at = Column(DateTime, nullable=True)
    approved_at = Column(DateTime, nullable=True)
    approved_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_by_name = Column(String(255), nullable=True)
    moderator_comments = Column(Text, nullable=True)
    rejection_reason = Column(Text, nullable=True)
    config_json = Column(Text, nullable=True)  # Serialized distribution config
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="papers", foreign_keys=[user_id])
    subject = relationship("SubjectCoursePlan", back_populates="papers")
    sets = relationship("PaperSet", back_populates="paper", cascade="all, delete-orphan")
    validation_logs = relationship("ValidationLog", back_populates="paper", cascade="all, delete-orphan")
    revisions = relationship("PaperRevision", back_populates="paper", cascade="all, delete-orphan", order_by="PaperRevision.version_number.desc()")
    reviews = relationship("PaperReview", back_populates="paper", cascade="all, delete-orphan", order_by="PaperReview.reviewed_at.desc()")
    status_history = relationship("PaperStatusHistory", back_populates="paper", cascade="all, delete-orphan", order_by="PaperStatusHistory.changed_at.desc()")


class PaperSet(Base):
    __tablename__ = "paper_sets"

    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("question_papers.id", ondelete="CASCADE"), nullable=False, index=True)
    set_label = Column(String(50), nullable=False)  # "Set A", "Set B", etc.
    total_marks = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    paper = relationship("QuestionPaper", back_populates="sets")
    questions = relationship("Question", back_populates="paper_set", cascade="all, delete-orphan", order_by="Question.question_number")


class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, index=True)
    set_id = Column(Integer, ForeignKey("paper_sets.id", ondelete="CASCADE"), nullable=False, index=True)
    question_number = Column(Integer, nullable=False)
    question_type = Column(String(100), nullable=False)  # short answer, descriptive, numerical, etc.
    marks = Column(Integer, nullable=False)
    module_id = Column(Integer, nullable=True)
    module_name = Column(String(255), nullable=False)
    question_text = Column(Text, nullable=False)
    co_level = Column(String(50), nullable=True)  # CO1, CO2, etc.
    bloom_level = Column(String(50), nullable=True)  # Remember, Understand, Apply, etc.
    difficulty = Column(String(50), nullable=True)  # Easy, Medium, Hard
    syllabus_reference = Column(Text, nullable=True)
    is_flagged = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Dynamic internal choice (Either/Or) fields
    choice_group = Column(Integer, nullable=True, index=True) # Groups alternatives (e.g. Q1(a) and Q1(b) both have choice_group=1)
    sub_question_label = Column(String(10), nullable=True) # "a", "b", "c", etc.
    is_internal_choice = Column(Boolean, default=False)

    # Demo sprint (additive): faculty-style metadata
    bloom_code = Column(String(10), nullable=True)      # L1..L6
    bloom_reason = Column(Text, nullable=True)
    diagram_required = Column(Boolean, default=False)
    diagram_svg = Column(Text, nullable=True)            # High-res vector SVG diagram
    diagram_caption = Column(String(255), nullable=True) # Caption e.g. "Figure 1: Adam Optimizer Flow"
    topic = Column(String(255), nullable=True)
    section_name = Column(String(100), nullable=True) # "Part A", "Part B", "Part C", etc.
    question_kind = Column(String(50), nullable=True)   # definition, explanation, comparison, numerical, ...
    answer_points = Column(Text, nullable=True)         # JSON list of expected answer points
    keywords = Column(Text, nullable=True)              # JSON list of technical keywords an answer must contain
    figure_json = Column(Text, nullable=True)           # editable figure spec the diagram is rendered from
    sub_parts_json = Column(Text, nullable=True)        # faculty-requested sub-questions: [{label, marks, bloom_code, question_text}]

    # Relationships
    paper_set = relationship("PaperSet", back_populates="questions")


class ValidationLog(Base):
    __tablename__ = "validation_logs"

    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("question_papers.id", ondelete="CASCADE"), nullable=False, index=True)
    rule_name = Column(String(100), nullable=False)
    status = Column(String(50), nullable=False)  # passed, warning, failed
    message = Column(Text, nullable=False)
    details_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    paper = relationship("QuestionPaper", back_populates="validation_logs")


class PaperRevision(Base):
    __tablename__ = "paper_revisions"

    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("question_papers.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number = Column(Integer, nullable=False, default=1)
    content = Column(Text, nullable=False) # JSON serialization of paper sets, questions, configurations
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_by_role = Column(String(50), default="faculty") # "faculty" or "moderator"
    created_by_name = Column(String(255), nullable=True)
    revision_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    paper = relationship("QuestionPaper", back_populates="revisions")


class PaperReview(Base):
    __tablename__ = "paper_reviews"

    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("question_papers.id", ondelete="CASCADE"), nullable=False, index=True)
    moderator_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    moderator_name = Column(String(255), nullable=True)
    comments = Column(Text, nullable=False)
    review_status = Column(String(50), nullable=False) # "CHANGES_REQUESTED", "APPROVED", "REJECTED", "UNDER_REVIEW"
    reviewed_at = Column(DateTime, default=datetime.utcnow)

    paper = relationship("QuestionPaper", back_populates="reviews")


class PaperStatusHistory(Base):
    __tablename__ = "paper_status_history"

    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("question_papers.id", ondelete="CASCADE"), nullable=False, index=True)
    previous_status = Column(String(50), nullable=True)
    new_status = Column(String(50), nullable=False)
    changed_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    changed_by_name = Column(String(255), nullable=True)
    changed_by_role = Column(String(50), nullable=True)
    changed_at = Column(DateTime, default=datetime.utcnow)
    remarks = Column(Text, nullable=True)

    paper = relationship("QuestionPaper", back_populates="status_history")


class ShapAnalysisReport(Base):
    """SHAP analysis of one question paper, linked to the paper and to the revision that was analysed."""
    __tablename__ = "shap_analysis_reports"

    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("question_papers.id", ondelete="CASCADE"), nullable=False, index=True)
    revision_id = Column(Integer, ForeignKey("paper_revisions.id", ondelete="SET NULL"), nullable=True, index=True)
    revision_version = Column(Integer, nullable=True)
    paper_model_version = Column(String(100), nullable=False)
    question_model_version = Column(String(100), nullable=False)
    predicted_score = Column(Float, nullable=True)
    rubric_score = Column(Float, nullable=True)
    report_json = Column(Text, nullable=False)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_by_name = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class CorrectionComment(Base):
    """A moderator's correction comment sent back to the faculty, usually drafted from a SHAP report.
    The faculty applies it (SmartQP changes the question as asked) or marks it done after editing by hand,
    then resubmits the paper to the moderator."""
    __tablename__ = "correction_comments"

    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("question_papers.id"), index=True, nullable=False)
    shap_report_id = Column(Integer, nullable=True)
    review_round = Column(Integer, default=1)
    question_id = Column(Integer, nullable=True)            # None = a comment on the whole paper
    set_label = Column(String(20), nullable=True)
    question_number = Column(Integer, nullable=True)
    sub_label = Column(String(10), nullable=True)
    question_excerpt = Column(Text, nullable=True)
    action = Column(String(30), default="regenerate")      # regenerate | set_bloom | note
    target_bloom = Column(String(5), nullable=True)
    comment = Column(Text, nullable=False)
    source = Column(String(20), default="moderator")       # shap (drafted from the report) | moderator
    status = Column(String(20), default="open")            # open | applied | resolved | superseded
    faculty_note = Column(Text, nullable=True)
    text_before = Column(Text, nullable=True)
    text_after = Column(Text, nullable=True)
    created_by = Column(Integer, nullable=True)
    created_by_name = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    resolved_at = Column(DateTime, nullable=True)

