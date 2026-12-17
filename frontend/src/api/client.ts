import axios from 'axios';
import {
  User, SubjectCoursePlan, Module, QuestionPaper,
  QuestionPaperListItem, Question, ValidationReport,
  ExtractedCoursePlan, AdminDashboardStats, AdminPaperItem
} from '../types';

const API_BASE_URL = import.meta.env.VITE_API_URL || '/api';

const api = axios.create({
  baseURL: API_BASE_URL,
});

// Interceptor to attach JWT token
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('smartqp_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Interceptor to handle unauthorized
api.interceptors.response.use(
  (res) => res,
  (error) => {
    const isLoginPath = window.location.pathname.includes('/login') || window.location.pathname.includes('/admin/login');
    if (error.response?.status === 401 && !isLoginPath) {
      localStorage.removeItem('smartqp_token');
      localStorage.removeItem('smartqp_user');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

export const apiClient = {
  // --- Modern Authentication & 2-Step OTP Verification ---
  getAdminStatus: () => api.get<{ has_admin: boolean }>('/auth/admin/status'),
  setupInitialAdmin: (data: any) => api.post<{ status: string; message: string; user_id: string; access_token?: string; user?: User }>('/auth/admin/setup-initial', data),
  loginStep1: (data: { user_id_or_email: string; password: string; portal: 'admin' | 'faculty' | 'moderator' }) =>
    api.post<{
      status: string;
      message?: string;
      access_token?: string;
      user?: User;
      temp_token?: string;
      masked_email?: string;
      masked_mobile?: string;
      user_id?: string;
      full_name?: string;
      role?: string;
      roles?: string;
      moderator_enabled?: boolean;
      is_first_login?: boolean;
      dev_otp?: string;
    }>('/auth/login-step1', data),
  sendOtp: (data: { temp_token: string; mobile_number?: string; email?: string; purpose?: string }) =>
    api.post<{ status: string; message: string; masked_email?: string; dev_otp?: string }>('/auth/send-otp', data),
  resendOtp: (data: { temp_token: string; purpose?: string }) =>
    api.post<{ status: string; message: string; masked_email?: string; dev_otp?: string }>('/auth/resend-otp', data),
  verifyOtp: (data: { temp_token: string; otp_code: string; purpose?: string }) =>
    api.post<{ access_token: string; user: User }>('/auth/verify-otp', data),
  firstLoginChangePassword: (data: { temp_token: string; new_password: string; confirm_password: string }) =>
    api.post<{ status: string; message: string; access_token?: string; user?: User; temp_token?: string; masked_email?: string; masked_mobile?: string }>('/auth/first-login-change-password', data),

  // Legacy fallback auth
  register: (data: any) => api.post<{ access_token: string; user: User }>('/auth/register', data),
  login: (data: any) => api.post<{ access_token: string; user: User }>('/auth/login', data),
  // Forgot password: code sent to the REGISTERED email, then verified, then the new password is set
  forgotPasswordRequestOtp: (data: { user_id_or_email: string }) =>
    api.post<{ status: string; message: string; reset_token: string; dev_otp?: string | null }>('/auth/forgot-password/request-otp', data),
  forgotPasswordVerifyOtp: (data: { reset_token: string; otp_code: string }) =>
    api.post<{ status: string; reset_session: string; masked_email: string }>('/auth/forgot-password/verify-otp', data),
  forgotPasswordReset: (data: { reset_session: string; new_password: string; confirm_password: string }) =>
    api.post<{ status: string; message: string }>('/auth/forgot-password/reset', data),
  changePassword: (data: { current_password: string; new_password: string; confirm_password: string }) =>
    api.post<{ status: string; message: string }>('/auth/change-password', data),
  getMe: () => api.get<User>('/auth/me'),
  updateApiKey: (data: { gemini_api_key: string; gemini_model?: string }) => api.post('/auth/api-key', data),
  getApiKeyStatus: () => api.get('/auth/api-key/status'),

  // --- Admin Dashboard & Faculty Management ---
  getAdminStats: () => api.get<AdminDashboardStats>('/admin/stats'),
  listFaculty: (params?: { search?: string; department?: string; status_filter?: string }) =>
    api.get<User[]>('/admin/faculty', { params }),
  createFaculty: (data: any) => api.post<User>('/admin/faculty', data),
  bulkUploadFaculty: (formData: FormData) =>
    api.post<{ success: boolean; created_count: number; skipped_count: number; errors: string[]; created_users: User[] }>(
      '/admin/faculty/bulk-upload',
      formData,
      { headers: { 'Content-Type': 'multipart/form-data' } }
    ),
  getFacultyCsvTemplateUrl: () => `${API_BASE_URL}/admin/faculty/csv-template`,
  downloadFacultyCsvTemplate: () =>
    api.get<string>('/admin/faculty/csv-template', { responseType: 'blob' as any }),
  updateFaculty: (id: number, data: any) => api.put<User>(`/admin/faculty/${id}`, data),
  toggleFacultyStatus: (id: number, is_active: boolean) =>
    api.patch(`/admin/faculty/${id}/status`, null, { params: { is_active } }),
  resetFacultyPassword: (id: number, data: { new_password: string }) =>
    api.post(`/admin/faculty/${id}/reset-password`, data),
  deleteFaculty: (id: number) => api.delete(`/admin/faculty/${id}`),

  // Administrator Management
  listAdministrators: () => api.get<User[]>('/admin/administrators'),
  createAdministrator: (data: any) => api.post<User>('/admin/administrators', data),
  updateAdministrator: (id: number, data: any) => api.put<User>(`/admin/administrators/${id}`, data),
  toggleAdministratorStatus: (id: number, is_active: boolean) =>
    api.patch(`/admin/administrators/${id}/status`, null, { params: { is_active } }),
  resetAdministratorPassword: (id: number, data: { new_password: string }) =>
    api.post(`/admin/administrators/${id}/reset-password`, data),
  deleteAdministrator: (id: number) => api.delete(`/admin/administrators/${id}`),
  bulkAdministratorAction: (data: { admin_ids: number[]; action: string }) =>
    api.post<{ message: string; affected_count: number; skipped_reasons: string[] }>('/admin/administrators/bulk-action', data),

  getAdminPapers: (params?: any) => api.get<AdminPaperItem[]>('/admin/papers', { params }),

  // Role Management & Moderator Management in Admin Portal
  listAllUsers: (params?: { search?: string; role_filter?: string; status_filter?: string }) =>
    api.get<any[]>('/admin/users', { params }),
  updateUserRoles: (userId: number, data: { roles: string[]; primary_role?: string }) =>
    api.post(`/admin/users/${userId}/roles`, data),
  toggleModeratorAccess: (userId: number, enabled: boolean) =>
    api.patch(`/admin/users/${userId}/moderator-access`, { enabled }),
  toggleUserStatus: (userId: number, is_active: boolean) =>
    api.patch(`/admin/users/${userId}/status`, { is_active }),
  listModerators: (params?: { search?: string }) =>
    api.get<any[]>('/admin/moderators', { params }),
  getApprovedPapers: (params?: { search?: string; department?: string }) =>
    api.get<any[]>('/admin/approved-papers', { params }),

  // --- Course Plans, Extraction & Modules ---
  parseCoursePlan: (formData: FormData) =>
    api.post<ExtractedCoursePlan>('/subjects/parse-course-plan', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    }),
  saveConfirmedPlan: (data: any) => api.post<SubjectCoursePlan>('/subjects/save-confirmed-plan', data),
  createSubject: (data: any) => api.post<SubjectCoursePlan>('/subjects', data),
  listSubjects: () => api.get<SubjectCoursePlan[]>('/subjects'),
  getSubject: (id: number) => api.get<SubjectCoursePlan>(`/subjects/${id}`),
  deleteSubject: (id: number) => api.delete(`/subjects/${id}`),
  getExaminationPattern: (subjectId: number) =>
    api.get<{ status: string; subject_id: number; examination_pattern: any }>(`/subjects/${subjectId}/examination-pattern`),
  saveExaminationPattern: (subjectId: number, pattern: any) =>
    api.post<{ status: string; subject_id: number; examination_pattern: any }>(`/subjects/${subjectId}/examination-pattern`, pattern),
  
  extractPreview: (formData: FormData) =>
    api.post<{ filename: string; extracted_text: string; word_count: number; used_ocr: boolean }>(
      '/subjects/extract-preview',
      formData,
      { headers: { 'Content-Type': 'multipart/form-data' } }
    ),

  parseModuleFile: (formData: FormData) =>
    api.post<{ filename: string; extracted_text: string; topics: string; topics_list: string[]; word_count: number }>(
      '/subjects/parse-module-file',
      formData,
      { headers: { 'Content-Type': 'multipart/form-data' } }
    ),

  uploadModuleFile: (subjectId: number, formData: FormData) =>
    api.post<Module>(`/subjects/${subjectId}/modules/upload`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }),
  uploadSupportingMaterial: (moduleId: number, formData: FormData) =>
    api.post<{ message: string; additional_materials: string[]; word_count: number }>(
      `/subjects/modules/${moduleId}/additional-material`,
      formData,
      { headers: { 'Content-Type': 'multipart/form-data' } }
    ),
  createModuleManual: (subjectId: number, formData: FormData) =>
    api.post<Module>(`/subjects/${subjectId}/modules/manual`, formData),
  updateModule: (moduleId: number, data: { module_name?: string; extracted_text?: string; topics?: string; is_included?: boolean }) =>
    api.put<Module>(`/subjects/modules/${moduleId}`, data),
  deleteModule: (moduleId: number) => api.delete(`/subjects/modules/${moduleId}`),

  // --- Question Papers & Generation ---
  generatePaper: (data: any) => api.post<QuestionPaper>('/papers/generate', data),
  listPapers: (status?: string) => api.get<QuestionPaperListItem[]>('/papers', { params: { status } }),
  getPaper: (id: number) => api.get<QuestionPaper>(`/papers/${id}`),
  updatePaperStatus: (id: number, status: 'draft' | 'validated' | 'approved') =>
    api.patch(`/papers/${id}/status`, null, { params: { status } }),
  deletePaper: (id: number) => api.delete(`/papers/${id}`),

  // Questions
  editQuestion: (id: number, data: any) => api.put<Question>(`/papers/questions/${id}`, data),
  updateQuestionDiagram: (id: number, data: { diagram_svg: string; diagram_caption?: string }) =>
    api.put<Question>(`/papers/questions/${id}/diagram`, data),
  generateQuestionDiagramPreset: (id: number, data: { preset: string; params?: any; caption?: string }) =>
    api.post<Question>(`/papers/questions/${id}/diagram/preset`, data),
  deleteQuestionDiagram: (id: number) =>
    api.delete<Question>(`/papers/questions/${id}/diagram`),
  moveQuestion: (questionId: number, direction: 'up' | 'down') =>
    api.post(`/papers/questions/${questionId}/move`, { direction }),
  deleteQuestion: (id: number) => api.delete(`/papers/questions/${id}`),
  regenerateQuestion: (id: number) => api.post<Question>(`/papers/questions/${id}/regenerate`),
  revalidatePaper: (paperId: number) => api.post<ValidationReport>(`/papers/${paperId}/revalidate`),

  // Three-Level Approval Workflow (Faculty submission & tracking)
  submitPaperForReview: (paperId: number, data?: { notes?: string }) =>
    api.post(`/papers/${paperId}/submit`, data),
  resubmitPaper: (paperId: number, data?: { notes?: string; content_json?: string }) =>
    api.post(`/papers/${paperId}/resubmit`, data),
  getMySubmittedPapers: (status?: string) =>
    api.get<any[]>('/papers/my-submitted-papers', { params: { status } }),
  getPaperReviews: (paperId: number) =>
    api.get<any>(`/papers/${paperId}/reviews`),

  // Moderator Portal Endpoints
  getModeratorDashboard: () =>
    api.get<any>('/moderator/dashboard'),
  getPendingPapers: (status?: string) =>
    api.get<any[]>('/moderator/pending-papers', { params: { status_filter: status } }),
  getModeratorPaper: (id: number) =>
    api.get<any>(`/moderator/papers/${id}`),
  startModeratorReview: (id: number) =>
    api.post(`/moderator/papers/${id}/start-review`),
  requestModeratorChanges: (id: number, data: { comments: string }) =>
    api.post(`/moderator/papers/${id}/request-changes`, data),
  editModeratorPaper: (id: number, data: { title?: string; instructions?: string; questions?: any[]; revision_notes?: string }) =>
    api.post(`/moderator/papers/${id}/edit`, data),
  requestApprovalOtp: (id: number) =>
    api.post<{ status: string; message: string; masked_email?: string; dev_otp?: string }>(`/moderator/papers/${id}/request-approval-otp`),
  verifyApprovalOtp: (id: number, data: { otp_code: string }) =>
    api.post<{ message: string; paper_id: number; current_status: string; approved_at: string; approved_by: string }>(`/moderator/papers/${id}/verify-approval-otp`, data),
  rejectModeratorPaper: (id: number, data: { reason: string }) =>
    api.post(`/moderator/papers/${id}/reject`, data),
  getModeratorHistory: () =>
    api.get<any[]>('/moderator/history'),

  // Bloom levels of Course Outcomes, extracted from each CO statement's action verb (max L4)
  coBloomLevels: (cos: { code: string; description: string; bloom_level?: string }[]) =>
    api.post<{ levels: { code: string; level: string; name: string; order: string; allowed: string[]; from_verb: string | null; source?: string }[];
               max_level: string; verbs: Record<string, string[]> }>('/papers/bloom/co-levels', { cos }),
  previewFigure: (figure: any) => api.post<{ figure: any; svg: string }>('/papers/figures/render', { figure }),
  saveQuestionFigure: (id: number, data: { figure: any; caption?: string }) =>
    api.put<Question>(`/papers/questions/${id}/figure`, data),

  // SHAP analysis of submitted papers (moderator)
  generateShapAnalysis: (paperId: number) =>
    api.post<{ report_id: number; summary: any; report: any }>(`/moderator/papers/${paperId}/shap-analysis`, undefined, { timeout: 180000 }),
  listShapReports: (paperId: number) =>
    api.get<any[]>(`/moderator/papers/${paperId}/shap-analysis`),
  getShapReport: (reportId: number) =>
    api.get<{ summary: any; report: any }>(`/moderator/shap-reports/${reportId}`),
  downloadShapReportPdf: (reportId: number) =>
    api.get<Blob>(`/moderator/shap-reports/${reportId}/pdf`, { responseType: 'blob' as any }),

  // Moderator correction comments (drafted from a SHAP report) and the faculty's response
  getShapDraftComments: (reportId: number) =>
    api.get<{ general: string; comments: any[] }>(`/moderator/shap-reports/${reportId}/draft-comments`),
  sendCorrections: (paperId: number, data: { report_id?: number; general_comment: string; comments: any[] }) =>
    api.post<{ status: string; review_round: number; comments: any[] }>(`/moderator/papers/${paperId}/send-corrections`, data),
  getModeratorCorrectionComments: (paperId: number) => api.get<any[]>(`/moderator/papers/${paperId}/correction-comments`),
  getCorrectionComments: (paperId: number) => api.get<any[]>(`/papers/${paperId}/correction-comments`),
  applyCorrectionComment: (paperId: number, commentId: number) =>
    api.post<any>(`/papers/${paperId}/correction-comments/${commentId}/apply`, undefined, { timeout: 180000 }),
  applyAllCorrectionComments: (paperId: number) =>
    api.post<{ applied: number; skipped: { id: number; reason: string }[]; comments: any[] }>(
      `/papers/${paperId}/correction-comments/apply-all`, undefined, { timeout: 600000 }),
  resolveCorrectionComment: (paperId: number, commentId: number, note?: string) =>
    api.post<any>(`/papers/${paperId}/correction-comments/${commentId}/resolve`, { note: note || '' }),

  // Exports
  getExportUrl: (paperId: number, setId: number, format: 'pdf' | 'docx', includeTags: boolean = false, templateId: string = 'autonomous_obe') => {
    const token = localStorage.getItem('smartqp_token');
    const tokenParam = token ? `&token=${encodeURIComponent(token)}` : '';
    return `${API_BASE_URL}/export/${paperId}/set/${setId}/${format}?include_tags=${includeTags}&template_id=${templateId}${tokenParam}`;
  },
  getBundleUrl: (paperId: number, format: 'pdf' | 'docx', includeTags: boolean = false, templateId: string = 'autonomous_obe') => {
    const token = localStorage.getItem('smartqp_token');
    const tokenParam = token ? `&token=${encodeURIComponent(token)}` : '';
    return `${API_BASE_URL}/export/${paperId}/bundle?format=${format}&include_tags=${includeTags}&template_id=${templateId}${tokenParam}`;
  },

  // Templates
  listTemplates: () => api.get<any[]>('/templates'),
  uploadTemplate: (formData: FormData) =>
    api.post<{ message: string; template: any }>('/templates/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }),
  createCustomTemplate: (data: any) => api.post<{ message: string; template: any }>('/templates/custom', data),
  getTemplate: (id: string) => api.get<any>(`/templates/${id}`),

  // Benchmarks
  getEvaluationDataset: () => api.get('/evaluation/dataset'),
  runSimilarityBenchmark: (threshold: number) => api.get('/evaluation/run-similarity-benchmark', { params: { threshold } }),
  getThresholdMatrix: () => api.get('/evaluation/threshold-matrix'),
};

export default api;
