import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  BarChart3,
  Bot,
  CheckCircle2,
  Database,
  Download,
  Edit3,
  Eye,
  FileSpreadsheet,
  Sparkles,
  Trash2,
  UploadCloud,
  Wand2,
  X,
} from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { useProject } from '../context/ProjectContext';
import { datasetService } from '../services/datasetService';
import { extractErrorMessage } from '../services/api';

const ALLOWED_EXT = ['.csv', '.xlsx', '.xls'];
const MAX_MB = 50;

export function DatasetsPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { projects, activeProjectId, selectProject, refreshAll } = useProject();

  const urlProjectId = searchParams.get('projectId');
  const effectiveProjectId = urlProjectId ? Number(urlProjectId) : activeProjectId;

  const [datasets, setDatasets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  // Upload state
  const fileInputRef = useRef(null);
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [customName, setCustomName] = useState('');
  const [justUploaded, setJustUploaded] = useState(null);

  // Rename & Delete
  const [renameTarget, setRenameTarget] = useState(null);
  const [renameValue, setRenameValue] = useState('');
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (urlProjectId && Number(urlProjectId) !== activeProjectId) {
      selectProject(Number(urlProjectId));
    }
  }, [urlProjectId, activeProjectId, selectProject]);

  const loadDatasets = useCallback(async () => {
    if (!effectiveProjectId) {
      setDatasets([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const list = await datasetService.listDatasets({ projectId: effectiveProjectId });
      setDatasets(list);
      setError('');
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load project datasets.'));
    } finally {
      setLoading(false);
    }
  }, [effectiveProjectId]);

  useEffect(() => {
    loadDatasets();
  }, [loadDatasets]);

  const validateAndUpload = async (file) => {
    if (!file) return;
    if (!effectiveProjectId) {
      setError('Please select or create a project first before uploading a dataset.');
      return;
    }
    const lowerName = file.name.toLowerCase();
    if (!ALLOWED_EXT.some((ext) => lowerName.endsWith(ext))) {
      setError('Unsupported file type. Please upload a CSV, XLSX, or XLS file.');
      return;
    }
    if (file.size === 0) {
      setError('The selected file is empty.');
      return;
    }
    if (file.size > MAX_MB * 1024 * 1024) {
      setError(`File exceeds maximum size of ${MAX_MB} MB.`);
      return;
    }

    setError('');
    setNotice('');
    setUploading(true);
    setUploadProgress(5);
    try {
      const uploaded = await datasetService.uploadDataset({
        projectId: effectiveProjectId,
        name: customName,
        file,
        onProgress: (pct) => setUploadProgress(pct),
      });
      setJustUploaded(uploaded);
      setCustomName('');
      setNotice(`Dataset "${uploaded.name}" uploaded and profiled successfully!`);
      await loadDatasets();
      await refreshAll();
    } catch (err) {
      setError(extractErrorMessage(err, 'Dataset upload failed.'));
    } finally {
      setUploading(false);
      setUploadProgress(0);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer.files?.[0];
    if (file) validateAndUpload(file);
  };

  const handleRename = async (e) => {
    e.preventDefault();
    if (!renameTarget || !renameValue.trim()) return;
    setBusy(true);
    try {
      await datasetService.renameDataset(renameTarget.id, renameValue.trim());
      setNotice(`Renamed dataset to "${renameValue.trim()}".`);
      setRenameTarget(null);
      await loadDatasets();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setBusy(true);
    try {
      await datasetService.deleteDataset(deleteTarget.id);
      if (justUploaded?.id === deleteTarget.id) setJustUploaded(null);
      setNotice(`Dataset "${deleteTarget.name}" deleted.`);
      setDeleteTarget(null);
      await loadDatasets();
      await refreshAll();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <DashboardLayout
      title="Dataset Upload & Management"
      subtitle="Upload CSV, XLSX, and XLS files into isolated projects with automatic profiling and cleaning"
    >
      <div className="space-y-6">
        {/* Project Isolation Selector */}
        <div className="glass-card p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Active Project Scope</p>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Datasets are strictly isolated per project and user.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <select
              value={effectiveProjectId || ''}
              onChange={(e) => selectProject(Number(e.target.value))}
              className="rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-900 px-3.5 py-2 text-sm font-medium min-w-[240px]"
            >
              {projects.length === 0 && <option value="">No projects available</option>}
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.workspace_name ? `${p.workspace_name} / ` : ''}
                  {p.name}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => navigate('/workspaces')}
              className="rounded-xl border border-slate-200 dark:border-white/10 px-3.5 py-2 text-xs font-semibold hover:border-plum-500/40"
            >
              Manage Projects
            </button>
          </div>
        </div>

        {error && (
          <div className="rounded-xl border border-status-error/30 bg-status-error/10 px-4 py-3 text-sm text-status-error dark:text-status-error flex items-center justify-between">
            <span>{error}</span>
            <button type="button" onClick={() => setError('')}>
              <X className="h-4 w-4" />
            </button>
          </div>
        )}
        {notice && (
          <div className="rounded-xl border border-status-success/30 bg-status-success/10 px-4 py-3 text-sm text-status-success dark:text-status-success flex items-center justify-between">
            <span className="flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4" />
              {notice}
            </span>
            <button type="button" onClick={() => setNotice('')}>
              <X className="h-4 w-4" />
            </button>
          </div>
        )}

        {/* Drag & Drop Upload Zone */}
        <section className="glass-card p-6 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-base font-bold text-slate-900 dark:text-white">
                Upload Structured Dataset
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Supported formats: CSV, XLSX, XLS (max {MAX_MB} MB). Original files are preserved untouched.
              </p>
            </div>
            <input
              type="text"
              value={customName}
              onChange={(e) => setCustomName(e.target.value)}
              placeholder="Optional custom dataset name..."
              className="rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-900 px-3.5 py-2 text-xs sm:w-64"
            />
          </div>

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={handleDrop}
            onClick={() => !uploading && fileInputRef.current?.click()}
            className={`cursor-pointer rounded-2xl border-2 border-dashed p-8 text-center transition-all ${
              dragActive
                ? 'border-plum-500 bg-plum-500/10'
                : 'border-slate-300 dark:border-white/15 hover:border-plum-500/50 hover:bg-slate-100/50 dark:hover:bg-white/5'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv,.xlsx,.xls"
              className="hidden"
              onChange={(e) => validateAndUpload(e.target.files?.[0])}
            />
            <UploadCloud className="h-10 w-10 text-plum-500 mx-auto mb-3" />
            <p className="text-sm font-semibold text-slate-900 dark:text-white">
              {uploading ? `Uploading & profiling (${uploadProgress}%)...` : 'Drag & drop your CSV or Excel file here'}
            </p>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              or click to browse files from your computer
            </p>

            {uploading && (
              <div className="max-w-md mx-auto mt-4">
                <div className="h-2 rounded-full bg-slate-200 dark:bg-plum-800 overflow-hidden">
                  <div
                    className="h-full bg-gradient-to-r from-plum-500 to-champagne-400 transition-all duration-200"
                    style={{ width: `${uploadProgress}%` }}
                  />
                </div>
              </div>
            )}
          </div>
        </section>

        {/* Automatically Displayed Summary After Upload */}
        {justUploaded && (
          <section className="glass-card p-6 border border-status-success/30 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <Sparkles className="h-5 w-5 text-status-success" />
                <h3 className="font-display text-base font-bold">
                  Upload Complete: {justUploaded.name}
                </h3>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => navigate(`/datasets/${justUploaded.id}?tab=clean`)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-plum-500/30 bg-plum-500/10 px-3 py-1.5 text-xs font-semibold text-plum-500 dark:text-champagne-300"
                >
                  <Wand2 className="h-3.5 w-3.5" />
                  Inspect & Auto-Clean
                </button>
                <button
                  type="button"
                  onClick={() => navigate(`/visualizations?projectId=${effectiveProjectId}&datasetId=${justUploaded.id}`)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-champagne-500/40 bg-champagne-400/15 px-3 py-1.5 text-xs font-semibold text-champagne-600 dark:text-champagne-300"
                >
                  <BarChart3 className="h-3.5 w-3.5" />
                  Auto Dashboard
                </button>
                <button
                  type="button"
                  onClick={() => navigate(`/analyst?projectId=${effectiveProjectId}&datasetId=${justUploaded.id}`)}
                  className="brand-gradient-btn inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold"
                >
                  <Bot className="h-3.5 w-3.5" />
                  Analyze with AI
                </button>
              </div>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-6 gap-3 text-xs">
              <div className="rounded-xl bg-slate-100/80 dark:bg-plum-900/70 p-3">
                <p className="text-slate-500">Format</p>
                <p className="font-bold mt-0.5">{justUploaded.file_type}</p>
              </div>
              <div className="rounded-xl bg-slate-100/80 dark:bg-plum-900/70 p-3">
                <p className="text-slate-500">Rows</p>
                <p className="font-bold mt-0.5">{justUploaded.row_count.toLocaleString()}</p>
              </div>
              <div className="rounded-xl bg-slate-100/80 dark:bg-plum-900/70 p-3">
                <p className="text-slate-500">Columns</p>
                <p className="font-bold mt-0.5">{justUploaded.column_count}</p>
              </div>
              <div className="rounded-xl bg-slate-100/80 dark:bg-plum-900/70 p-3">
                <p className="text-slate-500">File Size</p>
                <p className="font-bold mt-0.5">{justUploaded.size_label}</p>
              </div>
              <div className="rounded-xl bg-slate-100/80 dark:bg-plum-900/70 p-3">
                <p className="text-slate-500">Upload Date</p>
                <p className="font-bold mt-0.5">{new Date(justUploaded.created_at).toLocaleDateString()}</p>
              </div>
              <div className="rounded-xl bg-slate-100/80 dark:bg-plum-900/70 p-3">
                <p className="text-slate-500">Quality Score</p>
                <p className="font-bold mt-0.5">{justUploaded.quality_summary?.quality_score ?? '—'}/100</p>
              </div>
            </div>

            <div>
              <p className="text-xs font-semibold text-slate-500 mb-2">Detected Columns & Data Types</p>
              <div className="flex flex-wrap gap-2">
                {(justUploaded.columns || []).map((col) => (
                  <span
                    key={col.name}
                    className="rounded-lg border border-slate-200 dark:border-white/10 px-2.5 py-1 text-[11px]"
                  >
                    <span className="font-semibold">{col.name}</span>{' '}
                    <span className="text-slate-400">({col.semantic_type} / {col.dtype})</span>
                  </span>
                ))}
              </div>
            </div>

            {justUploaded.preview?.rows?.length > 0 && (
              <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-white/10">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-100/80 dark:bg-plum-900/80 border-b border-slate-200 dark:border-white/10">
                    <tr>
                      {justUploaded.preview.columns.map((c) => (
                        <th key={c} className="px-3 py-2 font-semibold whitespace-nowrap">
                          {c}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200/60 dark:divide-white/5">
                    {justUploaded.preview.rows.slice(0, 5).map((row, idx) => (
                      <tr key={idx}>
                        {justUploaded.preview.columns.map((c) => (
                          <td key={c} className="px-3 py-2 whitespace-nowrap max-w-[220px] truncate">
                            {row[c] === null || row[c] === undefined ? (
                              <span className="italic text-slate-400">null</span>
                            ) : (
                              String(row[c])
                            )}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        )}

        {/* Datasets Catalog Table */}
        <section className="glass-card overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-200/80 dark:border-white/10 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Database className="h-4 w-4 text-champagne-500" />
              <h3 className="font-display text-base font-bold">Project Datasets ({datasets.length})</h3>
            </div>
          </div>

          {loading ? (
            <div className="p-10 text-center text-sm text-slate-500">Loading datasets...</div>
          ) : datasets.length === 0 ? (
            <div className="p-10 text-center text-sm text-slate-500">
              No datasets uploaded to this project yet. Drag and drop a CSV, XLSX, or XLS file above.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-100/80 dark:bg-plum-900/80 border-b border-slate-200 dark:border-white/10 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-5 py-3.5">Dataset</th>
                    <th className="px-4 py-3.5">Format</th>
                    <th className="px-4 py-3.5">Rows × Cols</th>
                    <th className="px-4 py-3.5">Size</th>
                    <th className="px-4 py-3.5">Uploaded</th>
                    <th className="px-5 py-3.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200/60 dark:divide-white/5">
                  {datasets.map((ds) => (
                    <tr key={ds.id} className="hover:bg-slate-50/80 dark:hover:bg-white/5">
                      <td className="px-5 py-3.5">
                        <div className="flex items-center gap-2.5">
                          <FileSpreadsheet className="h-4 w-4 text-champagne-500 shrink-0" />
                          <div>
                            <div className="flex items-center gap-2">
                              <button
                                type="button"
                                onClick={() => navigate(`/datasets/${ds.id}`)}
                                className="font-semibold text-slate-900 dark:text-white hover:text-plum-500 text-left"
                              >
                                {ds.name}
                              </button>
                              {ds.is_cleaned ? (
                                <span className="rounded-full bg-status-success/15 px-2 py-0.5 text-[10px] font-semibold text-status-success">
                                  Cleaned
                                </span>
                              ) : (
                                <span className="rounded-full bg-champagne-400/15 px-2 py-0.5 text-[10px] font-semibold text-champagne-500">
                                  Original
                                </span>
                              )}
                            </div>
                            <p className="text-[11px] text-slate-400">
                              Quality: {ds.quality_summary?.quality_score ?? '—'}/100
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3.5 text-xs font-semibold">{ds.file_type}</td>
                      <td className="px-4 py-3.5 text-xs">
                        {ds.row_count.toLocaleString()} × {ds.column_count}
                      </td>
                      <td className="px-4 py-3.5 text-xs">{ds.size_label}</td>
                      <td className="px-4 py-3.5 text-xs text-slate-500">
                        {new Date(ds.created_at).toLocaleDateString()}
                      </td>
                      <td className="px-5 py-3.5">
                        <div className="flex items-center justify-end gap-1.5">
                          <button
                            type="button"
                            onClick={() => navigate(`/datasets/${ds.id}`)}
                            title="Open & Preview"
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 dark:border-white/10 px-2.5 py-1.5 text-xs font-semibold hover:border-plum-500/40"
                          >
                            <Eye className="h-3.5 w-3.5" />
                            Open
                          </button>
                          <button
                            type="button"
                            onClick={() => navigate(`/datasets/${ds.id}?tab=clean`)}
                            title="Auto-Clean Dataset"
                            className="inline-flex items-center gap-1 rounded-lg border border-status-success/30 bg-status-success/10 px-2.5 py-1.5 text-xs font-semibold text-status-success dark:text-status-success"
                          >
                            <Wand2 className="h-3.5 w-3.5" />
                            Clean
                          </button>
                          <button
                            type="button"
                            onClick={() => navigate(`/analyst?projectId=${effectiveProjectId}&datasetId=${ds.id}`)}
                            title="Select for AI Analysis"
                            className="inline-flex items-center gap-1 rounded-lg bg-plum-500/15 px-2.5 py-1.5 text-xs font-semibold text-plum-500 dark:text-champagne-300"
                          >
                            <Bot className="h-3.5 w-3.5" />
                            Analyze
                          </button>
                          <button
                            type="button"
                            onClick={() => datasetService.downloadDataset(ds.id, ds.original_filename || ds.name, 'original')}
                            title="Download file"
                            className="p-1.5 rounded-lg text-slate-400 hover:text-champagne-500 hover:bg-champagne-400/10"
                          >
                            <Download className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setRenameTarget(ds);
                              setRenameValue(ds.name);
                            }}
                            title="Rename dataset"
                            className="p-1.5 rounded-lg text-slate-400 hover:text-plum-500 hover:bg-plum-500/10"
                          >
                            <Edit3 className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => setDeleteTarget(ds)}
                            title="Delete dataset"
                            className="p-1.5 rounded-lg text-slate-400 hover:text-status-error hover:bg-status-error/10"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>

      {/* Rename Modal */}
      {renameTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-plum-950/75 backdrop-blur-sm p-4">
          <div className="glass-panel w-full max-w-md p-6 border border-plum-500/30 space-y-4">
            <h3 className="font-display text-lg font-bold">Rename Dataset</h3>
            <form onSubmit={handleRename} className="space-y-4">
              <input
                type="text"
                required
                value={renameValue}
                onChange={(e) => setRenameValue(e.target.value)}
                className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3.5 py-2.5 text-sm"
              />
              <div className="flex justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setRenameTarget(null)}
                  className="rounded-xl border border-slate-200 dark:border-white/10 px-4 py-2 text-xs font-semibold"
                >
                  Cancel
                </button>
                <button type="submit" disabled={busy} className="brand-gradient-btn rounded-xl px-4 py-2 text-xs font-semibold">
                  {busy ? 'Saving...' : 'Save Name'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Delete Confirmation */}
      {deleteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-plum-950/75 backdrop-blur-sm p-4">
          <div className="glass-panel w-full max-w-md p-6 border border-status-error/40 space-y-4">
            <h3 className="font-display text-lg font-bold">Delete Dataset</h3>
            <p className="text-sm text-slate-600 dark:text-slate-300">
              Delete <span className="font-semibold">"{deleteTarget.name}"</span>? This removes the dataset metadata and file from project storage.
            </p>
            <div className="flex justify-end gap-3">
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                className="rounded-xl border border-slate-200 dark:border-white/10 px-4 py-2 text-xs font-semibold"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={handleDelete}
                className="rounded-xl bg-status-error hover:bg-status-error text-white px-4 py-2 text-xs font-semibold"
              >
                {busy ? 'Deleting...' : 'Delete'}
              </button>
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}
