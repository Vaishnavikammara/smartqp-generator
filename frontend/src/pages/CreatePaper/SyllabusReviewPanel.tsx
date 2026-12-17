import React, { useState } from 'react';
import { ExtractedCoursePlan, TopicNode, DocumentBlock, ValidationIssue } from '../../types';
import { AlertTriangle, CheckCircle2, FileText, Info, ListTree, Plus, Trash2, XCircle, FlaskConical } from 'lucide-react';

const FIELD_LABELS: Record<string, string> = {
  course_code: 'Course code', course_name: 'Course name', university: 'University', institute: 'School / Institute',
  department: 'Department', program: 'Programme', semester: 'Semester', academic_year: 'Academic year',
  credits: 'Credits (L-T-P-C)', contact_hours: 'Contact hours', course_in_charge: 'Course in-charge',
  prerequisites: 'Prerequisites', description: 'Description', objectives: 'Objectives',
};

const SECTION_LABELS: Record<string, string> = {
  institute: 'Institute', course_info: 'Course information', prerequisites: 'Prerequisites', description: 'Description',
  objectives: 'Objectives', outcomes: 'Course Outcomes', po_mapping: 'PO / PSO mapping', content: 'Course content',
  lab: 'Practical / lab', lesson_plan: 'Lesson plan', assessment: 'Assessment', references: 'References', other: 'Other',
};

const SECTION_COLOURS: Record<string, string> = {
  outcomes: 'bg-emerald-100 text-emerald-800', content: 'bg-indigo-100 text-indigo-800', lab: 'bg-purple-100 text-purple-800',
  lesson_plan: 'bg-slate-200 text-slate-700', assessment: 'bg-rose-100 text-rose-800', references: 'bg-amber-100 text-amber-800',
  course_info: 'bg-sky-100 text-sky-800',
};

const statusBadge = (status: string, confidence: number) => {
  if (status === 'not_found') return <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-rose-50 text-rose-700 border border-rose-200">Not Found</span>;
  if (status === 'needs_review') return <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-amber-50 text-amber-700 border border-amber-200">Review ({Math.round(confidence * 100)}%)</span>;
  return <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">{Math.round(confidence * 100)}%</span>;
};

const IssueIcon: React.FC<{ severity: string }> = ({ severity }) =>
  severity === 'error' ? <XCircle className="w-3.5 h-3.5 text-rose-600 shrink-0 mt-0.5" />
    : severity === 'warning' ? <AlertTriangle className="w-3.5 h-3.5 text-amber-600 shrink-0 mt-0.5" />
      : <Info className="w-3.5 h-3.5 text-sky-600 shrink-0 mt-0.5" />;

export const ValidationSummary: React.FC<{ issues: ValidationIssue[]; status?: string }> = ({ issues, status }) => {
  if (!issues || issues.length === 0) {
    return (
      <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-2xl text-xs text-emerald-800 flex items-center gap-2">
        <CheckCircle2 className="w-4 h-4" /> Automated checks passed. Please still review the extracted structure before confirming.
      </div>
    );
  }
  const order = { error: 0, warning: 1, info: 2 } as Record<string, number>;
  const sorted = [...issues].sort((a, b) => (order[a.severity] ?? 3) - (order[b.severity] ?? 3));
  return (
    <div className="p-4 bg-white border border-slate-200 rounded-2xl space-y-2" data-testid="validation-summary">
      <div className="text-xs font-bold text-slate-800">
        Validation: <span className="uppercase">{(status || '').replace('_', ' ')}</span>
        <span className="font-normal text-slate-500"> ({issues.filter(i => i.severity === 'error').length} errors, {issues.filter(i => i.severity === 'warning').length} warnings)</span>
      </div>
      <ul className="space-y-1.5">
        {sorted.map((i, idx) => (
          <li key={idx} className="flex items-start gap-2 text-[11px] text-slate-700 leading-relaxed">
            <IssueIcon severity={i.severity} />
            <span>{i.message}</span>
          </li>
        ))}
      </ul>
    </div>
  );
};

const BlockView: React.FC<{ b: DocumentBlock }> = ({ b }) => {
  const tag = (
    <span className={`text-[9px] font-bold uppercase px-1.5 py-0.5 rounded mr-2 ${SECTION_COLOURS[b.section] || 'bg-slate-100 text-slate-600'}`}>
      {SECTION_LABELS[b.section] || b.section}
    </span>
  );
  if (b.type === 'table' && b.rows) {
    return (
      <div className="space-y-1">
        <div>{tag}<span className="text-[10px] text-slate-400">Table {b.table_index}{b.page ? `, page ${b.page}` : ''}</span></div>
        <div className="overflow-x-auto">
          <table className="text-[10px] border border-slate-200 w-full">
            <tbody>
              {b.rows.map((r, ri) => (
                <tr key={ri} className="border-b border-slate-100 align-top">
                  {r.map((c, ci) => <td key={ci} className="px-1.5 py-1 border-r border-slate-100 whitespace-pre-line">{c}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }
  return (
    <div className={`text-[11px] ${b.type === 'heading' ? 'font-bold text-slate-800' : 'text-slate-600'}`}>
      {b.type === 'heading' && tag}{b.text}
    </div>
  );
};

export const DocumentAndStructureView: React.FC<{ plan: ExtractedCoursePlan }> = ({ plan }) => {
  const [tab, setTab] = useState<'structure' | 'document' | 'sections'>('structure');
  const blocks = plan.document_blocks || [];
  const meta = plan.field_meta || {};
  return (
    <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-4" data-testid="syllabus-review-panel">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
        <h3 className="text-sm font-bold text-slate-800 flex items-center gap-2">
          <ListTree className="w-4 h-4 text-indigo-600" /> Review the extraction against your document
        </h3>
        <div className="flex gap-1 text-[11px] font-semibold">
          {(['structure', 'document', 'sections'] as const).map((t) => (
            <button key={t} type="button" onClick={() => setTab(t)}
              className={`px-3 py-1.5 rounded-xl transition ${tab === t ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600 hover:bg-slate-200'}`}>
              {t === 'structure' ? 'Extracted fields' : t === 'document' ? 'Original document' : 'Section map'}
            </button>
          ))}
        </div>
      </div>

      {tab === 'structure' && (
        <div className="overflow-x-auto">
          <table className="w-full text-[11px]">
            <thead>
              <tr className="text-left text-slate-500 border-b border-slate-200">
                <th className="py-1.5 pr-3">Field</th><th className="py-1.5 pr-3">Extracted value</th>
                <th className="py-1.5 pr-3">Confidence</th><th className="py-1.5">Found at</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(meta).map(([k, v]) => (
                <tr key={k} className="border-b border-slate-100 align-top">
                  <td className="py-1.5 pr-3 font-semibold text-slate-700 whitespace-nowrap">{FIELD_LABELS[k] || k}</td>
                  <td className="py-1.5 pr-3 text-slate-800">
                    {String(v.value).length > 140 ? String(v.value).slice(0, 140) + '...' : String(v.value)}
                    {v.note && <div className="text-[10px] text-amber-700 mt-0.5">{v.note}</div>}
                  </td>
                  <td className="py-1.5 pr-3">{statusBadge(v.status, v.confidence)}</td>
                  <td className="py-1.5 text-slate-500">{v.source_location || '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {Object.keys(meta).length === 0 && <p className="text-xs text-slate-500">Field-level details are not available for this document.</p>}
        </div>
      )}

      {tab === 'document' && (
        <div className="max-h-[480px] overflow-y-auto space-y-2 pr-1" data-testid="original-document-view">
          {blocks.length === 0
            ? <pre className="text-[11px] whitespace-pre-wrap text-slate-600">{plan.raw_text || 'The original text is not available.'}</pre>
            : blocks.map((b) => <BlockView key={b.position} b={b} />)}
        </div>
      )}

      {tab === 'sections' && (
        <ol className="space-y-1 text-[11px]">
          {(plan.section_map || []).map((s, idx) => (
            <li key={idx} className="flex items-center gap-2">
              <span className={`text-[9px] font-bold uppercase px-1.5 py-0.5 rounded ${SECTION_COLOURS[s.section] || 'bg-slate-100 text-slate-600'}`}>
                {SECTION_LABELS[s.section] || s.section}
              </span>
              <span className="text-slate-700">{s.heading.replace(/\n/g, ' ')}</span>
              <span className="text-slate-400">({s.location})</span>
            </li>
          ))}
        </ol>
      )}
      <p className="text-[10px] text-slate-500">
        Modules and topics come only from the Course Content section. Lesson plans, assessments and references are never used as modules.
        Your original upload is kept unchanged.
      </p>
    </div>
  );
};

export const TopicTreeEditor: React.FC<{ tree: TopicNode[]; onChange: (tree: TopicNode[]) => void }> = ({ tree, onChange }) => {
  const update = (i: number, node: TopicNode) => onChange(tree.map((t, idx) => (idx === i ? node : t)));
  const move = (i: number, d: number) => {
    const j = i + d;
    if (j < 0 || j >= tree.length) return;
    const next = [...tree];
    [next[i], next[j]] = [next[j], next[i]];
    onChange(next);
  };
  return (
    <div className="space-y-1.5" data-testid="topic-tree-editor">
      {tree.map((t, i) => (
        <div key={i} className="flex flex-col md:flex-row gap-1.5 items-start md:items-center bg-white border border-slate-200 rounded-xl p-2">
          <span className="text-[10px] font-mono text-slate-400 w-6 shrink-0">{i + 1}.</span>
          <input
            value={t.topic}
            onChange={(e) => update(i, { ...t, topic: e.target.value })}
            className="flex-1 min-w-0 text-xs font-semibold text-slate-800 border border-slate-200 rounded-lg px-2 py-1 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            placeholder="Topic"
          />
          <input
            value={t.subtopics.join(', ')}
            onChange={(e) => update(i, { ...t, subtopics: e.target.value.split(',').map((s) => s.trim()).filter(Boolean) })}
            className="flex-[1.4] min-w-0 text-xs text-slate-700 border border-slate-200 rounded-lg px-2 py-1 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            placeholder="Subtopics, separated by commas"
          />
          <div className="flex gap-1 shrink-0">
            <button type="button" onClick={() => move(i, -1)} disabled={i === 0} className="px-1.5 text-[10px] bg-slate-100 rounded disabled:opacity-30" title="Move topic up">▲</button>
            <button type="button" onClick={() => move(i, 1)} disabled={i === tree.length - 1} className="px-1.5 text-[10px] bg-slate-100 rounded disabled:opacity-30" title="Move topic down">▼</button>
            <button type="button" onClick={() => onChange(tree.filter((_, idx) => idx !== i))} className="p-1 text-slate-400 hover:text-rose-500" title="Remove topic">
              <Trash2 className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      ))}
      <button type="button" onClick={() => onChange([...tree, { topic: '', subtopics: [] }])}
        className="text-[11px] font-bold text-indigo-600 hover:text-indigo-700 flex items-center gap-1">
        <Plus className="w-3 h-3" /> Add topic
      </button>
    </div>
  );
};

export const LabContentPanel: React.FC<{ items: { experiment: string; source: string }[] }> = ({ items }) => {
  if (!items || items.length === 0) return null;
  return (
    <div className="bg-white border border-purple-200 rounded-3xl p-6 shadow-xs space-y-3">
      <h3 className="text-sm font-bold text-slate-800 flex items-center gap-2">
        <FlaskConical className="w-4 h-4 text-purple-600" /> Practical / laboratory content ({items.length} items, kept separate)
      </h3>
      <p className="text-[11px] text-slate-500">
        These items are not theory modules. Question generation uses the theory modules above unless you add lab content as a module yourself.
      </p>
      <ol className="list-decimal pl-5 space-y-0.5 text-[11px] text-slate-700">
        {items.map((it, idx) => <li key={idx}>{it.experiment}</li>)}
      </ol>
    </div>
  );
};

export const topicTreeToText = (tree: TopicNode[]) =>
  tree.filter((t) => t.topic.trim()).map((t) => (t.subtopics.length ? `${t.topic}: ${t.subtopics.join(', ')}` : t.topic)).join('; ');

export { FileText };
