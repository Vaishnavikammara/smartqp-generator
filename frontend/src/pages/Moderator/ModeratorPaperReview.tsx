import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { apiClient } from '../../api/client';
import {
  ClipboardCheck, Clock, CheckCircle2, AlertTriangle, XCircle,
  FileText, ArrowLeft, Loader2, RefreshCw, Eye, Edit3, Save,
  KeyRound, Mail, ShieldCheck, History, Info, Sparkles, BookOpen,
  HelpCircle, ChevronDown, ChevronUp, Layers, Check, Download
} from 'lucide-react';
import { BLOOM_LEVELS, bloomLabel, bloomCode } from '../../utils/bloom';
import { useFeatures } from '../../utils/features';
import { SendCorrectionsPanel } from './SendCorrectionsPanel';

/** What the faculty did with each correction comment (applied by SmartQP, done by hand, or still open). */
const CorrectionStatus: React.FC<{ paperId: number }> = ({ paperId }) => {
  const [rows, setRows] = useState<any[]>([]);
  useEffect(() => { apiClient.getModeratorCorrectionComments(paperId).then(r => setRows(r.data)).catch(() => setRows([])); }, [paperId]);
  const current = rows.filter(r => r.status !== 'superseded');
  if (!current.length) return null;
  const round = Math.max(...current.map(r => r.review_round || 1));
  const mine = current.filter(r => (r.review_round || 1) === round);
  const done = mine.filter(r => r.status === 'applied' || r.status === 'resolved').length;
  const tone = (s: string) => s === 'applied' ? 'text-emerald-300' : s === 'resolved' ? 'text-sky-300' : 'text-amber-300';
  const label = (s: string) => s === 'applied' ? 'Applied (SmartQP)' : s === 'resolved' ? 'Done by faculty' : 'Not yet addressed';
  return (
    <div className="p-4 bg-slate-900/90 border border-slate-700 rounded-2xl text-xs space-y-2">
      <p className="font-bold text-white">Correction comments, round {round}: {done} of {mine.length} addressed by the faculty</p>
      {mine.map(c => (
        <div key={c.id} className="border border-slate-800 rounded-xl p-2.5">
          <p className="text-[11px] font-mono text-slate-400">
            {c.question_id ? `${c.set_label} · Q${c.question_number}${c.sub_label || ''}` : 'Whole paper'} · <span className={tone(c.status)}>{label(c.status)}</span>
          </p>
          <p className="text-slate-200 mt-0.5 whitespace-pre-line">{c.comment}</p>
          {c.status === 'applied' && c.text_after && <p className="text-emerald-200 mt-1">New question: {c.text_after}</p>}
          {c.faculty_note && <p className="text-sky-200 mt-1">Faculty reply: {c.faculty_note}</p>}
        </div>
      ))}
    </div>
  );
};

export const ModeratorPaperReview: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const paperId = Number(id);
  const shapOn = !!useFeatures()?.shap_analysis;
  const navigate = useNavigate();

  const [paper, setPaper] = useState<any>(null);
  const [activeSetIndex, setActiveSetIndex] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  // Edit Mode State
  const [isEditMode, setIsEditMode] = useState(false);
  const [editedQuestions, setEditedQuestions] = useState<Record<number, { text: string; marks: number }>>({});
  const [revisionNotes, setRevisionNotes] = useState('');

  // Modals
  const [showRequestChangesModal, setShowRequestChangesModal] = useState(false);
  const [changeComments, setChangeComments] = useState('');

  const [showRejectModal, setShowRejectModal] = useState(false);
  const [rejectionReason, setRejectionReason] = useState('');

  const [showApprovalOtpModal, setShowApprovalOtpModal] = useState(false);
  const [approvalOtp, setApprovalOtp] = useState('');
  const [maskedEmail, setMaskedEmail] = useState('');
  const [otpDevCode, setOtpDevCode] = useState('');
  const [otpCooldown, setOtpCooldown] = useState(0);

  // Active view tab: 'questions' | 'revisions' | 'history'
  const [activeTab, setActiveTab] = useState<'questions' | 'revisions' | 'history'>('questions');

  // Cooldown timer
  useEffect(() => {
    let timer: any;
    if (otpCooldown > 0) {
      timer = setInterval(() => setOtpCooldown(prev => prev - 1), 1000);
    }
    return () => clearInterval(timer);
  }, [otpCooldown]);

  const fetchPaper = async () => {
    setIsLoading(true);
    setError('');
    try {
      const res = await apiClient.getModeratorPaper(paperId);
      setPaper(res.data);
      // Initialize edit state
      const qMap: Record<number, { text: string; marks: number }> = {};
      if (res.data.sets) {
        res.data.sets.forEach((s: any) => {
          s.questions?.forEach((q: any) => {
            qMap[q.id] = { text: q.question_text, marks: q.marks };
          });
        });
      }
      setEditedQuestions(qMap);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load question paper for review.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (paperId) {
      fetchPaper();
    }
  }, [paperId]);

  // 1. Start Review
  const handleStartReview = async () => {
    setActionLoading(true);
    setError('');
    try {
      await apiClient.startModeratorReview(paperId);
      setSuccessMsg('Paper status updated to UNDER REVIEW.');
      fetchPaper();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to update review status.');
    } finally {
      setActionLoading(false);
    }
  };

  // 2. Save Moderator Edits
  const handleSaveEdits = async () => {
    setActionLoading(true);
    setError('');
    try {
      const qPayload = Object.entries(editedQuestions).map(([qId, val]) => ({
        id: Number(qId),
        question_text: val.text,
        marks: val.marks
      }));

      await apiClient.editModeratorPaper(paperId, {
        questions: qPayload,
        revision_notes: revisionNotes || 'Moderator adjusted questions and formatting'
      });

      setSuccessMsg('Moderator revisions saved as a new version snapshot.');
      setIsEditMode(false);
      fetchPaper();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to save moderator edits.');
    } finally {
      setActionLoading(false);
    }
  };

  // 3. Request Changes
  const handleRequestChanges = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!changeComments.trim()) {
      setError('Please provide feedback comments for the faculty.');
      return;
    }
    setActionLoading(true);
    setError('');
    try {
      await apiClient.requestModeratorChanges(paperId, { comments: changeComments });
      setShowRequestChangesModal(false);
      setChangeComments('');
      setSuccessMsg('Change requests successfully dispatched to faculty member.');
      fetchPaper();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to request changes.');
    } finally {
      setActionLoading(false);
    }
  };

  // 4. Reject Paper
  const handleRejectPaper = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!rejectionReason.trim()) {
      setError('Please provide a justification for paper rejection.');
      return;
    }
    setActionLoading(true);
    setError('');
    try {
      await apiClient.rejectModeratorPaper(paperId, { reason: rejectionReason });
      setShowRejectModal(false);
      setRejectionReason('');
      setSuccessMsg('Question paper rejected.');
      fetchPaper();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to reject question paper.');
    } finally {
      setActionLoading(false);
    }
  };

  // 5. Trigger Approval OTP
  const handleInitiateApproval = async () => {
    setActionLoading(true);
    setError('');
    try {
      const res = await apiClient.requestApprovalOtp(paperId);
      setMaskedEmail(res.data.masked_email || 'your registered email');
      if (res.data.dev_otp) {
        setOtpDevCode(res.data.dev_otp);
      }
      setOtpCooldown(60);
      setShowApprovalOtpModal(true);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to generate approval OTP.');
    } finally {
      setActionLoading(false);
    }
  };

  // 6. Verify Approval OTP
  const handleVerifyApprovalOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (approvalOtp.length < 6) {
      setError('Please enter the full 6-digit OTP code.');
      return;
    }
    setActionLoading(true);
    setError('');
    try {
      await apiClient.verifyApprovalOtp(paperId, { otp_code: approvalOtp });
      setShowApprovalOtpModal(false);
      setApprovalOtp('');
      setSuccessMsg('Question paper verified with OTP and officially APPROVED!');
      fetchPaper();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Invalid or expired approval OTP.');
    } finally {
      setActionLoading(false);
    }
  };

  const getStatusBadge = (status: string) => {
    const s = (status || '').toUpperCase();
    switch (s) {
      case 'SUBMITTED':
        return <span className="px-3 py-1 rounded-full text-xs font-bold bg-amber-500/20 text-amber-300 border border-amber-500/40">⏳ Newly Submitted</span>;
      case 'UNDER_REVIEW':
        return <span className="px-3 py-1 rounded-full text-xs font-bold bg-blue-500/20 text-blue-300 border border-blue-500/40">🔍 Under Review</span>;
      case 'CHANGES_REQUESTED':
        return <span className="px-3 py-1 rounded-full text-xs font-bold bg-orange-500/20 text-orange-300 border border-orange-500/40">⚠️ Changes Requested</span>;
      case 'RESUBMITTED':
        return <span className="px-3 py-1 rounded-full text-xs font-bold bg-purple-500/20 text-purple-300 border border-purple-500/40">🔄 Resubmitted Revision</span>;
      case 'APPROVED':
        return <span className="px-3 py-1 rounded-full text-xs font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/40">✅ Approved (OTP Verified)</span>;
      case 'REJECTED':
        return <span className="px-3 py-1 rounded-full text-xs font-bold bg-rose-500/20 text-rose-300 border border-rose-500/40">❌ Rejected</span>;
      default:
        return <span className="px-3 py-1 rounded-full text-xs font-bold bg-slate-700 text-slate-300">{status}</span>;
    }
  };

  if (isLoading && !paper) {
    return (
      <div className="flex items-center justify-center py-24 text-teal-400">
        <Loader2 className="w-8 h-8 animate-spin mr-3" />
        <span className="text-sm font-semibold">Loading paper review details...</span>
      </div>
    );
  }

  if (!paper) {
    return (
      <div className="text-center py-20">
        <p className="text-rose-400 font-bold mb-4">Question Paper not found</p>
        <button
          onClick={() => navigate('/moderator/pending')}
          className="px-4 py-2 bg-slate-800 text-slate-200 rounded-xl text-xs font-bold"
        >
          Return to Pending Queue
        </button>
      </div>
    );
  }

  const currentSet = paper.sets && paper.sets[activeSetIndex] ? paper.sets[activeSetIndex] : null;
  const isApproved = paper.current_status === 'APPROVED';
  const isRejected = paper.current_status === 'REJECTED';

  return (
    <div className="space-y-6">
      {/* Top Navigation & Status Bar */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 bg-slate-900/90 border border-slate-800 p-6 rounded-3xl shadow-xl">
        <div>
          <button
            onClick={() => navigate('/moderator/pending')}
            className="inline-flex items-center gap-1.5 text-xs text-teal-400 hover:text-teal-300 font-bold hover:underline mb-2"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Back to Submissions Queue</span>
          </button>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-black text-white tracking-tight">{paper.title}</h1>
            {getStatusBadge(paper.current_status)}
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Course: <span className="text-slate-200 font-bold">{paper.subject?.course_name || paper.subject?.subject_name}</span> | Code:{' '}
            <span className="font-mono text-teal-400">{paper.subject?.subject_code || 'N/A'}</span> | Author:{' '}
            <span className="text-slate-200 font-semibold">{paper.faculty_name}</span>
          </p>
        </div>

        {/* Workflow Actions */}
        <div className="flex items-center flex-wrap gap-2">
          {!isApproved && !isRejected && (
            <>
              {paper.current_status === 'SUBMITTED' || paper.current_status === 'RESUBMITTED' ? (
                <button
                  onClick={handleStartReview}
                  disabled={actionLoading}
                  className="flex items-center gap-1.5 px-3.5 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-bold shadow-md shadow-blue-600/20 transition disabled:opacity-50"
                >
                  <Eye className="w-3.5 h-3.5" />
                  <span>Start Review</span>
                </button>
              ) : null}

              <button
                onClick={() => setIsEditMode(!isEditMode)}
                className={`flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold transition border ${
                  isEditMode
                    ? 'bg-amber-400 text-slate-950 border-amber-400 font-extrabold shadow-md shadow-amber-400/20'
                    : 'bg-slate-800 text-slate-200 border-slate-700 hover:bg-slate-700'
                }`}
              >
                <Edit3 className="w-3.5 h-3.5" />
                <span>{isEditMode ? 'Exit Edit Mode' : 'Edit Questions'}</span>
              </button>

              <button
                onClick={() => setShowRequestChangesModal(true)}
                disabled={actionLoading}
                className="flex items-center gap-1.5 px-3.5 py-2 bg-orange-600 hover:bg-orange-500 text-white rounded-xl text-xs font-bold shadow-md shadow-orange-600/20 transition disabled:opacity-50"
              >
                <AlertTriangle className="w-3.5 h-3.5" />
                <span>Request Changes</span>
              </button>

              <button
                onClick={() => setShowRejectModal(true)}
                disabled={actionLoading}
                className="flex items-center gap-1.5 px-3.5 py-2 bg-rose-600/30 hover:bg-rose-600/50 text-rose-300 border border-rose-500/40 rounded-xl text-xs font-bold transition disabled:opacity-50"
              >
                <XCircle className="w-3.5 h-3.5" />
                <span>Reject</span>
              </button>

              <button
                onClick={handleInitiateApproval}
                disabled={actionLoading}
                className="flex items-center gap-2 px-5 py-2 bg-gradient-to-r from-emerald-500 to-teal-400 hover:from-emerald-400 hover:to-teal-300 text-slate-950 rounded-xl text-xs font-black shadow-lg shadow-emerald-500/25 transition disabled:opacity-50"
              >
                <ShieldCheck className="w-4 h-4" />
                <span>Approve Paper (OTP)</span>
              </button>
            </>
          )}

          {isApproved && (
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-2 px-3 py-1.5 bg-emerald-500/20 border border-emerald-500/40 rounded-xl text-emerald-300 text-xs font-bold">
                <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                <span>Approved by {paper.approved_by_name || 'Moderator'} on {new Date(paper.approved_at).toLocaleDateString()}</span>
              </div>
              <a
                href={apiClient.getBundleUrl(paper.id, 'pdf')}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-teal-500 hover:bg-teal-400 text-slate-950 font-bold text-xs rounded-xl transition"
              >
                <Download className="w-3.5 h-3.5" />
                <span>Download PDF</span>
              </a>
            </div>
          )}
        </div>
      </div>

      {/* Notifications */}
      {error && (
        <div className="p-4 bg-rose-500/20 border border-rose-500/40 rounded-2xl text-xs font-semibold text-rose-300">
          {error}
        </div>
      )}
      {successMsg && (
        <div className="p-4 bg-emerald-500/20 border border-emerald-500/40 rounded-2xl text-xs font-semibold text-emerald-300">
          {successMsg}
        </div>
      )}

      <CorrectionStatus paperId={paperId} />

      {/* While SHAP analysis is switched off, correction comments are written here instead of at the end of the SHAP report */}
      {!shapOn && !isApproved && !isRejected && paper.current_status !== 'CHANGES_REQUESTED' && (
        <SendCorrectionsPanel paperId={paperId} paperStatus={paper.current_status}
          questions={(paper.sets || []).flatMap((st: any) => (st.questions || []).map((q: any) => ({
            question_id: q.id, set: st.set_label, number: q.question_number, label: q.sub_question_label || '', text: q.question_text || '',
          })))} />
      )}

      {/* Moderator Comments Banner if exists */}
      {paper.moderator_comments && (
        <div className="p-4 bg-orange-950/40 border border-orange-500/40 rounded-2xl flex items-start gap-3 text-xs">
          <AlertTriangle className="w-4 h-4 text-orange-400 shrink-0 mt-0.5" />
          <div>
            <p className="font-bold text-orange-200">Active Change Request Comments:</p>
            <p className="text-orange-300 mt-0.5 leading-relaxed">{paper.moderator_comments}</p>
          </div>
        </div>
      )}

      {/* Edit Mode Active Banner */}
      {isEditMode && (
        <div className="p-4 bg-amber-500/15 border-2 border-amber-400/50 rounded-2xl flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 text-xs">
          <div className="flex items-center gap-2 text-amber-300 font-bold">
            <Edit3 className="w-4 h-4 text-amber-400" />
            <span>Moderator Edit Mode Active: You can adjust question text and marks directly below.</span>
          </div>
          <div className="flex items-center gap-2">
            <input
              type="text"
              placeholder="Revision notes (optional)..."
              value={revisionNotes}
              onChange={(e) => setRevisionNotes(e.target.value)}
              className="px-3 py-1.5 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-1 focus:ring-amber-400 min-w-[200px]"
            />
            <button
              onClick={handleSaveEdits}
              disabled={actionLoading}
              className="flex items-center gap-1.5 px-4 py-1.5 bg-amber-400 hover:bg-amber-300 text-slate-950 font-extrabold rounded-xl text-xs shadow-md shadow-amber-400/20 transition disabled:opacity-50"
            >
              <Save className="w-3.5 h-3.5" />
              <span>Save Version</span>
            </button>
          </div>
        </div>
      )}

      {/* Main Tabs (Questions vs Revisions vs History) */}
      <div className="flex items-center gap-2 border-b border-slate-800 pb-3 text-xs font-bold">
        <button
          onClick={() => setActiveTab('questions')}
          className={`flex items-center gap-2 px-4 py-2 rounded-xl transition ${
            activeTab === 'questions'
              ? 'bg-teal-500/20 text-teal-300 border border-teal-500/40 shadow-xs'
              : 'text-slate-400 hover:text-white hover:bg-slate-800'
          }`}
        >
          <BookOpen className="w-4 h-4" />
          <span>Question Paper Content ({paper.num_sets} Sets)</span>
        </button>

        <button
          onClick={() => setActiveTab('revisions')}
          className={`flex items-center gap-2 px-4 py-2 rounded-xl transition ${
            activeTab === 'revisions'
              ? 'bg-teal-500/20 text-teal-300 border border-teal-500/40 shadow-xs'
              : 'text-slate-400 hover:text-white hover:bg-slate-800'
          }`}
        >
          <Layers className="w-4 h-4" />
          <span>Revisions ({paper.revisions?.length || 0})</span>
        </button>

        <button
          onClick={() => setActiveTab('history')}
          className={`flex items-center gap-2 px-4 py-2 rounded-xl transition ${
            activeTab === 'history'
              ? 'bg-teal-500/20 text-teal-300 border border-teal-500/40 shadow-xs'
              : 'text-slate-400 hover:text-white hover:bg-slate-800'
          }`}
        >
          <History className="w-4 h-4" />
          <span>Workflow Timeline & Reviews</span>
        </button>
      </div>

      {/* TAB 1: QUESTIONS REVIEW */}
      {activeTab === 'questions' && (
        <div className="space-y-4">
          {/* Paper Metadata Card */}
          <div className="bg-slate-900/80 border border-slate-800 p-5 rounded-2xl grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
            <div>
              <p className="text-slate-500 text-[11px] uppercase font-bold">Examination</p>
              <p className="font-semibold text-slate-200 mt-0.5">{paper.examination_name || 'Semester Exam'}</p>
            </div>
            <div>
              <p className="text-slate-500 text-[11px] uppercase font-bold">Total Marks</p>
              <p className="font-mono text-teal-400 font-bold mt-0.5">{paper.total_marks} Marks</p>
            </div>
            <div>
              <p className="text-slate-500 text-[11px] uppercase font-bold">Duration</p>
              <p className="font-mono text-slate-200 mt-0.5">{paper.duration_minutes || 180} Minutes</p>
            </div>
            <div>
              <p className="text-slate-500 text-[11px] uppercase font-bold">Department</p>
              <p className="font-semibold text-slate-200 mt-0.5">{paper.subject?.department_name || 'N/A'}</p>
            </div>
          </div>

          {paper.instructions && (
            <div className="bg-slate-900/60 border border-slate-800 p-4 rounded-2xl text-xs">
              <p className="text-slate-400 font-bold uppercase tracking-wider text-[10px] mb-1">Instructions to Candidates</p>
              <p className="text-slate-300 whitespace-pre-line leading-relaxed">{paper.instructions}</p>
            </div>
          )}

          {/* Sets Navigation Pills */}
          {paper.sets && paper.sets.length > 1 && (
            <div className="flex items-center gap-2">
              <span className="text-xs font-bold text-slate-400 uppercase tracking-wider mr-1">Select Set:</span>
              {paper.sets.map((s: any, idx: number) => (
                <button
                  key={s.id || idx}
                  onClick={() => setActiveSetIndex(idx)}
                  className={`px-3.5 py-1.5 rounded-xl text-xs font-bold transition ${
                    activeSetIndex === idx
                      ? 'bg-teal-500 text-slate-950 font-black shadow-md shadow-teal-500/20'
                      : 'bg-slate-900 text-slate-300 border border-slate-700 hover:bg-slate-800'
                  }`}
                >
                  {s.set_label || `Set ${String.fromCharCode(65 + idx)}`} ({s.questions?.length || 0} Qs)
                </button>
              ))}
            </div>
          )}

          {/* Questions List for Active Set */}
          {currentSet ? (
            <div className="bg-slate-900/90 border border-slate-800 rounded-3xl p-6 shadow-xl space-y-4">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                <h3 className="text-sm font-extrabold text-white flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-teal-400"></span>
                  <span>{currentSet.set_label} Questions</span>
                </h3>
                <span className="text-xs font-mono text-teal-300 font-bold">
                  Total Set Marks: {currentSet.total_marks || paper.total_marks}M
                </span>
              </div>

              <div className="space-y-4">
                {currentSet.questions && currentSet.questions.map((q: any, qIdx: number) => {
                  const editData = editedQuestions[q.id] || { text: q.question_text, marks: q.marks };
                  return (
                    <div
                      key={q.id || qIdx}
                      className="p-4 bg-slate-950/70 border border-slate-800/80 rounded-2xl hover:border-slate-700 transition space-y-3"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex items-center gap-2">
                          <span className="w-6 h-6 rounded-lg bg-teal-500/20 text-teal-300 border border-teal-500/30 flex items-center justify-center font-mono font-bold text-xs">
                            {q.question_number || qIdx + 1}
                          </span>
                          {q.is_internal_choice && (
                            <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-amber-500/20 text-amber-300 border border-amber-500/30">
                              Either/Or Alternative
                            </span>
                          )}
                          <span className="text-[11px] font-semibold text-slate-400">
                            Module: {q.module_name || 'N/A'}
                          </span>
                        </div>

                        <div className="flex items-center gap-2">
                          {q.bloom_level && (
                            <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-indigo-500/20 text-indigo-300 border border-indigo-500/30" title={(q as any).bloom_reason || ''}>
                              {bloomLabel(q)}
                            </span>
                          )}
                          {q.co_level && (
                            <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-purple-500/20 text-purple-300 border border-purple-500/30">
                              {q.co_level}
                            </span>
                          )}
                          {isEditMode ? (
                            <div className="flex items-center gap-1">
                              <span className="text-xs text-slate-400 font-bold">Marks:</span>
                              <input
                                type="number"
                                min={1}
                                max={50}
                                value={editData.marks}
                                onChange={(e) => {
                                  const m = Number(e.target.value);
                                  setEditedQuestions(prev => ({
                                    ...prev,
                                    [q.id]: { ...prev[q.id], marks: m }
                                  }));
                                }}
                                className="w-14 px-2 py-1 bg-slate-900 border border-slate-700 rounded-lg text-xs font-mono text-center text-teal-300 focus:outline-none focus:ring-1 focus:ring-teal-400"
                              />
                            </div>
                          ) : (
                            <span className="font-mono text-teal-300 font-extrabold text-xs px-2.5 py-1 bg-teal-500/10 border border-teal-500/20 rounded-lg">
                              {q.marks} Marks
                            </span>
                          )}
                        </div>
                      </div>

                      {/* Question Text Display or Edit */}
                      {isEditMode ? (
                        <textarea
                          rows={3}
                          value={editData.text}
                          onChange={(e) => {
                            const val = e.target.value;
                            setEditedQuestions(prev => ({
                              ...prev,
                              [q.id]: { ...prev[q.id], text: val }
                            }));
                          }}
                          className="w-full p-2.5 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white focus:outline-none focus:ring-1 focus:ring-amber-400 leading-relaxed font-sans"
                        />
                      ) : (
                        <div className="pl-8 space-y-2">
                          <p className="text-xs text-slate-200 leading-relaxed font-medium">
                            {q.question_text}
                          </p>
                          {q.diagram_svg && (
                            <div className="mt-2 p-3 bg-white border border-slate-300 rounded-2xl flex flex-col items-center shadow-xs">
                              <div dangerouslySetInnerHTML={{ __html: q.diagram_svg }} className="max-h-56 overflow-auto w-full flex justify-center" />
                              {q.diagram_caption && (
                                <p className="text-[11px] text-slate-600 font-sans italic mt-1.5">{q.diagram_caption}</p>
                              )}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-500">No question sets available for this paper.</p>
          )}
        </div>
      )}

      {/* TAB 2: REVISIONS */}
      {activeTab === 'revisions' && (
        <div className="bg-slate-900/90 border border-slate-800 rounded-3xl p-6 shadow-xl space-y-4">
          <h3 className="text-base font-extrabold text-white">Paper Revision Snapshots</h3>
          <p className="text-xs text-slate-400">
            Audit history of all faculty resubmissions and moderator editorial adjustments.
          </p>

          {!paper.revisions || paper.revisions.length === 0 ? (
            <div className="text-center py-10 text-slate-500">No revisions recorded yet.</div>
          ) : (
            <div className="space-y-3">
              {paper.revisions.map((rev: any) => (
                <div key={rev.id} className="p-4 bg-slate-950/70 border border-slate-800 rounded-2xl flex items-start justify-between text-xs">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="px-2.5 py-0.5 rounded-full font-mono font-bold bg-teal-500/20 text-teal-300 border border-teal-500/30">
                        Version {rev.version_number}
                      </span>
                      <span className="font-bold text-white">{rev.created_by_name || 'Contributor'}</span>
                    </div>
                    <p className="text-slate-300 mt-1.5 leading-relaxed">{rev.change_summary || 'Snapshot revision'}</p>
                  </div>
                  <span className="text-slate-500 font-mono text-[11px] whitespace-nowrap ml-4">
                    {new Date(rev.created_at).toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 3: WORKFLOW HISTORY */}
      {activeTab === 'history' && (
        <div className="bg-slate-900/90 border border-slate-800 rounded-3xl p-6 shadow-xl space-y-4">
          <h3 className="text-base font-extrabold text-white">Approval Workflow Audit Trail</h3>
          <p className="text-xs text-slate-400">
            Timeline of status changes, moderator comments, and lifecycle events.
          </p>

          {!paper.status_history || paper.status_history.length === 0 ? (
            <div className="text-center py-10 text-slate-500">No lifecycle events recorded yet.</div>
          ) : (
            <div className="space-y-3">
              {paper.status_history.map((h: any) => (
                <div key={h.id} className="p-4 bg-slate-950/70 border border-slate-800 rounded-2xl flex items-start justify-between text-xs">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-teal-400">{h.new_status}</span>
                      <span className="text-slate-500 text-[11px]">by</span>
                      <span className="font-semibold text-slate-200">{h.changed_by_name} ({h.changed_by_role})</span>
                    </div>
                    {h.remarks && (
                      <p className="text-slate-400 mt-1 leading-relaxed">{h.remarks}</p>
                    )}
                  </div>
                  <span className="text-slate-500 font-mono text-[11px] whitespace-nowrap ml-4">
                    {new Date(h.changed_at).toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* MODAL: REQUEST CHANGES */}
      {showRequestChangesModal && (
        <div className="fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-orange-500/40 rounded-3xl max-w-lg w-full p-6 shadow-2xl">
            <div className="flex items-center gap-3 text-orange-400 mb-2">
              <AlertTriangle className="w-6 h-6" />
              <h3 className="text-lg font-black text-white">Request Changes from Faculty</h3>
            </div>
            <p className="text-xs text-slate-400 mb-4">
              Enter clear and constructive feedback for the faculty member detailing the required modifications or corrections.
            </p>

            <form onSubmit={handleRequestChanges} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Moderator Review Comments / Specific Corrections Needed
                </label>
                <textarea
                  required
                  rows={4}
                  value={changeComments}
                  onChange={(e) => setChangeComments(e.target.value)}
                  placeholder="e.g. Please modify Question 3 in Set B to better align with Bloom's Analyze level, and verify the internal choice marks balance in Module 2."
                  className="w-full p-3 bg-slate-950 border border-slate-700 rounded-xl text-xs text-white focus:outline-none focus:ring-2 focus:ring-orange-500 leading-relaxed"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowRequestChangesModal(false)}
                  className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-400 hover:text-white bg-slate-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={actionLoading}
                  className="px-5 py-2 rounded-xl text-xs font-extrabold text-white bg-orange-600 hover:bg-orange-500 transition shadow-md shadow-orange-600/30 disabled:opacity-50"
                >
                  {actionLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : 'Dispatch Changes'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: REJECT PAPER */}
      {showRejectModal && (
        <div className="fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-rose-500/40 rounded-3xl max-w-lg w-full p-6 shadow-2xl">
            <div className="flex items-center gap-3 text-rose-400 mb-2">
              <XCircle className="w-6 h-6" />
              <h3 className="text-lg font-black text-white">Reject Question Paper</h3>
            </div>
            <p className="text-xs text-slate-400 mb-4">
              Specify the official justification for declining this question paper submission.
            </p>

            <form onSubmit={handleRejectPaper} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Reason for Rejection
                </label>
                <textarea
                  required
                  rows={4}
                  value={rejectionReason}
                  onChange={(e) => setRejectionReason(e.target.value)}
                  placeholder="e.g. Question paper fails multiple syllabus distribution criteria and does not meet departmental OBE standards."
                  className="w-full p-3 bg-slate-950 border border-slate-700 rounded-xl text-xs text-white focus:outline-none focus:ring-2 focus:ring-rose-500 leading-relaxed"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowRejectModal(false)}
                  className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-400 hover:text-white bg-slate-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={actionLoading}
                  className="px-5 py-2 rounded-xl text-xs font-extrabold text-white bg-rose-600 hover:bg-rose-500 transition shadow-md shadow-rose-600/30 disabled:opacity-50"
                >
                  {actionLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : 'Confirm Rejection'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL: APPROVE WITH MANDATORY OTP */}
      {showApprovalOtpModal && (
        <div className="fixed inset-0 z-50 bg-slate-950/85 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-900 border-2 border-emerald-500/60 rounded-3xl max-w-md w-full p-6 shadow-2xl animate-in fade-in">
            <div className="flex items-center gap-3 text-emerald-400 mb-2">
              <ShieldCheck className="w-7 h-7" />
              <div>
                <h3 className="text-lg font-black text-white">Confirm Paper Approval</h3>
                <p className="text-[11px] text-emerald-400/90 font-bold uppercase tracking-wider">Two-Factor OTP Security Check</p>
              </div>
            </div>

            <p className="text-xs text-slate-300 mb-4 leading-relaxed">
              To officially sign off on this question paper, enter the 6-digit verification code dispatched to your moderator email address:
            </p>

            <div className="p-3 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-300 flex items-center gap-2.5 mb-4">
              <Mail className="w-4 h-4 text-emerald-400 shrink-0" />
              <div>
                <span className="text-[11px] text-slate-400">Dispatched To:</span>
                <p className="font-mono text-emerald-300 font-bold">{maskedEmail}</p>
              </div>
            </div>

            <form onSubmit={handleVerifyApprovalOtp} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5 text-center">
                  Enter 6-Digit Approval Code
                </label>
                <div className="relative">
                  <KeyRound className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <input
                    type="text"
                    required
                    maxLength={6}
                    autoFocus
                    value={approvalOtp}
                    onChange={(e) => setApprovalOtp(e.target.value.replace(/\D/g, ''))}
                    placeholder="••••••"
                    className="w-full pl-10 pr-4 py-2.5 bg-slate-950 border border-slate-700 rounded-xl text-lg font-mono tracking-widest text-center text-emerald-300 focus:outline-none focus:ring-2 focus:ring-emerald-400"
                  />
                </div>
              </div>

              <div className="flex gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowApprovalOtpModal(false)}
                  className="w-1/3 py-2 px-3 rounded-xl text-xs font-semibold text-slate-400 hover:text-white bg-slate-800"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={actionLoading || approvalOtp.length < 6}
                  className="w-2/3 py-2 px-4 rounded-xl text-xs font-black text-slate-950 bg-emerald-400 hover:bg-emerald-300 shadow-md shadow-emerald-400/25 transition disabled:opacity-50 flex items-center justify-center gap-1.5"
                >
                  {actionLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <><Check className="w-4 h-4" /> Authorize & Approve Paper</>}
                </button>
              </div>

              <div className="text-center pt-1">
                <button
                  type="button"
                  onClick={handleInitiateApproval}
                  disabled={actionLoading || otpCooldown > 0}
                  className="text-xs text-teal-400 hover:text-teal-300 hover:underline disabled:text-slate-600 disabled:no-underline"
                >
                  {otpCooldown > 0 ? `Resend code in ${otpCooldown}s` : "Didn't receive code? Resend Email OTP"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
