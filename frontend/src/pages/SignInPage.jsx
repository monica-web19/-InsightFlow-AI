import { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Loader2,
  Lock,
  Mail,
  X,
} from 'lucide-react';
import { AuthLayout } from '../layouts/AuthLayout';
import { GoogleAuthButton } from '../components/auth/GoogleAuthButton';
import { useAuth } from '../hooks/useAuth';
import { authService } from '../services/authService';
import { extractErrorMessage } from '../services/api';

export function SignInPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const { signIn } = useAuth();

  const from = location.state?.from?.pathname || '/dashboard';

  const [form, setForm] = useState({
    email: '',
    password: '',
    remember_me: true,
  });
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  // Forgot Password Modal State
  const [forgotOpen, setForgotOpen] = useState(false);
  const [forgotEmail, setForgotEmail] = useState('');
  const [resetToken, setResetToken] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmNewPassword, setConfirmNewPassword] = useState('');
  const [forgotStep, setForgotStep] = useState('request'); // 'request' | 'reset'
  const [forgotStatus, setForgotStatus] = useState({ type: '', message: '' });
  const [forgotLoading, setForgotLoading] = useState(false);

  useEffect(() => {
    const oauthErr = searchParams.get('oauth_error');
    if (oauthErr) {
      setError(oauthErr);
    }
  }, [searchParams]);

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setForm((prev) => ({
      ...prev,
      [name]: type === 'checkbox' ? checked : value,
    }));
    if (error) setError('');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) {
      setError('Please enter a valid email address.');
      return;
    }
    if (!form.password) {
      setError('Please enter your password.');
      return;
    }

    setSubmitting(true);
    try {
      await signIn({
        email: form.email.trim(),
        password: form.password,
        remember_me: form.remember_me,
      });
      setSuccess('Signed in successfully! Redirecting to dashboard...');
      setTimeout(() => navigate(from, { replace: true }), 350);
    } catch (err) {
      setError(extractErrorMessage(err, 'Invalid email or password.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleForgotRequest = async (e) => {
    e.preventDefault();
    setForgotStatus({ type: '', message: '' });
    if (!forgotEmail.trim()) {
      setForgotStatus({ type: 'error', message: 'Enter your account email address.' });
      return;
    }
    setForgotLoading(true);
    try {
      const data = await authService.forgotPassword(forgotEmail.trim());
      if (data.reset_token) {
        setResetToken(data.reset_token);
      }
      setForgotStep('reset');
      setForgotStatus({
        type: 'success',
        message: data.reset_token
          ? 'Development reset token generated below. Set your new password.'
          : data.message,
      });
    } catch (err) {
      setForgotStatus({ type: 'error', message: extractErrorMessage(err) });
    } finally {
      setForgotLoading(false);
    }
  };

  const handleResetSubmit = async (e) => {
    e.preventDefault();
    setForgotStatus({ type: '', message: '' });
    setForgotLoading(true);
    try {
      const data = await authService.resetPassword({
        token: resetToken.trim(),
        new_password: newPassword,
        confirm_password: confirmNewPassword,
      });
      setForgotStatus({ type: 'success', message: data.message });
      setTimeout(() => {
        setForgotOpen(false);
        setForgotStep('request');
        setSuccess('Password updated. Sign in with your new password.');
      }, 900);
    } catch (err) {
      setForgotStatus({ type: 'error', message: extractErrorMessage(err) });
    } finally {
      setForgotLoading(false);
    }
  };

  return (
    <AuthLayout
      heading="Welcome back to your analytical command center."
      subheading="Resume your Hybrid RAG investigations, inspect live Plotly charts, and collaborate with your Groq-powered AI Analyst."
    >
      <div className="glass-card p-6 sm:p-8 shadow-elevated">
        <div className="mb-6">
          <h2 className="font-display text-2xl font-bold text-slate-900 dark:text-white">
            Sign in to InsightFlow AI
          </h2>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Enter your credentials or continue with Google OAuth.
          </p>
        </div>

        {error && (
          <div className="mb-5 flex items-start gap-2.5 rounded-xl border border-status-error/30 bg-status-error/10 px-4 py-3 text-xs sm:text-sm text-status-error dark:text-status-error">
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {success && (
          <div className="mb-5 flex items-start gap-2.5 rounded-xl border border-status-success/30 bg-status-success/10 px-4 py-3 text-xs sm:text-sm text-status-success dark:text-status-success">
            <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" />
            <span>{success}</span>
          </div>
        )}

        <GoogleAuthButton onError={setError} label="Continue with Google" />

        <div className="my-5 flex items-center gap-3">
          <div className="h-px flex-1 bg-slate-200 dark:bg-white/10" />
          <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
            or sign in with email
          </span>
          <div className="h-px flex-1 bg-slate-200 dark:bg-white/10" />
        </div>

        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          <div>
            <label htmlFor="email" className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
              Email address
            </label>
            <div className="relative">
              <Mail className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                id="email"
                name="email"
                type="email"
                autoComplete="email"
                required
                value={form.email}
                onChange={handleChange}
                placeholder="alex@company.com"
                className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-900/90 pl-10 pr-4 py-2.5 text-sm text-slate-900 dark:text-white placeholder:text-slate-400 focus:border-plum-500 focus:outline-none focus:ring-2 focus:ring-plum-500/20"
              />
            </div>
          </div>

          <div>
            <label htmlFor="password" className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
              Password
            </label>
            <div className="relative">
              <Lock className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                id="password"
                name="password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                required
                value={form.password}
                onChange={handleChange}
                placeholder="Enter your password"
                className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-900/90 pl-10 pr-10 py-2.5 text-sm text-slate-900 dark:text-white placeholder:text-slate-400 focus:border-plum-500 focus:outline-none focus:ring-2 focus:ring-plum-500/20"
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <div className="flex items-center justify-between gap-2 pt-1">
            <label className="inline-flex items-center gap-2 cursor-pointer select-none">
              <input
                type="checkbox"
                name="remember_me"
                checked={form.remember_me}
                onChange={handleChange}
                className="h-4 w-4 rounded border-slate-300 dark:border-white/20 text-plum-500 focus:ring-plum-500"
              />
              <span className="text-xs font-medium text-slate-600 dark:text-slate-300">Remember me</span>
            </label>

            <button
              type="button"
              onClick={() => {
                setForgotEmail(form.email);
                setForgotStatus({ type: '', message: '' });
                setForgotStep('request');
                setForgotOpen(true);
              }}
              className="text-xs font-semibold text-plum-500 dark:text-champagne-400 hover:underline"
            >
              Forgot password?
            </button>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="brand-gradient-btn w-full flex items-center justify-center gap-2 rounded-xl px-4 py-3 text-sm font-semibold disabled:opacity-60"
          >
            {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
            <span>{submitting ? 'Signing In...' : 'Sign In'}</span>
          </button>
        </form>

        <p className="mt-6 text-center text-xs text-slate-600 dark:text-slate-400">
          New to InsightFlow AI?{' '}
          <Link to="/signup" className="font-semibold text-plum-500 dark:text-champagne-400 hover:underline">
            Create an account
          </Link>
        </p>
      </div>

      {/* Forgot Password Modal */}
      {forgotOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-plum-950/75 backdrop-blur-sm p-4">
          <div className="glass-panel w-full max-w-md p-6 shadow-2xl border border-plum-500/30">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <KeyRound className="h-5 w-5 text-plum-500" />
                <h3 className="font-display text-lg font-bold text-slate-900 dark:text-white">
                  Reset Password
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setForgotOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:text-slate-700 dark:hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {forgotStatus.message && (
              <div
                className={`mb-4 rounded-xl border px-3.5 py-2.5 text-xs ${
                  forgotStatus.type === 'error'
                    ? 'border-status-error/30 bg-status-error/10 text-status-error dark:text-status-error'
                    : 'border-status-success/30 bg-status-success/10 text-status-success dark:text-status-success'
                }`}
              >
                {forgotStatus.message}
              </div>
            )}

            {forgotStep === 'request' ? (
              <form onSubmit={handleForgotRequest} className="space-y-4">
                <p className="text-xs text-slate-600 dark:text-slate-400">
                  Enter the email associated with your account to initiate a password reset.
                </p>
                <input
                  type="email"
                  required
                  value={forgotEmail}
                  onChange={(e) => setForgotEmail(e.target.value)}
                  placeholder="you@company.com"
                  className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3.5 py-2.5 text-sm text-slate-900 dark:text-white focus:border-plum-500 focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={forgotLoading}
                  className="brand-gradient-btn w-full rounded-xl py-2.5 text-sm font-semibold flex items-center justify-center gap-2"
                >
                  {forgotLoading && <Loader2 className="h-4 w-4 animate-spin" />}
                  Send Reset Instructions
                </button>
              </form>
            ) : (
              <form onSubmit={handleResetSubmit} className="space-y-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Reset Token</label>
                  <input
                    type="text"
                    required
                    value={resetToken}
                    onChange={(e) => setResetToken(e.target.value)}
                    placeholder="Paste reset token"
                    className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3.5 py-2 text-xs font-mono"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">New Password</label>
                  <input
                    type="password"
                    required
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="8+ chars, upper, lower, number, symbol"
                    className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3.5 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Confirm New Password</label>
                  <input
                    type="password"
                    required
                    value={confirmNewPassword}
                    onChange={(e) => setConfirmNewPassword(e.target.value)}
                    placeholder="Confirm new password"
                    className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3.5 py-2 text-sm"
                  />
                </div>
                <button
                  type="submit"
                  disabled={forgotLoading}
                  className="brand-gradient-btn w-full rounded-xl py-2.5 text-sm font-semibold flex items-center justify-center gap-2"
                >
                  {forgotLoading && <Loader2 className="h-4 w-4 animate-spin" />}
                  Update Password
                </button>
              </form>
            )}
          </div>
        </div>
      )}
    </AuthLayout>
  );
}
