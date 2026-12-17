import React, { useState, useEffect } from 'react';
import { useNavigate, useSearchParams, Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { apiClient } from '../api/client';
import {
  GraduationCap, ShieldCheck, UserPlus, Lock, User as UserIcon,
  Phone, KeyRound, Loader2, ArrowRight, CheckCircle2,
  AlertCircle, Eye, EyeOff, Building, Building2, Sparkles, Mail, RefreshCw,
  ClipboardCheck, ShieldAlert
} from 'lucide-react';

export const Login: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialParam = searchParams.get('tab');
  const initialTab: 'faculty' | 'admin' | 'moderator' =
    initialParam === 'admin' ? 'admin' : (initialParam === 'moderator' ? 'moderator' : 'faculty');

  // Active Tab: 'faculty' | 'moderator' | 'admin'
  const [activeTab, setActiveTab] = useState<'faculty' | 'admin' | 'moderator'>(initialTab);
  const [step, setStep] = useState<'credentials' | 'first_login_password' | 'mobile' | 'otp'>('credentials');
  const [hasAdmin, setHasAdmin] = useState<boolean | null>(null);

  // Credentials State
  const [userIdOrEmail, setUserIdOrEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);

  // First Login Password Change State (Faculty)
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showNewPassword, setShowNewPassword] = useState(false);

  // OTP State
  const [tempToken, setTempToken] = useState('');
  const [maskedEmail, setMaskedEmail] = useState('');
  const [maskedMobile, setMaskedMobile] = useState('');
  const [devOtp, setDevOtp] = useState('');
  const [enteredMobile, setEnteredMobile] = useState('');
  const [otpCode, setOtpCode] = useState('');
  const [resendCooldown, setResendCooldown] = useState(0);

  const [error, setError] = useState('');
  const [isModeratorDisabledError, setIsModeratorDisabledError] = useState(false);
  const [successMsg, setSuccessMsg] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  const { login } = useAuth();
  const navigate = useNavigate();

  // Cooldown timer for OTP resend
  useEffect(() => {
    let timer: any;
    if (resendCooldown > 0) {
      timer = setInterval(() => setResendCooldown(prev => prev - 1), 1000);
    }
    return () => clearInterval(timer);
  }, [resendCooldown]);

  // Check admin setup status on load
  useEffect(() => {
    const checkAdmin = async () => {
      try {
        const res = await apiClient.getAdminStatus();
        setHasAdmin(res.data.has_admin);
      } catch (e) {
        setHasAdmin(true);
      }
    };
    checkAdmin();
  }, []);

  // Sync activeTab when URL searchParams change
  useEffect(() => {
    const tabParam = searchParams.get('tab');
    if (tabParam === 'admin') {
      setActiveTab('admin');
      setStep('credentials');
    } else if (tabParam === 'moderator') {
      setActiveTab('moderator');
      setStep('credentials');
    } else if (tabParam === 'faculty') {
      setActiveTab('faculty');
      setStep('credentials');
    }
  }, [searchParams]);

  // Reset errors and step when switching tabs
  const handleTabSwitch = (tab: 'faculty' | 'admin' | 'moderator') => {
    setActiveTab(tab);
    setStep('credentials');
    setError('');
    setIsModeratorDisabledError(false);
    setSuccessMsg('');
    setOtpCode('');
    setSearchParams({ tab });
  };

  // 1. Submit Credentials (Faculty, Moderator, or Admin)
  const handleCredentialsSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setIsModeratorDisabledError(false);
    setSuccessMsg('');
    setIsLoading(true);

    try {
      const res = await apiClient.loginStep1({
        user_id_or_email: userIdOrEmail,
        password,
        portal: activeTab
      });

      if (res.data.status === 'requires_otp' || (!res.data.access_token && res.data.temp_token)) {
        setTempToken(res.data.temp_token || '');
        setMaskedEmail(res.data.masked_email || 'your registered email');
        if (res.data.dev_otp) {
          setDevOtp(res.data.dev_otp);
        }
        setResendCooldown(60);
        setSuccessMsg(`A 6-digit verification code has been dispatched to ${res.data.masked_email || 'your registered email'}.`);
        setStep('otp');
      } else if (res.data.status === 'requires_first_login_password_change') {
        setTempToken(res.data.temp_token || '');
        setStep('first_login_password');
      } else if (res.data.access_token && res.data.user) {
        login(res.data.access_token, res.data.user);
        if (activeTab === 'admin' || res.data.user.role === 'admin') {
          navigate('/admin/dashboard');
        } else if (activeTab === 'moderator' || res.data.user.role === 'moderator') {
          navigate('/moderator/dashboard');
        } else {
          navigate('/');
        }
      }
    } catch (err: any) {
      const detail = err.response?.data?.detail || 'Invalid User ID or password. Please verify credentials.';
      if (err.response?.status === 403 && detail.toLowerCase().includes('moderator access disabled')) {
        setIsModeratorDisabledError(true);
      }
      setError(detail);
    } finally {
      setIsLoading(false);
    }
  };

  const handleResendOtp = async () => {
    if (!tempToken || resendCooldown > 0) return;
    setError('');
    setIsLoading(true);
    try {
      const purposeMap = {
        admin: 'admin_login',
        moderator: 'moderator_login',
        faculty: 'login'
      };
      const res = await apiClient.resendOtp({
        temp_token: tempToken,
        purpose: purposeMap[activeTab] || 'login'
      });
      if (res.data.dev_otp) {
        setDevOtp(res.data.dev_otp);
      }
      setResendCooldown(60);
      setSuccessMsg(res.data.message || 'New verification code has been dispatched to your email.');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to resend OTP. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  // 1b. Change Initial Password (Faculty First Login)
  const handleFirstLoginPasswordSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    if (newPassword !== confirmPassword) {
      setError('New password and confirm password do not match.');
      return;
    }
    if (newPassword.length < 8 || !/[A-Za-z]/.test(newPassword) || !/\d/.test(newPassword)) {
      setError('Password must be at least 8 characters and contain both letters and numbers.');
      return;
    }

    setIsLoading(true);
    try {
      const res = await apiClient.firstLoginChangePassword({
        temp_token: tempToken,
        new_password: newPassword,
        confirm_password: confirmPassword
      });

      if (res.data.status === 'requires_otp' && res.data.temp_token) {
        // New password saved; sign-in continues with the code emailed to the registered address
        setTempToken(res.data.temp_token);
        setMaskedEmail(res.data.masked_email || 'your registered email');
        if ((res.data as any).dev_otp) setDevOtp((res.data as any).dev_otp);
        setResendCooldown(60);
        setSuccessMsg(`Password updated. A 6-digit verification code has been sent to ${res.data.masked_email || 'your registered email'}.`);
        setStep('otp');
      } else if (res.data.access_token && res.data.user) {
        login(res.data.access_token, res.data.user);
        navigate('/');
      } else {
        setSuccessMsg('Initial password updated! Please sign in with your new password.');
        setStep('credentials');
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to update temporary password.');
    } finally {
      setIsLoading(false);
    }
  };

  // 2. Dispatch OTP to Registered Mobile
  const handleSendOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setIsLoading(true);

    try {
      const res = await apiClient.sendOtp({
        temp_token: tempToken,
        mobile_number: enteredMobile,
        purpose: activeTab === 'admin' ? 'admin_login' : (activeTab === 'moderator' ? 'moderator_login' : 'login')
      });

      setSuccessMsg(res.data.message);
      setStep('otp');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Entered mobile number does not match the registered number for this account.');
    } finally {
      setIsLoading(false);
    }
  };

  // 3. Verify OTP
  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setIsLoading(true);

    try {
      const res = await apiClient.verifyOtp({
        temp_token: tempToken,
        otp_code: otpCode,
        purpose: activeTab === 'admin' ? 'admin_login' : (activeTab === 'moderator' ? 'moderator_login' : 'login')
      });

      login(res.data.access_token, res.data.user);

      if (activeTab === 'admin' || res.data.user.role === 'admin') {
        navigate('/admin/dashboard');
      } else if (activeTab === 'moderator' || res.data.user.role === 'moderator') {
        navigate('/moderator/dashboard');
      } else {
        navigate('/');
      }
    } catch (err: any) {
      const detail = err.response?.data?.detail || 'Invalid or expired OTP code.';
      if (err.response?.status === 403 && detail.toLowerCase().includes('moderator access disabled')) {
        setIsModeratorDisabledError(true);
      }
      setError(detail);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-indigo-950 flex flex-col justify-center py-10 sm:px-6 lg:px-8 text-slate-100 font-sans">
      {/* Brand Header */}
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center">
        <div className="inline-flex items-center justify-center w-14 h-14 rounded-2xl bg-gradient-to-tr from-amber-500 to-indigo-600 text-white shadow-xl shadow-indigo-950/60 mb-3 border border-indigo-400/30">
          <GraduationCap className="w-8 h-8" />
        </div>
        <h2 className="text-3xl font-extrabold text-white tracking-tight">
          Smart<span className="text-amber-400">QP</span>
        </h2>
        <p className="mt-1 text-xs uppercase tracking-wider font-bold text-slate-400">
          AI-Based Question Paper Generation & Three-Level Assessment Workflow
        </p>
      </div>

      <div className="mt-6 sm:mx-auto sm:w-full sm:max-w-lg px-4">
        <div className="bg-slate-800/90 backdrop-blur-md py-7 px-6 sm:px-8 shadow-2xl rounded-3xl border border-slate-700/80">

          {/* HEADER / SELECTOR TITLE */}
          <div className="flex items-center justify-between mb-3 px-1">
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
              Select Portal / Sign In Role:
            </span>
            <span className={`text-[11px] font-bold px-2 py-0.5 rounded-full ${
              activeTab === 'admin'
                ? 'bg-amber-400/20 text-amber-300 border border-amber-400/30'
                : activeTab === 'moderator'
                ? 'bg-teal-500/20 text-teal-300 border border-teal-500/30'
                : 'bg-indigo-500/20 text-indigo-300 border border-indigo-500/30'
            }`}>
              {activeTab === 'admin'
                ? '🛡️ Admin Portal Active'
                : activeTab === 'moderator'
                ? '📋 Moderator Portal Active'
                : '🎓 Faculty Portal Active'}
            </span>
          </div>

          {/* 3-TAB SELECTOR (Faculty Login | Moderator Login | Admin Login) */}
          <div className="grid grid-cols-3 gap-1.5 p-1.5 bg-slate-900/90 rounded-2xl border border-slate-700 mb-6 shadow-inner">
            <button
              type="button"
              onClick={() => handleTabSwitch('faculty')}
              className={`py-2 px-2 rounded-xl text-xs font-bold transition flex items-center justify-center gap-1.5 ${
                activeTab === 'faculty'
                  ? 'bg-indigo-600 text-white shadow-lg shadow-indigo-600/30 ring-2 ring-indigo-400/50'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/50'
              }`}
            >
              <GraduationCap className="w-3.5 h-3.5 shrink-0" />
              <span>Faculty</span>
            </button>

            <button
              type="button"
              onClick={() => handleTabSwitch('moderator')}
              className={`py-2 px-2 rounded-xl text-xs font-bold transition flex items-center justify-center gap-1.5 ${
                activeTab === 'moderator'
                  ? 'bg-teal-500 text-slate-950 font-black shadow-lg shadow-teal-500/30 ring-2 ring-teal-400'
                  : 'text-teal-400/70 hover:text-teal-300 hover:bg-slate-800/50'
              }`}
            >
              <ClipboardCheck className="w-3.5 h-3.5 shrink-0" />
              <span>Moderator</span>
            </button>

            <button
              type="button"
              onClick={() => handleTabSwitch('admin')}
              className={`py-2 px-2 rounded-xl text-xs font-bold transition flex items-center justify-center gap-1.5 ${
                activeTab === 'admin'
                  ? 'bg-amber-400 text-slate-950 shadow-lg shadow-amber-400/30 font-black ring-2 ring-amber-400'
                  : 'text-amber-400/70 hover:text-amber-300 hover:bg-slate-800/50'
              }`}
            >
              <ShieldCheck className="w-3.5 h-3.5 shrink-0" />
              <span>Admin</span>
            </button>
          </div>

          {/* Prominent Disabled Moderator Alert Banner */}
          {isModeratorDisabledError && (
            <div className="mb-5 p-4 bg-rose-950/80 border-2 border-rose-500/80 rounded-2xl shadow-xl flex items-start gap-3 text-left animate-pulse">
              <ShieldAlert className="w-6 h-6 text-rose-400 shrink-0 mt-0.5" />
              <div>
                <p className="font-extrabold text-sm text-rose-200 uppercase tracking-wide">
                  Moderator Access Disabled
                </p>
                <p className="text-xs text-rose-300 mt-1 leading-relaxed">
                  Your Moderator account access has been disabled by the administrator. Please contact the administrator for further assistance.
                </p>
              </div>
            </div>
          )}

          {/* Standard Feedback Alerts */}
          {error && !isModeratorDisabledError && (
            <div className="mb-4 p-3 bg-rose-500/20 border border-rose-500/40 rounded-xl text-xs font-semibold text-rose-300 flex items-start gap-2">
              <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {successMsg && (
            <div className="mb-4 p-3 bg-emerald-500/20 border border-emerald-500/40 rounded-xl text-xs font-semibold text-emerald-300 flex items-start gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
              <span>{successMsg}</span>
            </div>
          )}

          {/* LOGIN FLOW (CREDENTIALS -> OTP) */}
          {step === 'credentials' && (
            <form className="space-y-4" onSubmit={handleCredentialsSubmit}>
              <div className="border-b border-slate-700/80 pb-3 flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-bold text-white">
                    {activeTab === 'admin'
                      ? 'Administrator Sign In'
                      : activeTab === 'moderator'
                      ? 'Question Paper Moderator Sign In'
                      : 'Faculty / User Sign In'}
                  </h3>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    {activeTab === 'admin'
                      ? 'Enter Admin User ID and institutional credentials'
                      : activeTab === 'moderator'
                      ? 'Enter Moderator User ID to review faculty paper submissions'
                      : 'Enter your assigned Faculty User ID and password'}
                  </p>
                </div>
                <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                  activeTab === 'admin'
                    ? 'bg-amber-400/20 text-amber-300'
                    : activeTab === 'moderator'
                    ? 'bg-teal-500/20 text-teal-300'
                    : 'bg-indigo-500/20 text-indigo-300'
                }`}>
                  {activeTab === 'admin' ? 'Admin' : activeTab === 'moderator' ? 'Moderator' : 'Faculty'}
                </span>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">
                  {activeTab === 'admin'
                    ? 'Admin User ID or Email'
                    : activeTab === 'moderator'
                    ? 'Moderator User ID or Email'
                    : 'Faculty User ID or Email'}
                </label>
                <div className="relative">
                  <UserIcon className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <input
                    type="text"
                    required
                    value={userIdOrEmail}
                    onChange={(e) => setUserIdOrEmail(e.target.value)}
                    placeholder={
                      activeTab === 'admin'
                        ? 'e.g. ADM001 or admin@university.edu'
                        : activeTab === 'moderator'
                        ? 'e.g. MOD001 or moderator@university.edu'
                        : 'e.g. FAC001 or faculty@university.edu'
                    }
                    className="w-full pl-10 pr-4 py-2.5 bg-slate-900/80 border border-slate-600 rounded-xl text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="block text-xs font-semibold text-slate-300">Password</label>
                  <Link to="/forgot-password" className="text-[11px] font-semibold text-indigo-300 hover:text-indigo-200">
                    Forgot password?
                  </Link>
                </div>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full pl-10 pr-10 py-2.5 bg-slate-900/80 border border-slate-600 rounded-xl text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3 top-3 text-slate-400 hover:text-slate-200"
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <button
                type="submit"
                disabled={isLoading}
                className={`w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl text-xs font-bold transition shadow-md disabled:opacity-50 ${
                  activeTab === 'admin'
                    ? 'bg-amber-400 hover:bg-amber-300 text-slate-950 shadow-amber-400/20'
                    : activeTab === 'moderator'
                    ? 'bg-teal-500 hover:bg-teal-400 text-slate-950 shadow-teal-500/20 font-black'
                    : 'bg-indigo-600 hover:bg-indigo-500 text-white shadow-indigo-600/20'
                }`}
              >
                {isLoading ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : activeTab === 'admin' ? (
                  <>Sign In to Admin Portal <ArrowRight className="w-4 h-4" /></>
                ) : activeTab === 'moderator' ? (
                  <>Sign In to Moderator Portal <ArrowRight className="w-4 h-4" /></>
                ) : (
                  <>Sign In to Faculty Portal <ArrowRight className="w-4 h-4" /></>
                )}
              </button>

              {/* Bottom Helpers */}
              <div className="pt-3 border-t border-slate-700/60 text-center text-xs space-y-2">
                <p className="text-[11px] text-slate-400">
                  {activeTab === 'moderator'
                    ? 'Moderator accounts are assigned and activated by University Administration.'
                    : activeTab === 'faculty'
                    ? 'Faculty accounts are provisioned by University Administration.'
                    : 'Institutional credentials required.'}
                </p>

                {activeTab === 'admin' && hasAdmin === false && (
                  <div className="p-3 bg-amber-500/10 border border-amber-500/30 rounded-xl text-left">
                    <p className="font-bold text-amber-300 text-xs">Primary Administrator Setup Required</p>
                    <p className="text-slate-400 text-[11px] mt-0.5">
                      No administrator account is configured yet. Click below to initialize the system.
                    </p>
                    <Link
                      to="/admin/login"
                      className="inline-flex items-center gap-1.5 text-amber-400 font-bold hover:underline text-xs mt-2 bg-amber-500/20 px-2.5 py-1.5 rounded-lg border border-amber-500/30 hover:bg-amber-500/30 transition"
                    >
                      <ShieldCheck className="w-3.5 h-3.5" /> Initialize Primary Administrator →
                    </Link>
                  </div>
                )}
              </div>
            </form>
          )}

          {/* STEP 1b: FIRST LOGIN PASSWORD CHANGE (FACULTY ONLY) */}
          {step === 'first_login_password' && (
            <form className="space-y-4" onSubmit={handleFirstLoginPasswordSubmit}>
              <div className="border-b border-amber-500/30 pb-3">
                <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-amber-500/20 text-amber-300 uppercase">
                  First Login Security Requirement
                </span>
                <h3 className="text-sm font-bold text-white mt-1">Change Temporary Password</h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Please set your personal confidential password before continuing.
                </p>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">New Password</label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <input
                    type={showNewPassword ? 'text' : 'password'}
                    required
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="At least 6 characters"
                    className="w-full pl-10 pr-10 py-2.5 bg-slate-900/80 border border-slate-600 rounded-xl text-xs text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                  <button
                    type="button"
                    onClick={() => setShowNewPassword(!showNewPassword)}
                    className="absolute right-3 top-3 text-slate-400 hover:text-slate-200"
                  >
                    {showNewPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">Confirm New Password</label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <input
                    type="password"
                    required
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Re-enter new password"
                    className="w-full pl-10 pr-4 py-2.5 bg-slate-900/80 border border-slate-600 rounded-xl text-xs text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={isLoading}
                className="w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-500 shadow-md transition disabled:opacity-50"
              >
                {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <>Save Password & Proceed to OTP <ArrowRight className="w-4 h-4" /></>}
              </button>
            </form>
          )}

          {/* STEP 2: ENTER REGISTERED MOBILE FOR OTP */}
          {step === 'mobile' && (
            <form className="space-y-4" onSubmit={handleSendOtp}>
              <div className="border-b border-slate-700/80 pb-3">
                <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-indigo-500/20 text-indigo-300 uppercase">
                  Two-Factor Authentication
                </span>
                <h3 className="text-sm font-bold text-white mt-1">Verify Registered Mobile</h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Confirm the mobile number registered with this account ending with{' '}
                  <span className="font-mono text-amber-300 font-bold">{maskedMobile}</span> to receive the 6-digit OTP.
                </p>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">
                  Registered Mobile Number
                </label>
                <div className="relative">
                  <Phone className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <input
                    type="text"
                    required
                    value={enteredMobile}
                    onChange={(e) => setEnteredMobile(e.target.value)}
                    placeholder="e.g. +91 9876543200"
                    className="w-full pl-10 pr-4 py-2.5 bg-slate-900/80 border border-slate-600 rounded-xl text-xs text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
              </div>

              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setStep('credentials')}
                  className="w-1/3 py-2 px-3 rounded-xl text-xs font-semibold text-slate-400 bg-slate-700/60 hover:bg-slate-700 transition"
                >
                  Back
                </button>
                <button
                  type="submit"
                  disabled={isLoading}
                  className={`w-2/3 flex items-center justify-center gap-2 py-2 px-4 rounded-xl text-xs font-bold transition disabled:opacity-50 ${
                    activeTab === 'admin'
                      ? 'bg-amber-400 hover:bg-amber-300 text-slate-950 font-extrabold'
                      : activeTab === 'moderator'
                      ? 'bg-teal-500 hover:bg-teal-400 text-slate-950 font-extrabold'
                      : 'bg-indigo-600 hover:bg-indigo-500 text-white'
                  }`}
                >
                  {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <>Dispatch OTP Code <ArrowRight className="w-4 h-4" /></>}
                </button>
              </div>
            </form>
          )}

          {/* STEP 2: EMAIL OTP CODE VERIFICATION */}
          {step === 'otp' && (
            <form className="space-y-4" onSubmit={handleVerifyOtp}>
              <div className="border-b border-slate-700/80 pb-3">
                <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/20 text-emerald-300 uppercase">
                  Two-Factor Authentication
                </span>
                <h3 className="text-sm font-bold text-white mt-1">Enter Email Verification Code</h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  A 6-digit OTP has been sent to your registered email address.
                </p>
              </div>

              <div className="p-3.5 bg-slate-900/90 border border-slate-700/80 rounded-xl text-xs text-slate-300 flex items-start gap-2.5">
                <Mail className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                <div className="w-full">
                  <p className="font-semibold text-white">Verification Code Dispatched</p>
                  <p className="text-[11px] text-slate-400 mt-0.5 leading-relaxed">
                    A 6-digit OTP code has been sent to your email:{' '}
                    <span className="font-mono text-amber-300 font-bold">{maskedEmail}</span>.
                    <br />
                    <span className="text-[10px] text-slate-400 italic">
                      (Please check your University Webmail Inbox and Junk/Spam folder).
                    </span>
                  </p>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">6-Digit Email OTP</label>
                <div className="relative">
                  <KeyRound className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <input
                    type="text"
                    required
                    maxLength={6}
                    autoFocus
                    value={otpCode}
                    onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, ''))}
                    placeholder="••••••"
                    className="w-full pl-10 pr-4 py-2.5 bg-slate-900/80 border border-slate-600 rounded-xl text-lg font-mono tracking-widest text-center text-amber-300 placeholder-slate-600 focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
              </div>

              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setStep('credentials');
                    setOtpCode('');
                  }}
                  className="w-1/3 py-2 px-3 rounded-xl text-xs font-semibold text-slate-400 bg-slate-700/60 hover:bg-slate-700 transition"
                >
                  Back
                </button>
                <button
                  type="submit"
                  disabled={isLoading || otpCode.length < 6}
                  className="w-2/3 flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl text-xs font-bold text-slate-950 bg-emerald-400 hover:bg-emerald-300 shadow-md shadow-emerald-400/20 transition disabled:opacity-50"
                >
                  {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <>Verify OTP & Sign In <ArrowRight className="w-4 h-4" /></>}
                </button>
              </div>

              <div className="text-center pt-2">
                <button
                  type="button"
                  onClick={handleResendOtp}
                  disabled={isLoading || resendCooldown > 0}
                  className="text-xs text-indigo-400 hover:text-indigo-300 hover:underline inline-flex items-center gap-1.5 disabled:text-slate-500 disabled:no-underline"
                >
                  <RefreshCw className="w-3 h-3" />
                  {resendCooldown > 0
                    ? `Resend available in ${resendCooldown}s`
                    : "Didn't receive code? Resend to Email"}
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
};

