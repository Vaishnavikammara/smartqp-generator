import React, { useState } from 'react';
import { ExtractedCoursePlan, CourseOutcome, TopicNode } from '../../types';
import { ValidationSummary, TopicTreeEditor, LabContentPanel, topicTreeToText } from './SyllabusReviewPanel';
import {
  Building2, BookOpen, GraduationCap, Calendar, Award,
  Plus, Trash2, CheckCircle2, AlertTriangle, ArrowRight, ArrowLeft, HelpCircle
} from 'lucide-react';
import { BLOOM_LEVELS, bloomLabel, bloomCode } from '../../utils/bloom';

interface Step2Props {
  planData: ExtractedCoursePlan;
  onChangePlanData: (updated: ExtractedCoursePlan) => void;
  onConfirm: () => void;
  onBack: () => void;
  confirmError?: string | null;
}

export const Step2CourseDetails: React.FC<Step2Props> = ({
  planData,
  onChangePlanData,
  onConfirm,
  onBack,
  confirmError,
}) => {
  const [newCoCode, setNewCoCode] = useState('');
  const [newCoDesc, setNewCoDesc] = useState('');
  const [newCoBloom, setNewCoBloom] = useState('Understand');
  const [reviewed, setReviewed] = useState(false);
  const issues = planData.validation?.issues || [];
  const blockingErrors = planData.modules.length === 0 || planData.course_outcomes.length === 0;

  const updateField = (field: keyof ExtractedCoursePlan, value: any) => {
    onChangePlanData({
      ...planData,
      [field]: value,
      missing_fields: planData.missing_fields.filter((f) => f !== field),
    });
  };

  const isFieldMissing = (field: string) => {
    return planData.missing_fields.includes(field) || !planData[field as keyof ExtractedCoursePlan];
  };

  // CO Management
  const handleAddCO = () => {
    if (!newCoCode.trim() || !newCoDesc.trim()) return;
    const updated = [
      ...planData.course_outcomes,
      { code: newCoCode.trim().toUpperCase(), description: newCoDesc.trim(), bloom_level: newCoBloom }
    ];
    updateField('course_outcomes', updated);
    setNewCoCode('');
    setNewCoDesc('');
  };

  const handleRemoveCO = (index: number) => {
    const updated = planData.course_outcomes.filter((_, idx) => idx !== index);
    updateField('course_outcomes', updated);
  };

  // Module updates
  const handleModuleChange = (index: number, key: string, value: any) => {
    const updated = [...planData.modules];
    updated[index] = { ...updated[index], [key]: value };
    updateField('modules', updated);
  };

  const handleAddModule = () => {
    const nextNum = planData.modules.length + 1;
    const defaultTopic = `Topic ${nextNum}`;
    const updated = [
      ...planData.modules,
      {
        module_number: nextNum,
        module_name: defaultTopic,
        topic: defaultTopic,
        topics: '',
        subtopics: [],
        sub_topics: [],
        extracted_text: '',
        is_included: true
      }
    ];
    updateField('modules', updated);
  };

  const handleRemoveModule = (index: number) => {
    const updated = planData.modules.filter((_, idx) => idx !== index);
    const reindexed = updated.map((m, idx) => ({ ...m, module_number: idx + 1 }));
    updateField('modules', reindexed);
  };

  const handleMoveModule = (index: number, direction: 'up' | 'down') => {
    const targetIndex = direction === 'up' ? index - 1 : index + 1;
    if (targetIndex < 0 || targetIndex >= planData.modules.length) return;
    const updated = [...planData.modules];
    const temp = updated[index];
    updated[index] = updated[targetIndex];
    updated[targetIndex] = temp;
    const reindexed = updated.map((m, idx) => ({ ...m, module_number: idx + 1 }));
    updateField('modules', reindexed);
  };

  return (
    <div className="space-y-6">
      {/* Demo sprint: validation and confidence */}
      {planData.validation && <ValidationSummary issues={issues} status={planData.validation.status} />}

      {/* Alert Header if missing fields or low confidence items detected */}
      {((planData.missing_fields && planData.missing_fields.length > 0) || (planData.low_confidence_items && planData.low_confidence_items.length > 0)) && (
        <div className="p-4 bg-amber-50 border border-amber-200 rounded-2xl space-y-3">
          <div className="flex items-start gap-3">
            <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
            <div className="text-xs text-amber-900 leading-relaxed">
              <span className="font-bold">Institutional Validation & Hierarchy Audit:</span> Some syllabus items were extracted with low confidence or missing header values. Please review and verify the flagged fields below before continuing.
            </div>
          </div>
          {planData.low_confidence_items && planData.low_confidence_items.length > 0 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
              {planData.low_confidence_items.map((item, idx) => (
                <div key={idx} className="p-2.5 bg-white border border-amber-200/80 rounded-xl text-xs space-y-1">
                  <div className="flex items-center justify-between font-bold text-amber-900">
                    <span>{item.field}</span>
                    <span className="text-[10px] px-1.5 py-0.5 bg-amber-100 text-amber-800 rounded font-normal">Needs Review</span>
                  </div>
                  <p className="text-[11px] text-slate-600">{item.reason}</p>
                  <p className="text-[10px] text-indigo-700 font-semibold">{item.suggested_action}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* 1. INSTITUTION & PROGRAM DETAILS */}
      <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-4">
        <h3 className="text-sm font-bold text-slate-800 border-b border-slate-100 pb-2 flex items-center gap-2">
          <Building2 className="w-4 h-4 text-indigo-600" />
          1. Institutional & Academic Identification
        </h3>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Institute / University Name <span className="text-rose-500">*</span>
            </label>
            <input
              type="text"
              required
              value={planData.institute_name}
              onChange={(e) => updateField('institute_name', e.target.value)}
              className={`w-full px-3.5 py-2.5 rounded-xl text-xs border ${
                isFieldMissing('institute_name')
                  ? 'border-amber-400 bg-amber-50/30'
                  : 'border-slate-200 bg-slate-50'
              } focus:outline-none focus:ring-2 focus:ring-indigo-500`}
            />
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              School Name
            </label>
            <input
              type="text"
              value={planData.school_name}
              onChange={(e) => updateField('school_name', e.target.value)}
              placeholder="e.g. School of Computer Science & Engineering"
              className="w-full px-3.5 py-2.5 rounded-xl text-xs border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Department Name <span className="text-rose-500">*</span>
            </label>
            <input
              type="text"
              required
              value={planData.department_name}
              onChange={(e) => updateField('department_name', e.target.value)}
              className={`w-full px-3.5 py-2.5 rounded-xl text-xs border ${
                isFieldMissing('department_name')
                  ? 'border-amber-400 bg-amber-50/30'
                  : 'border-slate-200 bg-slate-50'
              } focus:outline-none focus:ring-2 focus:ring-indigo-500`}
            />
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Program / Degree Name
            </label>
            <input
              type="text"
              value={planData.program_name}
              onChange={(e) => updateField('program_name', e.target.value)}
              placeholder="e.g. B.Tech in Computer Science / Artificial Intelligence"
              className="w-full px-3.5 py-2.5 rounded-xl text-xs border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>
        </div>
      </div>

      {/* 2. COURSE & CREDIT STRUCTURE */}
      <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-4">
        <h3 className="text-sm font-bold text-slate-800 border-b border-slate-100 pb-2 flex items-center gap-2">
          <BookOpen className="w-4 h-4 text-indigo-600" />
          2. Course Details & Structure (L-T-P-C)
        </h3>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="md:col-span-2">
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Course / Subject Name <span className="text-rose-500">*</span>
            </label>
            <input
              type="text"
              required
              value={planData.course_name}
              onChange={(e) => updateField('course_name', e.target.value)}
              className={`w-full px-3.5 py-2.5 rounded-xl text-xs font-semibold border ${
                isFieldMissing('course_name')
                  ? 'border-amber-400 bg-amber-50/30'
                  : 'border-slate-200 bg-slate-50'
              } focus:outline-none focus:ring-2 focus:ring-indigo-500`}
            />
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Course / Subject Code <span className="text-rose-500">*</span>
            </label>
            <input
              type="text"
              required
              value={planData.course_code}
              onChange={(e) => updateField('course_code', e.target.value)}
              placeholder="e.g. 20CS301 / CSE2004"
              className={`w-full px-3.5 py-2.5 rounded-xl text-xs font-mono font-bold border ${
                isFieldMissing('course_code')
                  ? 'border-amber-400 bg-amber-50/30'
                  : 'border-slate-200 bg-slate-50'
              } focus:outline-none focus:ring-2 focus:ring-indigo-500`}
            />
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Semester <span className="text-rose-500">*</span>
            </label>
            <input
              type="text"
              required
              value={planData.semester}
              onChange={(e) => updateField('semester', e.target.value)}
              placeholder="e.g. Semester V / IV Sem"
              className="w-full px-3.5 py-2.5 rounded-xl text-xs border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Academic Year <span className="text-rose-500">*</span>
            </label>
            <input
              type="text"
              required
              value={planData.academic_year}
              onChange={(e) => updateField('academic_year', e.target.value)}
              placeholder="e.g. 2025-2026"
              className="w-full px-3.5 py-2.5 rounded-xl text-xs border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">
              Examination Weightage
            </label>
            <input
              type="text"
              value={planData.weightage}
              onChange={(e) => updateField('weightage', e.target.value)}
              placeholder="e.g. 100% / 50%"
              className="w-full px-3.5 py-2.5 rounded-xl text-xs border border-slate-200 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>
        </div>

        {/* L-T-P-C Credits Breakdown */}
        <div className="pt-2">
          <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-2">
            Weekly Contact Hours & Credits Structure (L - T - P - C)
          </label>
          <div className="grid grid-cols-4 gap-3 max-w-md">
            <div>
              <span className="text-[10px] text-slate-500 font-bold block mb-1">Lecture (L)</span>
              <input
                type="number"
                min={0}
                value={planData.lecture_hours}
                onChange={(e) => updateField('lecture_hours', Number(e.target.value))}
                className="w-full p-2 text-center font-bold text-xs bg-slate-50 border border-slate-200 rounded-xl"
              />
            </div>
            <div>
              <span className="text-[10px] text-slate-500 font-bold block mb-1">Tutorial (T)</span>
              <input
                type="number"
                min={0}
                value={planData.tutorial_hours}
                onChange={(e) => updateField('tutorial_hours', Number(e.target.value))}
                className="w-full p-2 text-center font-bold text-xs bg-slate-50 border border-slate-200 rounded-xl"
              />
            </div>
            <div>
              <span className="text-[10px] text-slate-500 font-bold block mb-1">Practical (P)</span>
              <input
                type="number"
                min={0}
                value={planData.practical_hours}
                onChange={(e) => updateField('practical_hours', Number(e.target.value))}
                className="w-full p-2 text-center font-bold text-xs bg-slate-50 border border-slate-200 rounded-xl"
              />
            </div>
            <div>
              <span className="text-[10px] text-indigo-700 font-bold block mb-1">Credits (C)</span>
              <input
                type="number"
                min={1}
                value={planData.credits}
                onChange={(e) => updateField('credits', Number(e.target.value))}
                className="w-full p-2 text-center font-bold text-xs bg-indigo-50 border border-indigo-200 text-indigo-700 rounded-xl"
              />
            </div>
          </div>
        </div>
      </div>

      {/* 3. COURSE OUTCOMES (COs) */}
      <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 pb-2">
          <h3 className="text-sm font-bold text-slate-800 flex items-center gap-2">
            <Award className="w-4 h-4 text-indigo-600" />
            3. Course Outcomes (COs) Mapping
          </h3>
          <span className="text-[11px] text-slate-400">
            {planData.course_outcomes.length} Course Outcomes Defined
          </span>
        </div>

        <div className="space-y-2.5">
          {planData.course_outcomes.map((co, idx) => (
            <div key={idx} className="p-3 bg-slate-50 border border-slate-200 rounded-2xl flex items-center gap-3">
              <span className="font-mono font-bold text-xs px-2.5 py-1 bg-indigo-100 text-indigo-800 rounded-lg">
                {co.code}
              </span>
              <input
                type="text"
                value={co.description}
                onChange={(e) => {
                  const updated = [...planData.course_outcomes];
                  updated[idx].description = e.target.value;
                  updateField('course_outcomes', updated);
                }}
                className="flex-1 text-xs text-slate-800 bg-transparent border-none focus:outline-none"
              />
              <select
                value={co.bloom_level || 'Understand'}
                onChange={(e) => {
                  const updated = [...planData.course_outcomes];
                  updated[idx].bloom_level = e.target.value;
                  updateField('course_outcomes', updated);
                }}
                className="text-xs bg-white border border-slate-200 rounded-lg px-2 py-1 text-slate-700"
              >
                {BLOOM_LEVELS.map((b) => (
                  <option key={b.code} value={b.value}>{b.code} {b.name}</option>
                ))}
              
              </select>
              <button
                type="button"
                onClick={() => handleRemoveCO(idx)}
                className="p-1.5 text-slate-400 hover:text-rose-500 rounded-lg"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          ))}
        </div>

        {/* Add New CO Form */}
        <div className="p-3 border border-dashed border-slate-200 rounded-2xl flex flex-wrap sm:flex-nowrap gap-2 items-center bg-slate-50/50">
          <input
            type="text"
            placeholder="CO Code (e.g. CO5)"
            value={newCoCode}
            onChange={(e) => setNewCoCode(e.target.value)}
            className="w-28 px-3 py-1.5 text-xs bg-white border border-slate-200 rounded-xl uppercase font-mono"
          />
          <input
            type="text"
            placeholder="Outcome statement..."
            value={newCoDesc}
            onChange={(e) => setNewCoDesc(e.target.value)}
            className="flex-1 px-3 py-1.5 text-xs bg-white border border-slate-200 rounded-xl"
          />
          <select
            value={newCoBloom}
            onChange={(e) => setNewCoBloom(e.target.value)}
            className="text-xs bg-white border border-slate-200 rounded-xl px-2.5 py-1.5 text-slate-700"
          >
            {BLOOM_LEVELS.map((b) => (
              <option key={b.code} value={b.value}>{b.code} {b.name}</option>
            ))}
          
          </select>
          <button
            type="button"
            onClick={handleAddCO}
            className="px-3.5 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-xs rounded-xl flex items-center gap-1 shrink-0"
          >
            <Plus className="w-3.5 h-3.5" /> Add CO
          </button>
        </div>
      </div>

      {/* 4. EXTRACTED MODULES: TOPIC & SUBTOPICS */}
      <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 pb-2">
          <div>
            <h3 className="text-sm font-bold text-slate-800 flex items-center gap-2">
              <BookOpen className="w-4 h-4 text-indigo-600" />
              4. Extracted Module Topics & Subtopics ({planData.modules.length} Modules)
            </h3>
            <p className="text-[11px] text-slate-500 mt-0.5">
              Strictly extracted academic topic name and discrete subtopics for question generation.
            </p>
          </div>
          <button
            type="button"
            onClick={handleAddModule}
            className="text-xs font-bold text-indigo-600 hover:text-indigo-700 flex items-center gap-1 bg-indigo-50 hover:bg-indigo-100 px-3 py-1.5 rounded-xl transition"
          >
            <Plus className="w-3.5 h-3.5" /> Add Module
          </button>
        </div>

        <div className="space-y-4">
          {planData.modules.map((m, idx) => {
            const subtopicsCount = m.subtopics?.length || (m.topics ? m.topics.split(';').filter((s: string) => s.trim().length > 0).length : 0);
            return (
              <div key={idx} className="p-4 bg-slate-50/80 border border-slate-200 rounded-2xl space-y-3">
                {/* Module Metadata Badges & Reorder Controls */}
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200/60 pb-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-bold font-mono px-2.5 py-1 bg-indigo-100 text-indigo-800 rounded-lg">
                      Module {m.module_number}
                    </span>
                    {m.source_reference && (
                      <span className="text-[10px] font-medium px-2 py-0.5 bg-slate-100 text-slate-700 border border-slate-200 rounded-md">
                        {m.source_reference}
                      </span>
                    )}
                    <span className={`text-[10px] font-bold px-2 py-0.5 rounded-md border ${
                      (m.confidence_score || 0.95) >= 0.90
                        ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                        : (m.confidence_score || 0.95) >= 0.75
                        ? 'bg-blue-50 text-blue-700 border-blue-200'
                        : 'bg-amber-50 text-amber-700 border-amber-200'
                    }`}>
                      {Math.round((m.confidence_score || 0.95) * 100)}% Conf.
                    </span>
                    <span className="text-[11px] font-semibold px-2.5 py-0.5 bg-emerald-50 text-emerald-700 border border-emerald-200 rounded-lg">
                      {subtopicsCount} Subtopics
                    </span>
                  </div>

                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      disabled={idx === 0}
                      onClick={() => handleMoveModule(idx, 'up')}
                      className="px-2 py-1 text-[10px] font-bold bg-white border border-slate-200 rounded text-slate-600 hover:bg-slate-100 disabled:opacity-30 transition"
                      title="Move Module Up"
                    >
                      ▲
                    </button>
                    <button
                      type="button"
                      disabled={idx === planData.modules.length - 1}
                      onClick={() => handleMoveModule(idx, 'down')}
                      className="px-2 py-1 text-[10px] font-bold bg-white border border-slate-200 rounded text-slate-600 hover:bg-slate-100 disabled:opacity-30 transition"
                      title="Move Module Down"
                    >
                      ▼
                    </button>
                    <button
                      type="button"
                      onClick={() => handleRemoveModule(idx)}
                      className="p-1.5 text-slate-400 hover:text-rose-500 hover:bg-rose-50 rounded-lg transition ml-1"
                      title="Remove Module"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <label className="text-[11px] font-bold text-slate-600 uppercase tracking-wider shrink-0">
                    Topic:
                  </label>
                  <input
                    type="text"
                    value={m.module_name || m.topic || ''}
                    onChange={(e) => {
                      const val = e.target.value;
                      const updated = [...planData.modules];
                      updated[idx] = { ...updated[idx], module_name: val, topic: val };
                      updateField('modules', updated);
                    }}
                    placeholder="Topic Name (e.g. Relational Data Model)"
                    className="flex-1 text-xs font-bold text-slate-800 bg-white border border-slate-200 rounded-xl px-3 py-1.5 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                  />
                </div>

                {m.warnings && m.warnings.length > 0 && (
                  <ul className="space-y-1">
                    {m.warnings.map((w: string, wi: number) => (
                      <li key={wi} className="text-[11px] text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-2 py-1 flex gap-1.5">
                        <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" /> {w}
                      </li>
                    ))}
                  </ul>
                )}
                {(m.co_mapping && m.co_mapping.length > 0) && (
                  <div className="text-[10px] text-slate-500">Mapped COs (from lesson plan): <span className="font-bold text-emerald-700">{m.co_mapping.join(', ')}</span></div>
                )}
                {(() => {
                  const effectiveTopicTree: TopicNode[] = (Array.isArray(m.topic_tree) && m.topic_tree.length > 0)
                    ? m.topic_tree
                    : (Array.isArray(m.subtopics) && m.subtopics.length > 0)
                      ? m.subtopics.map((s: string) => {
                          const cIdx = s.indexOf(':');
                          if (cIdx > 0) {
                            return {
                              topic: s.substring(0, cIdx).trim(),
                              subtopics: s.substring(cIdx + 1).split(',').map((x: string) => x.trim()).filter(Boolean)
                            };
                          }
                          return { topic: s.trim(), subtopics: [] };
                        })
                      : (m.topics && typeof m.topics === 'string' && m.topics.trim().length > 0)
                        ? m.topics.split(/;\s*/).map((s: string) => {
                            const cIdx = s.indexOf(':');
                            if (cIdx > 0) {
                              return {
                                topic: s.substring(0, cIdx).trim(),
                                subtopics: s.substring(cIdx + 1).split(',').map((x: string) => x.trim()).filter(Boolean)
                              };
                            }
                            return { topic: s.trim(), subtopics: [] };
                          }).filter((t: TopicNode) => t.topic.length > 0)
                        : [{ topic: m.module_name || m.topic || `Module ${m.module_number || idx + 1}`, subtopics: [] }];

                  return (
                    <div>
                      <label className="block text-[10px] font-bold uppercase tracking-wider text-slate-600 mb-1">
                        Topics and subtopics ({effectiveTopicTree.length} topics)
                      </label>
                      <TopicTreeEditor
                        tree={effectiveTopicTree}
                        onChange={(tree: TopicNode[]) => {
                          const updated = [...planData.modules];
                          const flat = tree.map((t) => t.topic).filter(Boolean);
                          updated[idx] = { ...updated[idx], topic_tree: tree, topics: topicTreeToText(tree), subtopics: flat, sub_topics: flat };
                          updateField('modules', updated);
                        }}
                      />
                    </div>
                  );
                })()}
              </div>
            );
          })}
        </div>
      </div>

      <LabContentPanel items={planData.lab_content || []} />

      {/* 5. TEXTBOOKS & REFERENCES (IF DETECTED) */}
      {((planData.textbooks && planData.textbooks.length > 0) || (planData.references && planData.references.length > 0)) && (
        <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-4">
          <h3 className="text-sm font-bold text-slate-800 border-b border-slate-100 pb-2 flex items-center gap-2">
            <BookOpen className="w-4 h-4 text-indigo-600" />
            5. Prescribed Textbooks & Reference Materials
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {planData.textbooks && planData.textbooks.length > 0 && (
              <div className="space-y-2">
                <span className="text-[11px] font-bold uppercase tracking-wider text-slate-600 block">
                  Recommended Textbooks ({planData.textbooks.length})
                </span>
                <ul className="space-y-1.5 text-xs text-slate-700 bg-slate-50 p-3 rounded-2xl border border-slate-200">
                  {planData.textbooks.map((tb, idx) => (
                    <li key={idx} className="flex items-start gap-2">
                      <span className="font-mono text-indigo-600 font-bold shrink-0">T{idx + 1}.</span>
                      <span>{tb}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {planData.references && planData.references.length > 0 && (
              <div className="space-y-2">
                <span className="text-[11px] font-bold uppercase tracking-wider text-slate-600 block">
                  Reference Materials ({planData.references.length})
                </span>
                <ul className="space-y-1.5 text-xs text-slate-700 bg-slate-50 p-3 rounded-2xl border border-slate-200">
                  {planData.references.map((rf, idx) => (
                    <li key={idx} className="flex items-start gap-2">
                      <span className="font-mono text-purple-600 font-bold shrink-0">R{idx + 1}.</span>
                      <span>{rf}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>
      )}

      {/* 6. OFFICIAL SAMPLE QUESTIONS (TABLE 6 REFERENCE) */}
      {planData.sample_questions && planData.sample_questions.length > 0 && (
        <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-2">
            <h3 className="text-sm font-bold text-slate-800 flex items-center gap-2">
              <HelpCircle className="w-4 h-4 text-emerald-600" />
              6. Official Course Plan Sample Questions (Table 6 Reference)
            </h3>
            <span className="text-[11px] font-semibold text-emerald-700 bg-emerald-50 px-2.5 py-1 rounded-lg border border-emerald-200">
              {planData.sample_questions.length} Benchmark Questions Detected
            </span>
          </div>
          <div className="text-xs text-slate-500 leading-relaxed">
            These authentic sample questions were extracted directly from Table 6 of your course plan and will be prioritized during examination question paper generation.
          </div>

          <div className="space-y-3">
            {planData.sample_questions.map((sq, idx) => (
              <div key={idx} className="p-3.5 bg-slate-50 border border-slate-200 rounded-2xl flex items-start justify-between gap-3">
                <div className="space-y-1 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="text-[10px] font-bold font-mono px-2 py-0.5 bg-slate-200 text-slate-800 rounded">
                      Q{sq.question_number || idx + 1}
                    </span>
                    <span className="text-[10px] font-bold px-2 py-0.5 bg-indigo-100 text-indigo-800 rounded">
                      Module {sq.module_number || 1}
                    </span>
                    <span className="text-[10px] font-bold px-2 py-0.5 bg-purple-100 text-purple-800 rounded">
                      {sq.marks || 10} Marks
                    </span>
                    <span className="text-[10px] font-bold px-2 py-0.5 bg-emerald-100 text-emerald-800 rounded">
                      {sq.co_level || 'CO1'}
                    </span>
                    <span className="text-[10px] font-bold px-2 py-0.5 bg-amber-100 text-amber-800 rounded">
                      {bloomLabel(sq.bloom_level, 'L2 Understand')}
                    </span>
                  </div>
                  <p className="text-xs font-semibold text-slate-800 pt-1 leading-relaxed">
                    {sq.question_text}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Explicit faculty confirmation */}
      <label className="flex items-start gap-3 p-4 bg-indigo-50 border border-indigo-200 rounded-2xl text-xs text-indigo-900 cursor-pointer" data-testid="confirm-syllabus">
        <input type="checkbox" className="mt-0.5" checked={reviewed} onChange={(e) => setReviewed(e.target.checked)} />
        <span>
          I have reviewed the course details, Course Outcomes, modules, topics and subtopics against the original document.
          This confirmed structure becomes the syllabus used for question generation. The uploaded file is kept unchanged.
          {blockingErrors && <span className="block mt-1 font-bold text-rose-700">At least one Course Outcome and one module are needed before you can confirm.</span>}
        </span>
      </label>

      {confirmError && (
        <div className="p-3 bg-rose-50 border border-rose-200 rounded-2xl text-xs text-rose-800">{confirmError}</div>
      )}

      {/* Action Buttons */}
      <div className="flex justify-between items-center pt-2">
        <button
          type="button"
          onClick={onBack}
          className="flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold text-slate-600 bg-slate-100 hover:bg-slate-200 transition"
        >
          <ArrowLeft className="w-4 h-4" /> Back to Upload
        </button>

        <button
          type="button"
          onClick={onConfirm}
          disabled={!reviewed || blockingErrors}
          className="flex items-center gap-2 px-6 py-3 bg-emerald-600 hover:bg-emerald-700 disabled:bg-slate-300 disabled:shadow-none text-white font-bold text-xs rounded-xl shadow-md shadow-emerald-200 transition"
        >
          <span>Confirm Syllabus & Select Modules</span>
          <ArrowRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};
