import React, { useState } from 'react';
import { NavLink } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { apiClient } from '../api/client';
import {
  LayoutDashboard, FilePlus, Files, BookOpen, Download,
  KeyRound, UserCheck, LogOut, Sparkles, Shield, X, CheckCircle2, AlertCircle
} from 'lucide-react';

export const Sidebar: React.FC = () => {
  const { user, logout, isAdmin, isModerator } = useAuth();
  const [isPwdModalOpen, setIsPwdModalOpen] = useState(false);
  const [isProfileModalOpen, setIsProfileModalOpen] = useState(false);

  const [currentPwd, setCurrentPwd] = useState('');
  const [newPwd, setNewPwd] = useState('');
  const [confirmPwd, setConfirmPwd] = useState('');
  const [pwdMsg, setPwdMsg] = useState('');
  const [pwdError, setPwdError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    setPwdMsg('');
    setPwdError('');

    if (newPwd !== confirmPwd) {
      setPwdError('Passwords do not match.');
      return;
    }
    if (newPwd.length < 8 || !/[A-Za-z]/.test(newPwd) || !/\d/.test(newPwd)) {
      setPwdError('Password must be at least 8 characters and contain both letters and numbers.');
      return;
    }

    setIsSubmitting(true);
    try {
      if (user) {
        await apiClient.changePassword({ current_password: currentPwd, new_password: newPwd, confirm_password: confirmPwd });
        setPwdMsg('Password updated successfully!');
        setTimeout(() => {
          setIsPwdModalOpen(false);
          setCurrentPwd('');
          setNewPwd('');
          setConfirmPwd('');
          setPwdMsg('');
        }, 1500);
      }
    } catch (err: any) {
      setPwdError(err.response?.data?.detail || 'Failed to update password.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const navItems = [
    { to: '/', label: 'Dashboard Overview', icon: LayoutDashboard, end: true },
    { to: '/create-paper', label: 'Generate Question Paper', icon: FilePlus, highlight: true },
    { to: '/course-plans', label: 'My Course Plans', icon: BookOpen },
    { to: '/papers', label: 'My Generated Question Papers', icon: Files },
  ];

  return (
    <>
      <aside className="w-64 bg-white border-r border-slate-200 min-h-[calc(100vh-4rem)] p-4 flex flex-col justify-between hidden md:flex shrink-0">
        <div className="space-y-5">
          {/* User Badge */}
          <div className="p-3 bg-slate-50 border border-slate-100 rounded-2xl flex items-center justify-between">
            <div className="truncate">
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block">Faculty Account</span>
              <span className="text-xs font-bold text-slate-800 truncate block">{user?.full_name}</span>
              <span className="text-[11px] font-mono text-indigo-600 block">{user?.user_id || `ID: ${user?.id}`}</span>
            </div>
            <div className="flex items-center gap-1">
              {isAdmin && (
                <NavLink
                  to="/admin/dashboard"
                  className="px-2 py-1 bg-amber-100 text-amber-800 hover:bg-amber-200 rounded-lg text-[10px] font-bold uppercase tracking-wider transition"
                >
                  Admin
                </NavLink>
              )}
              {isModerator && (
                <NavLink
                  to="/moderator/dashboard"
                  className="px-2 py-1 bg-teal-100 text-teal-800 hover:bg-teal-200 rounded-lg text-[10px] font-bold uppercase tracking-wider transition"
                  title="Switch to Moderator Portal"
                >
                  Moderator
                </NavLink>
              )}
            </div>
          </div>

          <div>
            <p className="px-3 text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-2">
              Faculty Portal
            </p>
            <nav className="space-y-1">
              {navItems.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    className={({ isActive }) =>
                      `flex items-center gap-3 px-3 py-2.5 rounded-xl text-xs font-semibold transition ${
                        isActive
                          ? 'bg-indigo-50 text-indigo-700 shadow-2xs font-bold'
                          : item.highlight
                          ? 'text-indigo-600 hover:bg-indigo-50/50'
                          : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                      }`
                    }
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    <span>{item.label}</span>
                  </NavLink>
                );
              })}
            </nav>
          </div>

          <div>
            <p className="px-3 text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-2">
              Account
            </p>
            <div className="space-y-1">
              <button
                onClick={() => setIsProfileModalOpen(true)}
                className="w-full flex items-center gap-3 px-3 py-2 rounded-xl text-xs font-semibold text-slate-600 hover:bg-slate-100 hover:text-slate-900 transition"
              >
                <UserCheck className="w-4 h-4 shrink-0" />
                <span>My Profile</span>
              </button>

              <button
                onClick={() => {
                  setIsPwdModalOpen(true);
                  setPwdError('');
                  setPwdMsg('');
                }}
                className="w-full flex items-center gap-3 px-3 py-2 rounded-xl text-xs font-semibold text-slate-600 hover:bg-slate-100 hover:text-slate-900 transition"
              >
                <KeyRound className="w-4 h-4 shrink-0" />
                <span>Change Password</span>
              </button>
            </div>
          </div>

          {/* Engine Highlights */}
          <div className="bg-gradient-to-br from-indigo-500/10 to-indigo-500/5 rounded-2xl p-3.5 border border-indigo-100/80">
            <div className="flex items-center gap-2 text-indigo-700 font-bold text-xs">
              <Sparkles className="w-3.5 h-3.5" />
              <span>SmartQP RAG Pipeline</span>
            </div>
            <p className="text-[11px] text-slate-600 mt-1 leading-relaxed">
              Course plan extraction with multi-set non-repetition and cosine uniqueness audit.
            </p>
          </div>
        </div>

        <div className="pt-3 border-t border-slate-100 flex flex-col gap-2">
          <button
            onClick={logout}
            className="w-full flex items-center justify-center gap-2 py-2 px-3 rounded-xl text-xs font-semibold text-rose-600 hover:bg-rose-50 transition border border-rose-100"
          >
            <LogOut className="w-3.5 h-3.5" />
            <span>Sign Out</span>
          </button>
          <div className="text-[10px] text-slate-400 text-center">SmartQP Institutional Edition</div>
        </div>
      </aside>

      {/* CHANGE PASSWORD MODAL */}
      {isPwdModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-sm w-full p-6 shadow-2xl border border-slate-100">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100 mb-4">
              <h3 className="text-sm font-bold text-slate-800 flex items-center gap-2">
                <KeyRound className="w-4 h-4 text-indigo-600" /> Change Password
              </h3>
              <button onClick={() => setIsPwdModalOpen(false)} className="text-slate-400 hover:text-slate-600">
                <X className="w-4 h-4" />
              </button>
            </div>

            {pwdError && (
              <div className="mb-3 p-2.5 bg-rose-50 border border-rose-200 rounded-xl text-xs text-rose-700">
                {pwdError}
              </div>
            )}
            {pwdMsg && (
              <div className="mb-3 p-2.5 bg-emerald-50 border border-emerald-200 rounded-xl text-xs text-emerald-800">
                {pwdMsg}
              </div>
            )}

            <form onSubmit={handlePasswordChange} className="space-y-3">
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">Current Password</label>
                <input
                  type="password"
                  required
                  autoComplete="current-password"
                  value={currentPwd}
                  onChange={(e) => setCurrentPwd(e.target.value)}
                  placeholder="••••••••"
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">New Password</label>
                <input
                  type="password"
                  required
                  value={newPwd}
                  onChange={(e) => setNewPwd(e.target.value)}
                  placeholder="••••••••"
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">Confirm New Password</label>
                <input
                  type="password"
                  required
                  value={confirmPwd}
                  onChange={(e) => setConfirmPwd(e.target.value)}
                  placeholder="••••••••"
                  className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setIsPwdModalOpen(false)}
                  className="px-3 py-1.5 text-xs text-slate-500 hover:bg-slate-100 rounded-xl"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="px-4 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-xs rounded-xl shadow-xs"
                >
                  {isSubmitting ? 'Updating...' : 'Update Password'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* PROFILE MODAL */}
      {isProfileModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-3xl max-w-sm w-full p-6 shadow-2xl border border-slate-100">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100 mb-4">
              <h3 className="text-sm font-bold text-slate-800 flex items-center gap-2">
                <UserCheck className="w-4 h-4 text-indigo-600" /> Faculty Profile
              </h3>
              <button onClick={() => setIsProfileModalOpen(false)} className="text-slate-400 hover:text-slate-600">
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="space-y-3 text-xs">
              <div>
                <span className="text-slate-400 block text-[10px] uppercase font-bold">Faculty Name</span>
                <span className="font-semibold text-slate-800">{user?.full_name}</span>
              </div>
              <div>
                <span className="text-slate-400 block text-[10px] uppercase font-bold">Faculty User ID</span>
                <span className="font-mono font-bold text-indigo-600">{user?.user_id || `FAC${user?.id}`}</span>
              </div>
              <div>
                <span className="text-slate-400 block text-[10px] uppercase font-bold">Official Email</span>
                <span className="text-slate-700">{user?.email}</span>
              </div>
              <div>
                <span className="text-slate-400 block text-[10px] uppercase font-bold">Registered Mobile</span>
                <span className="font-mono text-slate-700">{user?.mobile_number || 'Not Set'}</span>
              </div>
              <div>
                <span className="text-slate-400 block text-[10px] uppercase font-bold">Department</span>
                <span className="text-slate-700">{user?.department || 'Computer Science & Engineering'}</span>
              </div>
              <div>
                <span className="text-slate-400 block text-[10px] uppercase font-bold">Institution</span>
                <span className="text-slate-700">{user?.institute_name}</span>
              </div>
            </div>

            <div className="mt-5 pt-3 border-t border-slate-100 text-right">
              <button
                onClick={() => setIsProfileModalOpen(false)}
                className="px-4 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold text-xs rounded-xl"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
};
