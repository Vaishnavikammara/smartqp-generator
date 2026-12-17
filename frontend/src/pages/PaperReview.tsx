import React, { useState, useEffect, useRef } from 'react';
import { useParams, Link } from 'react-router-dom';
import { apiClient } from '../api/client';
import { QuestionPaper, PaperSet, Question, ValidationReport } from '../types';
import { ValidationBadge } from '../components/ValidationBadge';
import { Modal } from '../components/Modal';
import { DiagramViewer } from '../components/DiagramViewer';
import { DiagramEditorModal } from '../components/DiagramEditorModal';
import { ModeratorCorrections } from '../components/ModeratorCorrections';
import {
  Download,
  CheckCircle,
  FileText,
  Clock,
  Sparkles,
  RefreshCw,
  Edit2,
  Trash2,
  AlertTriangle,
  Eye,
  Layers,
  CheckCircle2,
  Printer,
  ChevronDown,
  Loader2,
  Upload,
  Sliders,
  Plus,
  Copy,
  Check,
  Filter,
  ListOrdered,
  BookOpen,
  GraduationCap,
  Send,
  ClipboardCheck,
  ShieldAlert,
  ShieldCheck as ShieldCheckIcon
} from 'lucide-react';
import { BLOOM_LEVELS, bloomLabel, bloomCode } from '../utils/bloom';

/** Figure (drawn from editable data or a saved SVG), answer keywords, and an add/edit-figure button for a question card. */
const QuestionFigure: React.FC<{ q: Question; onEdit: () => void }> = ({ q, onEdit }) => {
  let kws: string[] = [];
  try { kws = JSON.parse((q as any).keywords || '[]'); } catch { kws = []; }
  return (
    <div className="space-y-2">
      {q.diagram_svg && (
        <figure className="p-2 bg-white border border-slate-200 rounded-xl max-w-xl">
          <div className="w-full [&_svg]:w-full [&_svg]:h-auto" dangerouslySetInnerHTML={{ __html: q.diagram_svg }} />
          {q.diagram_caption && <figcaption className="text-[11px] text-slate-500 italic text-center mt-1">{q.diagram_caption}</figcaption>}
        </figure>
      )}
      <div className="flex flex-wrap items-center gap-1.5">
        <button type="button" onClick={onEdit}
                className="px-2 py-0.5 rounded-lg text-[11px] font-semibold border border-indigo-200 text-indigo-700 bg-indigo-50 hover:bg-indigo-100">
          {q.diagram_svg ? ((q as any).figure_json ? 'Edit figure data' : 'Edit diagram') : '+ Add figure / diagram'}
        </button>
        {kws.length > 0 && (
          <span className="flex flex-wrap items-center gap-1 text-[10px]" title="Technical keywords a correct answer should contain">
            <span className="text-slate-400 font-semibold">Keywords:</span>
            {kws.map((k) => <span key={k} className="px-1.5 py-0.5 rounded bg-teal-50 text-teal-800 border border-teal-100">{k}</span>)}
          </span>
        )}
      </div>
    </div>
  );
};

export const PaperReview: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const [paper, setPaper] = useState<QuestionPaper | null>(null);
  const [activeSetIdx, setActiveSetIdx] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [includeTagsExport, setIncludeTagsExport] = useState(false);

  // Marks Filtering & Question Bank State
  const [selectedMarksFilter, setSelectedMarksFilter] = useState<number | 'all'>('all');
  const [showMarksModal, setShowMarksModal] = useState(false);
  const [marksModalTab, setMarksModalTab] = useState<number | 'all'>('all');
  const [marksModalScope, setMarksModalScope] = useState<'active_set' | 'all_sets'>('active_set');
  const [copiedMarksToast, setCopiedMarksToast] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<'interactive' | 'template'>('interactive');

  // Institute Templates State
  const [templates, setTemplates] = useState<any[]>([]);
  const [selectedTemplateId, setSelectedTemplateId] = useState<string>('presidency_univ');
  const [isUploadingTemplate, setIsUploadingTemplate] = useState(false);
  const [showTemplateModal, setShowTemplateModal] = useState(false);
  const [templateForm, setTemplateForm] = useState({
    name: 'Custom Institute Template',
    header_title: '',
    header_subtitle: 'AUTONOMOUS SEMESTER END EXAMINATIONS',
    show_usn_box: true,
    show_obe_columns: true,
    instructions: '1. Answer all questions.\n2. Figures to the right indicate full marks.\n3. Assume suitable data if necessary.',
    sign_off_blocks: 'Course Coordinator, Module Lead, Head of Department (HOD)',
  });

  const fileInputRef = useRef<HTMLInputElement>(null);

  // Edit question modal state
  const [editingQuestion, setEditingQuestion] = useState<Question | null>(null);
  const [editForm, setEditForm] = useState({
    question_text: '',
    marks: 5,
    module_name: '',
    co_level: '',
    bloom_level: '',
    difficulty: 'Medium',
  });
  const [isSavingEdit, setIsSavingEdit] = useState(false);
  const [isRegeneratingId, setIsRegeneratingId] = useState<number | null>(null);
  const [isValidating, setIsValidating] = useState(false);
  const [showValidationReportModal, setShowValidationReportModal] = useState(false);

  // Diagram Editor & Generator State
  const [diagramEditingQuestion, setDiagramEditingQuestion] = useState<Question | null>(null);
  const [isDiagramModalOpen, setIsDiagramModalOpen] = useState(false);

  const handleDiagramUpdated = (updatedQ: Question) => {
    if (!paper) return;
    const updatedSets = paper.sets.map((s, idx) => {
      if (idx !== activeSetIdx) return s;
      return {
        ...s,
        questions: s.questions.map((q) => (q.id === updatedQ.id ? updatedQ : q)),
      };
    });
    setPaper({ ...paper, sets: updatedSets });
    setDiagramEditingQuestion(updatedQ);
  };

  // Workflow & Submission to Moderator State
  const [showSubmitModal, setShowSubmitModal] = useState(false);
  const [submitNotes, setSubmitNotes] = useState('');
  const [isSubmittingWorkflow, setIsSubmittingWorkflow] = useState(false);
  const [workflowSuccessMsg, setWorkflowSuccessMsg] = useState('');
  const [workflowErrorMsg, setWorkflowErrorMsg] = useState('');

  const fetchPaper = async () => {
    if (!id) return;
    setIsLoading(true);
    try {
      const res = await apiClient.getPaper(parseInt(id));
      setPaper(res.data);
      if (res.data.subject?.institute_name) {
        setTemplateForm((prev) => ({
          ...prev,
          header_title: res.data.subject?.institute_name || '',
        }));
      }
    } catch (err) {
      console.error('Failed to load paper', err);
    } finally {
      setIsLoading(false);
    }
  };

  const fetchTemplates = async () => {
    try {
      const res = await apiClient.listTemplates();
      setTemplates(res.data);
    } catch (err) {
      console.error('Failed to fetch templates', err);
    }
  };

  useEffect(() => {
    fetchPaper();
    fetchTemplates();
  }, [id]);

  const activeTemplate = templates.find((t) => t.id === selectedTemplateId) || templates[0] || {
    id: 'presidency_univ',
    name: 'Presidency University (Bengaluru) – Official Examination Format',
    header_title: 'PRESIDENCY UNIVERSITY',
    header_subtitle: 'Bengaluru',
    show_usn_box: true,
    show_obe_columns: true,
    instructions: 'Read all questions carefully and answer accordingly.\nDo not write anything on the question paper other than roll number.',
    sign_off_blocks: []
  };

  const handleSubmitForReview = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!paper) return;
    setIsSubmittingWorkflow(true);
    setWorkflowErrorMsg('');
    try {
      const isResubmit = paper.current_status === 'CHANGES_REQUESTED';
      if (isResubmit) {
        await apiClient.resubmitPaper(paper.id, { notes: submitNotes });
        setWorkflowSuccessMsg('Revised question paper successfully resubmitted to Moderator for review.');
      } else {
        await apiClient.submitPaperForReview(paper.id, { notes: submitNotes });
        setWorkflowSuccessMsg('Question paper successfully submitted for Moderator review.');
      }
      setShowSubmitModal(false);
      setSubmitNotes('');
      fetchPaper();
    } catch (err: any) {
      setWorkflowErrorMsg(err.response?.data?.detail || 'Failed to submit paper for review.');
    } finally {
      setIsSubmittingWorkflow(false);
    }
  };

  const handleUpdateStatus = async (status: 'draft' | 'approved') => {
    if (!paper) return;
    try {
      await apiClient.updatePaperStatus(paper.id, status);
      setPaper({ ...paper, status });
    } catch (err) {
      alert('Failed to update status');
    }
  };

  const handleStartEdit = (q: Question) => {
    setEditingQuestion(q);
    setEditForm({
      question_text: q.question_text,
      marks: q.marks,
      module_name: q.module_name,
      co_level: q.co_level || '',
      bloom_level: q.bloom_level || '',
      difficulty: q.difficulty || 'Medium',
    });
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingQuestion) return;

    setIsSavingEdit(true);
    try {
      const res = await apiClient.editQuestion(editingQuestion.id, editForm);
      setPaper((prev) => {
        if (!prev) return prev;
        const copy = { ...prev };
        copy.sets = copy.sets.map((s) => ({
          ...s,
          questions: s.questions.map((q) => (q.id === editingQuestion.id ? res.data : q)),
        }));
        return copy;
      });
      setEditingQuestion(null);
    } catch (err) {
      alert('Failed to update question');
    } finally {
      setIsSavingEdit(false);
    }
  };

  const handleDeleteQuestion = async (qId: number) => {
    if (!window.confirm('Are you sure you want to delete this question?')) return;
    try {
      await apiClient.deleteQuestion(qId);
      fetchPaper();
    } catch (err) {
      alert('Failed to delete question');
    }
  };

  const handleMoveQuestion = async (qId: number, direction: 'up' | 'down') => {
    try {
      await apiClient.moveQuestion(qId, direction);
      fetchPaper();
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Could not move the question.');
    }
  };

  const handleRegenerateQuestion = async (qId: number) => {
    setIsRegeneratingId(qId);
    try {
      const res = await apiClient.regenerateQuestion(qId);
      setPaper((prev) => {
        if (!prev) return prev;
        const copy = { ...prev };
        copy.sets = copy.sets.map((s) => ({
          ...s,
          questions: s.questions.map((q) => (q.id === qId ? res.data : q)),
        }));
        return copy;
      });
    } catch (err) {
      alert('Failed to regenerate question. Please try again.');
    } finally {
      setIsRegeneratingId(null);
    }
  };

  const handleRevalidate = async () => {
    if (!paper) return;
    setIsValidating(true);
    try {
      await apiClient.revalidatePaper(paper.id);
      fetchPaper();
      setShowValidationReportModal(true);
    } catch (err) {
      alert('Failed to revalidate paper');
    } finally {
      setIsValidating(false);
    }
  };

  const handleTemplateFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setIsUploadingTemplate(true);
    const formData = new FormData();
    formData.append('file', file);

    try {
      const res = await apiClient.uploadTemplate(formData);
      const newTpl = res.data.template;
      setTemplates((prev) => [newTpl, ...prev.filter((t) => t.id !== newTpl.id)]);
      setSelectedTemplateId(newTpl.id);
      alert(`Institute template '${newTpl.name}' uploaded and applied successfully!`);
    } catch (err) {
      alert('Failed to upload template. Please ensure it is a valid .docx Word or .txt file.');
    } finally {
      setIsUploadingTemplate(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleSaveCustomTemplate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const signBlocks = templateForm.sign_off_blocks
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);

      const res = await apiClient.createCustomTemplate({
        name: templateForm.name,
        header_title: templateForm.header_title,
        header_subtitle: templateForm.header_subtitle,
        show_usn_box: templateForm.show_usn_box,
        show_obe_columns: templateForm.show_obe_columns,
        instructions: templateForm.instructions,
        sign_off_blocks: signBlocks,
      });

      const newTpl = res.data.template;
      setTemplates((prev) => [newTpl, ...prev.filter((t) => t.id !== newTpl.id)]);
      setSelectedTemplateId(newTpl.id);
      setShowTemplateModal(false);
      alert('Custom institute template saved and applied!');
    } catch (err) {
      alert('Failed to save custom template');
    }
  };

  if (isLoading) {
    return (
      <div className="py-24 text-center">
        <Loader2 className="w-10 h-10 animate-spin mx-auto text-indigo-600 mb-3" />
        <p className="text-xs font-bold text-slate-600">Loading Question Paper...</p>
      </div>
    );
  }

  if (!paper) {
    return (
      <div className="py-16 text-center">
        <p className="text-sm font-bold text-slate-700">Question Paper Not Found</p>
        <Link to="/papers" className="mt-3 inline-block text-xs font-bold text-indigo-600 hover:underline">
          ← Back to Papers
        </Link>
      </div>
    );
  }

  if (!paper.sets || paper.sets.length === 0) {
    return (
      <div className="py-16 text-center">
        <p className="text-sm font-bold text-slate-700">No question paper sets found for this paper.</p>
        <Link to="/papers" className="mt-3 inline-block text-xs font-bold text-indigo-600 hover:underline">
          ← Back to Papers
        </Link>
      </div>
    );
  }

  const activeSet = paper.sets[activeSetIdx] || paper.sets[0];
  const passedLogs = (paper.validation_logs || []).filter((l) => l.status === 'passed');
  const warningLogs = (paper.validation_logs || []).filter((l) => l.status === 'warning');
  const failedLogs = (paper.validation_logs || []).filter((l) => l.status === 'failed');

  // Collect distinct marks values across all sets
  const allPaperQuestions = (paper.sets || []).flatMap((s) => (s.questions || []).map((q) => ({ ...q, set_label: s.set_label })));
  const distinctMarks: number[] = Array.from(
    new Set(allPaperQuestions.map((q) => q.marks))
  ).sort((a, b) => a - b);

  // Filter questions for the main exam view
  const displayedQuestions = (activeSet?.questions || []).filter((q) => {
    if (selectedMarksFilter === 'all') return true;
    return q.marks === selectedMarksFilter;
  });

  // Dynamic CO distribution for Presidency University Template (Plain object calculation, no conditional hooks)
  const coDistribution: Record<string, number> = { CO1: 0, CO2: 0, CO3: 0, CO4: 0, CO5: 0 };
  if (activeSet?.questions) {
    activeSet.questions.forEach((q) => {
      const coTag = (q.co_level || '').toUpperCase().replace(/\s+/g, '');
      let matched = false;
      for (const key of ['CO1', 'CO2', 'CO3', 'CO4', 'CO5']) {
        if (coTag.includes(key)) {
          coDistribution[key] += q.marks;
          matched = true;
          break;
        }
      }
      if (!matched) {
        coDistribution['CO1'] += q.marks;
      }
    });
  }

  const sortedQuestions = [...displayedQuestions].sort((a, b) => {
    if (a.question_number !== b.question_number) return a.question_number - b.question_number;
    return (a.sub_question_label || '').localeCompare(b.sub_question_label || '') || a.id - b.id;
  });
  const getQuestionSection = (q: Question): string => {
    if (q.section_name) {
      const s = q.section_name.trim();
      if (/part\s*a/i.test(s) || /section\s*a/i.test(s)) return 'Part A';
      if (/part\s*b/i.test(s) || /section\s*b/i.test(s)) return 'Part B';
      if (/part\s*c/i.test(s) || /section\s*c/i.test(s)) return 'Part C';
      if (/part\s*d/i.test(s) || /section\s*d/i.test(s)) return 'Part D';
      return s;
    }
    if (q.marks <= 2) return 'Part A';
    if (q.marks <= 5) return 'Part B';
    return 'Part C';
  };

  const partAQuestions = sortedQuestions.filter((q) => getQuestionSection(q) === 'Part A');
  const partBQuestions = sortedQuestions.filter((q) => getQuestionSection(q) === 'Part B');
  const partCQuestions = sortedQuestions.filter((q) => getQuestionSection(q) === 'Part C');

  // Answerable marks for both internal-choice formats: EITHER Q(n) (a)+(b) OR Q(n+1) (a)+(b) counts every part of
  // Q(n); the older "Q(n) (a) OR (b)" format counts one alternative.
  const calcAnswerable = (qs: Question[]) => {
    let total = 0;
    const groups = new Map<number, Question[]>();
    for (const q of qs) {
      if (q.is_internal_choice && q.choice_group != null) {
        groups.set(q.choice_group, [...(groups.get(q.choice_group) || []), q]);
      } else {
        total += q.marks;
      }
    }
    groups.forEach((rows) => {
      const nums = Array.from(new Set(rows.map((r) => r.question_number))).sort((a, b) => a - b);
      total += nums.length <= 1 ? rows[0].marks : rows.filter((r) => r.question_number === nums[0]).reduce((a, r) => a + r.marks, 0);
    });
    return total;
  };
  // "Or" goes between the two questions of a group (or between the alternatives of the older format)
  const orAfter = (list: Question[], idx: number) => {
    const q = list[idx];
    const nx = list[idx + 1];
    if (!q.is_internal_choice || !nx || nx.choice_group !== q.choice_group) return false;
    const twoNumbers = list.some((r) => r.choice_group === q.choice_group && r.question_number !== q.question_number);
    return twoNumbers ? nx.question_number !== q.question_number : true;
  };
  const showNumber = (list: Question[], idx: number) =>
    idx === 0 || list[idx - 1].choice_group !== list[idx].choice_group || list[idx - 1].question_number !== list[idx].question_number;

  const hasSubparts = partBQuestions.some((q) => q.is_internal_choice || (q.question_text || '').toLowerCase().includes('b.') || (q.question_text || '').includes('\nb.')) || partBQuestions.length >= 16;
  const hasSubpartsC = partCQuestions.some((q) => q.is_internal_choice || (q.question_text || '').toLowerCase().includes('b.') || (q.question_text || '').includes('\nb.')) || partCQuestions.length >= 16;

  // Maximum Answerable Marks calculation for Part B and Part C
  const partBAnswerableMarks = calcAnswerable(partBQuestions);
  const partCAnswerableMarks = calcAnswerable(partCQuestions);

  interface QuestionItemOrPair {
    isChoice: boolean;
    questionNumber: number;
    choiceGroup?: number | null;
    items: Question[];
  }

  const groupQuestionsForReview = (qs: Question[]): QuestionItemOrPair[] => {
    const groups: QuestionItemOrPair[] = [];
    let currentPair: QuestionItemOrPair | null = null;

    for (const q of qs) {
      if (q.is_internal_choice && q.choice_group != null) {
        if (currentPair && currentPair.choiceGroup === q.choice_group) {
          currentPair.items.push(q);
        } else {
          if (currentPair) groups.push(currentPair);
          currentPair = {
            isChoice: true,
            questionNumber: q.question_number,
            choiceGroup: q.choice_group,
            items: [q],
          };
        }
      } else {
        if (currentPair) {
          groups.push(currentPair);
          currentPair = null;
        }
        groups.push({
          isChoice: false,
          questionNumber: q.question_number,
          items: [q],
        });
      }
    }
    if (currentPair) groups.push(currentPair);
    return groups;
  };

  // EITHER Q(n) (a)+(b) OR Q(n+1) (a)+(b): a group holding two question numbers. Parts of one question are
  // answered together (no OR between them); OR goes only between Q(n) and Q(n+1). A group with a single number is
  // the older "Q(n) (a) OR (b)" format.
  const groupNumbers = (items: Question[]) => Array.from(new Set(items.map((r) => r.question_number))).sort((a, b) => a - b);
  const groupTitle = (items: Question[]) => {
    const nums = groupNumbers(items);
    return nums.length > 1 ? `Question ${nums[0]} OR Question ${nums[1]}` : `Question ${nums[0]}`;
  };
  const groupSubtitle = (items: Question[]) =>
    groupNumbers(items).length > 1
      ? 'Either / Or: students answer all parts of one question'
      : `Either / Or (Students Answer 1 of ${items.length})`;
  const groupMarks = (items: Question[]) => {
    const nums = groupNumbers(items);
    return nums.length > 1
      ? items.filter((r) => r.question_number === nums[0]).reduce((a, r) => a + (r.marks || 0), 0)
      : items[0]?.marks || 10;
  };
  const orBefore = (items: Question[], idx: number) =>
    idx > 0 && (groupNumbers(items).length > 1 ? items[idx - 1].question_number !== items[idx].question_number : true);
  const startsQuestion = (items: Question[], idx: number) =>
    groupNumbers(items).length > 1 && (idx === 0 || items[idx - 1].question_number !== items[idx].question_number);

  // Filter questions for the Marks-wise Question Bank Modal
  const modalQuestions = (marksModalScope === 'active_set' ? activeSet.questions : allPaperQuestions).filter((q) => {
    if (marksModalTab === 'all') return true;
    return q.marks === marksModalTab;
  });

  const handleCopyMarksQuestions = (marksValue: number | 'all') => {
    const listToCopy = modalQuestions.filter((q) => (marksValue === 'all' ? true : q.marks === marksValue));
    const title = marksValue === 'all' ? 'All Questions' : `All ${marksValue}-Mark Questions`;
    const header = `=== ${paper.subject?.subject_name || 'SmartQP'} - ${title} (${marksModalScope === 'active_set' ? activeSet.set_label : 'All Sets'}) ===\n\n`;
    
    const formattedText = header + listToCopy
      .map((q, idx) => {
        const setInfo = marksModalScope === 'all_sets' && (q as any).set_label ? `[${(q as any).set_label}] ` : '';
        return `${idx + 1}. ${setInfo}${q.question_text} [${q.marks} Marks | CO: ${q.co_level || 'CO1'} | BL: ${bloomLabel(q, 'L2')} | Module: ${q.module_name}]`;
      })
      .join('\n\n');

    navigator.clipboard.writeText(formattedText);
    setCopiedMarksToast(`Copied ${listToCopy.length} questions to clipboard!`);
    setTimeout(() => setCopiedMarksToast(null), 3000);
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-16 animate-fade-in">
      {/* Hidden File Input for Institute Template Upload */}
      <input
        type="file"
        ref={fileInputRef}
        onChange={handleTemplateFileUpload}
        accept=".docx,.doc,.pdf,.txt"
        className="hidden"
      />

      {/* Top Banner & Control Bar */}
      <div className="bg-white rounded-3xl border border-slate-200/80 p-6 shadow-xs flex flex-col lg:flex-row lg:items-center justify-between gap-6">
        <div>
          <div className="flex items-center gap-2.5 mb-1.5">
            <ValidationBadge status={paper.status} size="md" />
            <span className="text-xs font-semibold text-slate-500">•</span>
            <span className="text-xs font-bold text-indigo-700">
              {paper.num_sets} {paper.num_sets === 1 ? 'Set' : 'Sets'}
            </span>
            <span className="text-xs font-semibold text-slate-500">•</span>
            <span className="text-xs font-bold text-slate-700">{paper.total_marks} Marks</span>
          </div>
          <h1 className="text-2xl font-black text-slate-900 tracking-tight">{paper.title}</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            {paper.subject?.institute_name} • {paper.subject?.department_name} • {paper.subject?.course_name}
          </p>
        </div>

        {/* Action Buttons */}
        <div className="flex flex-wrap items-center gap-2.5">
          {/* Marks-wise Question Bank Button */}
          <button
            onClick={() => setShowMarksModal(true)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-amber-50 hover:bg-amber-100 text-amber-900 border border-amber-200 shadow-xs transition"
          >
            <ListOrdered className="w-4 h-4 text-amber-600" />
            <span>Questions by Marks</span>
          </button>

          <button
            onClick={() => setShowValidationReportModal(true)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-slate-100 hover:bg-slate-200 text-slate-700 transition"
          >
            <CheckCircle2 className="w-3.5 h-3.5 text-indigo-600" />
            <span>Validation ({passedLogs.length} Passed)</span>
          </button>

          {paper.num_sets > 1 && (
            <Link
              to={`/papers/${paper.id}/compare`}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-slate-100 hover:bg-slate-200 text-slate-700 transition"
            >
              <Layers className="w-3.5 h-3.5 text-indigo-600" /> Compare Sets
            </Link>
          )}

          <button
            onClick={handleRevalidate}
            disabled={isValidating}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-slate-100 hover:bg-slate-200 text-slate-700 transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isValidating ? 'animate-spin' : ''}`} />
            <span>Re-validate</span>
          </button>

          {paper.status !== 'approved' ? (
            <button
              onClick={() => handleUpdateStatus('approved')}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold text-white bg-emerald-600 hover:bg-emerald-700 shadow-xs transition"
            >
              <CheckCircle className="w-3.5 h-3.5" /> Approve Paper
            </button>
          ) : (
            <button
              onClick={() => handleUpdateStatus('draft')}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold text-slate-600 bg-slate-100 hover:bg-slate-200 transition"
            >
              Revert to Draft
            </button>
          )}

          {/* Submit to Moderator Action */}
          {(!paper.current_status || paper.current_status === 'DRAFT' || paper.current_status === 'REJECTED') && (
            <button
              onClick={() => { setSubmitNotes(''); setShowSubmitModal(true); }}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold text-white bg-teal-600 hover:bg-teal-700 shadow-xs transition"
              title="Submit this question paper to the Moderator Portal for review"
            >
              <Send className="w-3.5 h-3.5" />
              <span>Submit to Moderator</span>
            </button>
          )}

          {paper.current_status === 'CHANGES_REQUESTED' && (
            <button
              onClick={() => { setSubmitNotes(''); setShowSubmitModal(true); }}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold text-white bg-orange-600 hover:bg-orange-700 shadow-xs transition animate-pulse"
              title="Resubmit revised question paper after addressing moderator comments"
            >
              <Send className="w-3.5 h-3.5" />
              <span>Resubmit to Moderator</span>
            </button>
          )}

          {/* Export Dropdown Trigger / Group */}
          <div className="relative inline-flex items-center gap-1.5">
            <a
              href={apiClient.getExportUrl(paper.id, activeSet.id, 'pdf', includeTagsExport, selectedTemplateId)}
              download
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-700 shadow-xs transition cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" /> Export PDF
            </a>
            <a
              href={apiClient.getExportUrl(paper.id, activeSet.id, 'docx', includeTagsExport, selectedTemplateId)}
              download
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-bold text-indigo-700 bg-indigo-50 hover:bg-indigo-100 border border-indigo-200 transition cursor-pointer"
              title="Download editable Word document in chosen template format"
            >
              DOCX
            </a>
            {paper.num_sets > 1 && (
              <a
                href={apiClient.getBundleUrl(paper.id, 'pdf', includeTagsExport, selectedTemplateId)}
                download
                className="inline-flex items-center gap-1 px-3 py-2 rounded-xl text-xs font-bold text-slate-700 bg-slate-100 hover:bg-slate-200 border border-slate-200 transition cursor-pointer"
                title="Download All Sets in a ZIP bundle"
              >
                All Sets (ZIP)
              </a>
            )}
          </div>
        </div>
      </div>

      {/* Workflow Feedback Messages */}
      {workflowErrorMsg && (
        <div className="p-4 bg-rose-50 border border-rose-300 rounded-2xl text-xs font-semibold text-rose-800 flex items-center justify-between">
          <span>{workflowErrorMsg}</span>
          <button onClick={() => setWorkflowErrorMsg('')} className="text-rose-500 hover:text-rose-700 font-bold ml-2">✕</button>
        </div>
      )}
      {workflowSuccessMsg && (
        <div className="p-4 bg-emerald-50 border border-emerald-300 rounded-2xl text-xs font-semibold text-emerald-800 flex items-center justify-between">
          <span>{workflowSuccessMsg}</span>
          <button onClick={() => setWorkflowSuccessMsg('')} className="text-emerald-500 hover:text-emerald-700 font-bold ml-2">✕</button>
        </div>
      )}

      {/* Prominent Workflow Status Banner */}
      {paper.current_status === 'CHANGES_REQUESTED' && (
        <div className="bg-orange-50 border-2 border-orange-400 p-5 rounded-2xl flex flex-col sm:flex-row sm:items-center justify-between gap-4 text-xs shadow-xs animate-in fade-in">
          <div className="flex items-start gap-3">
            <AlertTriangle className="w-6 h-6 text-orange-600 shrink-0 mt-0.5" />
            <div>
              <p className="font-extrabold text-orange-950 text-sm">Action Required: Moderator Requested Changes</p>
              <p className="text-orange-900 mt-1 leading-relaxed font-medium bg-orange-100/70 p-3 rounded-xl border border-orange-200">
                "{paper.moderator_comments || 'Please revise the questions according to departmental assessment criteria.'}"
              </p>
            </div>
          </div>
          <button
            onClick={() => { setSubmitNotes(''); setShowSubmitModal(true); }}
            className="px-4 py-2 bg-orange-600 hover:bg-orange-700 text-white font-extrabold rounded-xl shadow-xs transition flex items-center gap-1.5 self-start sm:self-auto shrink-0"
          >
            <Send className="w-3.5 h-3.5" />
            <span>Resubmit Revised Paper</span>
          </button>
        </div>
      )}

      {/* The moderator's correction comments: apply them (SmartQP changes the questions) or mark done, then resubmit */}
      <ModeratorCorrections
        paperId={paper.id}
        editable={paper.current_status === 'CHANGES_REQUESTED'}
        onChanged={fetchPaper}
        onResubmit={() => { setSubmitNotes('All moderator comments addressed.'); setShowSubmitModal(true); }}
      />

      {(paper.current_status === 'SUBMITTED' || paper.current_status === 'RESUBMITTED' || paper.current_status === 'UNDER_REVIEW') && (
        <div className="bg-blue-50 border border-blue-200 p-4 rounded-2xl flex items-center justify-between gap-3 text-xs shadow-xs">
          <div className="flex items-center gap-3 text-blue-900 font-medium">
            <Clock className="w-5 h-5 text-blue-600 shrink-0" />
            <div>
              <span className="font-extrabold text-blue-950">
                {paper.current_status === 'UNDER_REVIEW'
                  ? 'Paper Under Active Moderator Review'
                  : 'Submitted to Moderator Queue'}
              </span>
              <p className="text-blue-700 text-[11px] mt-0.5">
                This question paper has been forwarded to the Moderator Portal. You will be notified if changes are requested or when approval is granted.
              </p>
            </div>
          </div>
          <span className="px-3 py-1 rounded-full text-[11px] font-bold bg-blue-100 text-blue-800 border border-blue-300 shrink-0">
            {paper.current_status === 'UNDER_REVIEW' ? 'Under Review' : 'Queued (Level 2)'}
          </span>
        </div>
      )}

      {paper.current_status === 'APPROVED' && (
        <div className="bg-emerald-50 border-2 border-emerald-300 p-4 rounded-2xl flex items-center justify-between gap-3 text-xs shadow-xs">
          <div className="flex items-center gap-3 text-emerald-950 font-medium">
            <ShieldCheckIcon className="w-6 h-6 text-emerald-600 shrink-0" />
            <div>
              <span className="font-extrabold text-emerald-900 text-sm">Officially Approved by Examination Moderator</span>
              <p className="text-emerald-700 text-[11px] mt-0.5">
                Two-factor OTP verified and signed off by <span className="font-bold">{paper.approved_by_name || 'Moderator'}</span> on{' '}
                {paper.approved_at ? new Date(paper.approved_at).toLocaleDateString() : 'recent review'}.
              </p>
            </div>
          </div>
          <span className="px-3 py-1 rounded-full text-[11px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-300 shrink-0">
            OTP Verified & Locked
          </span>
        </div>
      )}

      {paper.current_status === 'REJECTED' && (
        <div className="bg-rose-50 border-2 border-rose-300 p-4 rounded-2xl flex items-start gap-3 text-xs shadow-xs">
          <ShieldAlert className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
          <div>
            <span className="font-extrabold text-rose-950 text-sm">Question Paper Rejected by Moderator</span>
            <p className="text-rose-800 mt-1 leading-relaxed bg-rose-100/70 p-2.5 rounded-xl border border-rose-200">
              Reason: {paper.rejection_reason || 'Paper did not meet academic quality criteria.'}
            </p>
          </div>
        </div>
      )}

      {/* Institute Template Customization Bar */}
      <div className="bg-gradient-to-r from-indigo-50/70 via-white to-slate-50 p-4 rounded-2xl border border-indigo-100 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-indigo-600 text-white flex items-center justify-center shrink-0 shadow-sm">
            <GraduationCap className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-bold text-indigo-950 uppercase tracking-wider">Institute Template:</span>
              <span className="text-xs font-semibold px-2 py-0.5 rounded-md bg-indigo-100/70 text-indigo-800">
                {activeTemplate?.name?.split('–')[0]?.trim() || activeTemplate?.name}
              </span>
            </div>
            <p className="text-[11px] text-slate-500 mt-0.5">
              The exam layout, USN box, OBE columns, and instructions reflect this institutional template.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Template Selector Dropdown: Only shown after templates are uploaded */}
          {templates.length > 0 ? (
            <div className="flex items-center gap-1.5">
              <span className="text-[11px] font-bold text-slate-500 uppercase">Uploaded Template:</span>
              <select
                value={selectedTemplateId}
                onChange={(e) => setSelectedTemplateId(e.target.value)}
                className="text-xs font-bold px-3 py-2 rounded-xl border-2 border-indigo-300 bg-white text-indigo-900 focus:outline-none focus:ring-2 focus:ring-indigo-500"
              >
                {templates.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
            </div>
          ) : (
            <span className="text-xs text-slate-500 font-medium">No custom template uploaded yet.</span>
          )}

          {/* Upload Institute Template Button */}
          <button
            type="button"
            disabled={isUploadingTemplate}
            onClick={() => fileInputRef.current?.click()}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold transition shadow-xs ${
              templates.length === 0
                ? 'bg-indigo-600 text-white hover:bg-indigo-700'
                : 'text-indigo-700 bg-white border border-indigo-200 hover:bg-indigo-50'
            }`}
            title="Upload your institute's question paper template (.docx / .doc / .pdf / .txt)"
          >
            {isUploadingTemplate ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Upload className="w-3.5 h-3.5" />}
            <span>{templates.length === 0 ? 'Upload Institute Template' : '+ Upload Another Template'}</span>
          </button>

          {/* Customize / Edit Template Details Button */}
          <button
            type="button"
            onClick={() => setShowTemplateModal(true)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold text-slate-700 bg-white border border-slate-300 hover:bg-slate-50 transition"
            title="Edit template headers, USN, OBE columns, and sign-off blocks"
          >
            <Sliders className="w-3.5 h-3.5" />
            <span>Customize</span>
          </button>
        </div>
      </div>

      {/* Set Switcher Tabs & Quick Marks Filter Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-white p-3.5 rounded-2xl border border-slate-200/80 shadow-xs">
        {/* Set selector tabs */}
        <div className="flex items-center gap-2 overflow-x-auto">
          {paper.sets.map((s, idx) => (
            <button
              key={s.id}
              onClick={() => setActiveSetIdx(idx)}
              className={`px-4 py-2 rounded-xl text-xs font-bold transition whitespace-nowrap ${
                activeSetIdx === idx
                  ? 'bg-indigo-600 text-white shadow-xs'
                  : 'bg-slate-50 hover:bg-slate-100 text-slate-700'
              }`}
            >
              {s.set_label} ({s.questions.length} Qs • {s.total_marks}M)
            </button>
          ))}
        </div>

        {/* Marks Filter Buttons & Tag Export Toggle */}
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-1 bg-slate-50 p-1 rounded-xl border border-slate-200">
            <span className="text-[11px] font-bold text-slate-500 px-2 flex items-center gap-1">
              <Filter className="w-3 h-3" /> Marks:
            </span>
            <button
              onClick={() => setSelectedMarksFilter('all')}
              className={`px-2.5 py-1 rounded-lg text-xs font-bold transition ${
                selectedMarksFilter === 'all'
                  ? 'bg-white text-indigo-700 shadow-xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              All
            </button>
            {distinctMarks.map((m) => {
              const countInSet = activeSet.questions.filter((q) => q.marks === m).length;
              return (
                <button
                  key={m}
                  onClick={() => setSelectedMarksFilter(m)}
                  className={`px-2.5 py-1 rounded-lg text-xs font-bold transition flex items-center gap-1 ${
                    selectedMarksFilter === m
                      ? 'bg-indigo-600 text-white shadow-xs'
                      : 'text-slate-600 hover:bg-slate-200/50'
                  }`}
                >
                  <span>{m}M</span>
                  <span className={`text-[10px] px-1 rounded-full ${selectedMarksFilter === m ? 'bg-indigo-500 text-white' : 'bg-slate-200 text-slate-600'}`}>
                    {countInSet}
                  </span>
                </button>
              );
            })}
          </div>

          <label className="flex items-center gap-2 text-xs font-semibold text-slate-600 cursor-pointer px-1">
            <input
              type="checkbox"
              checked={includeTagsExport}
              onChange={(e) => setIncludeTagsExport(e.target.checked)}
              className="w-4 h-4 text-indigo-600 rounded focus:ring-indigo-500"
            />
            <span>Include CO & Bloom columns</span>
          </label>
        </div>
      </div>

      {/* Notice if filter active */}
      {selectedMarksFilter !== 'all' && (
        <div className="bg-amber-50 border border-amber-200 text-amber-900 px-4 py-2 rounded-xl text-xs flex items-center justify-between">
          <span className="font-semibold">
            Filtering active set by <b>{selectedMarksFilter} Marks</b>: Showing {displayedQuestions.length} of {activeSet.questions.length} questions.
          </span>
          <button
            onClick={() => setSelectedMarksFilter('all')}
            className="text-amber-700 font-bold hover:underline"
          >
            Show All Questions
          </button>
        </div>
      )}

      {/* View Switcher: Interactive Question Cards vs Official Template View */}
      <div className="flex items-center justify-between bg-slate-200/80 p-1 rounded-2xl max-w-md mx-auto shadow-xs">
        <button
          onClick={() => setViewMode('interactive')}
          className={`flex-1 py-2 px-4 rounded-xl text-xs font-bold transition flex items-center justify-center gap-2 ${
            viewMode === 'interactive'
              ? 'bg-white text-indigo-700 shadow-sm'
              : 'text-slate-600 hover:text-slate-900'
          }`}
        >
          <FileText className="w-4 h-4" />
          <span>Interactive Question Review</span>
        </button>
        <button
          onClick={() => setViewMode('template')}
          className={`flex-1 py-2 px-4 rounded-xl text-xs font-bold transition flex items-center justify-center gap-2 ${
            viewMode === 'template'
              ? 'bg-white text-indigo-700 shadow-sm'
              : 'text-slate-600 hover:text-slate-900'
          }`}
        >
          <BookOpen className="w-4 h-4" />
          <span>Presidency Template View</span>
        </button>
      </div>

      {/* Main Review Body: Interactive vs Template Sheet */}
      {viewMode === 'interactive' ? (
        <div className="space-y-6 max-w-5xl mx-auto">
          {/* Part A Section */}
          <div className="bg-white p-6 rounded-3xl border border-slate-200/80 shadow-xs">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-3 mb-5 border-b border-slate-200 gap-2">
              <div>
                <h3 className="text-base font-black text-slate-900">Part A – Short Answer Questions</h3>
                <p className="text-xs text-slate-500 font-medium">Answer ALL questions • Each question carries 2 marks</p>
              </div>
              <span className="px-3 py-1 rounded-xl bg-indigo-50 text-indigo-700 font-black text-xs border border-indigo-200 self-start sm:self-auto">
                {partAQuestions.length} Questions • {partAQuestions.reduce((s, q) => s + q.marks, 0)} Marks
              </span>
            </div>

            <div className="space-y-3.5">
              {partAQuestions.map((q) => (
                <div
                  key={q.id}
                  className="p-4 rounded-2xl border border-slate-100 hover:border-indigo-200 bg-slate-50/50 hover:bg-white transition group shadow-2xs"
                >
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex items-start gap-3 flex-1">
                      <span className="font-bold text-sm text-indigo-900 bg-indigo-50 w-8 h-8 rounded-xl flex items-center justify-center shrink-0 border border-indigo-100">
                        Q{q.question_number}
                      </span>
                      <div className="space-y-2 flex-1">
                        <p className="text-sm font-medium text-slate-900 leading-relaxed font-serif">
                          {q.question_text}
                        </p>
                        <QuestionFigure q={q} onEdit={() => { setDiagramEditingQuestion(q); setIsDiagramModalOpen(true); }} />
                        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                          <span className="px-2.5 py-0.5 rounded-lg bg-slate-200/70 text-slate-700 font-semibold">
                            {q.module_name}
                          </span>
                          <span className="px-2.5 py-0.5 rounded-lg bg-indigo-50 text-indigo-700 font-bold border border-indigo-100">
                            {q.co_level || 'CO1'}
                          </span>
                          <span className="px-2.5 py-0.5 rounded-lg bg-purple-50 text-purple-700 font-semibold border border-purple-100">
                            {bloomLabel(q, 'L1 Remember')}
                          </span>
                          {q.diagram_required && (
                            <span className="px-2.5 py-0.5 rounded-lg bg-amber-50 text-amber-800 font-semibold border border-amber-100" title="Answer needs a neat labelled diagram">
                              Diagram
                            </span>
                          )}
                          {q.topic && (
                            <span className="px-2.5 py-0.5 rounded-lg bg-white text-slate-600 border border-slate-200" title={q.bloom_reason || ''}>
                              {q.topic}
                            </span>
                          )}
                          <span className="px-2.5 py-0.5 rounded-lg bg-emerald-50 text-emerald-800 font-black border border-emerald-100">
                            {q.marks} Marks
                          </span>
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-1 shrink-0 opacity-80 group-hover:opacity-100 transition">
                      <button
                        type="button"
                        onClick={() => handleStartEdit(q)}
                        className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition"
                        title="Edit question text and parameters"
                      >
                        <Edit2 className="w-4 h-4" />
                      </button>
                      <button
                        type="button"
                        disabled={isRegeneratingId === q.id}
                        onClick={() => handleRegenerateQuestion(q.id)}
                        className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition"
                        title="Regenerate question from syllabus"
                      >
                        <RefreshCw className={`w-4 h-4 ${isRegeneratingId === q.id ? 'animate-spin text-indigo-600' : ''}`} />
                      </button>
                      <button type="button" onClick={() => handleMoveQuestion(q.id, 'up')} className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition text-[10px] font-bold" title="Move question up">▲</button>
                      <button type="button" onClick={() => handleMoveQuestion(q.id, 'down')} className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition text-[10px] font-bold" title="Move question down">▼</button>
                      <button
                        type="button"
                        onClick={() => handleDeleteQuestion(q.id)}
                        className="p-1.5 text-slate-400 hover:text-rose-600 rounded-lg hover:bg-rose-50 transition"
                        title="Delete question"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Part B Section */}
          {partBQuestions.length > 0 && (
            <div className="bg-white p-6 rounded-3xl border border-slate-200/80 shadow-xs">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-3 mb-5 border-b border-slate-200 gap-2">
                <div>
                  <h3 className="text-base font-black text-slate-900">Part B – Descriptive / Comprehensive Questions</h3>
                  <p className="text-xs text-slate-500 font-medium">
                    Answer the required questions • {hasSubparts ? 'Internal Choice (Either/Or) active' : 'Answer all questions'}
                  </p>
                </div>
                <span className="px-3 py-1 rounded-xl bg-indigo-50 text-indigo-700 font-black text-xs border border-indigo-200 self-start sm:self-auto">
                  {partBQuestions.length} Printed Alternatives • {partBAnswerableMarks} Max Answerable Marks
                </span>
              </div>

              <div className="space-y-4">
                {groupQuestionsForReview(partBQuestions).map((group) => {
                  if (group.isChoice) {
                    return (
                      <div
                        key={`group-${group.choiceGroup || group.questionNumber}`}
                        className="p-5 rounded-2xl border-2 border-indigo-100 bg-gradient-to-b from-indigo-50/30 to-white shadow-2xs space-y-3"
                      >
                        <div className="flex items-center justify-between pb-2 border-b border-indigo-100">
                          <div className="flex items-center gap-2">
                            <span className="font-bold text-xs text-indigo-900 bg-indigo-100 px-2.5 py-1 rounded-lg">
                              {groupTitle(group.items)}
                            </span>
                            <span className="text-xs font-bold text-indigo-700">
                              {groupSubtitle(group.items)}
                            </span>
                          </div>
                          <span className="text-xs font-extrabold text-indigo-900">
                            [{groupMarks(group.items)} Marks]
                          </span>
                        </div>

                        <div className="space-y-3">
                          {group.items.map((q, altIdx) => (
                            <React.Fragment key={q.id}>
                              {orBefore(group.items, altIdx) && (
                                <div className="flex items-center my-2">
                                  <div className="flex-grow border-t border-indigo-200"></div>
                                  <span className="px-3 py-0.5 text-[11px] font-black uppercase tracking-widest text-indigo-700 bg-indigo-100 rounded-full border border-indigo-200">
                                    OR
                                  </span>
                                  <div className="flex-grow border-t border-indigo-200"></div>
                                </div>
                              )}
                              {startsQuestion(group.items, altIdx) && (
                                <div className="text-xs font-black text-indigo-900 pt-1">Q{q.question_number}</div>
                              )}
                              <div className="p-3.5 rounded-xl border border-slate-200/90 bg-white hover:border-indigo-300 transition group shadow-2xs">
                                <div className="flex items-start justify-between gap-4">
                                  <div className="flex items-start gap-3 flex-1">
                                    <span className="font-bold text-xs text-indigo-800 bg-indigo-50 px-2 py-1 rounded-md shrink-0 border border-indigo-100">
                                      ({q.sub_question_label || (altIdx === 0 ? 'a' : 'b')})
                                    </span>
                                    <div className="space-y-2 flex-1">
                                      <p className="text-sm font-medium text-slate-900 leading-relaxed font-serif">
                                        {q.question_text}
                                      </p>
                                      <QuestionFigure q={q} onEdit={() => { setDiagramEditingQuestion(q); setIsDiagramModalOpen(true); }} />
                                      <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                                        <span className="px-2.5 py-0.5 rounded-lg bg-slate-100 text-slate-700 font-semibold">
                                          {q.module_name}
                                        </span>
                                        <span className="px-2.5 py-0.5 rounded-lg bg-indigo-50 text-indigo-700 font-bold border border-indigo-100">
                                          {q.co_level || 'CO2'}
                                        </span>
                                        <span className="px-2.5 py-0.5 rounded-lg bg-purple-50 text-purple-700 font-semibold border border-purple-100">
                                          {bloomLabel(q, 'L4 Analyse')}
                                        </span>
                                        <span className="px-2.5 py-0.5 rounded-lg bg-emerald-50 text-emerald-800 font-bold border border-emerald-100">
                                          {q.marks} Marks
                                        </span>
                                      </div>
                                    </div>
                                  </div>

                                  <div className="flex items-center gap-1 shrink-0 opacity-80 group-hover:opacity-100 transition">
                                    <button
                                      type="button"
                                      onClick={() => handleStartEdit(q)}
                                      className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition"
                                      title="Edit question"
                                    >
                                      <Edit2 className="w-4 h-4" />
                                    </button>
                                    <button
                                      type="button"
                                      disabled={isRegeneratingId === q.id}
                                      onClick={() => handleRegenerateQuestion(q.id)}
                                      className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition"
                                      title="Regenerate alternative from syllabus"
                                    >
                                      <RefreshCw className={`w-4 h-4 ${isRegeneratingId === q.id ? 'animate-spin text-indigo-600' : ''}`} />
                                    </button>
                                    <button type="button" onClick={() => handleMoveQuestion(q.id, 'up')} className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition text-[10px] font-bold" title="Move question up">▲</button>
                      <button type="button" onClick={() => handleMoveQuestion(q.id, 'down')} className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition text-[10px] font-bold" title="Move question down">▼</button>
                      <button
                                      type="button"
                                      onClick={() => handleDeleteQuestion(q.id)}
                                      className="p-1.5 text-slate-400 hover:text-rose-600 rounded-lg hover:bg-rose-50 transition"
                                      title="Delete alternative"
                                    >
                                      <Trash2 className="w-4 h-4" />
                                    </button>
                                  </div>
                                </div>
                              </div>
                            </React.Fragment>
                          ))}
                        </div>
                      </div>
                    );
                  }

                  // Non-choice single question
                  const q = group.items[0];
                  return (
                    <div
                      key={q.id}
                      className="p-4 rounded-2xl border border-slate-100 hover:border-indigo-200 bg-slate-50/50 hover:bg-white transition group shadow-2xs"
                    >
                      <div className="flex items-start justify-between gap-4">
                        <div className="flex items-start gap-3 flex-1">
                          <span className="font-bold text-sm text-indigo-900 bg-indigo-50 w-8 h-8 rounded-xl flex items-center justify-center shrink-0 border border-indigo-100">
                            Q{q.question_number}
                          </span>
                          <div className="space-y-2 flex-1">
                            <p className="text-sm font-medium text-slate-900 leading-relaxed font-serif">
                              {q.question_text}
                            </p>
                            <QuestionFigure q={q} onEdit={() => { setDiagramEditingQuestion(q); setIsDiagramModalOpen(true); }} />
                            <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                              <span className="px-2.5 py-0.5 rounded-lg bg-slate-200/70 text-slate-700 font-semibold">
                                {q.module_name}
                              </span>
                              <span className="px-2.5 py-0.5 rounded-lg bg-indigo-50 text-indigo-700 font-bold border border-indigo-100">
                                {q.co_level || 'CO2'}
                              </span>
                              <span className="px-2.5 py-0.5 rounded-lg bg-purple-50 text-purple-700 font-semibold border border-purple-100">
                                {bloomLabel(q, 'L4 Analyse')}
                              </span>
                              <span className="px-2.5 py-0.5 rounded-lg bg-indigo-100 text-indigo-900 font-black">
                                {q.marks} Marks
                              </span>
                            </div>
                          </div>
                        </div>

                        <div className="flex items-center gap-1 shrink-0 opacity-80 group-hover:opacity-100 transition">
                          <button
                            type="button"
                            onClick={() => handleStartEdit(q)}
                            className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition"
                            title="Edit question text and parameters"
                          >
                            <Edit2 className="w-4 h-4" />
                          </button>
                          <button
                            type="button"
                            disabled={isRegeneratingId === q.id}
                            onClick={() => handleRegenerateQuestion(q.id)}
                            className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition"
                            title="Regenerate question from syllabus"
                          >
                            <RefreshCw className={`w-4 h-4 ${isRegeneratingId === q.id ? 'animate-spin text-indigo-600' : ''}`} />
                          </button>
                          <button type="button" onClick={() => handleMoveQuestion(q.id, 'up')} className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition text-[10px] font-bold" title="Move question up">▲</button>
                      <button type="button" onClick={() => handleMoveQuestion(q.id, 'down')} className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition text-[10px] font-bold" title="Move question down">▼</button>
                      <button
                            type="button"
                            onClick={() => handleDeleteQuestion(q.id)}
                            className="p-1.5 text-slate-400 hover:text-rose-600 rounded-lg hover:bg-rose-50 transition"
                            title="Delete question"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Part C Section */}
          {partCQuestions.length > 0 && (
            <div className="bg-white p-6 rounded-3xl border border-slate-200/80 shadow-xs">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-3 mb-5 border-b border-slate-200 gap-2">
                <div>
                  <h3 className="text-base font-black text-slate-900">Part C – Comprehensive / Choice Questions</h3>
                  <p className="text-xs text-slate-500 font-medium">
                    Answer the required questions • {hasSubpartsC ? 'Internal Choice (Either/Or) active' : 'Answer all questions'}
                  </p>
                </div>
                <span className="px-3 py-1 rounded-xl bg-purple-50 text-purple-700 font-black text-xs border border-purple-200 self-start sm:self-auto">
                  {partCQuestions.length} Printed Alternatives • {partCAnswerableMarks} Max Answerable Marks
                </span>
              </div>

              <div className="space-y-4">
                {groupQuestionsForReview(partCQuestions).map((group) => {
                  if (group.isChoice) {
                    return (
                      <div
                        key={`group-${group.choiceGroup || group.questionNumber}`}
                        className="p-5 rounded-2xl border-2 border-purple-100 bg-gradient-to-b from-purple-50/30 to-white shadow-2xs space-y-3"
                      >
                        <div className="flex items-center justify-between pb-2 border-b border-purple-100">
                          <div className="flex items-center gap-2">
                            <span className="font-bold text-xs text-purple-900 bg-purple-100 px-2.5 py-1 rounded-lg">
                              {groupTitle(group.items)}
                            </span>
                            <span className="text-xs font-bold text-purple-700">
                              {groupSubtitle(group.items)}
                            </span>
                          </div>
                          <span className="text-xs font-extrabold text-purple-900">
                            [{groupMarks(group.items)} Marks]
                          </span>
                        </div>

                        <div className="space-y-3">
                          {group.items.map((q, altIdx) => (
                            <React.Fragment key={q.id}>
                              {orBefore(group.items, altIdx) && (
                                <div className="flex items-center my-2">
                                  <div className="flex-grow border-t border-purple-200"></div>
                                  <span className="px-3 py-0.5 text-[11px] font-black uppercase tracking-widest text-purple-700 bg-purple-100 rounded-full border border-purple-200">
                                    OR
                                  </span>
                                  <div className="flex-grow border-t border-purple-200"></div>
                                </div>
                              )}
                              {startsQuestion(group.items, altIdx) && (
                                <div className="text-xs font-black text-purple-900 pt-1">Q{q.question_number}</div>
                              )}
                              <div className="p-3.5 rounded-xl border border-slate-200/90 bg-white hover:border-purple-300 transition group shadow-2xs">
                                <div className="flex items-start justify-between gap-4">
                                  <div className="flex items-start gap-3 flex-1">
                                    <span className="font-bold text-xs text-purple-800 bg-purple-50 px-2 py-1 rounded-md shrink-0 border border-purple-100">
                                      ({q.sub_question_label || (altIdx === 0 ? 'a' : 'b')})
                                    </span>
                                    <div className="space-y-2 flex-1">
                                      <p className="text-sm font-medium text-slate-900 leading-relaxed font-serif">
                                        {q.question_text}
                                      </p>
                                      <QuestionFigure q={q} onEdit={() => { setDiagramEditingQuestion(q); setIsDiagramModalOpen(true); }} />
                                      <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                                        <span className="px-2.5 py-0.5 rounded-lg bg-slate-100 text-slate-700 font-semibold">
                                          {q.module_name}
                                        </span>
                                        <span className="px-2.5 py-0.5 rounded-lg bg-indigo-50 text-indigo-700 font-bold border border-indigo-100">
                                          {q.co_level || 'CO3'}
                                        </span>
                                        <span className="px-2.5 py-0.5 rounded-lg bg-purple-50 text-purple-700 font-semibold border border-purple-100">
                                          {bloomLabel(q, 'L4 Analyse')}
                                        </span>
                                        <span className="px-2.5 py-0.5 rounded-lg bg-emerald-50 text-emerald-800 font-bold border border-emerald-100">
                                          {q.marks} Marks
                                        </span>
                                      </div>
                                    </div>
                                  </div>

                                  <div className="flex items-center gap-1 shrink-0 opacity-80 group-hover:opacity-100 transition">
                                    <button
                                      type="button"
                                      onClick={() => handleStartEdit(q)}
                                      className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition"
                                      title="Edit question"
                                    >
                                      <Edit2 className="w-4 h-4" />
                                    </button>
                                    <button
                                      type="button"
                                      disabled={isRegeneratingId === q.id}
                                      onClick={() => handleRegenerateQuestion(q.id)}
                                      className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition"
                                      title="Regenerate alternative from syllabus"
                                    >
                                      <RefreshCw className={`w-4 h-4 ${isRegeneratingId === q.id ? 'animate-spin text-indigo-600' : ''}`} />
                                    </button>
                                    <button type="button" onClick={() => handleMoveQuestion(q.id, 'up')} className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition text-[10px] font-bold" title="Move question up">▲</button>
                                    <button type="button" onClick={() => handleMoveQuestion(q.id, 'down')} className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition text-[10px] font-bold" title="Move question down">▼</button>
                                    <button
                                      type="button"
                                      onClick={() => handleDeleteQuestion(q.id)}
                                      className="p-1.5 text-slate-400 hover:text-rose-600 rounded-lg hover:bg-rose-50 transition"
                                      title="Delete alternative"
                                    >
                                      <Trash2 className="w-4 h-4" />
                                    </button>
                                  </div>
                                </div>
                              </div>
                            </React.Fragment>
                          ))}
                        </div>
                      </div>
                    );
                  }

                  // Non-choice single question
                  const q = group.items[0];
                  return (
                    <div
                      key={q.id}
                      className="p-4 rounded-2xl border border-slate-100 hover:border-indigo-200 bg-slate-50/50 hover:bg-white transition group shadow-2xs"
                    >
                      <div className="flex items-start justify-between gap-4">
                        <div className="flex items-start gap-3 flex-1">
                          <span className="font-bold text-sm text-purple-900 bg-purple-50 w-8 h-8 rounded-xl flex items-center justify-center shrink-0 border border-purple-100">
                            Q{q.question_number}
                          </span>
                          <div className="space-y-2 flex-1">
                            <p className="text-sm font-medium text-slate-900 leading-relaxed font-serif">
                              {q.question_text}
                            </p>
                            <QuestionFigure q={q} onEdit={() => { setDiagramEditingQuestion(q); setIsDiagramModalOpen(true); }} />
                            <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                              <span className="px-2.5 py-0.5 rounded-lg bg-slate-200/70 text-slate-700 font-semibold">
                                {q.module_name}
                              </span>
                              <span className="px-2.5 py-0.5 rounded-lg bg-indigo-50 text-indigo-700 font-bold border border-indigo-100">
                                {q.co_level || 'CO3'}
                              </span>
                              <span className="px-2.5 py-0.5 rounded-lg bg-purple-50 text-purple-700 font-semibold border border-purple-100">
                                {bloomLabel(q, 'L4 Analyse')}
                              </span>
                              <span className="px-2.5 py-0.5 rounded-lg bg-purple-100 text-purple-900 font-black">
                                {q.marks} Marks
                              </span>
                            </div>
                          </div>
                        </div>

                        <div className="flex items-center gap-1 shrink-0 opacity-80 group-hover:opacity-100 transition">
                          <button
                            type="button"
                            onClick={() => handleStartEdit(q)}
                            className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition"
                            title="Edit question text and parameters"
                          >
                            <Edit2 className="w-4 h-4" />
                          </button>
                          <button
                            type="button"
                            disabled={isRegeneratingId === q.id}
                            onClick={() => handleRegenerateQuestion(q.id)}
                            className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition"
                            title="Regenerate question from syllabus"
                          >
                            <RefreshCw className={`w-4 h-4 ${isRegeneratingId === q.id ? 'animate-spin text-indigo-600' : ''}`} />
                          </button>
                          <button type="button" onClick={() => handleMoveQuestion(q.id, 'up')} className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition text-[10px] font-bold" title="Move question up">▲</button>
                          <button type="button" onClick={() => handleMoveQuestion(q.id, 'down')} className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition text-[10px] font-bold" title="Move question down">▼</button>
                          <button
                            type="button"
                            onClick={() => handleDeleteQuestion(q.id)}
                            className="p-1.5 text-slate-400 hover:text-rose-600 rounded-lg hover:bg-rose-50 transition"
                            title="Delete question"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      ) : (
        /* Exam Paper Sheet Layout */
        <div className="exam-sheet bg-white rounded-3xl border border-slate-200 p-8 sm:p-12 shadow-sm max-w-4xl mx-auto">
        {activeTemplate?.id === 'presidency_univ' ? (
          <div className="font-sans text-slate-900">
            {/* 1. Roll No Table (13 cells) */}
            <div className="flex items-center border border-slate-700 w-full mb-4 text-xs font-bold divide-x divide-slate-700">
              <div className="px-3 py-1.5 bg-slate-50 w-24 text-center shrink-0">Roll No.</div>
              {Array.from({ length: 12 }).map((_, i) => (
                <div key={i} className="flex-1 py-1.5 text-center font-mono h-7">&nbsp;</div>
              ))}
            </div>

            {/* 2. Logo & Header */}
            <div className="text-center mb-4">
              <img src="/presidency_logo.png" alt="Presidency University" className="w-12 h-12 mx-auto object-contain mb-1" />
              <h2 className="text-xl font-black uppercase tracking-wider text-slate-950 font-serif">PRESIDENCY UNIVERSITY</h2>
              <p className="text-sm font-semibold text-slate-700 font-sans">Bengaluru</p>
            </div>

            {/* 3. Table 1 (Exam & Schedule) */}
            <div className="border border-slate-700 mb-3 text-xs">
              <div className="border-b border-slate-700 py-1.5 px-3 text-center font-bold text-sm bg-slate-50">
                {paper.examination_name || 'End - Term Examinations – December 2025'}
              </div>
              <div className="py-1.5 px-4 flex justify-between font-bold text-slate-800">
                <span>Date: {paper.exam_date || '00 / 00/ 0000'}</span>
                <span>Time: {paper.exam_time || '00:00am – 00:00pm'}</span>
              </div>
            </div>

            {/* 4. Table 2 (Academic Metadata) */}
            <div className="border border-slate-700 mb-3 text-xs divide-y divide-slate-700">
              <div className="grid grid-cols-12 divide-x divide-slate-700">
                <div className="col-span-5 px-3 py-1.5">
                  <span className="font-bold">School: </span>
                  {paper.school_name || paper.subject?.school_name || 'School of Computer Science and Engineering'}
                </div>
                <div className="col-span-7 px-3 py-1.5">
                  <span className="font-bold">Program: </span>
                  {paper.program_name || paper.subject?.program_name || paper.subject?.course_name || 'M.Tech CSE Specialization in Data Science'}
                </div>
              </div>
              <div className="grid grid-cols-12 divide-x divide-slate-700">
                <div className="col-span-5 px-3 py-1.5">
                  <span className="font-bold">Course Code: </span>
                  {paper.subject?.subject_code || 'DSC4002'}
                </div>
                <div className="col-span-7 px-3 py-1.5">
                  <span className="font-bold">Course Name: </span>
                  {paper.subject?.subject_name || 'Data Analytics and Visualization'}
                </div>
              </div>
              <div className="grid grid-cols-12 divide-x divide-slate-700">
                <div className="col-span-4 px-3 py-1.5">
                  <span className="font-bold">Semester: </span>
                  {paper.subject?.semester || '1'}
                </div>
                <div className="col-span-4 px-3 py-1.5">
                  <span className="font-bold">Max Marks: </span>
                  {activeSet.total_marks}
                </div>
                <div className="col-span-4 px-3 py-1.5">
                  <span className="font-bold">Weightage: </span>
                  {paper.weightage || paper.subject?.weightage || '50%'}
                </div>
              </div>
            </div>

            {/* 5. Table 3 (CO - Levels Distribution) */}
            <div className="border border-slate-700 mb-4 text-xs">
              <div className="grid grid-cols-6 divide-x divide-slate-700 text-center font-bold bg-slate-50 border-b border-slate-700">
                <div className="py-1 px-2">CO - Levels</div>
                <div className="py-1 px-2">CO1</div>
                <div className="py-1 px-2">CO2</div>
                <div className="py-1 px-2">CO3</div>
                <div className="py-1 px-2">CO4</div>
                <div className="py-1 px-2">CO5</div>
              </div>
              <div className="grid grid-cols-6 divide-x divide-slate-700 text-center font-semibold">
                <div className="py-1 px-2 font-bold bg-slate-50">Marks</div>
                <div className="py-1 px-2">{coDistribution['CO1'] || ''}</div>
                <div className="py-1 px-2">{coDistribution['CO2'] || ''}</div>
                <div className="py-1 px-2">{coDistribution['CO3'] || ''}</div>
                <div className="py-1 px-2">{coDistribution['CO4'] || ''}</div>
                <div className="py-1 px-2">{coDistribution['CO5'] || ''}</div>
              </div>
            </div>

            {/* 6. Instructions */}
            <div className="text-xs mb-5 space-y-0.5">
              <div className="font-bold text-slate-900">Instructions:</div>
              <div className="text-slate-800">Read all questions carefully and answer accordingly.</div>
              <div className="text-slate-800">Do not write anything on the question paper other than roll number.</div>
            </div>

            {/* 7. Part A Table */}
            <div className="mb-6">
              <div className="text-center font-bold text-sm mb-1 uppercase tracking-wide">Part A</div>
              <div className="border border-slate-700 text-xs">
                <div className="border-b border-slate-700 py-1.5 px-3 font-bold bg-slate-50">
                  Answer ALL the Questions. Each question carries 2marks. &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; {partAQuestions.length}Q x 2M={partAQuestions.reduce((s,q)=>s+q.marks,0)}M
                </div>
                <div className="grid grid-cols-12 divide-x divide-slate-700 font-bold bg-slate-100 text-center border-b border-slate-700">
                  <div className="col-span-1 py-1.5">Q.No</div>
                  <div className="col-span-6 py-1.5 text-left px-3">Questions</div>
                  <div className="col-span-1 py-1.5">Marks</div>
                  <div className="col-span-2 py-1.5">Bloom's Level</div>
                  <div className="col-span-1 py-1.5">CO</div>
                  <div className="col-span-1 py-1.5">Actions</div>
                </div>
                {partAQuestions.map((q) => (
                  <div key={q.id} className="grid grid-cols-12 divide-x divide-slate-700 border-b border-slate-700 last:border-b-0 hover:bg-slate-50/60 transition items-center">
                    <div className="col-span-1 py-2 text-center font-bold">{q.question_number}.</div>
                    <div className="col-span-6 py-2 px-3 text-slate-900 leading-relaxed font-serif text-[13px]">
                      {q.question_text}
                      {q.diagram_svg && (
                        <div className="mt-2 p-2 border border-slate-200 rounded-xl bg-slate-50/50 flex flex-col items-center">
                          <div dangerouslySetInnerHTML={{ __html: q.diagram_svg }} className="max-h-48 overflow-auto w-full flex justify-center" />
                          {q.diagram_caption && <p className="text-[10px] text-slate-500 font-sans italic mt-1">{q.diagram_caption}</p>}
                        </div>
                      )}
                    </div>
                    <div className="col-span-1 py-2 text-center font-bold text-indigo-900">{q.marks} Marks</div>
                    <div className="col-span-2 py-2 text-center font-semibold text-slate-700">{bloomLabel(q, 'L1')}</div>
                    <div className="col-span-1 py-2 text-center font-bold text-indigo-700">{q.co_level || 'CO1'}</div>
                    <div className="col-span-1 py-2 flex items-center justify-center gap-1">
                      <button onClick={() => { setDiagramEditingQuestion(q); setIsDiagramModalOpen(true); }} className="p-1 text-slate-400 hover:text-indigo-600 rounded" title={q.diagram_svg ? "Edit Diagram" : "Add Diagram"}>
                        <Sliders className="w-3.5 h-3.5" />
                      </button>
                      <button onClick={() => handleStartEdit(q)} className="p-1 text-slate-400 hover:text-indigo-600 rounded" title="Edit">
                        <Edit2 className="w-3.5 h-3.5" />
                      </button>
                      <button onClick={() => handleRegenerateQuestion(q.id)} disabled={isRegeneratingId === q.id} className="p-1 text-slate-400 hover:text-indigo-600 rounded" title="Regenerate">
                        <RefreshCw className={`w-3.5 h-3.5 ${isRegeneratingId === q.id ? 'animate-spin text-indigo-600' : ''}`} />
                      </button>
                      <button onClick={() => handleDeleteQuestion(q.id)} className="p-1 text-slate-400 hover:text-rose-600 rounded" title="Delete">
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* 8. Part B Table */}
            {partBQuestions.length > 0 && (
              <div className="mb-6">
                <div className="text-center font-bold text-sm mb-1 uppercase tracking-wide">Part B</div>
                <div className="flex justify-between items-center text-xs font-bold mb-1 px-1">
                  <span>Answer the Questions.</span>
                  <span>Total Answerable Marks: {partBAnswerableMarks} Marks</span>
                </div>
                <div className="border border-slate-700 text-xs">
                  {hasSubparts ? (
                    <>
                      <div className="grid grid-cols-12 divide-x divide-slate-700 font-bold bg-slate-100 text-center border-b border-slate-700">
                        <div className="col-span-1 py-1.5">Q.No</div>
                        <div className="col-span-1 py-1.5">Sub</div>
                        <div className="col-span-5 py-1.5 text-left px-3">Questions</div>
                        <div className="col-span-1 py-1.5">Marks</div>
                        <div className="col-span-2 py-1.5">Bloom's Level</div>
                        <div className="col-span-1 py-1.5">CO</div>
                        <div className="col-span-1 py-1.5">Actions</div>
                      </div>
                      {partBQuestions.map((q, idx) => {
                        const isFirstOfGroup = idx === 0 || partBQuestions[idx - 1].choice_group !== q.choice_group;
                        const isNextSameGroup = idx + 1 < partBQuestions.length && partBQuestions[idx + 1].choice_group === q.choice_group;
                        const subLabel = q.sub_question_label ? `${q.sub_question_label}.` : (q.is_internal_choice ? (idx % 2 === 0 ? 'a.' : 'b.') : '-');
                        return (
                          <React.Fragment key={q.id}>
                            <div className="grid grid-cols-12 divide-x divide-slate-700 border-b border-slate-700 last:border-b-0 hover:bg-slate-50/60 transition items-center">
                              <div className="col-span-1 py-2 text-center font-bold">
                                {q.is_internal_choice ? (showNumber(partBQuestions, idx) ? `${q.question_number}.` : '') : `${q.question_number}.`}
                              </div>
                              <div className="col-span-1 py-2 text-center font-semibold">{subLabel}</div>
                              <div className="col-span-5 py-2 px-3 text-slate-900 leading-relaxed font-serif text-[13px]">
                                {q.question_text}
                                {q.diagram_svg && (
                                  <div className="mt-2 p-2 border border-slate-200 rounded-xl bg-slate-50/50 flex flex-col items-center">
                                    <div dangerouslySetInnerHTML={{ __html: q.diagram_svg }} className="max-h-48 overflow-auto w-full flex justify-center" />
                                    {q.diagram_caption && <p className="text-[10px] text-slate-500 font-sans italic mt-1">{q.diagram_caption}</p>}
                                  </div>
                                )}
                              </div>
                              <div className="col-span-1 py-2 text-center font-bold text-indigo-900">{q.marks} Marks</div>
                              <div className="col-span-2 py-2 text-center font-semibold text-slate-700">{bloomLabel(q, 'L2')}</div>
                              <div className="col-span-1 py-2 text-center font-bold text-indigo-700">{q.co_level || 'CO2'}</div>
                              <div className="col-span-1 py-2 flex items-center justify-center gap-1">
                                <button onClick={() => { setDiagramEditingQuestion(q); setIsDiagramModalOpen(true); }} className="p-1 text-slate-400 hover:text-indigo-600 rounded" title={q.diagram_svg ? "Edit Diagram" : "Add Diagram"}>
                                  <Sliders className="w-3.5 h-3.5" />
                                </button>
                                <button onClick={() => handleStartEdit(q)} className="p-1 text-slate-400 hover:text-indigo-600 rounded" title="Edit">
                                  <Edit2 className="w-3.5 h-3.5" />
                                </button>
                                <button onClick={() => handleRegenerateQuestion(q.id)} disabled={isRegeneratingId === q.id} className="p-1 text-slate-400 hover:text-indigo-600 rounded" title="Regenerate">
                                  <RefreshCw className={`w-3.5 h-3.5 ${isRegeneratingId === q.id ? 'animate-spin text-indigo-600' : ''}`} />
                                </button>
                                <button onClick={() => handleDeleteQuestion(q.id)} className="p-1 text-slate-400 hover:text-rose-600 rounded" title="Delete">
                                  <Trash2 className="w-3.5 h-3.5" />
                                </button>
                              </div>
                            </div>
                            {((q.is_internal_choice && orAfter(partBQuestions, idx)) || (!q.is_internal_choice && idx % 2 === 0 && idx + 1 < partBQuestions.length)) && (
                              <div className="py-1 text-center font-black bg-slate-100 border-b border-slate-700 text-xs tracking-wider">
                                Or
                              </div>
                            )}
                          </React.Fragment>
                        );
                      })}
                    </>
                  ) : (
                    <>
                      <div className="grid grid-cols-12 divide-x divide-slate-700 font-bold bg-slate-100 text-center border-b border-slate-700">
                        <div className="col-span-1 py-1.5">Q.No</div>
                        <div className="col-span-6 py-1.5 text-left px-3">Questions</div>
                        <div className="col-span-1 py-1.5">Marks</div>
                        <div className="col-span-2 py-1.5">Bloom's Level</div>
                        <div className="col-span-1 py-1.5">CO</div>
                        <div className="col-span-1 py-1.5">Actions</div>
                      </div>
                      {partBQuestions.map((q) => (
                        <div key={q.id} className="grid grid-cols-12 divide-x divide-slate-700 border-b border-slate-700 last:border-b-0 hover:bg-slate-50/60 transition items-center">
                          <div className="col-span-1 py-2 text-center font-bold">{q.question_number}.</div>
                          <div className="col-span-6 py-2 px-3 text-slate-900 leading-relaxed font-serif text-[13px]">
                            {q.question_text}
                            {q.diagram_svg && (
                              <div className="mt-2 p-2 border border-slate-200 rounded-xl bg-slate-50/50 flex flex-col items-center">
                                <div dangerouslySetInnerHTML={{ __html: q.diagram_svg }} className="max-h-48 overflow-auto w-full flex justify-center" />
                                {q.diagram_caption && <p className="text-[10px] text-slate-500 font-sans italic mt-1">{q.diagram_caption}</p>}
                              </div>
                            )}
                          </div>
                          <div className="col-span-1 py-2 text-center font-bold text-indigo-900">{q.marks} Marks</div>
                          <div className="col-span-2 py-2 text-center font-semibold text-slate-700">{bloomLabel(q, 'L2')}</div>
                          <div className="col-span-1 py-2 text-center font-bold text-indigo-700">{q.co_level || 'CO2'}</div>
                          <div className="col-span-1 py-2 flex items-center justify-center gap-1">
                            <button onClick={() => { setDiagramEditingQuestion(q); setIsDiagramModalOpen(true); }} className="p-1 text-slate-400 hover:text-indigo-600 rounded" title={q.diagram_svg ? "Edit Diagram" : "Add Diagram"}>
                              <Sliders className="w-3.5 h-3.5" />
                            </button>
                            <button onClick={() => handleStartEdit(q)} className="p-1 text-slate-400 hover:text-indigo-600 rounded" title="Edit">
                              <Edit2 className="w-3.5 h-3.5" />
                            </button>
                            <button onClick={() => handleRegenerateQuestion(q.id)} disabled={isRegeneratingId === q.id} className="p-1 text-slate-400 hover:text-indigo-600 rounded" title="Regenerate">
                              <RefreshCw className={`w-3.5 h-3.5 ${isRegeneratingId === q.id ? 'animate-spin text-indigo-600' : ''}`} />
                            </button>
                            <button onClick={() => handleDeleteQuestion(q.id)} className="p-1 text-slate-400 hover:text-rose-600 rounded" title="Delete">
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </div>
                      ))}
                    </>
                  )}
                </div>
              </div>
            )}

            {/* 9. Part C Table */}
            {partCQuestions.length > 0 && (
              <div className="mb-6">
                <div className="text-center font-bold text-sm mb-1 uppercase tracking-wide">Part C</div>
                <div className="flex justify-between items-center text-xs font-bold mb-1 px-1">
                  <span>Answer the Questions.</span>
                  <span>Total Answerable Marks: {partCAnswerableMarks} Marks</span>
                </div>
                <div className="border border-slate-700 text-xs">
                  {hasSubpartsC ? (
                    <>
                      <div className="grid grid-cols-12 divide-x divide-slate-700 font-bold bg-slate-100 text-center border-b border-slate-700">
                        <div className="col-span-1 py-1.5">Q.No</div>
                        <div className="col-span-1 py-1.5">Sub</div>
                        <div className="col-span-5 py-1.5 text-left px-3">Questions</div>
                        <div className="col-span-1 py-1.5">Marks</div>
                        <div className="col-span-2 py-1.5">Bloom's Level</div>
                        <div className="col-span-1 py-1.5">CO</div>
                        <div className="col-span-1 py-1.5">Actions</div>
                      </div>
                      {partCQuestions.map((q, idx) => {
                        const isFirstOfGroup = idx === 0 || partCQuestions[idx - 1].choice_group !== q.choice_group;
                        const isNextSameGroup = idx + 1 < partCQuestions.length && partCQuestions[idx + 1].choice_group === q.choice_group;
                        const subLabel = q.sub_question_label ? `${q.sub_question_label}.` : (q.is_internal_choice ? (idx % 2 === 0 ? 'a.' : 'b.') : '-');
                        return (
                          <React.Fragment key={q.id}>
                            <div className="grid grid-cols-12 divide-x divide-slate-700 border-b border-slate-700 last:border-b-0 hover:bg-slate-50/60 transition items-center">
                              <div className="col-span-1 py-2 text-center font-bold">
                                {q.is_internal_choice ? (showNumber(partCQuestions, idx) ? `${q.question_number}.` : '') : `${q.question_number}.`}
                              </div>
                              <div className="col-span-1 py-2 text-center font-semibold">{subLabel}</div>
                              <div className="col-span-5 py-2 px-3 text-slate-900 leading-relaxed font-serif text-[13px]">
                                {q.question_text}
                                {q.diagram_svg && (
                                  <div className="mt-2 p-2 border border-slate-200 rounded-xl bg-slate-50/50 flex flex-col items-center">
                                    <div dangerouslySetInnerHTML={{ __html: q.diagram_svg }} className="max-h-48 overflow-auto w-full flex justify-center" />
                                    {q.diagram_caption && <p className="text-[10px] text-slate-500 font-sans italic mt-1">{q.diagram_caption}</p>}
                                  </div>
                                )}
                              </div>
                              <div className="col-span-1 py-2 text-center font-bold text-indigo-900">{q.marks} Marks</div>
                              <div className="col-span-2 py-2 text-center font-semibold text-slate-700">{bloomLabel(q, 'L3')}</div>
                              <div className="col-span-1 py-2 text-center font-bold text-indigo-700">{q.co_level || 'CO3'}</div>
                              <div className="col-span-1 py-2 flex items-center justify-center gap-1">
                                <button onClick={() => { setDiagramEditingQuestion(q); setIsDiagramModalOpen(true); }} className="p-1 text-slate-400 hover:text-indigo-600 rounded" title={q.diagram_svg ? "Edit Diagram" : "Add Diagram"}>
                                  <Sliders className="w-3.5 h-3.5" />
                                </button>
                                <button onClick={() => handleStartEdit(q)} className="p-1 text-slate-400 hover:text-indigo-600 rounded" title="Edit">
                                  <Edit2 className="w-3.5 h-3.5" />
                                </button>
                                <button onClick={() => handleRegenerateQuestion(q.id)} disabled={isRegeneratingId === q.id} className="p-1 text-slate-400 hover:text-indigo-600 rounded" title="Regenerate">
                                  <RefreshCw className={`w-3.5 h-3.5 ${isRegeneratingId === q.id ? 'animate-spin text-indigo-600' : ''}`} />
                                </button>
                                <button onClick={() => handleDeleteQuestion(q.id)} className="p-1 text-slate-400 hover:text-rose-600 rounded" title="Delete">
                                  <Trash2 className="w-3.5 h-3.5" />
                                </button>
                              </div>
                            </div>
                            {((q.is_internal_choice && orAfter(partCQuestions, idx)) || (!q.is_internal_choice && idx % 2 === 0 && idx + 1 < partCQuestions.length)) && (
                              <div className="py-1 text-center font-black bg-slate-100 border-b border-slate-700 text-xs tracking-wider">
                                Or
                              </div>
                            )}
                          </React.Fragment>
                        );
                      })}
                    </>
                  ) : (
                    <>
                      <div className="grid grid-cols-12 divide-x divide-slate-700 font-bold bg-slate-100 text-center border-b border-slate-700">
                        <div className="col-span-1 py-1.5">Q.No</div>
                        <div className="col-span-6 py-1.5 text-left px-3">Questions</div>
                        <div className="col-span-1 py-1.5">Marks</div>
                        <div className="col-span-2 py-1.5">Bloom's Level</div>
                        <div className="col-span-1 py-1.5">CO</div>
                        <div className="col-span-1 py-1.5">Actions</div>
                      </div>
                      {partCQuestions.map((q) => (
                        <div key={q.id} className="grid grid-cols-12 divide-x divide-slate-700 border-b border-slate-700 last:border-b-0 hover:bg-slate-50/60 transition items-center">
                          <div className="col-span-1 py-2 text-center font-bold">{q.question_number}.</div>
                          <div className="col-span-6 py-2 px-3 text-slate-900 leading-relaxed font-serif text-[13px]">
                            {q.question_text}
                            {q.diagram_svg && (
                              <div className="mt-2 p-2 border border-slate-200 rounded-xl bg-slate-50/50 flex flex-col items-center">
                                <div dangerouslySetInnerHTML={{ __html: q.diagram_svg }} className="max-h-48 overflow-auto w-full flex justify-center" />
                                {q.diagram_caption && <p className="text-[10px] text-slate-500 font-sans italic mt-1">{q.diagram_caption}</p>}
                              </div>
                            )}
                          </div>
                          <div className="col-span-1 py-2 text-center font-bold text-indigo-900">{q.marks} Marks</div>
                          <div className="col-span-2 py-2 text-center font-semibold text-slate-700">{bloomLabel(q, 'L3')}</div>
                          <div className="col-span-1 py-2 text-center font-bold text-indigo-700">{q.co_level || 'CO3'}</div>
                          <div className="col-span-1 py-2 flex items-center justify-center gap-1">
                            <button onClick={() => { setDiagramEditingQuestion(q); setIsDiagramModalOpen(true); }} className="p-1 text-slate-400 hover:text-indigo-600 rounded" title={q.diagram_svg ? "Edit Diagram" : "Add Diagram"}>
                              <Sliders className="w-3.5 h-3.5" />
                            </button>
                            <button onClick={() => handleStartEdit(q)} className="p-1 text-slate-400 hover:text-indigo-600 rounded" title="Edit">
                              <Edit2 className="w-3.5 h-3.5" />
                            </button>
                            <button onClick={() => handleRegenerateQuestion(q.id)} disabled={isRegeneratingId === q.id} className="p-1 text-slate-400 hover:text-indigo-600 rounded" title="Regenerate">
                              <RefreshCw className={`w-3.5 h-3.5 ${isRegeneratingId === q.id ? 'animate-spin text-indigo-600' : ''}`} />
                            </button>
                            <button onClick={() => handleDeleteQuestion(q.id)} className="p-1 text-slate-400 hover:text-rose-600 rounded" title="Delete">
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </div>
                      ))}
                    </>
                  )}
                </div>
              </div>
            )}
          </div>
        ) : (
          <div>
            {/* USN / Register Number Grid (if configured in Institute Template) */}
            {(activeTemplate?.show_usn_box ?? true) && (
              <div className="mb-6 flex flex-col sm:flex-row sm:items-center justify-end gap-2 text-xs">
                <span className="font-bold text-slate-700">USN / Roll No:</span>
                <div className="inline-flex border-2 border-slate-800 rounded">
                  {Array.from({ length: 10 }).map((_, i) => (
                    <div
                      key={i}
                      className="w-7 h-7 border-r border-slate-300 last:border-r-0 flex items-center justify-center font-mono font-bold bg-slate-50/50"
                    >
                      &nbsp;
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Institute Header */}
            <div className="text-center space-y-1 border-b-2 border-slate-900 pb-5 mb-6">
              <h2 className="text-xl sm:text-2xl font-bold uppercase tracking-wider text-slate-950 font-serif">
                {activeTemplate?.header_title || paper.subject?.institute_name || 'INSTITUTION OF HIGHER EDUCATION'}
              </h2>
              <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-800">
                {paper.subject?.department_name || 'DEPARTMENT'}
              </h3>
              <p className="text-base font-bold text-indigo-900 pt-1 font-sans">
                {paper.examination_name || activeTemplate?.header_subtitle || 'SEMESTER EXAMINATION 2026'}
              </p>
              <div className="pt-2">
                <span className="inline-block px-4 py-1 rounded-md bg-indigo-50 text-indigo-800 border border-indigo-200 font-bold text-xs uppercase tracking-widest font-sans">
                  {activeSet.set_label}
                </span>
              </div>
            </div>

            {/* Exam Metadata Grid */}
            <div className="grid grid-cols-2 text-xs border border-slate-300 rounded-xl p-4 bg-slate-50/50 mb-6 gap-y-2 font-sans">
              <div>
                <span className="font-bold text-slate-600">Course / Program:</span>{' '}
                <span className="text-slate-900 font-semibold">{paper.subject?.course_name}</span>
              </div>
              <div className="text-right">
                <span className="font-bold text-slate-600">Duration:</span>{' '}
                <span className="text-slate-900 font-semibold">{paper.duration_minutes || 180} Minutes</span>
              </div>
              <div>
                <span className="font-bold text-slate-600">Subject:</span>{' '}
                <span className="text-slate-900 font-semibold">
                  {paper.subject?.subject_name} ({paper.subject?.subject_code || ''})
                </span>
              </div>
              <div className="text-right">
                <span className="font-bold text-slate-600">Max. Marks:</span>{' '}
                <span className="text-slate-900 font-black text-sm">{activeSet.total_marks}</span>
              </div>
              <div>
                <span className="font-bold text-slate-600">Semester / Year:</span>{' '}
                <span className="text-slate-900 font-semibold">
                  {paper.subject?.semester || ''} {paper.subject?.academic_year || ''}
                </span>
              </div>
              <div className="text-right">
                <span className="font-bold text-slate-600">Total Questions:</span>{' '}
                <span className="text-slate-900 font-semibold">{activeSet.questions.length}</span>
              </div>
            </div>

            {/* Instructions */}
            <div className="text-xs text-slate-700 italic mb-6 border-b border-slate-200 pb-4 font-serif whitespace-pre-line">
              <span className="font-bold font-sans not-italic">Instructions: </span>
              {activeTemplate?.instructions || paper.instructions || '1. Answer all questions. 2. Figures to the right indicate full marks.'}
            </div>

            {/* Questions Table */}
            <div className="space-y-5">
              {displayedQuestions.map((q) => (
                <div
                  key={q.id}
                  className={`group p-4 rounded-2xl border transition-all ${
                    q.is_flagged
                      ? 'border-amber-300 bg-amber-50/40'
                      : 'border-slate-100 hover:border-slate-300 bg-white hover:bg-slate-50/30'
                  }`}
                >
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex items-start gap-3 flex-1">
                      <span className="font-bold text-sm text-slate-900 font-sans shrink-0 pt-0.5">
                        Q{q.question_number}.
                      </span>
                      <div className="space-y-2 flex-1">
                        <p className="text-sm text-slate-900 leading-relaxed font-serif">
                          {q.question_text}
                        </p>

                        {/* Neural Network / Computational Diagram */}
                        <DiagramViewer
                          question={q}
                          onEditDiagram={(targetQ) => {
                            setDiagramEditingQuestion(targetQ);
                            setIsDiagramModalOpen(true);
                          }}
                        />

                        {/* Metadata Tags */}
                        <div className="flex flex-wrap items-center gap-1.5 pt-1 text-[11px] font-sans">
                          <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 font-medium">
                            {q.module_name}
                          </span>
                          {q.co_level && (
                            <span className="px-2 py-0.5 rounded-md bg-indigo-50 text-indigo-700 font-semibold">
                              {q.co_level}
                            </span>
                          )}
                          {q.bloom_level && (
                            <span className="px-2 py-0.5 rounded-md bg-purple-50 text-purple-700 font-semibold" title={(q as any).bloom_reason || ''}>
                              {bloomLabel(q)}
                            </span>
                          )}
                          {q.difficulty && (
                            <span
                              className={`px-2 py-0.5 rounded-md font-semibold ${
                                q.difficulty === 'Easy'
                                  ? 'bg-emerald-50 text-emerald-700'
                                  : q.difficulty === 'Medium'
                                  ? 'bg-blue-50 text-blue-700'
                                  : 'bg-amber-50 text-amber-700'
                              }`}
                            >
                              {q.difficulty}
                            </span>
                          )}
                          {q.is_flagged && (
                            <span className="px-2 py-0.5 rounded-md bg-amber-100 text-amber-800 font-bold flex items-center gap-1">
                              <AlertTriangle className="w-3 h-3" /> Flagged (Cross-Set Similarity)
                            </span>
                          )}
                        </div>
                        {(() => {
                          let kws: string[] = [];
                          try { kws = JSON.parse((q as any).keywords || '[]'); } catch { kws = []; }
                          return kws.length > 0 ? (
                            <div className="flex flex-wrap items-center gap-1 pt-1 text-[10px] font-sans" title="Technical keywords a correct answer should contain">
                              <span className="text-slate-400 font-semibold mr-0.5">Keywords:</span>
                              {kws.map((k) => (
                                <span key={k} className="px-1.5 py-0.5 rounded bg-teal-50 text-teal-800 border border-teal-100">{k}</span>
                              ))}
                            </div>
                          ) : null;
                        })()}
                      </div>
                    </div>

                    {/* Marks Column & Action buttons */}
                    <div className="flex flex-col items-end gap-2 shrink-0">
                      <span className="font-black text-sm text-slate-900 font-sans">
                        [{q.marks} M]
                      </span>
                      <div className="flex items-center gap-1 opacity-80 group-hover:opacity-100 transition">
                        <button
                          type="button"
                          onClick={() => handleStartEdit(q)}
                          className="p-1 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-slate-100"
                          title="Edit question text and parameters"
                        >
                          <Edit2 className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          disabled={isRegeneratingId === q.id}
                          onClick={() => handleRegenerateQuestion(q.id)}
                          className="p-1 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-slate-100"
                          title="Regenerate question from syllabus"
                        >
                          <RefreshCw
                            className={`w-3.5 h-3.5 ${isRegeneratingId === q.id ? 'animate-spin text-indigo-600' : ''}`}
                          />
                        </button>
                        <button type="button" onClick={() => handleMoveQuestion(q.id, 'up')} className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition text-[10px] font-bold" title="Move question up">▲</button>
                      <button type="button" onClick={() => handleMoveQuestion(q.id, 'down')} className="p-1.5 text-slate-400 hover:text-indigo-600 rounded-lg hover:bg-indigo-50 transition text-[10px] font-bold" title="Move question down">▼</button>
                      <button
                          type="button"
                          onClick={() => handleDeleteQuestion(q.id)}
                          className="p-1 text-slate-400 hover:text-rose-600 rounded-lg hover:bg-rose-50"
                          title="Delete question"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            {/* Sign-off Blocks from Template */}
            {activeTemplate?.sign_off_blocks && activeTemplate.sign_off_blocks.length > 0 && (
              <div className="mt-16 pt-8 border-t border-slate-200 grid grid-cols-2 sm:grid-cols-3 gap-6 text-center text-xs font-sans">
                {activeTemplate.sign_off_blocks.map((block: string, idx: number) => (
                  <div key={idx} className="space-y-6">
                    <div className="w-32 mx-auto border-b border-slate-400 pt-6" />
                    <p className="font-bold text-slate-700">{block}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        <div className="text-center text-xs text-slate-400 pt-12 pb-4 font-sans uppercase tracking-widest">
          --- End of Examination Paper ---
        </div>
      </div>
      )}

      {/* Marks-Wise Question Bank Modal ("give the list of all 2 marks or 5 marks") */}
      <Modal
        isOpen={showMarksModal}
        onClose={() => setShowMarksModal(false)}
        title="Question Bank by Marks"
      >
        <div className="space-y-5">
          {/* Controls: Scope Switcher and Tabs */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-slate-200">
            {/* Scope: Current Set vs All Sets */}
            <div className="inline-flex p-1 bg-slate-100 rounded-xl text-xs font-bold text-slate-600">
              <button
                onClick={() => setMarksModalScope('active_set')}
                className={`px-3 py-1.5 rounded-lg transition ${
                  marksModalScope === 'active_set' ? 'bg-white text-indigo-700 shadow-xs' : 'hover:text-slate-900'
                }`}
              >
                {activeSet.set_label} Only
              </button>
              <button
                onClick={() => setMarksModalScope('all_sets')}
                className={`px-3 py-1.5 rounded-lg transition ${
                  marksModalScope === 'all_sets' ? 'bg-white text-indigo-700 shadow-xs' : 'hover:text-slate-900'
                }`}
              >
                All Sets (Across Sets A–{String.fromCharCode(64 + paper.num_sets)})
              </button>
            </div>

            {/* Copy button */}
            <button
              onClick={() => handleCopyMarksQuestions(marksModalTab)}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-700 shadow-xs transition"
            >
              {copiedMarksToast ? <Check className="w-4 h-4 text-emerald-300" /> : <Copy className="w-4 h-4" />}
              <span>{marksModalTab === 'all' ? 'Copy All Questions' : `Copy All ${marksModalTab}-Mark Questions`}</span>
            </button>
          </div>

          {copiedMarksToast && (
            <div className="p-2.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-bold flex items-center gap-2 animate-fade-in">
              <CheckCircle className="w-4 h-4 text-emerald-600" />
              {copiedMarksToast}
            </div>
          )}

          {/* Marks Category Tabs */}
          <div className="flex items-center gap-2 overflow-x-auto pb-1">
            <button
              onClick={() => setMarksModalTab('all')}
              className={`px-3.5 py-1.5 rounded-xl text-xs font-bold transition whitespace-nowrap ${
                marksModalTab === 'all'
                  ? 'bg-slate-900 text-white shadow-xs'
                  : 'bg-slate-100 hover:bg-slate-200 text-slate-700'
              }`}
            >
              All Marks ({marksModalScope === 'active_set' ? activeSet.questions.length : allPaperQuestions.length})
            </button>
            {distinctMarks.map((m) => {
              const count = (marksModalScope === 'active_set' ? activeSet.questions : allPaperQuestions).filter(
                (q) => q.marks === m
              ).length;
              return (
                <button
                  key={m}
                  onClick={() => setMarksModalTab(m)}
                  className={`px-3.5 py-1.5 rounded-xl text-xs font-bold transition whitespace-nowrap flex items-center gap-1.5 ${
                    marksModalTab === m
                      ? 'bg-indigo-600 text-white shadow-xs'
                      : 'bg-indigo-50 hover:bg-indigo-100 text-indigo-700 border border-indigo-200'
                  }`}
                >
                  <span>{m}-Mark Questions</span>
                  <span className={`text-[10px] px-1.5 py-0.2 rounded-full font-black ${
                    marksModalTab === m ? 'bg-indigo-500 text-white' : 'bg-indigo-200 text-indigo-800'
                  }`}>
                    {count}
                  </span>
                </button>
              );
            })}
          </div>

          {/* Questions List */}
          <div className="max-h-[55vh] overflow-y-auto space-y-3 pr-1">
            {modalQuestions.length === 0 ? (
              <div className="py-12 text-center text-xs text-slate-500">
                No questions found for the selected marks filter.
              </div>
            ) : (
              modalQuestions.map((q, idx) => (
                <div
                  key={q.id}
                  className="p-4 rounded-xl border border-slate-200 bg-white hover:border-slate-300 transition space-y-2 text-xs"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-start gap-2.5 flex-1">
                      <span className="font-black text-indigo-700 font-sans shrink-0 pt-0.5">
                        #{idx + 1}
                      </span>
                      <p className="font-serif text-slate-900 text-sm leading-relaxed">
                        {q.question_text}
                      </p>
                    </div>
                    <span className="font-black text-xs px-2.5 py-1 rounded-md bg-slate-100 text-slate-800 shrink-0">
                      {q.marks} Marks
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 pt-1 font-sans text-[11px]">
                    {marksModalScope === 'all_sets' && (q as any).set_label && (
                      <span className="px-2 py-0.5 rounded bg-indigo-100 text-indigo-800 font-bold">
                        {(q as any).set_label}
                      </span>
                    )}
                    <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                      Module: {q.module_name}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-purple-50 text-purple-700 font-semibold">
                      CO: {q.co_level || 'CO1'}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-blue-50 text-blue-700 font-semibold">
                      Bloom: {bloomLabel(q, 'L2 Understand')}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 font-semibold">
                      Diff: {q.difficulty || 'Medium'}
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="flex justify-between items-center pt-3 border-t border-slate-100 text-xs text-slate-500">
            <span>
              Showing {modalQuestions.length} {marksModalTab === 'all' ? 'total' : `${marksModalTab}-mark`} questions
            </span>
            <button
              type="button"
              onClick={() => setShowMarksModal(false)}
              className="px-4 py-2 text-xs font-bold text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-xl transition"
            >
              Close
            </button>
          </div>
        </div>
      </Modal>

      {/* Edit Question Modal */}
      <Modal
        isOpen={!!editingQuestion}
        onClose={() => setEditingQuestion(null)}
        title={`Edit Question Q${editingQuestion?.question_number}`}
      >
        <form onSubmit={handleSaveEdit} className="space-y-4">
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Question Text
            </label>
            <textarea
              rows={4}
              required
              value={editForm.question_text}
              onChange={(e) => setEditForm({ ...editForm, question_text: e.target.value })}
              className="w-full p-3 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:bg-white"
            />
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">Marks</label>
              <input
                type="number"
                min="1"
                max="50"
                value={editForm.marks}
                onChange={(e) => setEditForm({ ...editForm, marks: parseInt(e.target.value) || 1 })}
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-sm font-bold"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">Bloom's Level</label>
              <select
                value={editForm.bloom_level}
                onChange={(e) => setEditForm({ ...editForm, bloom_level: e.target.value })}
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs font-medium"
              >
                {BLOOM_LEVELS.map((b: any) => (
                  <option key={b.code} value={b.value}>{b.code}</option>
                ))}
              
              </select>
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">Difficulty</label>
              <select
                value={editForm.difficulty}
                onChange={(e) => setEditForm({ ...editForm, difficulty: e.target.value })}
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs font-medium"
              >
                <option value="Easy">Easy</option>
                <option value="Medium">Medium</option>
                <option value="Hard">Hard</option>
              </select>
            </div>
          </div>

          {/* Technical Diagram / Architecture Schematic Control Card */}
          <div className="p-3.5 bg-slate-50 border border-slate-200 rounded-xl space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                <Sliders className="w-4 h-4 text-indigo-600" />
                Technical Diagram / Architecture Schematic
              </span>
              {editingQuestion?.diagram_svg && (
                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800">
                  Diagram Attached
                </span>
              )}
            </div>

            {editingQuestion?.diagram_svg ? (
              <div className="space-y-2">
                <div className="p-2.5 bg-white border border-slate-200 rounded-xl flex flex-col items-center max-h-48 overflow-y-auto">
                  <div
                    dangerouslySetInnerHTML={{ __html: editingQuestion.diagram_svg }}
                    className="w-full flex justify-center"
                  />
                  {editingQuestion.diagram_caption && (
                    <p className="text-[10px] text-slate-500 font-sans italic mt-1.5 text-center">
                      {editingQuestion.diagram_caption}
                    </p>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setDiagramEditingQuestion(editingQuestion);
                      setIsDiagramModalOpen(true);
                    }}
                    className="flex-1 py-1.5 px-3 text-xs font-bold text-indigo-700 bg-indigo-50 hover:bg-indigo-100 border border-indigo-200 rounded-lg transition flex items-center justify-center gap-1.5"
                  >
                    <Sliders className="w-3.5 h-3.5" /> Customize / Change Diagram
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      if (!window.confirm('Remove diagram from this question?')) return;
                      try {
                        const res = await apiClient.deleteQuestionDiagram(editingQuestion.id);
                        setEditingQuestion(res.data);
                        handleDiagramUpdated(res.data);
                      } catch (err) {
                        alert('Failed to remove diagram');
                      }
                    }}
                    className="py-1.5 px-3 text-xs font-bold text-rose-600 hover:bg-rose-50 border border-rose-200 rounded-lg transition flex items-center justify-center gap-1"
                  >
                    <Trash2 className="w-3.5 h-3.5" /> Remove Diagram
                  </button>
                </div>
              </div>
            ) : (
              <div className="p-4 bg-white border border-dashed border-slate-300 rounded-xl flex flex-col items-center justify-center text-center gap-2">
                <p className="text-xs text-slate-500 font-medium">No diagram is attached to this question.</p>
                <button
                  type="button"
                  onClick={() => {
                    setDiagramEditingQuestion(editingQuestion);
                    setIsDiagramModalOpen(true);
                  }}
                  className="py-2 px-4 text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-700 rounded-xl shadow-xs transition flex items-center gap-1.5"
                >
                  <Plus className="w-4 h-4" /> + Add Technical Diagram (Flowchart, Tree, Logic Gate, ER, Neural Net, or Custom SVG)
                </button>
              </div>
            )}
          </div>

          <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setEditingQuestion(null)}
              className="px-4 py-2 text-sm font-semibold text-slate-600 hover:bg-slate-100 rounded-xl transition"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSavingEdit}
              className="px-5 py-2 text-sm font-bold text-white bg-indigo-600 hover:bg-indigo-700 rounded-xl shadow-xs transition"
            >
              {isSavingEdit ? 'Saving...' : 'Save Changes'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Customize Institute Template Modal */}
      <Modal
        isOpen={showTemplateModal}
        onClose={() => setShowTemplateModal(false)}
        title="Customize Institute Paper Template"
      >
        <form onSubmit={handleSaveCustomTemplate} className="space-y-4">
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Template Name
            </label>
            <input
              type="text"
              required
              value={templateForm.name}
              onChange={(e) => setTemplateForm({ ...templateForm, name: e.target.value })}
              className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs font-semibold"
            />
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Institute Header Title
            </label>
            <input
              type="text"
              required
              value={templateForm.header_title}
              onChange={(e) => setTemplateForm({ ...templateForm, header_title: e.target.value })}
              className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs font-bold"
            />
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Examination Subtitle / Division
            </label>
            <input
              type="text"
              value={templateForm.header_subtitle}
              onChange={(e) => setTemplateForm({ ...templateForm, header_subtitle: e.target.value })}
              className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs"
            />
          </div>

          <div className="flex items-center gap-6 py-1">
            <label className="flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={templateForm.show_usn_box}
                onChange={(e) => setTemplateForm({ ...templateForm, show_usn_box: e.target.checked })}
                className="w-4 h-4 text-indigo-600 rounded"
              />
              <span>Display USN / Roll No. Grid Box</span>
            </label>

            <label className="flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={templateForm.show_obe_columns}
                onChange={(e) => setTemplateForm({ ...templateForm, show_obe_columns: e.target.checked })}
                className="w-4 h-4 text-indigo-600 rounded"
              />
              <span>Display OBE (CO & Bloom's) Columns</span>
            </label>
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Template Instructions
            </label>
            <textarea
              rows={3}
              value={templateForm.instructions}
              onChange={(e) => setTemplateForm({ ...templateForm, instructions: e.target.value })}
              className="w-full p-3 bg-slate-50 border border-slate-200 rounded-xl text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Sign-Off Authorities (comma-separated)
            </label>
            <input
              type="text"
              value={templateForm.sign_off_blocks}
              onChange={(e) => setTemplateForm({ ...templateForm, sign_off_blocks: e.target.value })}
              placeholder="e.g. Course Coordinator, Module Lead, Head of Department"
              className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs"
            />
          </div>

          <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-100">
            <button
              type="button"
              onClick={() => setShowTemplateModal(false)}
              className="px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 rounded-xl transition"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="px-5 py-2 text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-700 rounded-xl shadow-xs transition"
            >
              Save & Apply Template
            </button>
          </div>
        </form>
      </Modal>

      {/* Validation Report Modal */}
      <Modal
        isOpen={showValidationReportModal}
        onClose={() => setShowValidationReportModal(false)}
        title="Automated Academic Validation Report"
      >
        <div className="space-y-4">
          <div className="flex items-center justify-between p-4 rounded-2xl bg-slate-50 border border-slate-200">
            <div className="flex items-center gap-3">
              <ValidationBadge status={paper.status} size="lg" />
              <div>
                <p className="text-xs font-bold text-slate-800">
                  Overall Status: {paper.status.toUpperCase()}
                </p>
                <p className="text-[11px] text-slate-500">
                  {passedLogs.length} Passed • {warningLogs.length} Warnings • {failedLogs.length} Failures
                </p>
              </div>
            </div>
          </div>

          <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
            {paper.validation_logs.map((log) => (
              <div
                key={log.id}
                className="p-3.5 rounded-xl border border-slate-200 bg-white flex items-start justify-between gap-3 text-xs"
              >
                <div>
                  <p className="font-bold text-slate-800">{log.rule_name}</p>
                  <p className="text-slate-600 mt-0.5">{log.message}</p>
                </div>
                <ValidationBadge status={log.status} size="sm" />
              </div>
            ))}
          </div>

          <div className="flex justify-end pt-3">
            <button
              type="button"
              onClick={() => setShowValidationReportModal(false)}
              className="px-4 py-2 text-xs font-bold text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-xl transition"
            >
              Close
            </button>
          </div>
        </div>
      </Modal>

      {/* Modal: Submit / Resubmit to Moderator */}
      {showSubmitModal && (
        <Modal
          isOpen={showSubmitModal}
          onClose={() => setShowSubmitModal(false)}
          title={paper.current_status === 'CHANGES_REQUESTED' ? 'Resubmit Question Paper to Moderator' : 'Submit Question Paper for Moderator Review'}
        >
          <form onSubmit={handleSubmitForReview} className="space-y-4">
            <div className="p-3.5 bg-slate-50 border border-slate-200 rounded-2xl text-xs text-slate-600 leading-relaxed">
              <p className="font-bold text-slate-800 mb-1">
                {paper.current_status === 'CHANGES_REQUESTED' ? 'Submitting Revised Paper' : 'Submitting for Official Level 2 Review'}
              </p>
              {paper.current_status === 'CHANGES_REQUESTED'
                ? 'Your revised paper snapshot will be created as a new version and transmitted back to the Moderator. The moderator will be notified to review the adjustments made.'
                : 'This will submit your generated question paper sets to the Moderator Portal. The moderator will check syllabus alignment, marks balance, and finalize approval via OTP.'}
            </div>

            <div>
              <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1.5">
                Notes for Moderator (Optional)
              </label>
              <textarea
                rows={3}
                value={submitNotes}
                onChange={(e) => setSubmitNotes(e.target.value)}
                placeholder="e.g. Addressed Bloom's taxonomy adjustment in Module 3. Verified internal choice questions."
                className="w-full p-3 bg-white border border-slate-300 rounded-xl text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500 leading-relaxed"
              />
            </div>

            <div className="flex justify-end gap-2.5 pt-3 border-t border-slate-100">
              <button
                type="button"
                onClick={() => setShowSubmitModal(false)}
                className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-600 hover:bg-slate-100 transition"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={isSubmittingWorkflow}
                className="px-5 py-2 rounded-xl text-xs font-extrabold text-white bg-indigo-600 hover:bg-indigo-700 shadow-md shadow-indigo-600/20 transition flex items-center gap-2 disabled:opacity-50"
              >
                {isSubmittingWorkflow ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <>
                    <Send className="w-3.5 h-3.5" />
                    <span>{paper.current_status === 'CHANGES_REQUESTED' ? 'Resubmit to Moderator' : 'Confirm Submission'}</span>
                  </>
                )}
              </button>
            </div>
          </form>
        </Modal>
      )}

      {/* Neural Network & Vector Diagram Editor Modal */}
      <DiagramEditorModal
        isOpen={isDiagramModalOpen}
        onClose={() => setIsDiagramModalOpen(false)}
        question={diagramEditingQuestion}
        onDiagramUpdated={handleDiagramUpdated}
      />
    </div>
  );
};
