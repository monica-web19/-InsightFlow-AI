import { useCallback, useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import Plotly from 'plotly.js-dist-min';
import {
  Activity,
  BarChart3,
  Download,
  FileDown,
  FileSpreadsheet,
  FileText,
  Filter,
  Lightbulb,
  Plus,
  RefreshCw,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { PlotlyChart } from '../components/common/PlotlyChart';
import { useProject } from '../context/ProjectContext';
import { datasetService } from '../services/datasetService';
import { analystService } from '../services/analystService';
import { extractErrorMessage } from '../services/api';

const CHART_TYPES = [
  { id: 'bar', label: 'Bar Chart' },
  { id: 'stacked_bar', label: 'Stacked Bar Chart' },
  { id: 'line', label: 'Line Chart' },
  { id: 'area', label: 'Area Chart' },
  { id: 'pie', label: 'Pie Chart' },
  { id: 'donut', label: 'Donut Chart' },
  { id: 'scatter', label: 'Scatter Plot' },
  { id: 'bubble', label: 'Bubble Chart' },
  { id: 'histogram', label: 'Histogram' },
  { id: 'box', label: 'Box Plot' },
  { id: 'heatmap', label: 'Heatmap' },
  { id: 'correlation', label: 'Correlation Matrix' },
  { id: 'treemap', label: 'Treemap' },
  { id: 'waterfall', label: 'Waterfall Chart' },
  { id: 'funnel', label: 'Funnel Chart' },
  { id: 'combo', label: 'Combo (Bar + Line)' },
  { id: 'geo', label: 'Geographic Map' },
];

function downloadCsv(rows, filename) {
  if (!rows || !Array.isArray(rows) || rows.length === 0) return;
  const cols = Object.keys(rows[0]);
  const escapeCell = (val) => {
    const str = val === null || val === undefined ? '' : String(val);
    return /[",\n\r]/.test(str) ? `"${str.replace(/"/g, '""')}"` : str;
  };
  const header = cols.map(escapeCell).join(',');
  const body = rows.map((r) => cols.map((c) => escapeCell(r[c])).join(',')).join('\n');
  const blob = new Blob([`${header}\n${body}`], { type: 'text/csv;charset=utf-8;' });
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${String(filename || 'chart_data').replace(/[^a-z0-9_-]/gi, '_')}.csv`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}

export function VisualizationsPage() {
  const [searchParams] = useSearchParams();
  const { projects, activeProjectId, selectProject } = useProject();
  const urlProjectId = searchParams.get('projectId');
  const urlDatasetId = searchParams.get('datasetId');
  const effectiveProjectId = urlProjectId ? Number(urlProjectId) : activeProjectId;

  const [datasets, setDatasets] = useState([]);
  const [visualizations, setVisualizations] = useState([]);
  const [recommendations, setRecommendations] = useState([]);
  const [autoDashboard, setAutoDashboard] = useState(null);
  const [exportMap, setExportMap] = useState({});
  const chartRefs = useRef({});
  const activeDashboardKeyRef = useRef('');

  const [selectedDsId, setSelectedDsId] = useState(urlDatasetId || '');
  const [chartType, setChartType] = useState('bar');
  const [xCol, setXCol] = useState('');
  const [yCol, setYCol] = useState('');
  const [groupBy, setGroupBy] = useState('');
  const [agg, setAgg] = useState('mean');
  const [title, setTitle] = useState('');
  const [xLabel, setXLabel] = useState('');
  const [yLabel, setYLabel] = useState('');
  const [filterCol, setFilterCol] = useState('');
  const [filterOp, setFilterOp] = useState('eq');
  const [filterVal, setFilterVal] = useState('');

  const [pageLoading, setPageLoading] = useState(false);
  const [dashboardLoading, setDashboardLoading] = useState(false);
  const [dashboardError, setDashboardError] = useState('');
  const [busy, setBusy] = useState(false);
  const [exportingType, setExportingType] = useState('');
  const [downloadSuccess, setDownloadSuccess] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    if (urlProjectId && Number(urlProjectId) !== activeProjectId) {
      selectProject(Number(urlProjectId));
    }
  }, [urlProjectId, activeProjectId, selectProject]);

  useEffect(() => {
    if (urlDatasetId) {
      setSelectedDsId(String(urlDatasetId));
    }
  }, [urlDatasetId]);

  const loadData = useCallback(async () => {
    if (!effectiveProjectId) {
      setDatasets([]);
      setVisualizations([]);
      setPageLoading(false);
      return;
    }
    setPageLoading(true);
    setError('');
    try {
      const [dsList, vizList] = await Promise.all([
        datasetService.listDatasets({ projectId: effectiveProjectId }),
        analystService.listVisualizations(effectiveProjectId),
      ]);
      const safeDs = dsList || [];
      setDatasets(safeDs);
      setVisualizations(vizList || []);

      if (safeDs.length > 0) {
        setSelectedDsId((prev) => {
          const preferred = urlDatasetId || prev;
          const match = safeDs.find((d) => String(d.id) === String(preferred)) || safeDs[0];
          const cols = match.columns || [];
          if (cols.length > 0) {
            setXCol((prevX) => (cols.some((c) => c.name === prevX) ? prevX : cols[0].name));
          } else {
            setXCol('');
          }
          return String(match.id);
        });
      } else {
        setSelectedDsId('');
        setXCol('');
        setAutoDashboard(null);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setPageLoading(false);
    }
  }, [effectiveProjectId, urlDatasetId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const loadAutoDashboardAndRecs = useCallback(
    async (force = false) => {
      if (!effectiveProjectId || !selectedDsId) {
        setAutoDashboard(null);
        setRecommendations([]);
        setDashboardLoading(false);
        return;
      }
      const key = `${effectiveProjectId}:${selectedDsId}`;
      if (!force && activeDashboardKeyRef.current === key) {
        return;
      }
      activeDashboardKeyRef.current = key;
      setDashboardLoading(true);
      setDashboardError('');
      try {
        const [dashRes, recRes] = await Promise.all([
          analystService.getAutoDashboard(effectiveProjectId, Number(selectedDsId)),
          analystService.getVisualizationRecommendations(effectiveProjectId, Number(selectedDsId)).catch(() => null),
        ]);
        setAutoDashboard(dashRes || null);
        setRecommendations(recRes?.recommendations || []);
      } catch (err) {
        activeDashboardKeyRef.current = '';
        setDashboardError(extractErrorMessage(err));
        setAutoDashboard(null);
      } finally {
        setDashboardLoading(false);
      }
    },
    [effectiveProjectId, selectedDsId],
  );

  useEffect(() => {
    loadAutoDashboardAndRecs(false);
  }, [loadAutoDashboardAndRecs]);

  const selectedDataset = datasets.find((d) => d.id === Number(selectedDsId));
  const columns = selectedDataset?.columns || [];

  const handleDatasetChange = (newDsId) => {
    activeDashboardKeyRef.current = '';
    setSelectedDsId(newDsId);
    const ds = datasets.find((d) => d.id === Number(newDsId));
    if (ds?.columns?.length) {
      setXCol(ds.columns[0].name);
      setYCol('');
      setGroupBy('');
    } else {
      setXCol('');
      setYCol('');
      setGroupBy('');
    }
  };

  const handleGenerate = async (e, overridePayload = null) => {
    if (e) e.preventDefault();
    if (!effectiveProjectId || !selectedDsId) return;
    setBusy(true);
    setError('');
    try {
      const payload = overridePayload || {
        project_id: effectiveProjectId,
        dataset_id: Number(selectedDsId),
        chart_type: chartType,
        x_column: chartType === 'correlation' ? null : xCol || null,
        y_column: yCol || null,
        group_by: groupBy || null,
        aggregation: agg,
        title: title.trim() || null,
        x_label: xLabel.trim() || null,
        y_label: yLabel.trim() || null,
        filter_column: filterCol || null,
        filter_operator: filterOp,
        filter_value: filterVal || null,
      };
      const created = await analystService.generateVisualization(payload);
      if (created?.export_data) {
        setExportMap((prev) => ({ ...prev, [created.id]: created.export_data }));
      }
      setTitle('');
      const vizList = await analystService.listVisualizations(effectiveProjectId);
      setVisualizations(vizList || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleDownloadPng = async (vizId, vizTitle) => {
    const el = chartRefs.current[vizId];
    if (!el) return;
    setError('');
    setDownloadSuccess('');
    try {
      await Plotly.downloadImage(el, {
        format: 'png',
        width: 1200,
        height: 680,
        scale: 2,
        filename: String(vizTitle || 'chart').replace(/[^a-z0-9_-]/gi, '_'),
      });
      setDownloadSuccess(`Downloaded high-resolution PNG for "${vizTitle}".`);
    } catch {
      setError('PNG export is not supported for this chart in the current browser.');
    }
  };

  const handleExportDashboardPdf = async () => {
    if (!effectiveProjectId || !selectedDsId || !autoDashboard) return;
    setExportingType('pdf');
    setError('');
    setDownloadSuccess('');
    try {
      const chartImages = {};
      for (const ch of autoDashboard.charts || []) {
        const el = chartRefs.current[ch.id];
        if (el) {
          try {
            chartImages[ch.id] = await Plotly.toImage(el, {
              format: 'png',
              width: 1040,
              height: 520,
              scale: 2,
            });
          } catch {
            // Fallback to backend vector chart if browser snapshot fails for a chart
          }
        }
      }
      await analystService.exportDashboardPdf({
        projectId: effectiveProjectId,
        datasetId: Number(selectedDsId),
        datasetName: autoDashboard.dataset_name || selectedDataset?.name || 'dashboard',
        chartImages,
      });
      setDownloadSuccess('Complete Dashboard PDF downloaded successfully.');
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setExportingType('');
    }
  };

  const handleExportDashboardExcel = async () => {
    if (!effectiveProjectId || !selectedDsId) return;
    setExportingType('excel');
    setError('');
    setDownloadSuccess('');
    try {
      await analystService.exportDashboardExcel({
        projectId: effectiveProjectId,
        datasetId: Number(selectedDsId),
        datasetName: autoDashboard?.dataset_name || selectedDataset?.name || 'dashboard',
      });
      setDownloadSuccess('Formatted Excel workbook (.xlsx) downloaded successfully.');
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setExportingType('');
    }
  };

  const handleDelete = async (id) => {
    try {
      await analystService.deleteVisualization(id);
      const vizList = await analystService.listVisualizations(effectiveProjectId);
      setVisualizations(vizList || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <DashboardLayout
      title="Interactive Visualization Studio"
      subtitle="Automatic dataset analytics dashboards, KPI cards, 17 Plotly chart types, PNG download, and CSV export"
    >
      <div className="space-y-6">
        {/* Project & Dataset Scope Bar */}
        <div className="glass-card p-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2 text-xs font-semibold">
            <BarChart3 className="h-4 w-4 text-champagne-500" />
            <span>Analytics Scope</span>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <select
              value={effectiveProjectId || ''}
              onChange={(e) => {
                activeDashboardKeyRef.current = '';
                selectProject(Number(e.target.value));
              }}
              className="rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-900 px-3.5 py-2 text-xs font-medium min-w-[200px]"
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
            <select
              value={selectedDsId}
              onChange={(e) => handleDatasetChange(e.target.value)}
              disabled={datasets.length === 0}
              className="rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-900 px-3.5 py-2 text-xs font-medium min-w-[220px] disabled:opacity-50"
            >
              {datasets.length === 0 ? (
                <option value="">No datasets uploaded</option>
              ) : (
                datasets.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name} ({d.row_count ?? 0} rows)
                  </option>
                ))
              )}
            </select>
            <button
              type="button"
              onClick={() => loadAutoDashboardAndRecs(true)}
              disabled={dashboardLoading || !selectedDsId}
              className="rounded-xl border border-slate-200 dark:border-white/10 px-3 py-2 text-xs font-semibold inline-flex items-center gap-1.5 hover:border-champagne-500/60 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${dashboardLoading ? 'animate-spin' : ''}`} />
              Refresh Dashboard
            </button>
            {autoDashboard && (
              <>
                <button
                  type="button"
                  onClick={handleExportDashboardPdf}
                  disabled={Boolean(exportingType)}
                  className="rounded-xl border border-plum-500/40 bg-plum-500/10 px-3 py-2 text-xs font-semibold text-plum-600 dark:text-champagne-300 inline-flex items-center gap-1.5 hover:bg-plum-500/20 disabled:opacity-50"
                >
                  <FileText className="h-3.5 w-3.5" />
                  {exportingType === 'pdf' ? 'Exporting PDF...' : 'Download PDF'}
                </button>
                <button
                  type="button"
                  onClick={handleExportDashboardExcel}
                  disabled={Boolean(exportingType)}
                  className="rounded-xl border border-status-success/40 bg-status-success/10 px-3 py-2 text-xs font-semibold text-status-success inline-flex items-center gap-1.5 hover:bg-status-success/20 disabled:opacity-50"
                >
                  <FileSpreadsheet className="h-3.5 w-3.5" />
                  {exportingType === 'excel' ? 'Exporting Excel...' : 'Download Excel'}
                </button>
              </>
            )}
          </div>
        </div>

        {downloadSuccess && (
          <div className="rounded-xl border border-status-success/30 bg-status-success/10 px-4 py-3 text-xs text-status-success flex items-center justify-between gap-3">
            <span>{downloadSuccess}</span>
            <button type="button" onClick={() => setDownloadSuccess('')} className="underline font-semibold shrink-0">
              Dismiss
            </button>
          </div>
        )}

        {error && (
          <div className="rounded-xl border border-status-error/30 bg-status-error/10 px-4 py-3 text-xs text-status-error flex items-center justify-between gap-3">
            <span>{error}</span>
            <button type="button" onClick={loadData} className="underline font-semibold shrink-0">
              Retry
            </button>
          </div>
        )}

        {pageLoading && datasets.length === 0 && (
          <div className="glass-card p-10 text-center text-xs text-slate-500">
            Loading project datasets and visualizations...
          </div>
        )}

        {!pageLoading && datasets.length === 0 && (
          <div className="glass-card p-10 text-center space-y-2">
            <p className="text-sm font-semibold">No datasets available in this project</p>
            <p className="text-xs text-slate-500">
              Upload a CSV, XLSX, or XLS dataset in the Datasets section to automatically generate your interactive analytics dashboard.
            </p>
          </div>
        )}

        {/* Automatic Analytics Dashboard */}
        {selectedDsId && (
          <section className="space-y-5">
            {dashboardError && (
              <div className="rounded-xl border border-status-error/30 bg-status-error/10 px-4 py-3 text-xs text-status-error flex items-center justify-between gap-3">
                <span>Dashboard generation failed: {dashboardError}</span>
                <button
                  type="button"
                  onClick={() => loadAutoDashboardAndRecs(true)}
                  className="underline font-semibold shrink-0"
                >
                  Retry Dashboard
                </button>
              </div>
            )}

            {dashboardLoading ? (
              <div className="glass-card p-10 text-center text-xs text-slate-500 flex items-center justify-center gap-2">
                <RefreshCw className="h-4 w-4 animate-spin text-champagne-500" />
                <span>Analyzing dataset schema, calculating KPIs, and building interactive Plotly charts...</span>
              </div>
            ) : (
              autoDashboard && (
                <>
                  {/* KPI Cards */}
                  {autoDashboard.kpis?.length > 0 && (
                    <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4">
                      {autoDashboard.kpis.map((kpi, idx) => (
                        <div key={idx} className="glass-card p-4 space-y-1">
                          <div className="flex items-center justify-between gap-2">
                            <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                              {kpi.label}
                            </p>
                            <Activity className="h-3.5 w-3.5 text-champagne-500 shrink-0" />
                          </div>
                          <p className="font-display text-xl font-bold text-slate-900 dark:text-white">{kpi.value}</p>
                          {kpi.subtext && <p className="text-[11px] text-slate-500">{kpi.subtext}</p>}
                        </div>
                      ))}
                    </div>
                  )}

                  {/* Data-Driven Insights */}
                  {autoDashboard.insights?.length > 0 && (
                    <div className="glass-card p-5 space-y-2.5">
                      <div className="flex items-center gap-2 text-xs font-bold text-champagne-500">
                        <Lightbulb className="h-4 w-4" />
                        <span>Automated Dataset Insights — {autoDashboard.dataset_name}</span>
                      </div>
                      <ul className="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs text-slate-700 dark:text-slate-200">
                        {autoDashboard.insights.map((item, idx) => (
                          <li key={idx} className="rounded-lg bg-ivory-200/50 dark:bg-plum-900/50 px-3 py-2">
                            {item}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {/* Automatically Generated Charts */}
                  {autoDashboard.charts?.length > 0 ? (
                    <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
                      {autoDashboard.charts.map((ch) => (
                        <div key={ch.id} className="glass-card p-6 space-y-3">
                          <div className="flex items-start justify-between gap-3">
                            <div>
                              <div className="flex items-center gap-2">
                                <h3 className="font-display text-base font-bold">{ch.title}</h3>
                                <span className="rounded-full bg-champagne-400/15 px-2 py-0.5 text-[10px] font-semibold text-champagne-600 dark:text-champagne-400">
                                  {ch.chart_type}
                                </span>
                              </div>
                              {ch.insight && <p className="text-xs text-slate-500 mt-0.5">{ch.insight}</p>}
                            </div>
                            <div className="flex items-center gap-1 shrink-0">
                              <button
                                type="button"
                                onClick={() => handleDownloadPng(ch.id, ch.title)}
                                title="Download PNG"
                                className="p-1.5 rounded-lg text-slate-400 hover:text-champagne-500 hover:bg-champagne-400/10"
                              >
                                <Download className="h-4 w-4" />
                              </button>
                              {ch.export_data?.length > 0 && (
                                <button
                                  type="button"
                                  onClick={() => {
                                    downloadCsv(ch.export_data, ch.title);
                                    setDownloadSuccess(`Downloaded CSV data for "${ch.title}".`);
                                  }}
                                  title="Export Chart Data (CSV)"
                                  className="p-1.5 rounded-lg text-slate-400 hover:text-status-success hover:bg-status-success/10"
                                >
                                  <FileDown className="h-4 w-4" />
                                </button>
                              )}
                            </div>
                          </div>
                          <PlotlyChart
                            chartRef={(el) => {
                              if (el) chartRefs.current[ch.id] = el;
                            }}
                            data={ch.figure?.data || []}
                            layout={ch.figure?.layout || {}}
                            config={{ displayModeBar: true, displaylogo: false, responsive: true }}
                            className="w-full h-80"
                          />
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="glass-card p-6 text-center text-xs text-slate-500">
                      No automatic charts could be generated for this dataset. Try composing a custom chart below.
                    </div>
                  )}
                </>
              )
            )}
          </section>
        )}

        {/* AI Suggested Visualizations */}
        {recommendations.length > 0 && (
          <section className="glass-card p-5 space-y-3">
            <div className="flex items-center gap-2 text-xs font-bold text-plum-500">
              <Sparkles className="h-4 w-4" />
              <span>Save Recommended Visualizations for {selectedDataset?.name}</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              {recommendations.slice(0, 4).map((rec, i) => (
                <button
                  key={i}
                  type="button"
                  disabled={busy}
                  onClick={() =>
                    handleGenerate(null, {
                      project_id: effectiveProjectId,
                      dataset_id: Number(selectedDsId),
                      chart_type: rec.chart_type,
                      x_column: rec.x_column || null,
                      y_column: rec.y_column || null,
                      group_by: rec.group_by || null,
                      aggregation: rec.aggregation || 'mean',
                      title: rec.title,
                    })
                  }
                  className="text-left rounded-xl border border-slate-200 dark:border-white/10 p-3 hover:border-plum-500/50 transition-colors space-y-1"
                >
                  <span className="rounded-full bg-champagne-400/15 px-2 py-0.5 text-[10px] font-bold uppercase text-champagne-500">
                    {rec.chart_type}
                  </span>
                  <p className="text-xs font-bold text-slate-900 dark:text-white line-clamp-1">{rec.title}</p>
                  <p className="text-[11px] text-slate-500 line-clamp-2">{rec.reason}</p>
                </button>
              ))}
            </div>
          </section>
        )}

        {/* Interactive Chart Builder */}
        <form onSubmit={(e) => handleGenerate(e)} className="glass-card p-6 space-y-4 text-xs">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            <div>
              <label className="block font-semibold mb-1">Dataset</label>
              <select
                value={selectedDsId}
                onChange={(e) => handleDatasetChange(e.target.value)}
                className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2"
              >
                {datasets.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-semibold mb-1">Chart Type</label>
              <select
                value={chartType}
                onChange={(e) => setChartType(e.target.value)}
                className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2"
              >
                {CHART_TYPES.map((ct) => (
                  <option key={ct.id} value={ct.id}>
                    {ct.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-semibold mb-1">X-Axis Column</label>
              <select
                disabled={chartType === 'correlation'}
                value={xCol}
                onChange={(e) => setXCol(e.target.value)}
                className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2 disabled:opacity-40"
              >
                {columns.map((c) => (
                  <option key={c.name} value={c.name}>
                    {c.name} ({c.semantic_type})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-semibold mb-1">Y-Axis Column</label>
              <select
                disabled={chartType === 'correlation' || chartType === 'histogram'}
                value={yCol}
                onChange={(e) => setYCol(e.target.value)}
                className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2 disabled:opacity-40"
              >
                <option value="">Count / None</option>
                {columns.map((c) => (
                  <option key={c.name} value={c.name}>
                    {c.name} ({c.semantic_type})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-semibold mb-1">Group By / Color</label>
              <select
                disabled={chartType === 'correlation'}
                value={groupBy}
                onChange={(e) => setGroupBy(e.target.value)}
                className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2 disabled:opacity-40"
              >
                <option value="">No Grouping</option>
                {columns.map((c) => (
                  <option key={c.name} value={c.name}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 items-end">
            <div>
              <label className="block font-semibold mb-1">Aggregation</label>
              <select
                value={agg}
                onChange={(e) => setAgg(e.target.value)}
                className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2"
              >
                <option value="mean">Average (Mean)</option>
                <option value="sum">Sum</option>
                <option value="median">Median</option>
                <option value="count">Count</option>
                <option value="min">Minimum</option>
                <option value="max">Maximum</option>
                <option value="none">Raw / None</option>
              </select>
            </div>
            <div>
              <label className="block font-semibold mb-1">Custom Title</label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Optional chart title"
                className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2"
              />
            </div>
            <div>
              <label className="block font-semibold mb-1 flex items-center gap-1">
                <Filter className="h-3 w-3" /> Filter Column
              </label>
              <select
                value={filterCol}
                onChange={(e) => setFilterCol(e.target.value)}
                className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2"
              >
                <option value="">No Filter</option>
                {columns.map((c) => (
                  <option key={c.name} value={c.name}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-semibold mb-1">Operator</label>
              <select
                value={filterOp}
                onChange={(e) => setFilterOp(e.target.value)}
                className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2"
              >
                <option value="eq">Equals</option>
                <option value="contains">Contains</option>
                <option value="gt">&gt; Greater</option>
                <option value="gte">&gt;= Greater/Eq</option>
                <option value="lt">&lt; Less</option>
                <option value="lte">&lt;= Less/Eq</option>
              </select>
            </div>
            <div>
              <label className="block font-semibold mb-1">Filter Value</label>
              <input
                type="text"
                value={filterVal}
                onChange={(e) => setFilterVal(e.target.value)}
                placeholder="Value..."
                className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2"
              />
            </div>
            <button
              type="submit"
              disabled={busy || !selectedDsId}
              className="brand-gradient-btn rounded-xl py-2.5 px-4 font-semibold inline-flex items-center justify-center gap-1.5"
            >
              <Plus className="h-4 w-4" />
              {busy ? 'Generating...' : 'Generate Chart'}
            </button>
          </div>
        </form>

        {/* Saved Project Visualizations */}
        {visualizations.length > 0 && (
          <section className="space-y-4">
            <h2 className="font-display text-sm font-bold text-slate-700 dark:text-slate-200">
              Saved Custom Visualizations ({visualizations.length})
            </h2>
            <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
              {visualizations.map((viz) => (
                <div key={viz.id} className="glass-card p-6 space-y-3">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <h3 className="font-display text-base font-bold">{viz.title}</h3>
                        <span className="rounded-full bg-plum-500/15 px-2 py-0.5 text-[10px] font-semibold text-plum-500">
                          {viz.chart_type}
                        </span>
                      </div>
                      {viz.insight && <p className="text-xs text-slate-500 mt-0.5">{viz.insight}</p>}
                    </div>
                    <div className="flex items-center gap-1 shrink-0">
                      <button
                        type="button"
                        onClick={() => handleDownloadPng(`saved-${viz.id}`, viz.title)}
                        title="Download PNG"
                        className="p-1.5 rounded-lg text-slate-400 hover:text-champagne-500 hover:bg-champagne-400/10"
                      >
                        <Download className="h-4 w-4" />
                      </button>
                      {exportMap[viz.id]?.length > 0 && (
                        <button
                          type="button"
                          onClick={() => {
                            downloadCsv(exportMap[viz.id], viz.title);
                            setDownloadSuccess(`Downloaded CSV data for "${viz.title}".`);
                          }}
                          title="Export Chart Data (CSV)"
                          className="p-1.5 rounded-lg text-slate-400 hover:text-status-success hover:bg-status-success/10"
                        >
                          <FileDown className="h-4 w-4" />
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => handleDelete(viz.id)}
                        title="Delete chart"
                        className="p-1.5 rounded-lg text-slate-400 hover:text-status-error hover:bg-status-error/10"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                  {viz.figure?.data && (
                    <PlotlyChart
                      chartRef={(el) => {
                        if (el) chartRefs.current[`saved-${viz.id}`] = el;
                      }}
                      data={viz.figure.data}
                      layout={viz.figure.layout || {}}
                      config={{ displayModeBar: true, displaylogo: false, responsive: true }}
                      className="w-full h-80"
                    />
                  )}
                </div>
              ))}
            </div>
          </section>
        )}
      </div>
    </DashboardLayout>
  );
}
