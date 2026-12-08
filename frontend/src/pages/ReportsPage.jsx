import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Download, FileSpreadsheet, FileText, Plus, Trash2 } from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { useProject } from '../context/ProjectContext';
import { analystService } from '../services/analystService';
import { extractErrorMessage } from '../services/api';

export function ReportsPage() {
  const [searchParams] = useSearchParams();
  const { projects, activeProjectId, selectProject } = useProject();
  const urlProjectId = searchParams.get('projectId');
  const effectiveProjectId = urlProjectId ? Number(urlProjectId) : activeProjectId;

  const [reports, setReports] = useState([]);
  const [title, setTitle] = useState('');
  const [format, setFormat] = useState('PDF');
  const [busy, setBusy] = useState(false);
  const [downloadingId, setDownloadingId] = useState(null);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    if (urlProjectId && Number(urlProjectId) !== activeProjectId) {
      selectProject(Number(urlProjectId));
    }
  }, [urlProjectId, activeProjectId, selectProject]);

  const loadReports = useCallback(async () => {
    if (!effectiveProjectId) return;
    try {
      const list = await analystService.listReports(effectiveProjectId);
      setReports(list || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, [effectiveProjectId]);

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  const handleGenerate = async (e) => {
    e.preventDefault();
    if (!effectiveProjectId) return;
    setBusy(true);
    setError('');
    try {
      await analystService.generateReport({
        project_id: effectiveProjectId,
        title: title.trim() || null,
        format,
      });
      setTitle('');
      await loadReports();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <DashboardLayout
      title="Automated Report Generation"
      subtitle="Generate professional PDF, Excel, Markdown, HTML, and JSON reports from verified project analytics"
    >
      <div className="space-y-6">
        <div className="glass-card p-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2 text-xs font-semibold">
            <FileText className="h-4 w-4 text-status-success" />
            <span>Project Report Scope</span>
          </div>
          <select
            value={effectiveProjectId || ''}
            onChange={(e) => selectProject(Number(e.target.value))}
            className="rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-900 px-3.5 py-2 text-xs font-medium min-w-[240px]"
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>

        {error && (
          <div className="rounded-xl border border-status-error/30 bg-status-error/10 px-4 py-3 text-xs text-status-error">
            {error}
          </div>
        )}
        {notice && (
          <div className="rounded-xl border border-status-success/30 bg-status-success/10 px-4 py-3 text-xs text-status-success">
            {notice}
          </div>
        )}

        <form onSubmit={handleGenerate} className="glass-card p-6 flex flex-col sm:flex-row gap-3 items-end text-xs">
          <div className="flex-1 w-full">
            <label className="block font-semibold mb-1">Report Title (Optional)</label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Executive Intelligence & ML Audit Report"
              className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3.5 py-2.5"
            />
          </div>
          <div className="w-full sm:w-48">
            <label className="block font-semibold mb-1">Format</label>
            <select
              value={format}
              onChange={(e) => setFormat(e.target.value)}
              className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2.5"
            >
              <option value="PDF">PDF Report (.pdf)</option>
              <option value="XLSX">Excel Workbook (.xlsx)</option>
              <option value="Markdown">Markdown (.md)</option>
              <option value="HTML">HTML (.html)</option>
              <option value="JSON">JSON (.json)</option>
            </select>
          </div>
          <button
            type="submit"
            disabled={busy || !effectiveProjectId}
            className="brand-gradient-btn rounded-xl px-5 py-2.5 font-semibold inline-flex items-center gap-1.5 shrink-0"
          >
            <Plus className="h-4 w-4" />
            {busy ? 'Generating...' : 'Generate Report'}
          </button>
        </form>

        <div className="space-y-4">
          {reports.length === 0 ? (
            <div className="glass-card p-10 text-center text-sm text-slate-500">
              No reports generated for this project yet. Generate a PDF or Excel report above.
            </div>
          ) : (
            reports.map((rep) => (
              <div key={rep.id} className="glass-card p-6 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-3">
                    {rep.format === 'XLSX' ? (
                      <FileSpreadsheet className="h-5 w-5 text-status-success shrink-0" />
                    ) : (
                      <FileText className="h-5 w-5 text-plum-500 shrink-0" />
                    )}
                    <div>
                      <h3 className="font-display text-base font-bold">{rep.title}</h3>
                      <p className="text-xs text-slate-500">
                        <span className="font-semibold text-plum-500">{rep.format}</span> • Created{' '}
                        {new Date(rep.created_at).toLocaleString()}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={downloadingId === rep.id}
                      onClick={async () => {
                        setDownloadingId(rep.id);
                        setError('');
                        setNotice('');
                        try {
                          await analystService.downloadReport(rep.id, rep.title, rep.format);
                          setNotice(`Downloaded "${rep.title}" (${rep.format}).`);
                        } catch (err) {
                          setError(extractErrorMessage(err));
                        } finally {
                          setDownloadingId(null);
                        }
                      }}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-status-success/30 bg-status-success/10 px-3.5 py-2 text-xs font-semibold text-status-success dark:text-status-success disabled:opacity-50"
                    >
                      <Download className="h-3.5 w-3.5" />
                      {downloadingId === rep.id ? 'Downloading...' : `Download ${rep.format}`}
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        await analystService.deleteReport(rep.id);
                        await loadReports();
                      }}
                      className="p-2 text-slate-400 hover:text-status-error"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
                <pre className="rounded-xl bg-slate-100/80 dark:bg-plum-950/70 p-4 text-xs overflow-x-auto max-h-64 whitespace-pre-wrap">
                  {rep.content}
                </pre>
              </div>
            ))
          )}
        </div>
      </div>
    </DashboardLayout>
  );
}
