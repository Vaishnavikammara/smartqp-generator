import React, { useState, useEffect } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { apiClient } from '../../api/client';
import {
  ShieldCheck, Lock, User as UserIcon, Mail, KeyRound,
  Loader2, ArrowRight, Building, CheckCircle2, AlertCircle, Eye, EyeOff, RotateCcw
} from 'lucide-react';

export const AdminLogin: React.FC = () => {
  const [hasAdmin, setHasAdmin] = useState<boolean | null>(null);
  const [isSetupMode, setIsSetupMode] = useState(false);

  // Form State
  const [userIdOrEmail, setUserIdOrEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);

  // OTP Verification Stage
  const [step, setStep] = useState<'credentials' | 'otp'>('credentials');
  const [tempToken, setTempToken] = useState('');
  const [maskedEmail, setMaskedEmail] = useState('');
  const [devOtp, setDevOtp] = useState<string | null>(null);
  const [otpCode, setOtpCode] = useState('');

  // Setup Form State - Empty so user provides their own details
  const [setupUserId, setSetupUserId] = useState('');
  const [setupName, setSetupName] = useState('');
  const [setupEmail, setSetupEmail] = useState('');
  const [setupMobile, setSetupMobile] = useState('');
  const [setupInstitute, setSetupInstitute] = useState('');
  const [setupDepartment, setSetupDepartment] = useState('');
  const [setupPassword, setSetupPassword] = useState('');

  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  const { login } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    const checkStatus = async () => {
      try {
        const res = await apiClient.getAdminStatus();
        setHasAdmin(res.data.has_admin);
        if (!res.data.has_admin) {
          setIsSetupMode(true);
        }
      } catch (e) {
        console.error('Error checking admin status', e);
        setHasAdmin(true);
      }
    };
    checkStatus();
  }, []);

  // Handle Step 1: Credentials
  const handleCredentialsSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccessMsg('');
    setIsLoading(true);

    try {
      const res = await apiClient.loginStep1({
        user_id_or_email: userIdOrEmail,
        password,
        portal: 'admin'
      });

      if (res.data.status === 'requires_otp') {
        setTempToken(res.data.temp_token || '');
        setMaskedEmail(res.data.masked_email || '');
        setDevOtp(res.data.dev_otp || null);
        setStep('otp');
        setSuccessMsg(res.data.message || 'OTP verification code has been sent to your email.');
      } else if (res.data.access_token && res.data.user) {
        login(res.data.access_token, res.data.user);
        navigate('/admin/dashboard');
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Invalid admin credentials. Access denied.');
    } finally {
      setIsLoading(false);
    }
  };

  // Handle Resend OTP
  const handleResendOtp = async () => {
    if (!tempToken) return;
    setError('');
    setIsLoading(true);
    try {
      const res = await apiClient.resendOtp({ temp_token: tempToken });
      setSuccessMsg(res.data.message || 'A fresh OTP has been sent to your email.');
      if (res.data.dev_otp) {
        setDevOtp(res.data.dev_otp);
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to resend OTP.');
    } finally {
      setIsLoading(false);
    }
  };

  // Handle Step 2: Verify OTP
  const handleOtpSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setIsLoading(true);

    try {
      const res = await apiClient.verifyOtp({
        temp_token: tempToken,
        otp_code: otpCode,
        purpose: 'admin_login'
      });

      login(res.data.access_token, res.data.user);
      navigate('/admin/dashboard');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Invalid or expired OTP. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  // Handle Initial Admin Setup
  const handleSetupSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setIsLoading(true);

    try {
      const res = await apiClient.setupInitialAdmin({
        user_id: setupUserId,
        full_name: setupName,
        email: setupEmail,
        mobile_number: setupMobile,
        institute_name: setupInstitute,
        department: setupDepartment,
        password: setupPassword
      });

      if (res.data.access_token && res.data.user) {
        login(res.data.access_token, res.data.user);
        navigate('/admin/dashboard');
      } else {
        setSuccessMsg(res.data.message);
        setIsSetupMode(false);
        setHasAdmin(true);
        setUserIdOrEmail(setupUserId);
        setStep('credentials');
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to setup admin account.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-indigo-950 flex flex-col justify-center py-12 sm:px-6 lg:px-8 text-slate-100">
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center">
        <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-gradient-to-tr from-amber-500 to-indigo-600 text-white shadow-xl shadow-indigo-950 mb-4 border border-indigo-400/30">
          <ShieldCheck className="w-9 h-9" />
        </div>
        <h2 className="text-3xl font-extrabold text-white tracking-tight">
          Smart<span className="text-amber-400">QP</span> <span className="text-indigo-400 font-light text-xl">Admin Portal</span>
        </h2>
        <p className="mt-2 text-xs text-slate-400 tracking-wide uppercase font-semibold">
          University & College Examination Administration
        </p>
      </div>

      <div className="mt-8 sm:mx-auto sm:w-full sm:max-w-md px-4">
        <div className="bg-slate-800/90 backdrop-blur-md py-8 px-6 sm:px-10 shadow-2xl rounded-3xl border border-slate-700">
          {error && (
            <div className="mb-5 p-3.5 bg-rose-500/15 border border-rose-500/30 rounded-xl text-xs font-medium text-rose-300 flex items-start gap-2.5">
              <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {successMsg && (
            <div className="mb-5 p-3.5 bg-emerald-500/15 border border-emerald-500/30 rounded-xl text-xs font-medium text-emerald-300 flex items-start gap-2.5">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
              <span>{successMsg}</span>
            </div>
          )}

          {/* SETUP MODE (When no admin exists yet) */}
          {isSetupMode ? (
            <form className="space-y-4" onSubmit={handleSetupSubmit}>
              <div className="border-b border-slate-700 pb-3">
                <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-amber-500/20 text-amber-300 border border-amber-500/40 uppercase tracking-wider">
                  Initial Setup Required
                </span>
                <h3 className="text-lg font-bold text-white mt-2">Create Primary Administrator</h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Secure initial setup for institutional administrator. Once created, public registration is locked.
                </p>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">Admin User ID</label>
                <input
                  type="text"
                  required
                  value={setupUserId}
                  onChange={(e) => setSetupUserId(e.target.value)}
                  placeholder="e.g. ADM001 / ADMIN_CE"
                  className="w-full px-3.5 py-2.5 bg-slate-900/80 border border-slate-600 rounded-xl text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-amber-500"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  value={setupName}
                  onChange={(e) => setSetupName(e.target.value)}
                  placeholder="e.g. Dr. K. Srinivasan (Dean / Exam Controller)"
                  className="w-full px-3.5 py-2.5 bg-slate-900/80 border border-slate-600 rounded-xl text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-amber-500"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">Official Email</label>
                  <input
                    type="email"
                    required
                    value={setupEmail}
                    onChange={(e) => setSetupEmail(e.target.value)}
                    placeholder="coe@university.edu"
                    className="w-full px-3.5 py-2.5 bg-slate-900/80 border border-slate-600 rounded-xl text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">Mobile (Optional)</label>
                  <input
                    type="text"
                    value={setupMobile}
                    onChange={(e) => setSetupMobile(e.target.value)}
                    placeholder="+91 9876543210"
                    className="w-full px-3.5 py-2.5 bg-slate-900/80 border border-slate-600 rounded-xl text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">University / Institute</label>
                  <input
                    type="text"
                    required
                    value={setupInstitute}
                    onChange={(e) => setSetupInstitute(e.target.value)}
                    placeholder="e.g. Presidency University"
                    className="w-full px-3.5 py-2.5 bg-slate-900/80 border border-slate-600 rounded-xl text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">Department</label>
                  <input
                    type="text"
                    value={setupDepartment}
                    onChange={(e) => setSetupDepartment(e.target.value)}
                    placeholder="e.g. Examination Cell"
                    className="w-full px-3.5 py-2.5 bg-slate-900/80 border border-slate-600 rounded-xl text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">Master Password</label>
                <input
                  type="password"
                  required
                  value={setupPassword}
                  onChange={(e) => setSetupPassword(e.target.value)}
                  placeholder="••••••••••••"
                  className="w-full px-3.5 py-2.5 bg-slate-900/80 border border-slate-600 rounded-xl text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-amber-500"
                />
              </div>

              <button
                type="submit"
                disabled={isLoading}
                className="w-full mt-2 flex items-center justify-center gap-2 py-3 px-4 rounded-xl text-sm font-bold text-slate-950 bg-gradient-to-r from-amber-400 to-amber-500 hover:from-amber-300 hover:to-amber-400 shadow-lg shadow-amber-500/20 transition disabled:opacity-50"
              >
                {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <ShieldCheck className="w-4 h-4" />}
                Complete Administrator Setup
              </button>
            </form>
          ) : step === 'credentials' ? (
            /* STEP 1: CREDENTIALS */
            <form className="space-y-4" onSubmit={handleCredentialsSubmit}>
              <div className="border-b border-slate-700 pb-3">
                <h3 className="text-base font-bold text-white">Administrator Authentication</h3>
                <p className="text-xs text-slate-400 mt-0.5">Enter assigned Admin User ID and password</p>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">
                  Admin User ID or Email
                </label>
                <div className="relative">
                  <UserIcon className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <input
                    type="text"
                    required
                    value={userIdOrEmail}
                    onChange={(e) => setUserIdOrEmail(e.target.value)}
                    placeholder="e.g. ADM001 or admin@university.edu"
                    className="w-full pl-10 pr-4 py-2.5 bg-slate-900/80 border border-slate-600 rounded-xl text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">Password</label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full pl-10 pr-10 py-2.5 bg-slate-900/80 border border-slate-600 rounded-xl text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-amber-500"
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
                className="w-full flex items-center justify-center gap-2 py-3 px-4 rounded-xl text-sm font-bold text-slate-950 bg-amber-400 hover:bg-amber-300 shadow-md shadow-amber-400/20 transition disabled:opacity-50"
              >
                {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <>Sign In as Administrator <ArrowRight className="w-4 h-4" /></>}
              </button>
            </form>
          ) : (
            /* STEP 2: EMAIL OTP VERIFICATION */
            <form className="space-y-4" onSubmit={handleOtpSubmit}>
              <div className="border-b border-slate-700 pb-3">
                <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 uppercase">
                  Step 2 of 2: Email OTP Authentication
                </span>
                <h3 className="text-base font-bold text-white mt-1.5">Enter Verification Code</h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  A 6-digit OTP code has been dispatched to your email <span className="font-semibold text-amber-300">{maskedEmail}</span>.
                </p>
              </div>

              <div className="p-3.5 bg-slate-900/90 border border-slate-700 rounded-xl text-xs text-slate-300 flex items-start gap-2.5">
                <Mail className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                <div>
                  <p className="font-semibold text-white">Verification Code Sent via Email</p>
                  <p className="text-[11px] text-slate-400 mt-0.5">
                    Please check your inbox (and spam/junk folder) for <span className="font-mono text-amber-300">{maskedEmail}</span>. Code is valid for 5 minutes.
                  </p>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">
                  6-Digit OTP Code
                </label>
                <div className="relative">
                  <KeyRound className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <input
                    type="text"
                    required
                    maxLength={6}
                    value={otpCode}
                    onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, ''))}
                    placeholder="123456"
                    className="w-full pl-10 pr-4 py-3 bg-slate-900/80 border border-slate-600 rounded-xl text-lg font-mono tracking-widest text-center text-amber-300 placeholder-slate-600 focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
              </div>

              <div className="flex gap-2.5">
                <button
                  type="button"
                  onClick={() => {
                    setStep('credentials');
                    setOtpCode('');
                  }}
                  className="w-1/3 py-2.5 px-3 rounded-xl text-xs font-semibold text-slate-400 bg-slate-700/60 hover:bg-slate-700 transition"
                >
                  Back
                </button>
                <button
                  type="submit"
                  disabled={isLoading || otpCode.length < 6}
                  className="w-2/3 flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl text-sm font-bold text-slate-950 bg-emerald-400 hover:bg-emerald-300 shadow-md shadow-emerald-400/20 transition disabled:opacity-50"
                >
                  {isLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <>Verify & Open Dashboard <ArrowRight className="w-4 h-4" /></>}
                </button>
              </div>

              <div className="text-center pt-2">
                <button
                  type="button"
                  onClick={handleResendOtp}
                  disabled={isLoading}
                  className="inline-flex items-center gap-1.5 text-xs text-amber-400 hover:text-amber-300 hover:underline transition font-medium disabled:opacity-50"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                  Didn't receive email? Resend OTP
                </button>
              </div>
            </form>
          )}

          <div className="mt-6 pt-5 border-t border-slate-700/80 flex items-center justify-between text-xs text-slate-400">
            <Link to="/login" className="text-indigo-400 hover:text-indigo-300 hover:underline">
              ← Switch to Faculty Login
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
};
