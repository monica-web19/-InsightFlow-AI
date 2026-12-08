import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Bot,
  CheckCircle2,
  Database,
  KeyRound,
  LogOut,
  Palette,
  Shield,
  Trash2,
  Upload,
  User,
} from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { useAuth } from '../hooks/useAuth';
import { useTheme } from '../hooks/useTheme';
import { settingsService } from '../services/analystService';
import { extractErrorMessage } from '../services/api';

export function SettingsPage() {
  const { user, signOut, refreshUser } = useAuth();
  const { theme, setTheme } = useTheme();
  const navigate = useNavigate();

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [status, setStatus] = useState({ type: '', message: '' });

  // Profile & Account
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [avatarUrl, setAvatarUrl] = useState(user?.avatar_url || '');
  const [accountMeta, setAccountMeta] = useState(null);

  // AI & Data Preferences
  const [prefs, setPrefs] = useState({
    response_style: 'balanced',
    explanation_detail: 'standard',
    default_dataset_behavior: 'cleaned_first',
    auto_clean_on_upload: false,
    preferred_export_format: 'PDF',
    rag_top_k: 6,
  });

  // Security: Password change & Account deletion
  const [pwForm, setPwForm] = useState({ current_password: '', new_password: '' });
  const [pwBusy, setPwBusy] = useState(false);
  const [deleteModalOpen, setDeleteModalOpen] = useState(false);
  const [deleteConfirmText, setDeleteConfirmText] = useState('');

  const loadSettings = useCallback(async () => {
    setLoading(true);
    try {
      const data = await settingsService.getPreferences();
      setFullName(data.profile.full_name || '');
      setAvatarUrl(data.profile.avatar_url || '');
      setAccountMeta(data.profile);
      if (data.profile.theme_preference) {
        setTheme(data.profile.theme_preference);
      }
      setPrefs(data.preferences);
    } catch (err) {
      setStatus({ type: 'error', message: extractErrorMessage(err) });
    } finally {
      setLoading(false);
    }
  }, [setTheme]);

  useEffect(() => {
    loadSettings();
  }, [loadSettings]);

  const handleAvatarFile = (file) => {
    if (!file) return;
    if (file.size > 300 * 1024) {
      setStatus({ type: 'error', message: 'Profile image must be under 300 KB.' });
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      setAvatarUrl(String(reader.result || ''));
    };
    reader.readAsDataURL(file);
  };

  const handleSaveAll = async (e) => {
    e.preventDefault();
    setSaving(true);
    setStatus({ type: '', message: '' });
    try {
      await settingsService.updatePreferences({
        full_name: fullName,
        avatar_url: avatarUrl,
        theme_preference: theme,
        ...prefs,
        rag_top_k: Number(prefs.rag_top_k),
      });
      if (refreshUser) await refreshUser();
      setStatus({ type: 'success', message: 'Profile, appearance, AI, and data preferences saved.' });
    } catch (err) {
      setStatus({ type: 'error', message: extractErrorMessage(err) });
    } finally {
      setSaving(false);
    }
  };

  const handlePasswordChange = async (e) => {
    e.preventDefault();
    setPwBusy(true);
    setStatus({ type: '', message: '' });
    try {
      const res = await settingsService.changePassword(pwForm);
      setPwForm({ current_password: '', new_password: '' });
      setStatus({ type: 'success', message: res.message });
    } catch (err) {
      setStatus({ type: 'error', message: extractErrorMessage(err) });
    } finally {
      setPwBusy(false);
    }
  };

  const handleRevokeAll = async () => {
    try {
      await settingsService.revokeAllSessions();
      await signOut();
      navigate('/signin');
    } catch (err) {
      setStatus({ type: 'error', message: extractErrorMessage(err) });
    }
  };

  const handleDeleteAccount = async () => {
    try {
      await settingsService.deleteAccount(deleteConfirmText);
      await signOut();
      navigate('/');
    } catch (err) {
      setStatus({ type: 'error', message: extractErrorMessage(err) });
    }
  };

  return (
    <DashboardLayout
      title="Settings & Preferences"
      subtitle="Manage your profile, appearance, AI analyst behavior, data defaults, and account security"
    >
      <div className="max-w-4xl space-y-6">
        {status.message && (
          <div
            className={`flex items-center gap-2 rounded-xl border px-4 py-3 text-xs font-medium ${
              status.type === 'error'
                ? 'border-status-error/30 bg-status-error/10 text-status-error'
                : 'border-status-success/30 bg-status-success/10 text-status-success dark:text-status-success'
            }`}
          >
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{status.message}</span>
          </div>
        )}

        {loading ? (
          <div className="glass-card p-10 text-center text-sm text-slate-500">Loading user settings...</div>
        ) : (
          <>
            <form onSubmit={handleSaveAll} className="space-y-6">
              {/* 1. Profile & Account Settings */}
              <section className="glass-card p-6 sm:p-8 space-y-5">
                <div className="flex items-center gap-2.5 border-b border-slate-200/80 dark:border-white/10 pb-3">
                  <User className="h-5 w-5 text-plum-500" />
                  <h2 className="font-display text-lg font-bold">Profile & Account Settings</h2>
                </div>

                <div className="flex flex-wrap items-center gap-4">
                  {avatarUrl ? (
                    <img
                      src={avatarUrl}
                      alt={fullName}
                      className="h-16 w-16 rounded-full object-cover border-2 border-plum-500/50"
                    />
                  ) : (
                    <div className="h-16 w-16 rounded-full bg-gradient-to-br from-plum-500 to-champagne-400 flex items-center justify-center text-white font-bold text-lg">
                      {(fullName || 'U').slice(0, 2).toUpperCase()}
                    </div>
                  )}
                  <div className="space-y-1.5 text-xs">
                    <label className="inline-flex items-center gap-1.5 cursor-pointer rounded-xl border border-slate-200 dark:border-white/10 px-3 py-1.5 font-semibold hover:border-plum-500/40">
                      <Upload className="h-3.5 w-3.5" />
                      Upload Profile Picture
                      <input
                        type="file"
                        accept="image/*"
                        className="hidden"
                        onChange={(e) => handleAvatarFile(e.target.files?.[0])}
                      />
                    </label>
                    {avatarUrl && (
                      <button
                        type="button"
                        onClick={() => setAvatarUrl('')}
                        className="ml-2 text-status-error hover:underline"
                      >
                        Remove
                      </button>
                    )}
                    <p className="text-[11px] text-slate-400">
                      Account Provider: <span className="capitalize font-semibold">{accountMeta?.auth_provider || 'local'}</span> • Joined{' '}
                      {accountMeta?.created_at ? new Date(accountMeta.created_at).toLocaleDateString() : '—'}
                    </p>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                  <div>
                    <label className="block font-semibold mb-1">Full Name</label>
                    <input
                      type="text"
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3.5 py-2.5 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block font-semibold mb-1">Email Address</label>
                    <input
                      type="email"
                      disabled
                      value={accountMeta?.email || user?.email || ''}
                      className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-slate-100 dark:bg-plum-950/60 px-3.5 py-2.5 text-sm text-slate-500 cursor-not-allowed"
                    />
                  </div>
                </div>
              </section>

              {/* 2. Appearance */}
              <section className="glass-card p-6 sm:p-8 space-y-4">
                <div className="flex items-center gap-2.5 border-b border-slate-200/80 dark:border-white/10 pb-3">
                  <Palette className="h-5 w-5 text-champagne-500" />
                  <h2 className="font-display text-lg font-bold">Appearance</h2>
                </div>
                <div className="flex flex-wrap gap-3">
                  {['dark', 'light'].map((mode) => (
                    <button
                      key={mode}
                      type="button"
                      onClick={() => setTheme(mode)}
                      className={`rounded-xl px-5 py-2.5 text-xs font-semibold capitalize border transition-all ${
                        theme === mode
                          ? 'brand-gradient-btn border-transparent'
                          : 'border-slate-200 dark:border-white/10 text-slate-600 dark:text-slate-300'
                      }`}
                    >
                      {mode} Mode
                    </button>
                  ))}
                </div>
              </section>

              {/* 3. AI Preferences */}
              <section className="glass-card p-6 sm:p-8 space-y-4">
                <div className="flex items-center gap-2.5 border-b border-slate-200/80 dark:border-white/10 pb-3">
                  <Bot className="h-5 w-5 text-plum-500" />
                  <h2 className="font-display text-lg font-bold">AI Preferences</h2>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
                  <div>
                    <label className="block font-semibold mb-1">Preferred Response Style</label>
                    <select
                      value={prefs.response_style}
                      onChange={(e) => setPrefs((p) => ({ ...p, response_style: e.target.value }))}
                      className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2.5"
                    >
                      <option value="concise">Concise</option>
                      <option value="balanced">Balanced</option>
                      <option value="executive">Executive Brief</option>
                      <option value="technical">Technical Deep-Dive</option>
                    </select>
                  </div>
                  <div>
                    <label className="block font-semibold mb-1">Explanation Detail</label>
                    <select
                      value={prefs.explanation_detail}
                      onChange={(e) => setPrefs((p) => ({ ...p, explanation_detail: e.target.value }))}
                      className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2.5"
                    >
                      <option value="brief">Brief</option>
                      <option value="standard">Standard</option>
                      <option value="detailed">Detailed</option>
                    </select>
                  </div>
                  <div>
                    <label className="block font-semibold mb-1">Default Dataset Behavior</label>
                    <select
                      value={prefs.default_dataset_behavior}
                      onChange={(e) => setPrefs((p) => ({ ...p, default_dataset_behavior: e.target.value }))}
                      className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2.5"
                    >
                      <option value="cleaned_first">Prefer Cleaned Version</option>
                      <option value="latest">Latest Uploaded</option>
                      <option value="ask">Ask Each Session</option>
                    </select>
                  </div>
                </div>
              </section>

              {/* 4. Data Preferences */}
              <section className="glass-card p-6 sm:p-8 space-y-4">
                <div className="flex items-center gap-2.5 border-b border-slate-200/80 dark:border-white/10 pb-3">
                  <Database className="h-5 w-5 text-status-success" />
                  <h2 className="font-display text-lg font-bold">Data & Export Preferences</h2>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs items-center">
                  <div>
                    <label className="block font-semibold mb-1">Preferred Export Format</label>
                    <select
                      value={prefs.preferred_export_format}
                      onChange={(e) => setPrefs((p) => ({ ...p, preferred_export_format: e.target.value }))}
                      className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2.5"
                    >
                      <option value="PDF">PDF Report</option>
                      <option value="XLSX">Excel (.xlsx)</option>
                      <option value="CSV">CSV (.csv)</option>
                      <option value="Markdown">Markdown (.md)</option>
                    </select>
                  </div>
                  <div>
                    <label className="block font-semibold mb-1">RAG Retrieved Chunks (Top-K)</label>
                    <input
                      type="number"
                      min={2}
                      max={15}
                      value={prefs.rag_top_k}
                      onChange={(e) => setPrefs((p) => ({ ...p, rag_top_k: e.target.value }))}
                      className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2.5"
                    />
                  </div>
                  <label className="flex items-center gap-2.5 pt-4 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={prefs.auto_clean_on_upload}
                      onChange={(e) => setPrefs((p) => ({ ...p, auto_clean_on_upload: e.target.checked }))}
                      className="rounded text-plum-500"
                    />
                    <span>Flag quality suggestions automatically on upload</span>
                  </label>
                </div>

                <div className="pt-2">
                  <button
                    type="submit"
                    disabled={saving}
                    className="brand-gradient-btn rounded-xl px-6 py-2.5 text-sm font-semibold"
                  >
                    {saving ? 'Saving Preferences...' : 'Save All Preferences'}
                  </button>
                </div>
              </section>
            </form>

            {/* 5. Security & Session Management */}
            <section className="glass-card p-6 sm:p-8 space-y-6">
              <div className="flex items-center gap-2.5 border-b border-slate-200/80 dark:border-white/10 pb-3">
                <Shield className="h-5 w-5 text-amber-500" />
                <h2 className="font-display text-lg font-bold">Security & Session Management</h2>
              </div>

              <form onSubmit={handlePasswordChange} className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end text-xs">
                <div>
                  <label className="block font-semibold mb-1">Current Password</label>
                  <input
                    type="password"
                    required
                    value={pwForm.current_password}
                    onChange={(e) => setPwForm((p) => ({ ...p, current_password: e.target.value }))}
                    className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block font-semibold mb-1">New Password (min 8 chars)</label>
                  <input
                    type="password"
                    required
                    minLength={8}
                    value={pwForm.new_password}
                    onChange={(e) => setPwForm((p) => ({ ...p, new_password: e.target.value }))}
                    className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2"
                  />
                </div>
                <button
                  type="submit"
                  disabled={pwBusy}
                  className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-plum-500/30 bg-plum-500/10 px-4 py-2.5 font-semibold text-plum-500 dark:text-champagne-300"
                >
                  <KeyRound className="h-3.5 w-3.5" />
                  {pwBusy ? 'Updating...' : 'Update Password'}
                </button>
              </form>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-slate-200/70 dark:border-white/10 text-xs">
                <div className="flex flex-wrap gap-3">
                  <button
                    type="button"
                    onClick={async () => {
                      await signOut();
                      navigate('/signin');
                    }}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 dark:border-white/10 px-4 py-2 font-semibold"
                  >
                    <LogOut className="h-3.5 w-3.5" />
                    Sign Out
                  </button>
                  <button
                    type="button"
                    onClick={handleRevokeAll}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-2 font-semibold text-amber-600 dark:text-amber-300"
                  >
                    Sign Out of All Devices
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() => setDeleteModalOpen(true)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-status-error/30 bg-status-error/10 px-4 py-2 font-semibold text-status-error"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Delete Account
                </button>
              </div>
            </section>
          </>
        )}
      </div>

      {/* Delete Account Confirmation Modal */}
      {deleteModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-plum-950/75 backdrop-blur-sm p-4">
          <div className="glass-panel w-full max-w-md p-6 border border-status-error/40 space-y-4">
            <h3 className="font-display text-lg font-bold text-status-error">Delete Account Permanently</h3>
            <p className="text-xs text-slate-600 dark:text-slate-300">
              This will permanently delete your account, workspaces, projects, datasets, AI conversations, documents, and reports. Type <span className="font-bold">DELETE</span> to confirm.
            </p>
            <input
              type="text"
              value={deleteConfirmText}
              onChange={(e) => setDeleteConfirmText(e.target.value)}
              placeholder="Type DELETE"
              className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3.5 py-2 text-sm"
            />
            <div className="flex justify-end gap-3">
              <button
                type="button"
                onClick={() => setDeleteModalOpen(false)}
                className="rounded-xl border border-slate-200 dark:border-white/10 px-4 py-2 text-xs font-semibold"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleDeleteAccount}
                className="rounded-xl bg-status-error hover:bg-status-error text-white px-4 py-2 text-xs font-semibold"
              >
                Permanently Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}
