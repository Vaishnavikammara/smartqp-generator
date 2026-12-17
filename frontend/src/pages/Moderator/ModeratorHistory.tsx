import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { apiClient } from '../../api/client';
import {
  History, Search, RefreshCw, Eye, Download, CheckCircle2,
  XCircle, Loader2, ArrowRight
} from 'lucide-react';

export const ModeratorHistory: React.FC = () => {
  const [history, setHistory] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<'ALL' | 'APPROVED' | 'REJECTED'>('ALL');
  const navigate = useNavigate();

  const fetchHistory = async () => {
    setIsLoading(true);
    setError('');
    try {
      const res = await apiClient.getModeratorHistory();
      setHistory(res.data);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load moderator review history.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchHistory();
  }, []);

  const filteredHistory = history.filter((p) => {
    if (statusFilter !== 'ALL' && p.current_status !== statusFilter) return false;
    if (!search.trim()) return true;
    const term = search.toLowerCase();
    return (
      p.title.toLowerCase().includes(term) ||
      (p.subject_name && p.subject_name.toLowerCase().includes(term)) ||
      (p.faculty_name && p.faculty_name.toLowerCase().includes(term)) ||
      (p.approved_by_name && p.approved_by_name.toLowerCase().includes(term))
    );
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 bg-slate-900/90 border border-slate-800 p-6 rounded-3xl shadow-xl">
        <div>
          <h1 className="text-2xl font-black text-white tracking-tight flex items-center gap-2">
            <History className="w-6 h-6 text-teal-400" />
            <span>Moderator Review History & Audits</span>
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Complete audit trail of all approved question papers, OTP verifications, and evaluation decisions.
          </p>
        </div>

        <button
          onClick={fetchHistory}
          disabled={isLoading}
          className="flex items-center gap-2 px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 rounded-xl text-xs font-semibold self-start sm:self-auto transition"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
          <span>Refresh</span>
        </button>
      </div>

      {/* Filter and Search */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3 bg-slate-900/60 border border-slate-800 p-3 rounded-2xl">
        <div className="flex items-center gap-1.5 text-xs font-bold">
          <button
            onClick={() => setStatusFilter('ALL')}
            className={`px-3 py-1.5 rounded-xl transition ${
              statusFilter === 'ALL'
                ? 'bg-teal-500 text-slate-950 font-black shadow-xs'
                : 'text-slate-400 hover:text-white hover:bg-slate-800'
            }`}
          >
            All Decided ({history.length})
          </button>
          <button
            onClick={() => setStatusFilter('APPROVED')}
            className={`px-3 py-1.5 rounded-xl transition ${
              statusFilter === 'APPROVED'
                ? 'bg-emerald-400 text-slate-950 font-black shadow-xs'
                : 'text-emerald-400/80 hover:text-emerald-300 hover:bg-slate-800'
            }`}
          >
            Approved Only
          </button>
          <button
            onClick={() => setStatusFilter('REJECTED')}
            className={`px-3 py-1.5 rounded-xl transition ${
              statusFilter === 'REJECTED'
                ? 'bg-rose-400 text-slate-950 font-black shadow-xs'
                : 'text-rose-400/80 hover:text-rose-300 hover:bg-slate-800'
            }`}
          >
            Rejected Only
          </button>
        </div>

        <div className="relative min-w-[260px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search reviewed papers..."
            className="w-full pl-9 pr-3 py-1.5 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-teal-500"
          />
        </div>
      </div>

      {error && (
        <div className="p-4 bg-rose-500/20 border border-rose-500/40 rounded-2xl text-xs font-semibold text-rose-300">
          {error}
        </div>
      )}

      {/* History Table */}
      <div className="bg-slate-900/90 border border-slate-800 rounded-3xl p-6 shadow-xl">
        {isLoading ? (
          <div className="flex items-center justify-center py-16 text-teal-400">
            <Loader2 className="w-8 h-8 animate-spin mr-3" />
            <span className="text-sm font-semibold">Loading history...</span>
          </div>
        ) : filteredHistory.length === 0 ? (
          <div className="text-center py-16 text-slate-500 border border-dashed border-slate-800 rounded-2xl">
            <History className="w-12 h-12 text-slate-600 mx-auto mb-2" />
            <p className="text-base font-semibold text-slate-400">No review records found</p>
            <p className="text-xs text-slate-500 mt-1">When papers are officially approved or declined, their records appear here.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-800/70 text-slate-400 font-bold uppercase tracking-wider border-b border-slate-700/60">
                <tr>
                  <th className="py-3 px-3">S.No.</th>
                  <th className="py-3 px-3">Question Paper Title</th>
                  <th className="py-3 px-3">Course / Subject</th>
                  <th className="py-3 px-3">Faculty Member</th>
                  <th className="py-3 px-3">Decision</th>
                  <th className="py-3 px-3">Decision Date</th>
                  <th className="py-3 px-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-medium">
                {filteredHistory.map((p, idx) => (
                  <tr key={p.id} className="hover:bg-slate-800/40 transition">
                    <td className="py-3 px-3 font-mono text-slate-400">{idx + 1}</td>
                    <td className="py-3 px-3 font-bold text-white max-w-[220px] truncate" title={p.title}>
                      {p.title}
                    </td>
                    <td className="py-3 px-3 text-slate-300 max-w-[180px] truncate" title={p.subject_name}>
                      {p.subject_name}
                    </td>
                    <td className="py-3 px-3 text-slate-300">{p.faculty_name}</td>
                    <td className="py-3 px-3">
                      {p.current_status === 'APPROVED' ? (
                        <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                          ✅ Approved (OTP)
                        </span>
                      ) : (
                        <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-rose-500/20 text-rose-300 border border-rose-500/30">
                          ❌ Rejected
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-3 text-slate-400 font-mono text-[11px]">
                      {p.approved_at ? new Date(p.approved_at).toLocaleDateString() : (p.updated_at ? new Date(p.updated_at).toLocaleDateString() : 'N/A')}
                    </td>
                    <td className="py-3 px-3 text-right">
                      <div className="flex items-center justify-end gap-2">
                        <button
                          onClick={() => navigate(`/moderator/papers/${p.id}`)}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 font-semibold rounded-lg text-xs transition"
                        >
                          <Eye className="w-3.5 h-3.5" />
                          <span>View Details</span>
                        </button>
                        {p.current_status === 'APPROVED' && (
                          <a
                            href={apiClient.getBundleUrl(p.id, 'pdf')}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 px-2.5 py-1.5 bg-teal-500 hover:bg-teal-400 text-slate-950 font-bold rounded-lg text-xs transition"
                            title="Download Official PDF"
                          >
                            <Download className="w-3.5 h-3.5" />
                            <span>PDF</span>
                          </a>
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
