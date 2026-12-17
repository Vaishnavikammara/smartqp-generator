export interface User {
  id: number;
  user_id?: string;
  email: string;
  full_name: string;
  institute_name: string;
  department?: string;
  role: 'admin' | 'faculty' | 'moderator';
  roles?: string[] | string;
  moderator_enabled?: boolean;
  is_primary_admin?: boolean;
  mobile_number?: string;
  is_active: boolean;
  is_first_login: boolean;
  created_at: string;
}

export interface Module {
  id: number;
  subject_id: number;
  module_number: number;
  module_name: string;
  original_filename?: string;
  file_path?: string;
  extracted_text: string;
  topics?: string;
  additional_materials?: string;
  is_included: boolean;
  created_at: string;
  topic_tree_json?: string | null;
  co_mapping?: string | null;
}

export interface CourseOutcome {
  code: string;
  description: string;
  bloom_level?: string;
  bloom_hint?: string; // Bloom level printed in the document (hint only)
  source_location?: string;
}

export interface TopicNode {
  topic: string;
  subtopics: string[];
}

export interface FieldMeta {
  value: string | number;
  source_text: string;
  source_location: string;
  confidence: number;
  status: 'extracted' | 'needs_review' | 'not_found';
  note?: string;
}

export interface ValidationIssue {
  code: string;
  severity: 'error' | 'warning' | 'info';
  message: string;
  target?: string;
}

export interface DocumentBlock {
  type: string;
  text?: string;
  rows?: string[][];
  section: string;
  section_heading?: string;
  page?: number | null;
  table_index?: number | null;
  position: number;
}

export interface UniversalHierarchyItem {
  item_id: string;
  parent_id?: string | null;
  hierarchy_level: number;
  original_label?: string | null;
  normalized_type: string;
  original_text: string;
  normalized_text: string;
  module_or_unit_identifier?: string | null;
  topic?: string | null;
  subtopic?: string | null;
  detailed_content?: string | null;
  page_number?: number | null;
  source_table_or_section?: string | null;
  source_row_or_location?: string | null;
  extraction_method?: string;
  confidence_score?: number;
  faculty_approval_status?: string;
}

export interface ExtractedCoursePlan {
  institute_name: string;
  school_name: string;
  department_name: string;
  program_name: string;
  course_name: string;
  course_code: string;
  semester: string;
  academic_year: string;
  examination_name: string;
  examination_type: string;
  lecture_hours: number;
  tutorial_hours: number;
  practical_hours: number;
  credits: number;
  weightage: string;
  course_outcomes: CourseOutcome[];
  course_objectives?: string[];
  textbooks?: string[];
  references?: string[];
  modules: {
    module_number: number;
    module_name: string;
    topic?: string;
    topics: string;
    subtopics?: string[];
    sub_topics?: string[];
    extracted_text: string;
    co_mapping?: string[];
    bloom_level?: string;
    is_included: boolean;
    extraction_method?: string;
    confidence_score?: number;
    source_reference?: string;
    teaching_hours?: number;
    topic_tree?: TopicNode[];
    warnings?: string[];
    hours?: string;
  }[];
  field_meta?: Record<string, FieldMeta>;
  section_map?: { section: string; heading: string; location: string; position: number }[];
  validation?: { status: string; issues: ValidationIssue[]; errors: number; warnings: number };
  document_blocks?: DocumentBlock[];
  lab_content?: { experiment: string; source: string }[];
  online_resources?: string[];
  extraction_method?: string;
  course_in_charge?: string;
  prerequisites?: string;
  contact_hours?: number | string;
  confirmed?: boolean;
  hierarchy_items?: UniversalHierarchyItem[];
  low_confidence_items?: {
    field: string;
    item_id?: string;
    current_value?: string;
    reason?: string;
    suggested_action?: string;
  }[];
  document_type_detected?: string;
  total_pages?: number;
  sample_questions?: {
    question_number: number;
    question_text: string;
    marks: number;
    co_level?: string;
    bloom_level?: string;
    module_number?: number;
  }[];
  missing_fields: string[];
  filename?: string;
  word_count?: number;
  used_ocr?: boolean;
  raw_text?: string;
  examination_pattern?: ExaminationPattern;
  examination_pattern_json?: string;
}

export interface SubjectCoursePlan {
  id: number;
  institute_name: string;
  school_name?: string;
  department_name: string;
  program_name?: string;
  course_name: string;
  subject_name: string;
  subject_code?: string;
  semester?: string;
  academic_year?: string;
  examination_name?: string;
  lecture_hours?: number;
  tutorial_hours?: number;
  practical_hours?: number;
  credits?: number;
  weightage?: string;
  co_definitions?: string;
  examination_pattern_json?: string;
  examination_pattern?: ExaminationPattern;
  created_at: string;
  modules: Module[];
  syllabus_confirmed?: boolean | null;
  confirmed_at?: string | null;
}

export interface ExaminationPatternRow {
  co_code: string;
  co_name?: string;
  marks: Record<string, number>;
}

export interface ExaminationPattern {
  assessment_columns: string[];
  rows: ExaminationPatternRow[];
  assessment_module_mapping?: Record<string, number[] | 'all' | string>;
}

/** one sub-question: its marks and Bloom level; a part of an Either/Or question may itself be split into (i)/(ii) */
export interface SubPartSpec {
  marks: number;
  bloom: string;
  split?: { marks: number; bloom: string }[];
}

export interface MarksCategoryConfig {
  category_id: string;
  name: string;
  question_type: string;
  marks_per_question: number;
  num_questions: number;
  module_distribution: Record<string, number>;
  difficulty?: 'Easy' | 'Medium' | 'Hard' | 'Balanced';
  bloom_level?: string;
  co_level?: string;
  // Dynamic internal choice (Either/Or) configuration
  has_internal_choice?: boolean;
  enable_internal_choice?: boolean;
  num_main_questions?: number;
  alternatives_per_question?: number;
  num_answerable_questions?: number;
  // Faculty-set number of questions per Bloom level (per question pair for internal choice); empty = follow CO levels
  bloom_distribution?: Record<string, number>;
  /** optional sub-questions per question: {"1": [{marks: 6, bloom: 'L3'}, {marks: 4, bloom: 'L2'}], "2a": [...]} */
  sub_parts?: Record<string, SubPartSpec[]>;
  /** 'question_pair' (default): EITHER Q(n) (a)+(b) OR Q(n+1) (a)+(b); 'alternatives': Q(n) (a) OR (b) */
  choice_style?: 'question_pair' | 'alternatives';
}

export interface Question {
  id: number;
  set_id: number;
  question_number: number;
  question_type: string;
  marks: number;
  module_id?: number;
  module_name: string;
  question_text: string;
  co_level?: string;
  bloom_level?: string;
  difficulty?: string;
  syllabus_reference?: string;
  is_flagged: boolean;
  created_at: string;
  // Dynamic internal choice (Either/Or) fields
  choice_group?: number | null;
  sub_question_label?: string | null;
  is_internal_choice?: boolean;
  bloom_code?: string | null;
  bloom_reason?: string | null;
  diagram_required?: boolean | null;
  diagram_svg?: string | null;
  diagram_caption?: string | null;
  topic?: string | null;
  section_name?: string | null;
  question_kind?: string | null;
  answer_points?: string | null;
  keywords?: string | null;
  figure_json?: string | null;
  sub_parts_json?: string | null;
}

export interface PaperSet {
  id: number;
  paper_id: number;
  set_label: string;
  total_marks: number;
  created_at: string;
  questions: Question[];
}

export interface ValidationLog {
  id: number;
  paper_id: number;
  rule_name: string;
  status: 'passed' | 'warning' | 'failed';
  message: string;
  details_json?: string;
  created_at: string;
}

export interface QuestionPaper {
  id: number;
  user_id?: number;
  subject_id: number;
  faculty_name?: string;
  school_name?: string;
  program_name?: string;
  title: string;
  examination_name?: string;
  examination_type?: string;
  exam_date?: string;
  exam_time?: string;
  lecture_hours?: number;
  tutorial_hours?: number;
  practical_hours?: number;
  credits?: number;
  weightage?: string;
  total_marks: number;
  duration_minutes?: number;
  num_sets: number;
  instructions?: string;
  status: 'draft' | 'validated' | 'approved' | 'submitted' | 'resubmitted';
  current_status?: string; // 'DRAFT' | 'SUBMITTED' | 'UNDER_REVIEW' | 'CHANGES_REQUESTED' | 'RESUBMITTED' | 'APPROVED' | 'REJECTED'
  submitted_at?: string;
  approved_at?: string;
  approved_by?: number;
  approved_by_name?: string;
  moderator_comments?: string;
  rejection_reason?: string;
  created_at: string;
  updated_at: string;
  subject?: SubjectCoursePlan;
  sets: PaperSet[];
  validation_logs: ValidationLog[];
}

export interface QuestionPaperListItem {
  id: number;
  title: string;
  subject_name: string;
  course_name: string;
  institute_name: string;
  department_name?: string;
  program_name?: string;
  faculty_name?: string;
  semester?: string;
  academic_year?: string;
  examination_type?: string;
  total_marks: number;
  num_sets: number;
  status: 'draft' | 'validated' | 'approved' | 'submitted' | 'resubmitted';
  current_status?: string;
  submitted_at?: string;
  approved_at?: string;
  approved_by_name?: string;
  moderator_comments?: string;
  rejection_reason?: string;
  created_at: string;
  sets_count: number;
}

export interface ValidationReport {
  paper_id: number;
  overall_status: 'passed' | 'warning' | 'failed';
  passed_count: number;
  warning_count: number;
  failed_count: number;
  logs: ValidationLog[];
}

export interface AdminDashboardStats {
  total_faculty: number;
  active_faculty: number;
  disabled_faculty: number;
  total_admins?: number;
  active_admins?: number;
  total_papers: number;
  total_sets: number;
  recent_activity: {
    id: number;
    title: string;
    subject_name: string;
    faculty_name: string;
    examination_name: string;
    examination_type: string;
    total_marks: number;
    num_sets: number;
    status: string;
    created_at: string;
  }[];
}

export interface AdminPaperItem {
  s_no: number;
  id: number;
  faculty_name: string;
  semester: string;
  academic_year: string;
  school_name: string;
  department: string;
  program_name: string;
  course_name: string;
  course_code: string;
  examination_type: string;
  examination_name: string;
  l: number;
  t: number;
  p: number;
  c: number;
  weightage: string;
  examination_marks: number;
  time_duration: number;
  set_number: string;
  num_sets: number;
  generated_date: string;
  sets: { id: number; label: string; marks: number }[];
}

export interface PaperRevision {
  id: number;
  paper_id: number;
  version_number: number;
  created_by: number;
  created_by_name?: string;
  change_summary?: string;
  snapshot_json?: string;
  created_at: string;
}

export interface PaperReview {
  id: number;
  paper_id: number;
  moderator_id: number;
  moderator_name?: string;
  comments: string;
  review_status: string;
  reviewed_at: string;
}

export interface PaperStatusHistory {
  id: number;
  paper_id: number;
  previous_status?: string;
  new_status: string;
  changed_by?: number;
  changed_by_name?: string;
  changed_by_role?: string;
  changed_at: string;
  remarks?: string;
}

export interface ModeratorStats {
  total_received: number;
  pending_reviews: number;
  under_review: number;
  changes_requested: number;
  resubmitted: number;
  approved: number;
  rejected: number;
}

export interface ModeratorPendingPaper {
  id: number;
  title: string;
  subject_name: string;
  course_name: string;
  course_code: string;
  semester: string;
  faculty_name: string;
  faculty_email: string;
  department: string;
  current_status: string;
  submitted_at: string;
  updated_at: string;
  total_marks: number;
  num_sets: number;
  revision_count: number;
  moderator_comments?: string;
}

export interface ModeratorAccount {
  id: number;
  user_id: string;
  full_name: string;
  email: string;
  mobile_number: string;
  department: string;
  moderator_enabled: boolean;
  is_active: boolean;
  approved_papers_count: number;
  created_at: string;
}

export interface ApprovedPaperAdminView {
  id: number;
  title: string;
  subject_name: string;
  course_name: string;
  course_code: string;
  semester: string;
  department: string;
  faculty_name: string;
  faculty_email: string;
  approved_by_name: string;
  approved_at: string;
  moderator_comments?: string;
  examination_name: string;
  examination_type: string;
  total_marks: number;
  num_sets: number;
  sets_count: number;
  status: string;
  current_status: string;
  created_at: string;
}

