import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiClient } from '../../api/client';
import { useFeatures } from '../../utils/features';
import {
  Clock, Search, Filter, RefreshCw, Eye, ArrowRight,
  Loader2, AlertTriangle, CheckCircle2, ChevronRight, FileText, BarChart3
} from 'lucide-react';

interface PendingPaper {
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
  latest_revision_id?: number | null;
  latest_revision_version?: number | null;
  latest_shap_report?: { id: number; predicted_score: number; revision_version?: number | null; is_current: boolean } | null;
}

export const PendingSubmissions: React.FC = () => {
  const [papers, setPapers] = useState<PendingPaper[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const [statusTab, setStatusTab] = useState<string>('ALL');
  const [search, setSearch] = useState('');
  const [shapBusy, setShapBusy] = useState<number | null>(null);
  const navigate = useNavigate();
  const shapOn = !!useFeatures()?.shap_analysis;   // SHAP can be switched off on the server

  const generateShap = async (paperId: number) => {
    setShapBusy(paperId);
    setError('');
    try {
      const res = await apiClient.generateShapAnalysis(paperId);
      navigate(`/moderator/shap-reports/${res.data.report_id}`);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'SHAP analysis could not be generated for this paper.');
    } finally {
      setShapBusy(null);
    }
  };

  const fetchPapers = async (tab: string) => {
    setIsLoading(true);
    setError('');
    try {
      const statusParam = tab === 'ALL' ? undefined : tab;
      const res = await apiClient.getPendingPapers(statusParam);
      setPapers(res.data);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to fetch pending submissions.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchPapers(statusTab);
  }, [statusTab]);

  const filteredPapers = papers.filter((p) => {
    if (!search.trim()) return true;
    const term = search.toLowerCase();
    return (
      p.title.toLowerCase().includes(term) ||
      p.subject_name.toLowerCase().includes(term) ||
      (p.course_code && p.course_code.toLowerCase().includes(term)) ||
      (p.faculty_name && p.faculty_name.toLowerCase().includes(term)) ||
      (p.department && p.department.toLowerCase().includes(term))
    );
  });

  const getStatusBadge = (status: string) => {
    const s = (status || '').toUpperCase();
    switch (s) {
      case 'SUBMITTED':
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-amber-500/20 text-amber-300 border border-amber-500/30">⏳ Newly Submitted</span>;
      case 'UNDER_REVIEW':
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-blue-500/20 text-blue-300 border border-blue-500/30">🔍 Under Review</span>;
      case 'CHANGES_REQUESTED':
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-orange-500/20 text-orange-300 border border-orange-500/30">⚠️ Changes Requested</span>;
      case 'RESUBMITTED':
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-purple-500/20 text-purple-300 border border-purple-500/30">🔄 Resubmitted Revision</span>;
      case 'APPROVED':
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">✅ Approved</span>;
      default:
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-slate-700 text-slate-300">{status}</span>;
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 bg-slate-900/90 border border-slate-800 p-6 rounded-3xl shadow-xl">
        <div>
          <h1 className="text-2xl font-black text-white tracking-tight flex items-center gap-2">
            <Clock className="w-6 h-6 text-teal-400" />
            <span>Pending Question Paper Submissions</span>
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Browse and review faculty submissions awaiting syllabus alignment inspection and examination paper sign-off.
          </p>
        </div>

        <button
          onClick={() => fetchPapers(statusTab)}
          disabled={isLoading}
          className="flex items-center gap-2 px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 rounded-xl text-xs font-semibold self-start sm:self-auto transition"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
          <span>Refresh Queue</span>
        </button>
      </div>

      {/* Filter Tabs & Search Bar */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3 bg-slate-900/60 border border-slate-800 p-3 rounded-2xl">
        <div className="flex items-center gap-1.5 overflow-x-auto text-xs font-bold">
          <button
            onClick={() => setStatusTab('ALL')}
            className={`px-3 py-1.5 rounded-xl transition ${
              statusTab === 'ALL'
                ? 'bg-teal-500 text-slate-950 font-black shadow-xs'
                : 'text-slate-400 hover:text-white hover:bg-slate-800'
            }`}
          >
            All Pending ({papers.length})
          </button>
          <button
            onClick={() => setStatusTab('SUBMITTED')}
            className={`px-3 py-1.5 rounded-xl transition ${
              statusTab === 'SUBMITTED'
                ? 'bg-amber-400 text-slate-950 font-black shadow-xs'
                : 'text-amber-400/80 hover:text-amber-300 hover:bg-slate-800'
            }`}
          >
            Newly Submitted
          </button>
          <button
            onClick={() => setStatusTab('RESUBMITTED')}
            className={`px-3 py-1.5 rounded-xl transition ${
              statusTab === 'RESUBMITTED'
                ? 'bg-purple-400 text-slate-950 font-black shadow-xs'
                : 'text-purple-300 hover:text-purple-200 hover:bg-slate-800'
            }`}
          >
            Resubmitted
          </button>
          <button
            onClick={() => setStatusTab('UNDER_REVIEW')}
            className={`px-3 py-1.5 rounded-xl transition ${
              statusTab === 'UNDER_REVIEW'
                ? 'bg-blue-400 text-slate-950 font-black shadow-xs'
                : 'text-blue-300 hover:text-blue-200 hover:bg-slate-800'
            }`}
          >
            Under Review
          </button>
          <button
            onClick={() => setStatusTab('CHANGES_REQUESTED')}
            className={`px-3 py-1.5 rounded-xl transition ${
              statusTab === 'CHANGES_REQUESTED'
                ? 'bg-orange-400 text-slate-950 font-black shadow-xs'
                : 'text-orange-300 hover:text-orange-200 hover:bg-slate-800'
            }`}
          >
            Changes Requested
          </button>
        </div>

        {/* Search */}
        <div className="relative min-w-[260px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by title, course, or faculty..."
            className="w-full pl-9 pr-3 py-1.5 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-teal-500"
          />
        </div>
      </div>

      {error && (
        <div className="p-4 bg-rose-500/20 border border-rose-500/40 rounded-2xl text-xs font-semibold text-rose-300">
          {error}
        </div>
      )}

      {/* Main Table */}
      <div className="bg-slate-900/90 border border-slate-800 rounded-3xl p-6 shadow-xl">
        {isLoading ? (
          <div className="flex items-center justify-center py-16 text-teal-400">
            <Loader2 className="w-8 h-8 animate-spin mr-3" />
            <span className="text-sm font-semibold">Loading submissions...</span>
          </div>
        ) : filteredPapers.length === 0 ? (
          <div className="text-center py-16 text-slate-500 border border-dashed border-slate-800 rounded-2xl">
            <Clock className="w-12 h-12 text-slate-600 mx-auto mb-2" />
            <p className="text-base font-semibold text-slate-400">No submissions matching current criteria</p>
            <p className="text-xs text-slate-500 mt-1">There are no faculty question papers awaiting review in this category.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-800/70 text-slate-400 font-bold uppercase tracking-wider border-b border-slate-700/60">
                <tr>
                  <th className="py-3 px-3">S.No.</th>
                  <th className="py-3 px-3">Question Paper Title</th>
                  <th className="py-3 px-3">Course & Code</th>
                  <th className="py-3 px-3">Department</th>
                  <th className="py-3 px-3">Faculty Member</th>
                  <th className="py-3 px-3 text-center">Marks / Sets</th>
                  <th className="py-3 px-3 text-center">Version</th>
                  <th className="py-3 px-3">Current Status</th>
                  <th className="py-3 px-3">Submitted</th>
                  <th className="py-3 px-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-medium">
                {filteredPapers.map((p, idx) => (
                  <tr key={p.id} className="hover:bg-slate-800/40 transition">
                    <td className="py-3.5 px-3 font-mono text-slate-400">{idx + 1}</td>
                    <td className="py-3.5 px-3 max-w-[200px]">
                      <p className="font-bold text-white truncate" title={p.title}>{p.title}</p>
                      {p.moderator_comments && (
                        <p className="text-[10px] text-orange-300/80 truncate mt-0.5" title={p.moderator_comments}>
                          Last note: {p.moderator_comments}
                        </p>
                      )}
                    </td>
                    <td className="py-3.5 px-3 max-w-[170px]">
                      <p className="font-semibold text-slate-200 truncate">{p.course_name || p.subject_name}</p>
                      <p className="text-[10px] text-teal-400 font-mono">{p.course_code || 'CODE-N/A'}</p>
                    </td>
                    <td className="py-3.5 px-3 text-slate-400 text-[11px] truncate max-w-[130px]">{p.department}</td>
                    <td className="py-3.5 px-3">
                      <p className="text-slate-200 font-semibold">{p.faculty_name}</p>
                      <p className="text-[10px] text-slate-500 font-mono">{p.faculty_email}</p>
                    </td>
                    <td className="py-3.5 px-3 text-center">
                      <span className="font-mono text-teal-300 font-bold">{p.total_marks}M</span>
                      <span className="text-slate-500 text-[10px] block">({p.num_sets} sets)</span>
                    </td>
                    <td className="py-3.5 px-3 text-center">
                      <span className="px-2 py-0.5 rounded-md text-[10px] font-mono font-bold bg-slate-800 text-teal-300 border border-slate-700">
                        v{p.revision_count || 1}
                      </span>
                    </td>
                    <td className="py-3.5 px-3">{getStatusBadge(p.current_status)}</td>
                    <td className="py-3.5 px-3 text-slate-400 font-mono text-[11px]">
                      {new Date(p.submitted_at).toLocaleDateString()}
                    </td>
                    <td className="py-3.5 px-3 text-right">
                      <div className="inline-flex flex-col items-end gap-1.5">
                      <div className="inline-flex flex-col items-stretch gap-1.5">
                      {shapOn && (
                      <button
                        onClick={() => generateShap(p.id)}
                        disabled={shapBusy !== null}
                        title={`Analyse paper #${p.id}${p.latest_revision_version ? ` (revision v${p.latest_revision_version})` : ''} with the SHAP-explained evaluation model`}
                        className="inline-flex items-center justify-center gap-1.5 px-3 py-1.5 whitespace-nowrap bg-slate-800 hover:bg-slate-700 text-teal-300 border border-teal-500/40 font-bold rounded-xl text-xs transition disabled:opacity-50"
                      >
                        {shapBusy === p.id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <BarChart3 className="w-3.5 h-3.5" />}
                        <span>{shapBusy === p.id ? 'Analysing…' : 'Generate SHAP Analysis'}</span>
                      </button>
                      )}
                      <button
                        onClick={() => navigate(`/moderator/papers/${p.id}`)}
                        className="inline-flex items-center justify-center gap-1.5 px-3.5 py-1.5 whitespace-nowrap bg-teal-500 hover:bg-teal-400 text-slate-950 font-extrabold rounded-xl text-xs shadow-md shadow-teal-500/20 transition"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        <span>Review Paper</span>
                      </button>
                      </div>
                      {shapOn && p.latest_shap_report && (
                        <button
                          onClick={() => navigate(`/moderator/shap-reports/${p.latest_shap_report!.id}`)}
                          className="text-[10px] text-slate-400 hover:text-teal-300 underline underline-offset-2"
                        >
                          View last report ({p.latest_shap_report.predicted_score?.toFixed(1)}/100
                          {p.latest_shap_report.is_current ? '' : ', older revision'})
                        </button>
                      )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
