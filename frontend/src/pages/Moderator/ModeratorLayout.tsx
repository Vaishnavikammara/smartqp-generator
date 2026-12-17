import React from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import {
  GraduationCap, ClipboardCheck, LayoutDashboard, Clock, History,
  LogOut, Shield, User, ExternalLink, ShieldCheck
} from 'lucide-react';

export const ModeratorLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, logout, isAdmin, isFaculty } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login?tab=moderator');
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col font-sans">
      {/* Top Navbar */}
      <header className="bg-slate-900/90 border-b border-teal-900/40 backdrop-blur sticky top-0 z-40 px-4 sm:px-8 py-3.5 flex items-center justify-between shadow-lg">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-teal-600 to-emerald-400 flex items-center justify-center text-slate-950 font-black shadow-md shadow-teal-500/20">
            <ClipboardCheck className="w-6 h-6" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-lg font-black tracking-tight text-white">Smart<span className="text-teal-400">QP</span></span>
              <span className="px-2 py-0.5 rounded-full text-[10px] font-extrabold uppercase tracking-wider bg-teal-500/20 text-teal-300 border border-teal-500/30">
                Moderator Portal
              </span>
            </div>
            <p className="text-[11px] text-slate-400 hidden sm:block">
              Intelligent Question Paper Review & Multi-Set Approval System
            </p>
          </div>
        </div>

        {/* User Info & Portal Switching */}
        <div className="flex items-center gap-3">
          {isFaculty && (
            <button
              onClick={() => navigate('/')}
              className="hidden md:flex items-center gap-1.5 text-xs text-indigo-300 hover:text-white bg-indigo-950/60 hover:bg-indigo-900/80 px-2.5 py-1.5 rounded-lg border border-indigo-700/50 transition font-semibold"
              title="Switch to Faculty Portal"
            >
              <GraduationCap className="w-3.5 h-3.5 text-indigo-400" />
              <span>Faculty Portal</span>
            </button>
          )}

          {isAdmin && (
            <button
              onClick={() => navigate('/admin/dashboard')}
              className="hidden md:flex items-center gap-1.5 text-xs text-amber-300 hover:text-white bg-amber-950/60 hover:bg-amber-900/80 px-2.5 py-1.5 rounded-lg border border-amber-700/50 transition font-semibold"
              title="Switch to Admin Portal"
            >
              <ShieldCheck className="w-3.5 h-3.5 text-amber-400" />
              <span>Admin Portal</span>
            </button>
          )}

          <div className="flex items-center gap-2 px-3 py-1.5 bg-slate-800/80 border border-slate-700/80 rounded-xl text-xs">
            <User className="w-4 h-4 text-teal-400" />
            <div className="text-left">
              <p className="font-bold text-slate-200 leading-none">{user?.full_name || 'Moderator'}</p>
              <p className="text-[10px] text-teal-300/80 font-mono mt-0.5">{user?.user_id || user?.department || 'Assessment Moderator'}</p>
            </div>
          </div>

          <button
            onClick={handleLogout}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-rose-500/15 hover:bg-rose-500/25 text-rose-300 border border-rose-500/30 rounded-xl text-xs font-bold transition"
            title="Sign Out"
          >
            <LogOut className="w-4 h-4" />
            <span className="hidden sm:inline">Sign Out</span>
          </button>
        </div>
      </header>

      {/* Nav Sub-Bar */}
      <nav className="bg-slate-900/60 border-b border-slate-800 px-4 sm:px-8 py-2 flex items-center gap-2 overflow-x-auto text-xs font-semibold">
        <NavLink
          to="/moderator/dashboard"
          className={({ isActive }) =>
            `flex items-center gap-2 px-3.5 py-2 rounded-xl transition ${
              isActive
                ? 'bg-teal-500/20 text-teal-300 border border-teal-500/40 shadow-xs font-bold'
                : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/60'
            }`
          }
        >
          <LayoutDashboard className="w-4 h-4" />
          <span>Dashboard</span>
        </NavLink>

        <NavLink
          to="/moderator/pending"
          className={({ isActive }) =>
            `flex items-center gap-2 px-3.5 py-2 rounded-xl transition ${
              isActive
                ? 'bg-teal-500/20 text-teal-300 border border-teal-500/40 shadow-xs font-bold'
                : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/60'
            }`
          }
        >
          <Clock className="w-4 h-4" />
          <span>Pending Submissions</span>
        </NavLink>

        <NavLink
          to="/moderator/history"
          className={({ isActive }) =>
            `flex items-center gap-2 px-3.5 py-2 rounded-xl transition ${
              isActive
                ? 'bg-teal-500/20 text-teal-300 border border-teal-500/40 shadow-xs font-bold'
                : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/60'
            }`
          }
        >
          <History className="w-4 h-4" />
          <span>Review History & Audits</span>
        </NavLink>
      </nav>

      {/* Page Content */}
      <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl mx-auto w-full">
        {children}
      </main>
    </div>
  );
};
