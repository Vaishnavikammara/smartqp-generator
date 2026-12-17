import React, { useState, useEffect } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { apiClient } from '../api/client';
import { QuestionPaperListItem } from '../types';
import {
  Files, FilePlus, Eye, Layers, Trash2, Download, Search,
  Filter, Loader2, ArrowRight, RefreshCw, Sparkles, Send,
  Clock, AlertTriangle, CheckCircle2, XCircle, ShieldCheck
} from 'lucide-react';

export const SavedPapers: React.FC = () => {
  const [papers, setPapers] = useState<QuestionPaperListItem[]>([]);
  const [submittedPapers, setSubmittedPapers] = useState<any[]>([]);
  const [activeTab, setActiveTab] = useState<'all' | 'submitted'>('all');
  const [isLoading, setIsLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const navigate = useNavigate();

  const fetchPapers = async () => {
    setIsLoading(true);
    try {
      const [resAll, resSubmitted] = await Promise.all([
        apiClient.listPapers(),
        apiClient.getMySubmittedPapers()
      ]);
      setPapers(resAll.data);
      setSubmittedPapers(resSubmitted.data);
    } catch (err) {
      console.error('Failed to load papers', err);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchPapers();
  }, []);

  const handleDelete = async (id: number) => {
    if (window.confirm('Are you sure you want to delete this question paper? This action cannot be undone.')) {
      try {
        await apiClient.deletePaper(id);
        setPapers((prev) => prev.filter((p) => p.id !== id));
        setSubmittedPapers((prev) => prev.filter((p) => p.id !== id));
      } catch (err) {
        alert('Failed to delete paper');
      }
    }
  };

  const getWorkflowBadge = (status: string) => {
    const s = (status || '').toUpperCase();
    switch (s) {
      case 'SUBMITTED':
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-amber-50 text-amber-800 border border-amber-300">⏳ Awaiting Review</span>;
      case 'UNDER_REVIEW':
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-blue-50 text-blue-800 border border-blue-300">🔍 Under Review</span>;
      case 'CHANGES_REQUESTED':
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-orange-100 text-orange-900 border border-orange-400 font-extrabold animate-pulse">⚠️ Changes Requested</span>;
      case 'RESUBMITTED':
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-purple-50 text-purple-800 border border-purple-300">🔄 Resubmitted Revision</span>;
      case 'APPROVED':
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-emerald-50 text-emerald-800 border border-emerald-300">✅ Approved (OTP)</span>;
      case 'REJECTED':
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-rose-50 text-rose-800 border border-rose-300">❌ Rejected</span>;
      default:
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-slate-100 text-slate-700">{status || 'Draft'}</span>;
    }
  };

  const filtered = papers.filter((p) => {
    const s = searchTerm.toLowerCase();
    const matchesSearch =
      p.title.toLowerCase().includes(s) ||
      p.subject_name.toLowerCase().includes(s) ||
      p.course_name.toLowerCase().includes(s);
    const matchesStatus = statusFilter === 'all' || p.status === statusFilter;
    return matchesSearch && matchesStatus;
  });

  const filteredSubmitted = submittedPapers.filter((p) => {
    const s = searchTerm.toLowerCase();
    return (
      p.title.toLowerCase().includes(s) ||
      (p.subject_name && p.subject_name.toLowerCase().includes(s)) ||
      (p.course_name && p.course_name.toLowerCase().includes(s))
    );
  });

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-16 animate-fade-in">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-6 rounded-3xl border border-slate-200/80 shadow-xs">
        <div>
          <h1 className="text-2xl font-black text-slate-900 tracking-tight">Question Paper Management</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Manage your generated examination papers and track Level 2 Moderator review submissions
          </p>
        </div>
        <Link
          to="/create-paper"
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-700 shadow-sm transition"
        >
          <FilePlus className="w-4 h-4" /> Generate New Paper
        </Link>
      </div>

      {/* View Tabs (All Papers vs My Submitted Papers) */}
      <div className="flex items-center gap-2 border-b border-slate-200 pb-2">
        <button
          onClick={() => setActiveTab('all')}
          className={`px-4 py-2 rounded-xl text-xs font-bold transition flex items-center gap-2 ${
            activeTab === 'all'
              ? 'bg-indigo-600 text-white shadow-xs'
              : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
          }`}
        >
          <Files className="w-4 h-4" />
          <span>All Generated Papers ({papers.length})</span>
        </button>

        <button
          onClick={() => setActiveTab('submitted')}
          className={`px-4 py-2 rounded-xl text-xs font-bold transition flex items-center gap-2 ${
            activeTab === 'submitted'
              ? 'bg-teal-600 text-white shadow-xs'
              : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
          }`}
        >
          <Send className="w-4 h-4" />
          <span>My Submitted Papers ({submittedPapers.length})</span>
        </button>
      </div>

      {/* Filter and Search Bar */}
      <div className="flex flex-col sm:flex-row items-center justify-between gap-3 bg-white p-4 rounded-2xl border border-slate-200 shadow-xs">
        <div className="relative w-full sm:w-80">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
          <input
            type="text"
            placeholder="Search by course name, subject, or title..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-10 pr-4 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs text-slate-800 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>

        {activeTab === 'all' && (
          <div className="flex items-center gap-2 w-full sm:w-auto">
            <Filter className="w-4 h-4 text-slate-400" />
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="w-full sm:w-auto px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs text-slate-700 font-semibold focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              <option value="all">All Statuses</option>
              <option value="approved">Approved</option>
              <option value="validated">Validated</option>
              <option value="draft">Drafts</option>
            </select>
          </div>
        )}
      </div>

      {/* TAB 1: ALL GENERATED PAPERS */}
      {activeTab === 'all' && (
        <div className="bg-white border border-slate-200/90 rounded-3xl overflow-hidden shadow-xs">
          {isLoading ? (
            <div className="py-16 text-center">
              <Loader2 className="w-8 h-8 animate-spin text-indigo-600 mx-auto mb-2" />
              <p className="text-xs text-slate-500 font-semibold">Loading your examination papers...</p>
            </div>
          ) : filtered.length === 0 ? (
            <div className="py-16 text-center max-w-sm mx-auto space-y-3">
              <Files className="w-12 h-12 text-slate-300 mx-auto" />
              <h3 className="text-sm font-bold text-slate-800">No Question Papers Found</h3>
              <p className="text-xs text-slate-500">
                {searchTerm ? 'No papers match your search criteria.' : "You haven't generated any question papers yet."}
              </p>
              <Link
                to="/create-paper"
                className="inline-flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white font-bold text-xs rounded-xl shadow-xs"
              >
                <FilePlus className="w-4 h-4" /> Generate First Paper
              </Link>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="text-[11px] font-bold text-slate-500 uppercase tracking-wider border-b border-slate-200 bg-slate-50/70">
                  <tr>
                    <th className="py-3.5 px-4 w-12">S. No.</th>
                    <th className="py-3.5 px-4">Course Name</th>
                    <th className="py-3.5 px-4">Examination Title</th>
                    <th className="py-3.5 px-4">Sem / AY</th>
                    <th className="py-3.5 px-4">Total Marks</th>
                    <th className="py-3.5 px-4">Sets</th>
                    <th className="py-3.5 px-4">Generated Date</th>
                    <th className="py-3.5 px-4">Status</th>
                    <th className="py-3.5 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filtered.map((paper, idx) => (
                    <tr key={paper.id} className="hover:bg-slate-50/60 transition">
                      <td className="py-4 px-4 text-slate-400 font-mono">{idx + 1}</td>
                      <td className="py-4 px-4">
                        <div className="font-bold text-slate-800">{paper.subject_name}</div>
                        <div className="text-[11px] text-slate-400">{paper.course_name}</div>
                      </td>
                      <td className="py-4 px-4 text-slate-700 font-medium">{paper.title}</td>
                      <td className="py-4 px-4 text-slate-600">
                        {paper.semester || 'Semester V'} {paper.academic_year || '2025-26'}
                      </td>
                      <td className="py-4 px-4 font-bold text-indigo-700">{paper.total_marks} Marks</td>
                      <td className="py-4 px-4 font-semibold text-slate-700">{paper.num_sets} Sets</td>
                      <td className="py-4 px-4 text-slate-500 whitespace-nowrap">
                        {new Date(paper.created_at).toLocaleDateString()}
                      </td>
                      <td className="py-4 px-4">
                        <span className={`px-2.5 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider border ${
                          paper.status === 'approved'
                            ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                            : 'bg-indigo-50 text-indigo-700 border-indigo-200'
                        }`}>
                          {paper.status}
                        </span>
                      </td>
                      <td className="py-4 px-4 text-right">
                        <div className="flex items-center justify-end gap-1.5">
                          <Link
                            to={`/papers/${paper.id}`}
                            className="px-2.5 py-1.5 rounded-lg bg-indigo-50 text-indigo-700 hover:bg-indigo-100 border border-indigo-200 font-bold text-[11px] flex items-center gap-1 transition"
                          >
                            <Eye className="w-3.5 h-3.5" /> View & Preview
                          </Link>
                          <a
                            href={apiClient.getBundleUrl(paper.id, 'pdf')}
                            target="_blank"
                            rel="noreferrer"
                            className="px-2.5 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-bold text-[11px] flex items-center gap-1 transition"
                            title="Download All Sets ZIP"
                          >
                            <Download className="w-3.5 h-3.5" /> ZIP
                          </a>
                          <button
                            onClick={() => handleDelete(paper.id)}
                            className="p-1.5 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition"
                            title="Delete Paper"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* TAB 2: MY SUBMITTED PAPERS (MODERATOR WORKFLOW) */}
      {activeTab === 'submitted' && (
        <div className="bg-white border border-slate-200/90 rounded-3xl overflow-hidden shadow-xs">
          {isLoading ? (
            <div className="py-16 text-center">
              <Loader2 className="w-8 h-8 animate-spin text-teal-600 mx-auto mb-2" />
              <p className="text-xs text-slate-500 font-semibold">Loading submitted papers...</p>
            </div>
          ) : filteredSubmitted.length === 0 ? (
            <div className="py-16 text-center max-w-sm mx-auto space-y-3">
              <Send className="w-12 h-12 text-slate-300 mx-auto" />
              <h3 className="text-sm font-bold text-slate-800">No Submitted Papers Yet</h3>
              <p className="text-xs text-slate-500">
                You haven't submitted any papers for moderator review yet. Open any generated paper and click "Submit to Moderator".
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="text-[11px] font-bold text-slate-500 uppercase tracking-wider border-b border-slate-200 bg-slate-50/70">
                  <tr>
                    <th className="py-3.5 px-4 w-12">S. No.</th>
                    <th className="py-3.5 px-4">Paper Title & Notes</th>
                    <th className="py-3.5 px-4">Course Code / Name</th>
                    <th className="py-3.5 px-4 text-center">Marks / Sets</th>
                    <th className="py-3.5 px-4 text-center">Version</th>
                    <th className="py-3.5 px-4">Workflow Status</th>
                    <th className="py-3.5 px-4">Submission Date</th>
                    <th className="py-3.5 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredSubmitted.map((p, idx) => (
                    <tr key={p.id} className="hover:bg-slate-50/60 transition">
                      <td className="py-4 px-4 text-slate-400 font-mono">{idx + 1}</td>
                      <td className="py-4 px-4 max-w-[240px]">
                        <p className="font-bold text-slate-900 truncate" title={p.title}>{p.title}</p>
                        {p.moderator_comments && (
                          <p className="text-[11px] text-orange-700 font-medium truncate mt-0.5" title={p.moderator_comments}>
                            Moderator: {p.moderator_comments}
                          </p>
                        )}
                      </td>
                      <td className="py-4 px-4">
                        <div className="font-semibold text-slate-800">{p.course_name || p.subject_name}</div>
                        <div className="text-[11px] text-teal-600 font-mono">{p.course_code || 'CODE-N/A'}</div>
                      </td>
                      <td className="py-4 px-4 text-center">
                        <span className="font-mono text-indigo-700 font-bold">{p.total_marks}M</span>
                        <span className="text-slate-400 text-[11px] block">({p.num_sets} sets)</span>
                      </td>
                      <td className="py-4 px-4 text-center">
                        <span className="px-2 py-0.5 rounded-md text-[10px] font-mono font-bold bg-slate-100 text-slate-700 border border-slate-200">
                          v{p.revision_count || 1}
                        </span>
                      </td>
                      <td className="py-4 px-4">{getWorkflowBadge(p.current_status)}</td>
                      <td className="py-4 px-4 text-slate-500 font-mono text-[11px]">
                        {p.submitted_at ? new Date(p.submitted_at).toLocaleDateString() : 'N/A'}
                      </td>
                      <td className="py-4 px-4 text-right">
                        <Link
                          to={`/papers/${p.id}`}
                          className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg font-bold text-[11px] transition ${
                            p.current_status === 'CHANGES_REQUESTED'
                              ? 'bg-orange-600 text-white hover:bg-orange-700 shadow-xs'
                              : 'bg-indigo-50 text-indigo-700 hover:bg-indigo-100 border border-indigo-200'
                          }`}
                        >
                          <Eye className="w-3.5 h-3.5" />
                          <span>{p.current_status === 'CHANGES_REQUESTED' ? 'Edit & Resubmit' : 'View Paper'}</span>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
