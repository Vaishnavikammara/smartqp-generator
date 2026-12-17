import React, { useState, useEffect } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { apiClient } from '../../api/client';
import {
  ClipboardCheck, Clock, CheckCircle2, AlertTriangle, XCircle,
  FileText, ArrowRight, Loader2, RefreshCw, Eye, Sparkles, Filter
} from 'lucide-react';

interface DashboardData {
  stats: {
    total_received: number;
    pending_reviews: number;
    under_review: number;
    changes_requested: number;
    resubmitted: number;
    approved: number;
    rejected: number;
  };
  recent_papers: Array<{
    id: number;
    title: string;
    subject_name: string;
    course_name: string;
    faculty_name: string;
    current_status: string;
    submitted_at: string;
    updated_at: string;
    total_marks: number;
    num_sets: number;
  }>;
  moderator_name: string;
}

export const ModeratorDashboard: React.FC = () => {
  const [data, setData] = useState<DashboardData | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const navigate = useNavigate();

  const fetchDashboard = async () => {
    setIsLoading(true);
    setError('');
    try {
      const res = await apiClient.getModeratorDashboard();
      setData(res.data);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load moderator dashboard data.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboard();
  }, []);

  const getStatusBadge = (status: string) => {
    const s = (status || '').toUpperCase();
    switch (s) {
      case 'SUBMITTED':
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-amber-500/20 text-amber-300 border border-amber-500/30">⏳ Awaiting Review</span>;
      case 'UNDER_REVIEW':
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-blue-500/20 text-blue-300 border border-blue-500/30">🔍 Under Review</span>;
      case 'CHANGES_REQUESTED':
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-orange-500/20 text-orange-300 border border-orange-500/30">⚠️ Changes Requested</span>;
      case 'RESUBMITTED':
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-purple-500/20 text-purple-300 border border-purple-500/30">🔄 Resubmitted Revision</span>;
      case 'APPROVED':
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">✅ Approved (OTP Verified)</span>;
      case 'REJECTED':
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-rose-500/20 text-rose-300 border border-rose-500/30">❌ Rejected</span>;
      default:
        return <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-slate-700 text-slate-300">{status}</span>;
    }
  };

  if (isLoading && !data) {
    return (
      <div className="flex items-center justify-center py-20 text-teal-400">
        <Loader2 className="w-8 h-8 animate-spin mr-3" />
        <span className="text-sm font-semibold">Loading Moderator Overview...</span>
      </div>
    );
  }

  const stats = data?.stats || {
    total_received: 0,
    pending_reviews: 0,
    under_review: 0,
    changes_requested: 0,
    resubmitted: 0,
    approved: 0,
    rejected: 0
  };

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 bg-gradient-to-r from-teal-950/80 via-slate-900 to-slate-900 p-6 rounded-3xl border border-teal-800/40 shadow-xl">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-black text-white tracking-tight">Moderator Assessment Console</h1>
            <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-teal-500/20 text-teal-300 border border-teal-500/40">
              Level 2 Review
            </span>
          </div>
          <p className="text-xs text-slate-400 mt-1 max-w-2xl leading-relaxed">
            Review faculty submitted question papers, request corrections, inspect revision histories,
            and securely approve question papers with two-factor email OTP authorization.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={fetchDashboard}
            disabled={isLoading}
            className="flex items-center gap-2 px-3.5 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 rounded-xl text-xs font-semibold transition"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
          <Link
            to="/moderator/pending"
            className="flex items-center gap-2 px-4 py-2 bg-teal-500 hover:bg-teal-400 text-slate-950 rounded-xl text-xs font-extrabold shadow-md shadow-teal-500/20 transition"
          >
            <span>Review Pending Queue</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      </div>

      {error && (
        <div className="p-4 bg-rose-500/20 border border-rose-500/40 rounded-2xl text-xs font-semibold text-rose-300">
          {error}
        </div>
      )}

      {/* Metric Cards Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-7 gap-3">
        {/* Total Received */}
        <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-4 shadow-sm">
          <div className="flex items-center justify-between text-slate-400 mb-1">
            <span className="text-[11px] font-bold uppercase tracking-wider">Received</span>
            <FileText className="w-4 h-4 text-teal-400" />
          </div>
          <p className="text-2xl font-black text-white">{stats.total_received}</p>
          <p className="text-[10px] text-slate-500 mt-0.5">All Submissions</p>
        </div>

        {/* Pending Review */}
        <div className="bg-amber-950/20 border border-amber-800/40 rounded-2xl p-4 shadow-sm">
          <div className="flex items-center justify-between text-amber-300 mb-1">
            <span className="text-[11px] font-bold uppercase tracking-wider">Pending</span>
            <Clock className="w-4 h-4 text-amber-400" />
          </div>
          <p className="text-2xl font-black text-amber-300">{stats.pending_reviews}</p>
          <p className="text-[10px] text-amber-400/70 mt-0.5">Awaiting Action</p>
        </div>

        {/* Under Review */}
        <div className="bg-blue-950/20 border border-blue-800/40 rounded-2xl p-4 shadow-sm">
          <div className="flex items-center justify-between text-blue-300 mb-1">
            <span className="text-[11px] font-bold uppercase tracking-wider">In Progress</span>
            <Eye className="w-4 h-4 text-blue-400" />
          </div>
          <p className="text-2xl font-black text-blue-300">{stats.under_review}</p>
          <p className="text-[10px] text-blue-400/70 mt-0.5">Under Review</p>
        </div>

        {/* Changes Requested */}
        <div className="bg-orange-950/20 border border-orange-800/40 rounded-2xl p-4 shadow-sm">
          <div className="flex items-center justify-between text-orange-300 mb-1">
            <span className="text-[11px] font-bold uppercase tracking-wider">Changes Req.</span>
            <AlertTriangle className="w-4 h-4 text-orange-400" />
          </div>
          <p className="text-2xl font-black text-orange-300">{stats.changes_requested}</p>
          <p className="text-[10px] text-orange-400/70 mt-0.5">Sent to Faculty</p>
        </div>

        {/* Resubmitted */}
        <div className="bg-purple-950/20 border border-purple-800/40 rounded-2xl p-4 shadow-sm">
          <div className="flex items-center justify-between text-purple-300 mb-1">
            <span className="text-[11px] font-bold uppercase tracking-wider">Resubmitted</span>
            <RefreshCw className="w-4 h-4 text-purple-400" />
          </div>
          <p className="text-2xl font-black text-purple-300">{stats.resubmitted}</p>
          <p className="text-[10px] text-purple-400/70 mt-0.5">New Revision</p>
        </div>

        {/* Approved */}
        <div className="bg-emerald-950/20 border border-emerald-800/40 rounded-2xl p-4 shadow-sm">
          <div className="flex items-center justify-between text-emerald-300 mb-1">
            <span className="text-[11px] font-bold uppercase tracking-wider">Approved</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
          </div>
          <p className="text-2xl font-black text-emerald-300">{stats.approved}</p>
          <p className="text-[10px] text-emerald-400/70 mt-0.5">OTP Confirmed</p>
        </div>

        {/* Rejected */}
        <div className="bg-rose-950/20 border border-rose-800/40 rounded-2xl p-4 shadow-sm">
          <div className="flex items-center justify-between text-rose-300 mb-1">
            <span className="text-[11px] font-bold uppercase tracking-wider">Rejected</span>
            <XCircle className="w-4 h-4 text-rose-400" />
          </div>
          <p className="text-2xl font-black text-rose-300">{stats.rejected}</p>
          <p className="text-[10px] text-rose-400/70 mt-0.5">Declined</p>
        </div>
      </div>

      {/* Recent Submissions Table */}
      <div className="bg-slate-900/90 border border-slate-800 rounded-3xl p-6 shadow-xl">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-base font-extrabold text-white">Recent Faculty Submissions</h2>
            <p className="text-xs text-slate-400 mt-0.5">Submissions awaiting moderator review, revision verification, or decision</p>
          </div>
          <Link
            to="/moderator/pending"
            className="text-xs text-teal-400 hover:text-teal-300 font-bold hover:underline flex items-center gap-1"
          >
            <span>View All Pending</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        {!data?.recent_papers || data.recent_papers.length === 0 ? (
          <div className="text-center py-12 text-slate-500 border border-dashed border-slate-800 rounded-2xl">
            <ClipboardCheck className="w-10 h-10 text-slate-600 mx-auto mb-2" />
            <p className="text-sm font-semibold text-slate-400">No question papers currently submitted for review</p>
            <p className="text-xs text-slate-500 mt-1">When faculty submit generated question papers, they will appear here.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-800/70 text-slate-400 font-bold uppercase tracking-wider border-b border-slate-700/60">
                <tr>
                  <th className="py-3 px-3">S.No.</th>
                  <th className="py-3 px-3">Question Paper Title</th>
                  <th className="py-3 px-3">Course / Subject</th>
                  <th className="py-3 px-3">Faculty Author</th>
                  <th className="py-3 px-3 text-center">Marks / Sets</th>
                  <th className="py-3 px-3">Status</th>
                  <th className="py-3 px-3">Submitted At</th>
                  <th className="py-3 px-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-medium">
                {data.recent_papers.map((p, idx) => (
                  <tr key={p.id} className="hover:bg-slate-800/40 transition">
                    <td className="py-3 px-3 font-mono text-slate-400">{idx + 1}</td>
                    <td className="py-3 px-3 font-bold text-white max-w-[220px] truncate" title={p.title}>
                      {p.title}
                    </td>
                    <td className="py-3 px-3 text-slate-300 max-w-[180px] truncate" title={p.subject_name}>
                      {p.subject_name}
                    </td>
                    <td className="py-3 px-3 text-slate-300">{p.faculty_name}</td>
                    <td className="py-3 px-3 text-center">
                      <span className="font-mono text-teal-300 font-bold">{p.total_marks}M</span>
                      <span className="text-slate-500 text-[10px] ml-1">({p.num_sets} sets)</span>
                    </td>
                    <td className="py-3 px-3">{getStatusBadge(p.current_status)}</td>
                    <td className="py-3 px-3 text-slate-400 font-mono text-[11px]">
                      {new Date(p.submitted_at).toLocaleDateString()}
                    </td>
                    <td className="py-3 px-3 text-right">
                      <button
                        onClick={() => navigate(`/moderator/papers/${p.id}`)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-teal-500 hover:bg-teal-400 text-slate-950 font-extrabold rounded-lg text-xs shadow-xs transition"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        <span>Review</span>
                      </button>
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
