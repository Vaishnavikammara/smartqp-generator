import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiClient } from '../api/client';
import { GraduationCap, Mail, Lock, Loader2, ArrowLeft, CheckCircle2, ShieldCheck, KeyRound } from 'lucide-react';

type Step = 'identify' | 'otp' | 'password' | 'done';

const inputCls =
  'w-full pl-10 pr-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:bg-white transition';

/**
 * Password reset in three verified steps:
 * 1. enter User ID or registered email -> a 6-digit code goes to the account's REGISTERED email
 * 2. enter that code
 * 3. choose a new password
 */
export const ForgotPassword: React.FC = () => {
  const [step, setStep] = useState<Step>('identify');
  const [identifier, setIdentifier] = useState('');
  const [resetToken, setResetToken] = useState('');
  const [resetSession, setResetSession] = useState('');
  const [otp, setOtp] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [info, setInfo] = useState('');
  const [devOtp, setDevOtp] = useState<string | null>(null);
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [cooldown, setCooldown] = useState(0);

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setTimeout(() => setCooldown(c => c - 1), 1000);
    return () => clearTimeout(t);
  }, [cooldown]);

  const requestCode = async (e?: React.FormEvent) => {
    e?.preventDefault();
    setError('');
    setIsLoading(true);
    try {
      const res = await apiClient.forgotPasswordRequestOtp({ user_id_or_email: identifier.trim() });
      setResetToken(res.data.reset_token);
      setDevOtp(res.data.dev_otp || null);
      setInfo(res.data.message);
      setCooldown(30);
      setOtp('');
      setStep('otp');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Could not send the verification code. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  const verifyCode = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!/^\d{6}$/.test(otp)) {
      setError('Enter the 6-digit code from your email.');
      return;
    }
    setIsLoading(true);
    try {
      const res = await apiClient.forgotPasswordVerifyOtp({ reset_token: resetToken, otp_code: otp });
      setResetSession(res.data.reset_session);
      setInfo(`Code verified for ${res.data.masked_email}. Choose a new password.`);
      setStep('password');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Invalid or expired code.');
    } finally {
      setIsLoading(false);
    }
  };

  const resetPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (newPassword !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    if (newPassword.length < 8 || !/[A-Za-z]/.test(newPassword) || !/\d/.test(newPassword)) {
      setError('Password must be at least 8 characters and contain both letters and numbers.');
      return;
    }
    setIsLoading(true);
    try {
      const res = await apiClient.forgotPasswordReset({ reset_session: resetSession, new_password: newPassword, confirm_password: confirmPassword });
      setInfo(res.data.message);
      setStep('done');
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to reset password. Please start again.');
    } finally {
      setIsLoading(false);
    }
  };

  const stepNo = { identify: 1, otp: 2, password: 3, done: 3 }[step];

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 via-indigo-50/30 to-slate-100 flex flex-col justify-center py-12 sm:px-6 lg:px-8">
      <div className="sm:mx-auto sm:w-full sm:max-w-md text-center">
        <div className="inline-flex items-center justify-center w-12 h-12 rounded-2xl bg-indigo-600 text-white shadow-lg shadow-indigo-200 mb-3">
          <GraduationCap className="w-6 h-6" />
        </div>
        <h2 className="text-2xl font-extrabold text-slate-900 tracking-tight">Reset Password</h2>
        <p className="mt-1 text-xs text-slate-600">A verification code is sent to the email address registered with your account</p>
      </div>

      <div className="mt-6 sm:mx-auto sm:w-full sm:max-w-md px-4">
        <div className="bg-white py-8 px-6 sm:px-10 shadow-xl shadow-slate-200/60 rounded-3xl border border-slate-100">
          {step !== 'done' && (
            <div className="flex items-center gap-2 mb-5 text-[11px] font-bold">
              {['Account', 'Email code', 'New password'].map((l, i) => (
                <React.Fragment key={l}>
                  <span className={`px-2 py-1 rounded-lg ${stepNo === i + 1 ? 'bg-indigo-600 text-white' : stepNo > i + 1 ? 'bg-emerald-100 text-emerald-700' : 'bg-slate-100 text-slate-500'}`}>{i + 1}. {l}</span>
                  {i < 2 && <span className="text-slate-300">›</span>}
                </React.Fragment>
              ))}
            </div>
          )}

          {error && <div className="mb-4 p-3 bg-rose-50 border border-rose-200 rounded-xl text-xs font-semibold text-rose-700">{error}</div>}
          {info && step !== 'done' && step !== 'identify' && (
            <div className="mb-4 p-3 bg-indigo-50 border border-indigo-100 rounded-xl text-xs text-indigo-800">{info}</div>
          )}

          {step === 'identify' && (
            <form className="space-y-4" onSubmit={requestCode}>
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">User ID or registered email</label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <input required value={identifier} onChange={e => setIdentifier(e.target.value)} placeholder="FAC001 or faculty@institute.edu" className={inputCls} autoComplete="username" />
                </div>
              </div>
              <button type="submit" disabled={isLoading || !identifier.trim()} className="w-full flex items-center justify-center gap-2 py-3 px-4 rounded-xl text-sm font-bold text-white bg-indigo-600 hover:bg-indigo-700 shadow-md shadow-indigo-200 transition disabled:opacity-50">
                {isLoading ? <><Loader2 className="w-4 h-4 animate-spin" /> Sending code...</> : 'Send verification code'}
              </button>
            </form>
          )}

          {step === 'otp' && (
            <form className="space-y-4" onSubmit={verifyCode}>
              <div>
                <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">6-digit code from your email</label>
                <div className="relative">
                  <ShieldCheck className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <input inputMode="numeric" autoComplete="one-time-code" maxLength={6} required value={otp}
                         onChange={e => setOtp(e.target.value.replace(/\D/g, ''))} placeholder="••••••" className={`${inputCls} tracking-[0.4em] font-mono`} />
                </div>
                {devOtp && <p className="mt-1 text-[11px] text-amber-700">Development mode code: <span className="font-mono font-bold">{devOtp}</span></p>}
              </div>
              <button type="submit" disabled={isLoading} className="w-full flex items-center justify-center gap-2 py-3 px-4 rounded-xl text-sm font-bold text-white bg-indigo-600 hover:bg-indigo-700 transition disabled:opacity-50">
                {isLoading ? <><Loader2 className="w-4 h-4 animate-spin" /> Verifying...</> : 'Verify code'}
              </button>
              <div className="flex justify-between text-xs">
                <button type="button" onClick={() => { setStep('identify'); setError(''); }} className="text-slate-500 hover:text-indigo-600">Use a different account</button>
                <button type="button" disabled={cooldown > 0 || isLoading} onClick={() => requestCode()} className="font-bold text-indigo-600 disabled:text-slate-400">
                  {cooldown > 0 ? `Resend in ${cooldown}s` : 'Resend code'}
                </button>
              </div>
            </form>
          )}

          {step === 'password' && (
            <form className="space-y-4" onSubmit={resetPassword}>
              {[{ l: 'New password', v: newPassword, s: setNewPassword }, { l: 'Confirm new password', v: confirmPassword, s: setConfirmPassword }].map(f => (
                <div key={f.l}>
                  <label className="block text-xs font-bold uppercase tracking-wider text-slate-700 mb-1">{f.l}</label>
                  <div className="relative">
                    <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                    <input type="password" required value={f.v} onChange={e => f.s(e.target.value)} placeholder="••••••••" className={inputCls} autoComplete="new-password" />
                  </div>
                </div>
              ))}
              <p className="text-[11px] text-slate-500">At least 8 characters, with letters and numbers.</p>
              <button type="submit" disabled={isLoading} className="w-full flex items-center justify-center gap-2 py-3 px-4 rounded-xl text-sm font-bold text-white bg-indigo-600 hover:bg-indigo-700 transition disabled:opacity-50">
                {isLoading ? <><Loader2 className="w-4 h-4 animate-spin" /> Saving...</> : <><KeyRound className="w-4 h-4" /> Set new password</>}
              </button>
            </form>
          )}

          {step === 'done' && (
            <div className="text-center space-y-4">
              <div className="w-12 h-12 rounded-full bg-emerald-100 text-emerald-600 flex items-center justify-center mx-auto"><CheckCircle2 className="w-6 h-6" /></div>
              <h3 className="text-base font-bold text-slate-900">Password updated</h3>
              <p className="text-xs text-slate-600">{info}</p>
              <Link to="/login" className="inline-flex items-center justify-center w-full py-2.5 px-4 rounded-xl text-sm font-bold text-white bg-indigo-600 hover:bg-indigo-700 transition">Proceed to Sign In</Link>
            </div>
          )}

          <div className="mt-6 pt-5 border-t border-slate-100 text-center">
            <Link to="/login" className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-600 hover:text-indigo-600 transition">
              <ArrowLeft className="w-3.5 h-3.5" /> Back to Sign In
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
};
