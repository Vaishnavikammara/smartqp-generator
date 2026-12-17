import React, { useState } from 'react';
import { apiClient } from '../../api/client';
import {
  CheckSquare, Square, UploadCloud, FileText, ChevronDown,
  ChevronUp, Edit3, ArrowRight, ArrowLeft, Check, AlertCircle,
  Loader2, Plus, Trash2, CheckCircle2, Sparkles, BookOpen,
  FileCheck, HelpCircle, Layers, FileCode
} from 'lucide-react';

export interface ModuleItem {
  id?: number;
  module_number: number;
  module_name: string;
  topics: string;
  extracted_text: string;
  is_included: boolean;
  additional_materials?: string[];
  supporting_file?: File;
  topic_tree?: { topic: string; subtopics: string[] }[];
  co_mapping?: string[];
}

interface Step3Props {
  modules: ModuleItem[];
  onChangeModules: (updated: ModuleItem[]) => void;
  subjectId: number | null;
  onNext: () => void;
  onBack: () => void;
}

export const Step3ModuleSelection: React.FC<Step3Props> = ({
  modules,
  onChangeModules,
  subjectId,
  onNext,
  onBack,
}) => {
  // Option A: Course Plan Only vs Option B: Course Plan + Course Materials
  const [generationMode, setGenerationMode] = useState<'A' | 'B'>('B');
  const [expandedModule, setExpandedModule] = useState<number | null>(null);
  const [uploadingForModule, setUploadingForModule] = useState<number | null>(null);
  const [uploadSuccessMsg, setUploadSuccessMsg] = useState<{ [key: number]: string }>({});
  const [error, setError] = useState('');

  // Normalize module numbering and ensure strictly max 5 modules
  const currentModules = modules.slice(0, 5);

  const handleSelectAll = (select: boolean) => {
    onChangeModules(currentModules.map((m) => ({ ...m, is_included: select })));
  };

  const handleToggleModule = (index: number) => {
    const updated = [...currentModules];
    updated[index].is_included = !updated[index].is_included;
    onChangeModules(updated);
  };

  const handleTextChange = (index: number, newText: string) => {
    const updated = [...currentModules];
    updated[index].extracted_text = newText;
    onChangeModules(updated);
  };

  const handleNameChange = (index: number, newName: string) => {
    const updated = [...currentModules];
    updated[index].module_name = newName;
    onChangeModules(updated);
  };

  const handleTopicsChange = (index: number, newTopics: string) => {
    const updated = [...currentModules];
    updated[index].topics = newTopics;
    onChangeModules(updated);
  };

  // Add a module (strictly max 5 modules)
  const handleAddModule = () => {
    if (currentModules.length >= 5) {
      setError('A maximum of 5 modules is allowed per examination course plan.');
      return;
    }
    const nextNum = currentModules.length + 1;
    const newModule: ModuleItem = {
      module_number: nextNum,
      module_name: `Module ${nextNum}`,
      topics: '',
      extracted_text: '',
      is_included: true,
      additional_materials: [],
    };
    onChangeModules([...currentModules, newModule]);
    setExpandedModule(currentModules.length);
  };

  // Remove a module
  const handleRemoveModule = (index: number) => {
    if (currentModules.length <= 1) {
      setError('You must keep at least one module in the course plan.');
      return;
    }
    const filtered = currentModules.filter((_, idx) => idx !== index);
    const renumbered = filtered.map((m, idx) => ({
      ...m,
      module_number: idx + 1,
    }));
    onChangeModules(renumbered);
  };

  // Direct upload of module document (PDF, DOC, DOCX, PPT, PPTX, TXT)
  const handleUploadModuleDocument = async (index: number, file: File) => {
    const mod = currentModules[index];
    setUploadingForModule(index);
    setError('');

    try {
      const formData = new FormData();
      formData.append('file', file);
      if (mod.id) {
        formData.append('module_id', String(mod.id));
      }

      // Call dedicated module parser endpoint
      const res = await apiClient.parseModuleFile(formData);

      const updated = [...currentModules];
      const existingText = updated[index].extracted_text.trim();
      updated[index].extracted_text = existingText
        ? `${existingText}\n\n--- Uploaded Document: ${res.data.filename} ---\n${res.data.extracted_text}`
        : res.data.extracted_text;

      const existingTopics = updated[index].topics.trim();
      updated[index].topics = existingTopics
        ? `${existingTopics}; ${res.data.topics}`
        : res.data.topics;

      const mats = updated[index].additional_materials || [];
      if (!mats.includes(res.data.filename)) {
        updated[index].additional_materials = [...mats, res.data.filename];
      }

      // Ensure module is included
      updated[index].is_included = true;

      onChangeModules(updated);
      setUploadSuccessMsg((prev) => ({
        ...prev,
        [index]: `✓ Loaded "${res.data.filename}": ${res.data.word_count.toLocaleString()} words extracted, technical topics identified! Questions will be synthesized according to this document.`
      }));
      setExpandedModule(index);
    } catch (err: any) {
      setError(err.response?.data?.detail || `Failed to process document for Module ${mod.module_number}.`);
    } finally {
      setUploadingForModule(null);
    }
  };

  const handleProceed = () => {
    setError('');
    const included = currentModules.filter((m) => m.is_included);
    if (included.length === 0) {
      setError('Please select at least one module to generate question papers.');
      return;
    }

    const withoutContent = included.filter(
      (m) => !m.extracted_text.trim() && !m.topics.trim() && (!m.additional_materials || m.additional_materials.length === 0)
    );
    if (withoutContent.length > 0) {
      setError(`Module ${withoutContent[0].module_number} ("${withoutContent[0].module_name}") has insufficient content. Please upload a document (PDF, DOC, DOCX, PPT) or type in syllabus topics.`);
      return;
    }

    onNext();
  };

  const selectedCount = currentModules.filter((m) => m.is_included).length;

  return (
    <div className="space-y-6 animate-fade-in">
      {error && (
        <div className="p-4 bg-rose-50 border border-rose-200 rounded-2xl text-xs font-semibold text-rose-700 flex items-start gap-3 shadow-xs">
          <AlertCircle className="w-5 h-5 text-rose-500 shrink-0 mt-0.5" />
          <div className="flex-1">{error}</div>
        </div>
      )}

      {/* Mode Selection Banner (Option A vs Option B) */}
      <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-4">
        <div>
          <h3 className="text-sm font-bold text-slate-800">
            Generation Mode
          </h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Choose whether to generate solely from the course plan or augment with module-specific documents.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {/* Option A */}
          <div
            onClick={() => setGenerationMode('A')}
            className={`cursor-pointer p-4 rounded-2xl border-2 transition relative flex items-start gap-3.5 ${
              generationMode === 'A'
                ? 'border-indigo-600 bg-indigo-50/40 shadow-xs'
                : 'border-slate-200 hover:border-slate-300 bg-white'
            }`}
          >
            <div className={`w-5 h-5 rounded-full border flex items-center justify-center shrink-0 mt-0.5 ${
              generationMode === 'A' ? 'border-indigo-600 bg-indigo-600 text-white' : 'border-slate-300'
            }`}>
              {generationMode === 'A' && <div className="w-2 h-2 rounded-full bg-white" />}
            </div>
            <div>
              <h4 className="text-xs font-bold text-slate-900">
                Option A: Course Plan Only
              </h4>
              <p className="text-[11px] text-slate-500 mt-1 leading-relaxed">
                The AI synthesizes questions strictly from the syllabus topics and textual outline extracted from the uploaded course plan.
              </p>
            </div>
          </div>

          {/* Option B */}
          <div
            onClick={() => setGenerationMode('B')}
            className={`cursor-pointer p-4 rounded-2xl border-2 transition relative flex items-start gap-3.5 ${
              generationMode === 'B'
                ? 'border-indigo-600 bg-indigo-50/40 shadow-xs'
                : 'border-slate-200 hover:border-slate-300 bg-white'
            }`}
          >
            <div className={`w-5 h-5 rounded-full border flex items-center justify-center shrink-0 mt-0.5 ${
              generationMode === 'B' ? 'border-indigo-600 bg-indigo-600 text-white' : 'border-slate-300'
            }`}>
              {generationMode === 'B' && <div className="w-2 h-2 rounded-full bg-white" />}
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h4 className="text-xs font-bold text-slate-900">
                  Option B: Course Plan + Course Materials
                </h4>
                <span className="text-[10px] font-bold px-2 py-0.5 bg-emerald-100 text-emerald-800 rounded-full">
                  Recommended
                </span>
              </div>
              <p className="text-[11px] text-slate-500 mt-1 leading-relaxed">
                Upload lecture slides (PPT/PPTX), Word docs (DOC/DOCX), notes (PDF), or unit files for individual modules to enrich question synthesis according to that document.
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Main Module Selection & Document Upload Card */}
      <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-4 border-b border-slate-100 gap-3">
          <div>
            <div className="flex items-center gap-2">
              <BookOpen className="w-5 h-5 text-indigo-600" />
              <h3 className="text-base font-bold text-slate-900">
                Module Selection ({selectedCount} of {currentModules.length} Included)
              </h3>
              <span className="text-xs font-bold px-2.5 py-0.5 bg-indigo-50 text-indigo-700 border border-indigo-200 rounded-full">
                {currentModules.length} of max 5 modules
              </span>
            </div>
            <p className="text-xs text-slate-500 mt-1">
              Select modules to be tested in this examination paper. You can upload module documents in <strong className="text-slate-700">PDF, DOC, DOCX, PPT, PPTX, or TXT</strong> format to generate questions according to each document.
            </p>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => handleSelectAll(true)}
              className="px-3 py-1.5 bg-slate-100 hover:bg-slate-200 rounded-xl text-xs font-semibold text-slate-700 transition"
            >
              Select All
            </button>
            <button
              type="button"
              onClick={() => handleSelectAll(false)}
              className="px-3 py-1.5 bg-slate-100 hover:bg-slate-200 rounded-xl text-xs font-semibold text-slate-700 transition"
            >
              Deselect All
            </button>
            {currentModules.length < 5 && (
              <button
                type="button"
                onClick={handleAddModule}
                className="px-3.5 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-bold flex items-center gap-1.5 shadow-sm transition"
              >
                <Plus className="w-3.5 h-3.5" />
                <span>Add Module ({currentModules.length}/5)</span>
              </button>
            )}
          </div>
        </div>

        {/* List of Modules */}
        <div className="space-y-4">
          {currentModules.map((m, idx) => {
            const isExpanded = expandedModule === idx || generationMode === 'B';
            const isUploading = uploadingForModule === idx;
            const successMsg = uploadSuccessMsg[idx];
            const hasMaterial = m.additional_materials && m.additional_materials.length > 0;

            return (
              <div
                key={idx}
                className={`border rounded-2xl transition overflow-hidden ${
                  m.is_included
                    ? 'border-indigo-200 bg-white shadow-xs'
                    : 'border-slate-200 bg-slate-50/70 opacity-60'
                }`}
              >
                {/* Module Bar */}
                <div className="p-4 flex flex-col md:flex-row md:items-center justify-between gap-3 bg-white">
                  {/* Left: Checkbox & Name */}
                  <div className="flex items-center gap-3.5 flex-1 min-w-0">
                    <button
                      type="button"
                      onClick={() => handleToggleModule(idx)}
                      className="text-indigo-600 focus:outline-none shrink-0"
                      title={m.is_included ? 'Exclude module' : 'Include module'}
                    >
                      {m.is_included ? (
                        <CheckSquare className="w-5 h-5 text-indigo-600" />
                      ) : (
                        <Square className="w-5 h-5 text-slate-400" />
                      )}
                    </button>

                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-0.5">
                        <span className="font-mono text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 bg-indigo-100/70 text-indigo-800 rounded">
                          Module {m.module_number}
                        </span>
                        {hasMaterial && (
                          <span className="text-[10px] font-bold px-2 py-0.5 bg-emerald-50 text-emerald-700 border border-emerald-200 rounded-full flex items-center gap-1">
                            <Sparkles className="w-2.5 h-2.5 text-emerald-600" />
                            {m.additional_materials!.length} Document(s) Attached
                          </span>
                        )}
                      </div>
                      <input
                        type="text"
                        value={m.module_name}
                        onChange={(e) => handleNameChange(idx, e.target.value)}
                        placeholder={`Module ${m.module_number} Title...`}
                        className="font-bold text-xs text-slate-900 bg-transparent border-b border-transparent hover:border-slate-300 focus:border-indigo-500 focus:outline-none w-full truncate py-0.5"
                      />
                    </div>
                  </div>

                  {/* Right: Direct File Upload Action */}
                  <div className="flex items-center gap-2.5 shrink-0 ml-8 md:ml-0">
                    {/* Upload Module Document Button */}
                    <label className={`cursor-pointer inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border text-xs font-bold transition shadow-xs ${
                      isUploading
                        ? 'bg-indigo-50 text-indigo-400 border-indigo-200 cursor-not-allowed'
                        : 'bg-indigo-600 hover:bg-indigo-700 text-white border-transparent'
                    }`}>
                      {isUploading ? (
                        <>
                          <Loader2 className="w-3.5 h-3.5 animate-spin text-white" />
                          <span>Parsing File...</span>
                        </>
                      ) : (
                        <>
                          <UploadCloud className="w-3.5 h-3.5 text-white" />
                          <span>Upload Module Document</span>
                        </>
                      )}
                      <input
                        type="file"
                        accept=".pdf,.doc,.docx,.ppt,.pptx,.txt,.md"
                        className="hidden"
                        disabled={isUploading}
                        onChange={(e) => {
                          if (e.target.files && e.target.files[0]) {
                            handleUploadModuleDocument(idx, e.target.files[0]);
                          }
                        }}
                      />
                    </label>

                    {/* Collapse / Expand Button */}
                    <button
                      type="button"
                      onClick={() => setExpandedModule(expandedModule === idx ? null : idx)}
                      className="p-1.5 text-slate-400 hover:text-slate-700 hover:bg-slate-100 rounded-lg transition"
                      title={isExpanded ? 'Collapse' : 'Expand topics and file dropzone'}
                    >
                      {isExpanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                    </button>

                    {/* Delete Module button */}
                    {currentModules.length > 1 && (
                      <button
                        type="button"
                        onClick={() => handleRemoveModule(idx)}
                        className="p-1.5 text-slate-300 hover:text-rose-500 hover:bg-rose-50 rounded-lg transition"
                        title="Remove module"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    )}
                  </div>
                </div>

                {/* Upload Success Alert */}
                {successMsg && (
                  <div className="mx-4 mb-2 p-2.5 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl text-[11px] font-semibold flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                    <span>{successMsg}</span>
                  </div>
                )}

                {/* Expanded Drawer: Dropzone, Format Support & Topics */}
                {isExpanded && (
                  <div className="px-5 pb-5 pt-3 border-t border-slate-100 space-y-4 text-xs bg-slate-50/60 rounded-b-2xl">
                    {/* Big Drag-and-Drop Upload Area */}
                    <div className="bg-white border-2 border-dashed border-indigo-200 hover:border-indigo-400 rounded-2xl p-4 text-center transition">
                      <div className="flex flex-col items-center justify-center gap-1.5">
                        <div className="w-10 h-10 rounded-xl bg-indigo-50 border border-indigo-100 flex items-center justify-center text-indigo-600 mb-1">
                          <UploadCloud className="w-5 h-5" />
                        </div>
                        <div className="font-bold text-xs text-slate-800">
                          Upload Module {m.module_number} Material in Any Format
                        </div>
                        <p className="text-[11px] text-slate-500 max-w-md">
                          Upload lecture slides, course units, notes, or sample papers in <strong>PDF, DOC, DOCX, PPT, PPTX, or TXT</strong> format. Questions will be generated according to this file.
                        </p>

                        <div className="flex flex-wrap items-center justify-center gap-1.5 my-2">
                          <span className="text-[10px] font-bold px-2 py-0.5 bg-rose-50 text-rose-700 border border-rose-200 rounded">
                            PDF (.pdf)
                          </span>
                          <span className="text-[10px] font-bold px-2 py-0.5 bg-blue-50 text-blue-700 border border-blue-200 rounded">
                            Word (.docx, .doc)
                          </span>
                          <span className="text-[10px] font-bold px-2 py-0.5 bg-amber-50 text-amber-700 border border-amber-200 rounded">
                            PowerPoint (.pptx, .ppt)
                          </span>
                          <span className="text-[10px] font-bold px-2 py-0.5 bg-slate-100 text-slate-700 border border-slate-200 rounded">
                            Text (.txt, .md)
                          </span>
                        </div>

                        <label className={`cursor-pointer inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold transition shadow-xs ${
                          isUploading
                            ? 'bg-indigo-100 text-indigo-400 cursor-not-allowed'
                            : 'bg-indigo-50 hover:bg-indigo-100 text-indigo-700 border border-indigo-200 hover:border-indigo-300'
                        }`}>
                          {isUploading ? (
                            <>
                              <Loader2 className="w-4 h-4 animate-spin text-indigo-600" />
                              <span>Processing Document...</span>
                            </>
                          ) : (
                            <>
                              <UploadCloud className="w-4 h-4 text-indigo-600" />
                              <span>Browse File to Upload for Module {m.module_number}</span>
                            </>
                          )}
                          <input
                            type="file"
                            accept=".pdf,.doc,.docx,.ppt,.pptx,.txt,.md"
                            className="hidden"
                            disabled={isUploading}
                            onChange={(e) => {
                              if (e.target.files && e.target.files[0]) {
                                handleUploadModuleDocument(idx, e.target.files[0]);
                              }
                            }}
                          />
                        </label>
                      </div>
                    </div>

                    {/* Attached Documents List */}
                    {hasMaterial && (
                      <div className="bg-emerald-50/70 border border-emerald-200 rounded-2xl p-3">
                        <div className="text-[11px] font-bold text-emerald-900 mb-1 flex items-center gap-1.5">
                          <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                          <span>Attached Documents for this Module:</span>
                        </div>
                        <ul className="text-[11px] text-emerald-800 space-y-1 ml-5 list-disc">
                          {m.additional_materials!.map((mat, mIdx) => (
                            <li key={mIdx} className="font-mono font-medium">
                              {mat}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {/* Identified Syllabus Topics */}
                    <div>
                      <div className="flex items-center justify-between mb-1">
                        <span className="text-[10px] font-bold uppercase text-slate-500 tracking-wider">
                          Identified Syllabus Topics (Used for Question Synthesis)
                        </span>
                      </div>
                      <textarea
                        rows={2}
                        value={m.topics}
                        onChange={(e) => handleTopicsChange(idx, e.target.value)}
                        placeholder="Topics for this module (e.g. MapReduce architecture, Mapper and Reducer, weather dataset processing)..."
                        className="w-full text-xs text-slate-800 bg-white border border-slate-200 rounded-xl p-2.5 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                      />
                    </div>

                    {/* Extracted Syllabus / Document Text */}
                    <div>
                      <div className="flex items-center justify-between mb-1">
                        <span className="text-[10px] font-bold uppercase text-slate-500 tracking-wider">
                          Extracted Document Text & Syllabus Grounding Context
                        </span>
                      </div>
                      <textarea
                        rows={3}
                        value={m.extracted_text}
                        onChange={(e) => handleTextChange(idx, e.target.value)}
                        placeholder="Raw syllabus text or content extracted from uploaded files..."
                        className="w-full text-xs text-slate-800 font-mono bg-white border border-slate-200 rounded-xl p-2.5 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                      />
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Navigation Buttons */}
      <div className="flex items-center justify-between pt-2">
        <button
          type="button"
          onClick={onBack}
          className="px-5 py-2.5 border border-slate-200 rounded-2xl text-xs font-bold text-slate-600 hover:bg-slate-50 flex items-center gap-2 transition"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back to Course Details</span>
        </button>

        <button
          type="button"
          onClick={handleProceed}
          className="px-6 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-2xl text-xs font-bold flex items-center gap-2 shadow-sm transition"
        >
          <span>Continue to Exam Configuration</span>
          <ArrowRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};
