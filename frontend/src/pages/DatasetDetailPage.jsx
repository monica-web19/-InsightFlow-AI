import { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowDown,
  ArrowLeft,
  ArrowUp,
  Bot,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Columns,
  Download,
  History,
  Search,
  Sparkles,
  Table2,
  Wand2,
} from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { datasetService } from '../services/datasetService';
import { extractErrorMessage } from '../services/api';

export function DatasetDetailPage() {
  const { datasetId } = useParams();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialTab = searchParams.get('tab') || 'preview';

  const [detail, setDetail] = useState(null);
  const [activeTab, setActiveTab] = useState(initialTab);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Preview table state
  const [preview, setPreview] = useState(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [search, setSearch] = useState('');
  const [sortBy, setSortBy] = useState('');
  const [sortDir, setSortDir] = useState('asc');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);

  // Quality & Cleaning state
  const [qualityData, setQualityData] = useState(null);
  const [cleanConfig, setCleanConfig] = useState({
    cleaned_name: '',
    drop_empty_columns: true,
    trim_whitespace: true,
    remove_duplicates: true,
    auto_convert_types: true,
    auto_standardize_dates: true,
    auto_normalize_categories: true,
    category_case: 'title',
    missing_strategy: 'smart',
    outlier_strategy: 'none',
    output_format: 'CSV',
    drop_columns: [],
  });
  const [cleaningBusy, setCleaningBusy] = useState(false);
  const [cleanResult, setCleanResult] = useState(null);
  const [compareSide, setCompareSide] = useState('after');

  const loadDetail = useCallback(async () => {
    setLoading(true);
    try {
      const data = await datasetService.getDatasetDetail(Number(datasetId));
      setDetail(data);
      setCleanConfig((prev) => ({
        ...prev,
        cleaned_name: `${data.name.replace(/\.[^.]+$/, '')} (Cleaned)`,
      }));
      setError('');
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load dataset details.'));
    } finally {
      setLoading(false);
    }
  }, [datasetId]);

  const loadPreview = useCallback(async () => {
    setPreviewLoading(true);
    try {
      const data = await datasetService.previewDataset(Number(datasetId), {
        page,
        pageSize,
        search,
        sortBy,
        sortDir,
      });
      setPreview(data);
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load dataset preview.'));
    } finally {
      setPreviewLoading(false);
    }
  }, [datasetId, page, pageSize, search, sortBy, sortDir]);

  const loadQuality = useCallback(async () => {
    try {
      const q = await datasetService.inspectQuality(Number(datasetId));
      setQualityData(q);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, [datasetId]);

  useEffect(() => {
    loadDetail();
    loadQuality();
  }, [loadDetail, loadQuality]);

  useEffect(() => {
    loadPreview();
  }, [loadPreview]);

  const handleSort = (col) => {
    if (sortBy === col) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(col);
      setSortDir('asc');
    }
    setPage(1);
  };

  const toggleDropColumn = (colName) => {
    setCleanConfig((prev) => {
      const exists = prev.drop_columns.includes(colName);
      return {
        ...prev,
        drop_columns: exists
          ? prev.drop_columns.filter((c) => c !== colName)
          : [...prev.drop_columns, colName],
      };
    });
  };

  const handleApplyCleaning = async () => {
    setCleaningBusy(true);
    setError('');
    try {
      const res = await datasetService.applyCleaning(Number(datasetId), cleanConfig);
      setCleanResult(res);
      await loadDetail();
      await loadQuality();
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to apply cleaning pipeline.'));
    } finally {
      setCleaningBusy(false);
    }
  };

  return (
    <DashboardLayout
      title={detail ? detail.name : 'Dataset Explorer'}
      subtitle={
        detail
          ? `${detail.file_type} • ${detail.row_count.toLocaleString()} rows × ${detail.column_count} columns • ${detail.size_label}`
          : 'Inspect schema, preview records, and clean data'
      }
    >
      <div className="space-y-6">
        {/* Top Navigation */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={() => navigate('/datasets')}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-200 dark:border-white/10 px-3.5 py-2 text-xs font-semibold hover:border-plum-500/40"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Datasets
          </button>

          {detail && (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() =>
                  datasetService.downloadDataset(detail.id, detail.original_filename || detail.name, 'original')
                }
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 dark:border-white/10 px-3.5 py-2 text-xs font-semibold hover:border-champagne-400/40"
              >
                <Download className="h-3.5 w-3.5" />
                Download Original
              </button>
              {detail.has_cleaned_version && (
                <button
                  type="button"
                  onClick={() =>
                    datasetService.downloadDataset(detail.id, detail.original_filename || detail.name, 'cleaned')
                  }
                  className="inline-flex items-center gap-1.5 rounded-xl border border-status-success/30 bg-status-success/10 px-3.5 py-2 text-xs font-semibold text-status-success dark:text-status-success"
                >
                  <Download className="h-3.5 w-3.5" />
                  Download Cleaned
                </button>
              )}
              <button
                type="button"
                onClick={() => navigate(`/analyst?projectId=${detail.project_id}&datasetId=${detail.id}`)}
                className="brand-gradient-btn inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold"
              >
                <Bot className="h-4 w-4" />
                Analyze with AI
              </button>
            </div>
          )}
        </div>

        {error && (
          <div className="rounded-xl border border-status-error/30 bg-status-error/10 px-4 py-3 text-sm text-status-error">
            {error}
          </div>
        )}

        {/* Tabs */}
        <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-white/10 pb-3">
          {[
            { id: 'preview', label: 'Data Preview', icon: Table2 },
            { id: 'schema', label: 'Columns & Statistics', icon: Columns },
            { id: 'clean', label: 'Auto-Clean & Quality', icon: Wand2 },
          ].map((tab) => {
            const Icon = tab.icon;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold ${
                  activeTab === tab.id
                    ? 'brand-gradient-btn'
                    : 'border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-900 text-slate-600 dark:text-slate-300'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {tab.label}
              </button>
            );
          })}
        </div>

        {loading ? (
          <div className="glass-card p-10 text-center text-sm text-slate-500">Loading dataset...</div>
        ) : (
          detail && (
            <>
              {/* TAB 1: DATA PREVIEW */}
              {activeTab === 'preview' && (
                <section className="glass-card overflow-hidden">
                  <div className="p-4 sm:p-5 border-b border-slate-200 dark:border-white/10 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div className="relative flex-1 max-w-sm">
                      <Search className="h-3.5 w-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                      <input
                        type="text"
                        value={search}
                        onChange={(e) => {
                          setSearch(e.target.value);
                          setPage(1);
                        }}
                        placeholder="Search across all columns..."
                        className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 pl-8 pr-3 py-2 text-xs"
                      />
                    </div>
                    <div className="flex items-center gap-3 text-xs text-slate-500">
                      <span>
                        Showing {preview ? preview.filtered_rows.toLocaleString() : '—'} of{' '}
                        {detail.row_count.toLocaleString()} rows
                      </span>
                      <select
                        value={pageSize}
                        onChange={(e) => {
                          setPageSize(Number(e.target.value));
                          setPage(1);
                        }}
                        className="rounded-lg border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-2.5 py-1.5 text-xs"
                      >
                        {[15, 25, 50, 100].map((sz) => (
                          <option key={sz} value={sz}>
                            {sz} / page
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>

                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-100/90 dark:bg-plum-900/90 border-b border-slate-200 dark:border-white/10">
                        <tr>
                          {(preview?.columns || []).map((col) => {
                            const colMeta = detail.columns.find((c) => c.name === col);
                            return (
                              <th
                                key={col}
                                onClick={() => handleSort(col)}
                                className="px-4 py-3 cursor-pointer select-none whitespace-nowrap hover:text-plum-500"
                              >
                                <div className="flex items-center gap-1.5 font-semibold">
                                  <span>{col}</span>
                                  {sortBy === col &&
                                    (sortDir === 'asc' ? (
                                      <ArrowUp className="h-3 w-3 text-plum-500" />
                                    ) : (
                                      <ArrowDown className="h-3 w-3 text-plum-500" />
                                    ))}
                                </div>
                                {colMeta && (
                                  <span className="text-[10px] font-normal text-slate-400">
                                    {colMeta.semantic_type} ({colMeta.dtype})
                                  </span>
                                )}
                              </th>
                            );
                          })}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-200/60 dark:divide-white/5">
                        {previewLoading ? (
                          <tr>
                            <td colSpan={preview?.columns?.length || 1} className="p-8 text-center text-slate-500">
                              Loading rows...
                            </td>
                          </tr>
                        ) : !preview?.rows?.length ? (
                          <tr>
                            <td colSpan={preview?.columns?.length || 1} className="p-8 text-center text-slate-500">
                              No matching rows found.
                            </td>
                          </tr>
                        ) : (
                          preview.rows.map((row, idx) => (
                            <tr key={idx} className="hover:bg-slate-50/70 dark:hover:bg-white/5">
                              {preview.columns.map((col) => (
                                <td key={col} className="px-4 py-2.5 whitespace-nowrap max-w-[260px] truncate">
                                  {row[col] === null || row[col] === undefined ? (
                                    <span className="italic text-slate-400">null</span>
                                  ) : (
                                    String(row[col])
                                  )}
                                </td>
                              ))}
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>

                  {/* Pagination Footer */}
                  {preview && (
                    <div className="px-5 py-3 border-t border-slate-200 dark:border-white/10 flex items-center justify-between text-xs">
                      <span className="text-slate-500">
                        Page {preview.page} of {preview.total_pages}
                      </span>
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          disabled={preview.page <= 1}
                          onClick={() => setPage((p) => Math.max(1, p - 1))}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 dark:border-white/10 px-3 py-1.5 disabled:opacity-40"
                        >
                          <ChevronLeft className="h-3.5 w-3.5" />
                          Prev
                        </button>
                        <button
                          type="button"
                          disabled={preview.page >= preview.total_pages}
                          onClick={() => setPage((p) => p + 1)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 dark:border-white/10 px-3 py-1.5 disabled:opacity-40"
                        >
                          Next
                          <ChevronRight className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  )}
                </section>
              )}

              {/* TAB 2: SCHEMA & STATS */}
              {activeTab === 'schema' && (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                  {detail.columns.map((col) => (
                    <div key={col.name} className="glass-card p-5 space-y-2.5">
                      <div className="flex items-start justify-between gap-2">
                        <h4 className="font-display text-sm font-bold truncate">{col.name}</h4>
                        <span className="rounded-full bg-plum-500/15 px-2 py-0.5 text-[10px] font-semibold text-plum-500">
                          {col.semantic_type}
                        </span>
                      </div>
                      <p className="text-xs text-slate-500">
                        Dtype: <span className="font-mono">{col.dtype}</span> • Unique: {col.unique_count.toLocaleString()} • Missing:{' '}
                        {col.null_count.toLocaleString()} ({col.null_pct}%)
                      </p>
                      {col.stats && (
                        <div className="grid grid-cols-2 gap-1.5 text-[11px] bg-slate-100/70 dark:bg-plum-900/60 p-2.5 rounded-xl">
                          <span>Min: {col.stats.min}</span>
                          <span>Max: {col.stats.max}</span>
                          <span>Mean: {col.stats.mean}</span>
                          <span>Median: {col.stats.median}</span>
                        </div>
                      )}
                      {col.top_values && (
                        <div className="text-[11px] text-slate-500">
                          Top: {col.top_values.map((t) => `${t.value} (${t.count})`).join(', ')}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {/* TAB 3: AUTOMATIC DATA CLEANING & PREPROCESSING */}
              {activeTab === 'clean' && qualityData && (
                <div className="space-y-6">
                  {/* Quality Summary KPIs */}
                  <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
                    <div className="glass-card p-4">
                      <p className="text-[11px] uppercase text-slate-500 font-semibold">Quality Score</p>
                      <p className="font-display text-2xl font-extrabold text-plum-500 mt-1">
                        {qualityData.quality.quality_score}/100
                      </p>
                    </div>
                    <div className="glass-card p-4">
                      <p className="text-[11px] uppercase text-slate-500 font-semibold">Original Rows</p>
                      <p className="font-display text-2xl font-bold mt-1">
                        {qualityData.quality.row_count.toLocaleString()}
                      </p>
                    </div>
                    <div className="glass-card p-4">
                      <p className="text-[11px] uppercase text-slate-500 font-semibold">Missing Values</p>
                      <p className="font-display text-2xl font-bold text-amber-500 mt-1">
                        {qualityData.quality.missing_cells.toLocaleString()}
                      </p>
                    </div>
                    <div className="glass-card p-4">
                      <p className="text-[11px] uppercase text-slate-500 font-semibold">Duplicate Rows</p>
                      <p className="font-display text-2xl font-bold text-status-error mt-1">
                        {qualityData.quality.duplicate_rows.toLocaleString()}
                      </p>
                    </div>
                    <div className="glass-card p-4">
                      <p className="text-[11px] uppercase text-slate-500 font-semibold">Detected Issues</p>
                      <p className="font-display text-2xl font-bold mt-1">{qualityData.quality.issue_count}</p>
                    </div>
                  </div>

                  {/* Detected Issues & Cleaning Options */}
                  <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                    {/* Detected Issues List */}
                    <div className="lg:col-span-5 glass-card p-6 space-y-4">
                      <div className="flex items-center gap-2">
                        <AlertTriangle className="h-4 w-4 text-amber-500" />
                        <h3 className="font-display text-base font-bold">Detected Data Quality Issues</h3>
                      </div>
                      {qualityData.quality.issues.length === 0 ? (
                        <div className="rounded-xl bg-status-success/10 border border-status-success/30 p-4 text-xs text-status-success dark:text-status-success flex items-center gap-2">
                          <CheckCircle2 className="h-4 w-4" />
                          No critical data quality problems detected!
                        </div>
                      ) : (
                        <div className="space-y-2.5 max-h-[420px] overflow-y-auto pr-1">
                          {qualityData.quality.issues.map((issue) => (
                            <div
                              key={issue.id}
                              className="rounded-xl border border-slate-200/80 dark:border-white/10 p-3 text-xs space-y-1"
                            >
                              <div className="flex items-center justify-between gap-2">
                                <span className="font-bold uppercase text-[10px] tracking-wider text-plum-500">
                                  {issue.issue_type.replace(/_/g, ' ')}
                                </span>
                                <span
                                  className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                                    issue.severity === 'high'
                                      ? 'bg-status-error/15 text-status-error'
                                      : issue.severity === 'medium'
                                      ? 'bg-amber-500/15 text-amber-500'
                                      : 'bg-champagne-400/15 text-champagne-500'
                                  }`}
                                >
                                  {issue.severity}
                                </span>
                              </div>
                              <p className="text-slate-700 dark:text-slate-200">{issue.description}</p>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>

                    {/* Interactive Cleaning Suggestions & Pipeline Controls */}
                    <div className="lg:col-span-7 glass-card p-6 space-y-5">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <Sparkles className="h-4 w-4 text-plum-500" />
                          <h3 className="font-display text-base font-bold">
                            Review Cleaning Suggestions & Apply
                          </h3>
                        </div>
                        <span className="text-[11px] text-status-success font-semibold">
                          Original file preserved untouched
                        </span>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                        {[
                          { key: 'drop_empty_columns', label: 'Drop 100% empty columns' },
                          { key: 'trim_whitespace', label: 'Trim whitespace & invalid tokens (N/A, null)' },
                          { key: 'remove_duplicates', label: 'Remove exact duplicate rows' },
                          { key: 'auto_convert_types', label: 'Convert numeric/currency strings to numbers' },
                          { key: 'auto_standardize_dates', label: 'Standardize date strings to ISO format' },
                          { key: 'auto_normalize_categories', label: 'Normalize inconsistent categorical casing' },
                        ].map((opt) => (
                          <label
                            key={opt.key}
                            className="flex items-center gap-2.5 rounded-xl border border-slate-200/80 dark:border-white/10 p-3 cursor-pointer hover:border-plum-500/40"
                          >
                            <input
                              type="checkbox"
                              checked={cleanConfig[opt.key]}
                              onChange={(e) =>
                                setCleanConfig((p) => ({ ...p, [opt.key]: e.target.checked }))
                              }
                              className="rounded text-plum-500"
                            />
                            <span>{opt.label}</span>
                          </label>
                        ))}
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
                        <div>
                          <label className="block font-semibold mb-1">Missing Value Strategy</label>
                          <select
                            value={cleanConfig.missing_strategy}
                            onChange={(e) =>
                              setCleanConfig((p) => ({ ...p, missing_strategy: e.target.value }))
                            }
                            className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2"
                          >
                            <option value="smart">Smart (Median / Mode)</option>
                            <option value="median">Numeric Median + Mode</option>
                            <option value="mean">Numeric Mean + Mode</option>
                            <option value="zero">Fill with Zero / Unknown</option>
                            <option value="ffill">Forward / Backward Fill</option>
                            <option value="drop_rows">Drop Rows with Missing</option>
                            <option value="none">Leave Missing As-Is</option>
                          </select>
                        </div>

                        <div>
                          <label className="block font-semibold mb-1">Outlier Handling (IQR)</label>
                          <select
                            value={cleanConfig.outlier_strategy}
                            onChange={(e) =>
                              setCleanConfig((p) => ({ ...p, outlier_strategy: e.target.value }))
                            }
                            className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2"
                          >
                            <option value="none">Keep Outliers</option>
                            <option value="clip_iqr">Cap/Clip to IQR Bounds</option>
                            <option value="remove_rows">Remove Outlier Rows</option>
                          </select>
                        </div>

                        <div>
                          <label className="block font-semibold mb-1">Cleaned File Format</label>
                          <select
                            value={cleanConfig.output_format}
                            onChange={(e) =>
                              setCleanConfig((p) => ({ ...p, output_format: e.target.value }))
                            }
                            className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2"
                          >
                            <option value="CSV">CSV (.csv)</option>
                            <option value="XLSX">Excel (.xlsx)</option>
                          </select>
                        </div>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                        <div>
                          <label className="block font-semibold mb-1">New Cleaned Dataset Name</label>
                          <input
                            type="text"
                            value={cleanConfig.cleaned_name}
                            onChange={(e) =>
                              setCleanConfig((p) => ({ ...p, cleaned_name: e.target.value }))
                            }
                            className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2"
                          />
                        </div>
                        <div>
                          <label className="block font-semibold mb-1">Drop Specific Columns (Optional)</label>
                          <div className="flex flex-wrap gap-1.5 max-h-20 overflow-y-auto p-1.5 rounded-xl border border-slate-200 dark:border-white/10">
                            {detail.columns.map((c) => {
                              const dropped = cleanConfig.drop_columns.includes(c.name);
                              return (
                                <button
                                  key={c.name}
                                  type="button"
                                  onClick={() => toggleDropColumn(c.name)}
                                  className={`px-2 py-0.5 rounded-md text-[11px] border ${
                                    dropped
                                      ? 'bg-status-error/20 border-status-error/40 text-status-error line-through'
                                      : 'border-slate-200 dark:border-white/10 text-slate-600 dark:text-slate-300'
                                  }`}
                                >
                                  {c.name}
                                </button>
                              );
                            })}
                          </div>
                        </div>
                      </div>

                      <button
                        type="button"
                        disabled={cleaningBusy}
                        onClick={handleApplyCleaning}
                        className="brand-gradient-btn w-full rounded-xl py-3 text-sm font-semibold inline-flex items-center justify-center gap-2"
                      >
                        <Wand2 className="h-4 w-4" />
                        {cleaningBusy
                          ? 'Running Pandas & NumPy Cleaning Pipeline...'
                          : 'Apply Cleaning & Save Separate Cleaned Dataset'}
                      </button>
                    </div>
                  </div>

                  {/* Before & After Comparison */}
                  {cleanResult && (
                    <section className="glass-card p-6 border border-status-success/30 space-y-5">
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div>
                          <h3 className="font-display text-lg font-bold text-status-success dark:text-status-success">
                            Before vs. After Cleaning Comparison
                          </h3>
                          <p className="text-xs text-slate-500">
                            Saved separate cleaned dataset: <span className="font-semibold">{cleanResult.cleaned_dataset.name}</span>
                          </p>
                        </div>
                        <div className="flex flex-wrap items-center gap-2">
                          <button
                            type="button"
                            onClick={() =>
                              datasetService.downloadDataset(
                                cleanResult.cleaned_dataset.id,
                                cleanResult.cleaned_dataset.original_filename,
                                'original'
                              )
                            }
                            className="inline-flex items-center gap-1.5 rounded-xl border border-status-success/30 bg-status-success/10 px-3.5 py-2 text-xs font-semibold text-status-success dark:text-status-success"
                          >
                            <Download className="h-3.5 w-3.5" />
                            Download Cleaned Dataset
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              navigate(
                                `/analyst?projectId=${detail.project_id}&datasetId=${cleanResult.cleaned_dataset.id}`
                              )
                            }
                            className="brand-gradient-btn inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold"
                          >
                            <Bot className="h-3.5 w-3.5" />
                            Analyze Cleaned Data
                          </button>
                        </div>
                      </div>

                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
                        <div className="rounded-xl bg-slate-100/80 dark:bg-plum-900/70 p-4">
                          <p className="text-slate-500">Rows (Before → After)</p>
                          <p className="font-display text-lg font-bold mt-1">
                            {cleanResult.before_summary.rows.toLocaleString()} →{' '}
                            <span className="text-status-success">
                              {cleanResult.after_summary.rows.toLocaleString()}
                            </span>
                          </p>
                        </div>
                        <div className="rounded-xl bg-slate-100/80 dark:bg-plum-900/70 p-4">
                          <p className="text-slate-500">Missing Cells</p>
                          <p className="font-display text-lg font-bold mt-1">
                            {cleanResult.before_summary.missing_cells.toLocaleString()} →{' '}
                            <span className="text-status-success">
                              {cleanResult.after_summary.missing_cells.toLocaleString()}
                            </span>
                          </p>
                        </div>
                        <div className="rounded-xl bg-slate-100/80 dark:bg-plum-900/70 p-4">
                          <p className="text-slate-500">Duplicate Rows</p>
                          <p className="font-display text-lg font-bold mt-1">
                            {cleanResult.before_summary.duplicate_rows.toLocaleString()} →{' '}
                            <span className="text-status-success">
                              {cleanResult.after_summary.duplicate_rows.toLocaleString()}
                            </span>
                          </p>
                        </div>
                        <div className="rounded-xl bg-slate-100/80 dark:bg-plum-900/70 p-4">
                          <p className="text-slate-500">Quality Score</p>
                          <p className="font-display text-lg font-bold mt-1">
                            {cleanResult.before_quality.quality_score} →{' '}
                            <span className="text-status-success">
                              {cleanResult.after_quality.quality_score}/100
                            </span>
                          </p>
                        </div>
                      </div>

                      {/* Cleaning Operations Performed */}
                      <div>
                        <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">
                          Cleaning Operations Performed
                        </h4>
                        <div className="space-y-1.5">
                          {cleanResult.operations_performed.length === 0 ? (
                            <p className="text-xs text-slate-500">Dataset already conformed to selected cleaning rules.</p>
                          ) : (
                            cleanResult.operations_performed.map((op, idx) => (
                              <div key={idx} className="flex items-center gap-2 text-xs">
                                <CheckCircle2 className="h-3.5 w-3.5 text-status-success shrink-0" />
                                <span>{op.detail}</span>
                              </div>
                            ))
                          )}
                        </div>
                      </div>

                      {/* Before / After Row Preview Toggle */}
                      <div className="space-y-2">
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                            Sample Rows Comparison
                          </span>
                          <div className="inline-flex rounded-xl border border-slate-200 dark:border-white/10 p-0.5 text-xs">
                            <button
                              type="button"
                              onClick={() => setCompareSide('before')}
                              className={`px-3 py-1 rounded-lg ${
                                compareSide === 'before' ? 'bg-plum-500 text-white' : ''
                              }`}
                            >
                              Before Cleaning
                            </button>
                            <button
                              type="button"
                              onClick={() => setCompareSide('after')}
                              className={`px-3 py-1 rounded-lg ${
                                compareSide === 'after' ? 'bg-status-success text-white' : ''
                              }`}
                            >
                              After Cleaning
                            </button>
                          </div>
                        </div>
                        <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-white/10">
                          {(() => {
                            const rows =
                              compareSide === 'before'
                                ? cleanResult.before_preview
                                : cleanResult.after_preview;
                            const cols = rows?.[0] ? Object.keys(rows[0]) : [];
                            return (
                              <table className="w-full text-left text-xs">
                                <thead className="bg-slate-100/80 dark:bg-plum-900/80 border-b border-slate-200 dark:border-white/10">
                                  <tr>
                                    {cols.map((c) => (
                                      <th key={c} className="px-3 py-2 whitespace-nowrap">
                                        {c}
                                      </th>
                                    ))}
                                  </tr>
                                </thead>
                                <tbody className="divide-y divide-slate-200/60 dark:divide-white/5">
                                  {(rows || []).slice(0, 6).map((r, i) => (
                                    <tr key={i}>
                                      {cols.map((c) => (
                                        <td key={c} className="px-3 py-2 whitespace-nowrap max-w-[200px] truncate">
                                          {r[c] === null || r[c] === undefined ? (
                                            <span className="italic text-slate-400">null</span>
                                          ) : (
                                            String(r[c])
                                          )}
                                        </td>
                                      ))}
                                    </tr>
                                  ))}
                                </tbody>
                              </table>
                            );
                          })()}
                        </div>
                      </div>
                    </section>
                  )}

                  {/* Cleaning History */}
                  {qualityData.cleaning_runs?.length > 0 && (
                    <section className="glass-card p-6 space-y-3">
                      <div className="flex items-center gap-2">
                        <History className="h-4 w-4 text-champagne-500" />
                        <h3 className="font-display text-sm font-bold uppercase tracking-wider">
                          Preserved Cleaning Operations History
                        </h3>
                      </div>
                      <div className="space-y-2">
                        {qualityData.cleaning_runs.map((run) => (
                          <div
                            key={run.id}
                            className="rounded-xl border border-slate-200/80 dark:border-white/10 p-3 text-xs flex flex-wrap items-center justify-between gap-2"
                          >
                            <div>
                              <span className="font-semibold">
                                Rows: {run.original_rows.toLocaleString()} → {run.cleaned_rows.toLocaleString()}
                              </span>
                              <span className="text-slate-500 ml-3">
                                Missing: {run.missing_before} → {run.missing_after} • Duplicates:{' '}
                                {run.duplicates_before} → {run.duplicates_after}
                              </span>
                            </div>
                            <span className="text-slate-400">{new Date(run.created_at).toLocaleString()}</span>
                          </div>
                        ))}
                      </div>
                    </section>
                  )}
                </div>
              )}
            </>
          )
        )}
      </div>
    </DashboardLayout>
  );
}
