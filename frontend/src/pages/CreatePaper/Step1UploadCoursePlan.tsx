import React, { useState } from 'react';
import { apiClient } from '../../api/client';
import { ExtractedCoursePlan, SubjectCoursePlan } from '../../types';
import {
  UploadCloud, FileText, Loader2, Sparkles, AlertCircle,
  CheckCircle2, ArrowRight, BookOpen, RefreshCw
} from 'lucide-react';

interface Step1UploadProps {
  onPlanExtracted: (plan: ExtractedCoursePlan) => void;
  savedSubjects: SubjectCoursePlan[];
  onSelectExistingPlan: (subject: SubjectCoursePlan) => void;
}

export const Step1UploadCoursePlan: React.FC<Step1UploadProps> = ({
  onPlanExtracted,
  savedSubjects,
  onSelectExistingPlan,
}) => {
  const [file, setFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState('');
  const [isDragging, setIsDragging] = useState(false);

  const handleFileChange = (selectedFile: File) => {
    setError('');
    const ext = selectedFile.name.split('.').pop()?.toLowerCase();
    const allowed = ['pdf', 'docx', 'doc', 'pptx', 'ppt', 'txt'];
    if (!ext || !allowed.includes(ext)) {
      setError(`Unsupported file format '.${ext}'. Please upload PDF, DOCX, DOC, PPTX, PPT, or TXT.`);
      return;
    }
    setFile(selectedFile);
  };

  const handleProcessFile = async () => {
    if (!file) {
      setError('Please choose a course plan document to upload.');
      return;
    }

    setIsUploading(true);
    setError('');

    try {
      const formData = new FormData();
      formData.append('file', file);
      const res = await apiClient.parseCoursePlan(formData);
      onPlanExtracted(res.data);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to extract syllabus and academic details from the course plan.');
    } finally {
      setIsUploading(false);
    }
  };

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => {
    setIsDragging(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileChange(e.dataTransfer.files[0]);
    }
  };

  return (
    <div className="space-y-6">
      {/* Existing Course Plans Quick-Select */}
      {savedSubjects.length > 0 && (
        <div className="bg-indigo-50/70 border border-indigo-100 rounded-2xl p-4">
          <div className="flex items-center gap-2 text-indigo-900 font-bold text-xs mb-2">
            <BookOpen className="w-4 h-4" />
            <span>Quick Fill from Previously Saved Course Plans:</span>
          </div>
          <div className="flex flex-wrap gap-2">
            {savedSubjects.map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => onSelectExistingPlan(s)}
                className="px-3 py-1.5 bg-white border border-indigo-200 text-indigo-700 hover:bg-indigo-100/70 rounded-xl text-xs font-semibold shadow-2xs transition"
              >
                {s.subject_name} ({s.subject_code || s.course_name})
              </button>
            ))}
          </div>
        </div>
      )}

      {error && (
        <div className="p-3.5 bg-rose-50 border border-rose-200 rounded-xl text-xs font-semibold text-rose-700 flex items-start gap-2.5">
          <AlertCircle className="w-4 h-4 text-rose-500 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {/* Upload Drag & Drop Box */}
      <div
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className={`border-2 border-dashed rounded-3xl p-8 text-center transition ${
          isDragging
            ? 'border-indigo-500 bg-indigo-50/60'
            : file
            ? 'border-emerald-400 bg-emerald-50/20'
            : 'border-slate-300 hover:border-indigo-400 bg-slate-50/50'
        }`}
      >
        <div className="max-w-md mx-auto space-y-4">
          <div className="w-16 h-16 rounded-2xl bg-indigo-100 text-indigo-600 flex items-center justify-center mx-auto shadow-inner">
            <UploadCloud className="w-8 h-8" />
          </div>

          <div>
            <h3 className="text-base font-bold text-slate-800">
              Upload Official Course Plan / Syllabus
            </h3>
            <p className="text-xs text-slate-500 mt-1">
              Supports <span className="font-semibold text-slate-700">PDF, DOCX, DOC, PPTX, PPT, TXT</span> documents.
              Optical Character Recognition (OCR) is automatically applied for scanned files.
            </p>
          </div>

          <label className="inline-block cursor-pointer">
            <span className="px-5 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-xs rounded-xl shadow-md shadow-indigo-200 transition">
              Select Course Plan File
            </span>
            <input
              type="file"
              accept=".pdf,.docx,.doc,.pptx,.ppt,.txt"
              className="hidden"
              onChange={(e) => {
                if (e.target.files && e.target.files[0]) {
                  handleFileChange(e.target.files[0]);
                }
              }}
            />
          </label>

          {file && (
            <div className="p-3.5 bg-white border border-slate-200 rounded-2xl flex items-center justify-between text-left shadow-xs">
              <div className="flex items-center gap-3 truncate">
                <FileText className="w-5 h-5 text-indigo-600 shrink-0" />
                <div className="truncate">
                  <p className="text-xs font-bold text-slate-800 truncate">{file.name}</p>
                  <p className="text-[10px] text-slate-400">{(file.size / (1024 * 1024)).toFixed(2)} MB</p>
                </div>
              </div>
              <span className="text-[10px] font-bold text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded-full border border-emerald-200">
                Ready to Parse
              </span>
            </div>
          )}
        </div>
      </div>

      {/* Feature notice */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
        <div className="p-3.5 bg-white border border-slate-200/80 rounded-2xl">
          <div className="font-bold text-slate-800 mb-0.5">Automated Extraction</div>
          <div className="text-slate-500 text-[11px]">Identifies course name, code, L-T-P-C credits, and semester.</div>
        </div>
        <div className="p-3.5 bg-white border border-slate-200/80 rounded-2xl">
          <div className="font-bold text-slate-800 mb-0.5">Module Partitioning</div>
          <div className="text-slate-500 text-[11px]">Splits content into modules, topics, and Bloom levels.</div>
        </div>
        <div className="p-3.5 bg-white border border-slate-200/80 rounded-2xl">
          <div className="font-bold text-slate-800 mb-0.5">Editable Review</div>
          <div className="text-slate-500 text-[11px]">Correct any field or add missing details before proceeding.</div>
        </div>
      </div>

      <div className="flex justify-end pt-2">
        <button
          type="button"
          onClick={handleProcessFile}
          disabled={!file || isUploading}
          className="flex items-center gap-2 px-6 py-3 bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-xs rounded-xl shadow-md shadow-indigo-200 transition disabled:opacity-50"
        >
          {isUploading ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>Parsing Syllabus & Metadata...</span>
            </>
          ) : (
            <>
              <span>Extract Course Details</span>
              <ArrowRight className="w-4 h-4" />
            </>
          )}
        </button>
      </div>
    </div>
  );
};
