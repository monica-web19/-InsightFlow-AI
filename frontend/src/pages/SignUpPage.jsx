import { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  Mail,
  User,
} from 'lucide-react';
import { AuthLayout } from '../layouts/AuthLayout';
import { GoogleAuthButton } from '../components/auth/GoogleAuthButton';
import { useAuth } from '../hooks/useAuth';
import { extractErrorMessage } from '../services/api';

function getPasswordChecks(password) {
  return [
    { label: '8+ chars', ok: password.length >= 8 },
    { label: 'Uppercase', ok: /[A-Z]/.test(password) },
    { label: 'Lowercase', ok: /[a-z]/.test(password) },
    { label: 'Number', ok: /\d/.test(password) },
    { label: 'Symbol', ok: /[^A-Za-z0-9]/.test(password) },
  ];
}

export function SignUpPage() {
  const navigate = useNavigate();
  const { signUp } = useAuth();

  const [form, setForm] = useState({
    full_name: '',
    email: '',
    password: '',
    confirm_password: '',
    accepted_terms: false,
  });
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const checks = useMemo(() => getPasswordChecks(form.password), [form.password]);
  const passedCount = checks.filter((c) => c.ok).length;

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setForm((prev) => ({
      ...prev,
      [name]: type === 'checkbox' ? checked : value,
    }));
    if (error) setError('');
  };

  const validateClient = () => {
    if (form.full_name.trim().length < 2) {
      return 'Please enter your full name (at least 2 characters).';
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) {
      return 'Please enter a valid email address.';
    }
    if (passedCount < checks.length) {
      return 'Password must meet all strength requirements (8+ chars, upper, lower, number, symbol).';
    }
    if (form.password !== form.confirm_password) {
      return 'Passwords do not match.';
    }
    if (!form.accepted_terms) {
      return 'Please accept the Terms and Conditions to create your account.';
    }
    return '';
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');

    const clientError = validateClient();
    if (clientError) {
      setError(clientError);
      return;
    }

    setSubmitting(true);
    try {
      await signUp({
        full_name: form.full_name.trim(),
        email: form.email.trim(),
        password: form.password,
        confirm_password: form.confirm_password,
        accepted_terms: form.accepted_terms,
      });
      setSuccess('Account created! Preparing your analytics workspace...');
      setTimeout(() => navigate('/dashboard', { replace: true }), 450);
    } catch (err) {
      setError(extractErrorMessage(err, 'Unable to create account. Please review your details.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout
      heading="Launch your autonomous data intelligence workspace."
      subheading="Create an InsightFlow AI account to ingest datasets, run Hybrid RAG queries across documents and tables, and generate interactive executive insights."
    >
      <div className="glass-card p-6 sm:p-8 shadow-elevated">
        <div className="mb-6">
          <h2 className="font-display text-2xl font-bold text-slate-900 dark:text-white">
            Create your account
          </h2>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Start analyzing structured datasets & documents in seconds.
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
            or sign up with email
          </span>
          <div className="h-px flex-1 bg-slate-200 dark:bg-white/10" />
        </div>

        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          {/* Full Name */}
          <div>
            <label htmlFor="full_name" className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
              Full name
            </label>
            <div className="relative">
              <User className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                id="full_name"
                name="full_name"
                type="text"
                autoComplete="name"
                required
                value={form.full_name}
                onChange={handleChange}
                placeholder="Alex Rivera"
                className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-900/90 pl-10 pr-4 py-2.5 text-sm text-slate-900 dark:text-white placeholder:text-slate-400 focus:border-plum-500 focus:outline-none focus:ring-2 focus:ring-plum-500/20"
              />
            </div>
          </div>

          {/* Email */}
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

          {/* Password */}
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
                autoComplete="new-password"
                required
                value={form.password}
                onChange={handleChange}
                placeholder="Create a strong password"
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
            {form.password && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {checks.map((check) => (
                  <span
                    key={check.label}
                    className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-medium ${
                      check.ok
                        ? 'bg-status-success/15 text-status-success dark:text-status-success'
                        : 'bg-slate-200/70 dark:bg-white/5 text-slate-500 dark:text-slate-400'
                    }`}
                  >
                    {check.label}
                  </span>
                ))}
              </div>
            )}
          </div>

          {/* Confirm Password */}
          <div>
            <label
              htmlFor="confirm_password"
              className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5"
            >
              Confirm password
            </label>
            <div className="relative">
              <Lock className="h-4 w-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                id="confirm_password"
                name="confirm_password"
                type={showConfirm ? 'text' : 'password'}
                autoComplete="new-password"
                required
                value={form.confirm_password}
                onChange={handleChange}
                placeholder="Re-enter your password"
                className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-900/90 pl-10 pr-10 py-2.5 text-sm text-slate-900 dark:text-white placeholder:text-slate-400 focus:border-plum-500 focus:outline-none focus:ring-2 focus:ring-plum-500/20"
              />
              <button
                type="button"
                onClick={() => setShowConfirm((prev) => !prev)}
                aria-label={showConfirm ? 'Hide confirm password' : 'Show confirm password'}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
              >
                {showConfirm ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          {/* Terms */}
          <label className="flex items-start gap-2.5 cursor-pointer select-none pt-1">
            <input
              type="checkbox"
              name="accepted_terms"
              checked={form.accepted_terms}
              onChange={handleChange}
              className="mt-0.5 h-4 w-4 rounded border-slate-300 dark:border-white/20 text-plum-500 focus:ring-plum-500"
            />
            <span className="text-xs leading-relaxed text-slate-600 dark:text-slate-400">
              I agree to the{' '}
              <span className="font-semibold text-plum-500 dark:text-champagne-400">Terms of Service</span> and{' '}
              <span className="font-semibold text-plum-500 dark:text-champagne-400">Privacy Policy</span>.
            </span>
          </label>

          <button
            type="submit"
            disabled={submitting}
            className="brand-gradient-btn w-full flex items-center justify-center gap-2 rounded-xl px-4 py-3 text-sm font-semibold disabled:opacity-60"
          >
            {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
            <span>{submitting ? 'Creating Account...' : 'Create Account'}</span>
          </button>
        </form>

        <p className="mt-6 text-center text-xs text-slate-600 dark:text-slate-400">
          Already have an account?{' '}
          <Link to="/signin" className="font-semibold text-plum-500 dark:text-champagne-400 hover:underline">
            Sign In
          </Link>
        </p>
      </div>
    </AuthLayout>
  );
}
