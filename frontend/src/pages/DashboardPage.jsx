import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  ArrowUpRight,
  BarChart3,
  Bot,
  Cpu,
  Database,
  FileText,
  FolderKanban,
  Layers,
  Plus,
  Sparkles,
  UploadCloud,
  X,
} from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { PlotlyChart } from '../components/common/PlotlyChart';
import { useAuth } from '../hooks/useAuth';
import { useProject } from '../context/ProjectContext';
import { dashboardService } from '../services/dashboardService';
import { extractErrorMessage } from '../services/api';

function formatRelativeTime(isoDate) {
  if (!isoDate) return '';
  const diffMs = Date.now() - new Date(isoDate).getTime();
  const minutes = Math.max(1, Math.floor(diffMs / 60000));
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  return `${days}d ago`;
}

export function DashboardPage() {
  const { user } = useAuth();
  const { refreshAll } = useProject();
  const navigate = useNavigate();

  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Quick Action Modal
  const [modalType, setModalType] = useState(null); // 'workspace' | null
  const [projectForm, setProjectForm] = useState({
    name: '',
    description: '',
    category: 'Hybrid RAG',
  });
  const [saving, setSaving] = useState(false);

  const loadOverview = useCallback(async () => {
    try {
      const data = await dashboardService.getOverview();
      setOverview(data);
      setError('');
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load dashboard overview.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  const handleCreateProject = async (e) => {
    e.preventDefault();
    if (!projectForm.name.trim()) return;
    setSaving(true);
    try {
      await dashboardService.createWorkspace(projectForm);
      setProjectForm({ name: '', description: '', category: 'Hybrid RAG' });
      setModalType(null);
      await loadOverview();
      await refreshAll();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const kpiCards = useMemo(() => {
    const kpis = overview?.kpis || {
      total_datasets: 0,
      total_analyses: 0,
      visualizations_created: 0,
      reports_generated: 0,
    };
    return [
      {
        label: 'Total Datasets',
        value: kpis.total_datasets,
        delta: 'Indexed in workspace',
        icon: Database,
        color: 'text-champagne-500 dark:text-champagne-400 bg-champagne-400/15 border-champagne-400/30',
      },
      {
        label: 'Analyses Performed',
        value: kpis.total_analyses,
        delta: 'Groq + Pandas runs',
        icon: Cpu,
        color: 'text-plum-500 dark:text-champagne-300 bg-plum-500/15 border-plum-500/30',
      },
      {
        label: 'Visualizations Created',
        value: kpis.visualizations_created,
        delta: 'Interactive Plotly',
        icon: BarChart3,
        color: 'text-champagne-600 dark:text-champagne-400 bg-champagne-400/15 border-champagne-400/30',
      },
      {
        label: 'Reports Generated',
        value: kpis.reports_generated,
        delta: 'Executive briefs',
        icon: FileText,
        color: 'text-status-success bg-status-success/15 border-status-success/30',
      },
    ];
  }, [overview]);

  const trendData = useMemo(() => {
    const trend = overview?.activity_trend;
    if (!trend) return [];
    return [
      {
        x: trend.labels,
        y: trend.rag_queries,
        type: 'scatter',
        mode: 'lines+markers',
        name: 'Hybrid RAG Queries',
        line: { color: '#D6AE72', width: 3, shape: 'spline' },
        fill: 'tozeroy',
        fillcolor: 'rgba(214, 174, 114, 0.14)',
      },
      {
        x: trend.labels,
        y: trend.sql_agent_runs,
        type: 'scatter',
        mode: 'lines+markers',
        name: 'SQL / Pandas Runs',
        line: { color: '#704477', width: 3, shape: 'spline' },
      },
      {
        x: trend.labels,
        y: trend.ml_predictions,
        type: 'bar',
        name: 'ML Predictions',
        marker: { color: 'rgba(57, 124, 96, 0.65)' },
      },
    ];
  }, [overview]);

  const mixData = useMemo(() => {
    const mix = overview?.retrieval_mix || [];
    return [
      {
        labels: mix.map((m) => m.channel),
        values: mix.map((m) => m.share),
        type: 'pie',
        hole: 0.6,
        marker: {
          colors: ['#704477', '#D6AE72', '#397C60'],
        },
        textinfo: 'percent',
        hoverinfo: 'label+percent',
      },
    ];
  }, [overview]);

  const firstName = user?.full_name?.split(' ')[0] || 'Analyst';

  return (
    <DashboardLayout
      title="Analytics Command Center"
      subtitle="Monitor datasets, Hybrid RAG pipelines, and recent workspace intelligence"
    >
      <div className="space-y-7">
        {/* Welcome Banner + AI Analyst Access */}
        <section className="relative overflow-hidden rounded-3xl border border-champagne-400/25 bg-plum-900 p-6 sm:p-8 text-ivory-100 shadow-card-dark">
          <div className="relative z-10 flex flex-col lg:flex-row lg:items-center justify-between gap-6">
            <div className="space-y-2.5 max-w-2xl">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-champagne-400/15 border border-champagne-400/35 px-3 py-1 text-xs font-semibold text-champagne-300">
                <Sparkles className="h-3.5 w-3.5 text-champagne-400" />
                Workspace Active
              </span>
              <h2 className="font-display text-2xl sm:text-3xl font-extrabold tracking-tight text-ivory-100">
                Welcome back, {firstName}.
              </h2>
              <p className="text-sm text-ivory-200/80 leading-relaxed">
                Your Hybrid RAG knowledge graph and structured data sandbox are synchronized. Launch an
                agentic investigation, inspect recent datasets, or create a new analytics project.
              </p>
            </div>

            {/* Direct AI Analyst Access */}
            <div className="shrink-0 rounded-2xl border border-ivory-100/15 bg-plum-850 p-4 sm:p-5 flex flex-col sm:flex-row items-start sm:items-center gap-4">
              <div className="h-12 w-12 rounded-2xl bg-plum-500 border border-champagne-400/40 flex items-center justify-center shrink-0">
                <Bot className="h-6 w-6 text-champagne-300" />
              </div>
              <div className="space-y-1">
                <p className="text-sm font-bold text-ivory-100">AI Data Analyst</p>
                <p className="text-xs text-ink-400">Groq LPU • Pandas • ChromaDB</p>
              </div>
              <button
                type="button"
                onClick={() => navigate('/analyst')}
                className="brand-gradient-btn inline-flex items-center gap-1.5 rounded-xl px-4 py-2.5 text-xs font-semibold shrink-0"
              >
                Launch Analyst
                <ArrowUpRight className="h-4 w-4 text-champagne-300" />
              </button>
            </div>
          </div>
        </section>

        {error && (
          <div className="rounded-xl border border-status-error/30 bg-status-error/10 px-4 py-3 text-sm text-status-error dark:text-status-error">
            {error}
          </div>
        )}

        {/* Quick Action Buttons */}
        <section className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => setModalType('workspace')}
            className="inline-flex items-center gap-2 rounded-xl border border-plum-500/35 bg-plum-500/10 px-4 py-2.5 text-xs font-semibold text-plum-900 dark:text-champagne-300 hover:bg-plum-500/20 transition-colors"
          >
            <Plus className="h-4 w-4 text-plum-500 dark:text-champagne-400" />
            New Project
          </button>
          <button
            type="button"
            onClick={() => navigate('/datasets')}
            className="inline-flex items-center gap-2 rounded-xl border border-champagne-400/40 bg-champagne-400/15 px-4 py-2.5 text-xs font-semibold text-ink-900 dark:text-champagne-200 hover:bg-champagne-400/25 transition-colors"
          >
            <UploadCloud className="h-4 w-4 text-champagne-600 dark:text-champagne-400" />
            Upload Dataset
          </button>
          <button
            type="button"
            onClick={() => navigate('/documents')}
            className="inline-flex items-center gap-2 rounded-xl border border-ink-900/15 dark:border-ivory-100/15 bg-ivory-50 dark:bg-plum-850 px-4 py-2.5 text-xs font-semibold text-ink-900 dark:text-ivory-100 hover:border-champagne-400 transition-colors"
          >
            <Layers className="h-4 w-4 text-plum-500 dark:text-champagne-400" />
            Document Intelligence
          </button>
          <button
            type="button"
            onClick={() => navigate('/visualizations')}
            className="inline-flex items-center gap-2 rounded-xl border border-ink-900/15 dark:border-ivory-100/15 bg-ivory-50 dark:bg-plum-850 px-4 py-2.5 text-xs font-semibold text-ink-900 dark:text-ivory-100 hover:border-champagne-400 transition-colors"
          >
            <BarChart3 className="h-4 w-4 text-champagne-500 dark:text-champagne-400" />
            Create Visualization
          </button>
        </section>

        {/* KPI Grid */}
        <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
          {kpiCards.map((card) => {
            const Icon = card.icon;
            return (
              <div key={card.label} className="glass-card p-6 hover:-translate-y-0.5 hover:border-plum-500/40">
                <div className="flex items-start justify-between">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                      {card.label}
                    </p>
                    <p className="mt-2 font-display text-3xl font-extrabold text-slate-900 dark:text-white">
                      {loading ? '—' : card.value}
                    </p>
                  </div>
                  <div className={`h-11 w-11 rounded-2xl border flex items-center justify-center ${card.color}`}>
                    <Icon className="h-5 w-5" />
                  </div>
                </div>
                <p className="mt-3 text-xs font-medium text-slate-500 dark:text-slate-400">{card.delta}</p>
              </div>
            );
          })}
        </section>

        {/* Interactive Charts Row */}
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-8 glass-card p-6">
            <div className="flex items-center justify-between mb-3">
              <div>
                <h3 className="font-display text-base font-bold text-slate-900 dark:text-white">
                  Agentic Execution & Hybrid RAG Telemetry
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  7-day breakdown across SQL/Pandas agents, vector retrieval, and ML runs
                </p>
              </div>
            </div>
            <PlotlyChart data={trendData} className="w-full h-72" />
          </div>

          <div className="lg:col-span-4 glass-card p-6 flex flex-col">
            <div className="mb-2">
              <h3 className="font-display text-base font-bold text-slate-900 dark:text-white">
                Hybrid RAG Retrieval Mix
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Evidence contribution across retrieval channels
              </p>
            </div>
            <div className="flex-1 flex items-center justify-center">
              <PlotlyChart
                data={mixData}
                layout={{ margin: { t: 10, r: 10, b: 40, l: 10 }, showlegend: true }}
                className="w-full h-64"
              />
            </div>
          </div>
        </section>

        {/* Recent Projects, Recent Datasets & Recent Activity */}
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Recent Projects */}
          <div className="lg:col-span-4 glass-card p-6 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <FolderKanban className="h-4 w-4 text-plum-500" />
                <h3 className="font-display text-base font-bold text-slate-900 dark:text-white">
                  Recent Projects
                </h3>
              </div>
              <button
                type="button"
                onClick={() => navigate('/workspaces')}
                className="text-xs font-semibold text-plum-500 dark:text-champagne-400 hover:underline"
              >
                View all
              </button>
            </div>

            <div className="space-y-3">
              {(overview?.recent_projects || []).map((proj) => (
                <div
                  key={proj.id}
                  onClick={() => navigate(`/projects/${proj.id}`)}
                  className="cursor-pointer rounded-xl border border-slate-200/80 dark:border-white/10 bg-slate-50/80 dark:bg-plum-900/60 p-3.5 hover:border-plum-500/40 transition-colors"
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-sm font-semibold text-slate-900 dark:text-white leading-snug">
                      {proj.name}
                    </p>
                    <span className="shrink-0 rounded-full bg-plum-500/15 px-2 py-0.5 text-[10px] font-semibold text-plum-500 dark:text-champagne-300">
                      {proj.category}
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-500 dark:text-slate-400 line-clamp-2">
                    {proj.description}
                  </p>
                </div>
              ))}
            </div>
          </div>

          {/* Recent Datasets */}
          <div className="lg:col-span-4 glass-card p-6 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Database className="h-4 w-4 text-champagne-500" />
                <h3 className="font-display text-base font-bold text-slate-900 dark:text-white">
                  Recent Datasets
                </h3>
              </div>
              <button
                type="button"
                onClick={() => navigate('/datasets')}
                className="text-xs font-semibold text-plum-500 dark:text-champagne-400 hover:underline"
              >
                View all
              </button>
            </div>

            <div className="space-y-3">
              {(overview?.recent_datasets || []).map((ds) => (
                <div
                  key={ds.id}
                  onClick={() => navigate(`/datasets/${ds.id}`)}
                  className="cursor-pointer rounded-xl border border-slate-200/80 dark:border-white/10 bg-slate-50/80 dark:bg-plum-900/60 p-3.5 flex items-center justify-between gap-3 hover:border-champagne-400/40 transition-colors"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-slate-900 dark:text-white">
                      {ds.name}
                    </p>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {ds.row_count.toLocaleString()} rows • {ds.column_count} cols • {ds.size_label}
                    </p>
                  </div>
                  <span className="shrink-0 rounded-lg bg-champagne-400/15 px-2 py-1 text-[11px] font-bold text-champagne-600 dark:text-champagne-300">
                    {ds.file_type}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Recent Activity */}
          <div className="lg:col-span-4 glass-card p-6 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Activity className="h-4 w-4 text-status-success" />
                <h3 className="font-display text-base font-bold text-slate-900 dark:text-white">
                  Recent Activity
                </h3>
              </div>
              <button
                type="button"
                onClick={() => navigate('/history')}
                className="text-xs font-semibold text-plum-500 dark:text-champagne-400 hover:underline"
              >
                Full log
              </button>
            </div>

            <div className="space-y-3">
              {(overview?.recent_activity || []).map((item) => (
                <div
                  key={item.id}
                  className="flex items-start gap-3 rounded-xl border border-slate-200/70 dark:border-white/5 bg-slate-50/60 dark:bg-plum-900/45 p-3"
                >
                  <span className="mt-1.5 h-2 w-2 rounded-full bg-plum-500 shrink-0" />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <p className="truncate text-xs font-semibold text-slate-900 dark:text-white">
                        {item.action}
                      </p>
                      <span className="shrink-0 text-[10px] text-slate-400">
                        {formatRelativeTime(item.created_at)}
                      </span>
                    </div>
                    {item.detail && (
                      <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400 truncate">
                        {item.detail}
                      </p>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>
      </div>

      {/* Quick Action Modal */}
      {modalType === 'workspace' && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-plum-950/75 backdrop-blur-sm p-4">
          <div className="glass-panel w-full max-w-md p-6 border border-plum-500/30 shadow-2xl">
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-display text-lg font-bold text-ink-900 dark:text-ivory-100">
                Create New Project
              </h3>
              <button
                type="button"
                onClick={() => setModalType(null)}
                className="rounded-lg p-1 text-ink-500 hover:text-ink-900 dark:hover:text-ivory-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleCreateProject} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold mb-1">Project Name</label>
                <input
                  type="text"
                  required
                  value={projectForm.name}
                  onChange={(e) => setProjectForm((p) => ({ ...p, name: e.target.value }))}
                  placeholder="e.g., Marketing Attribution Q1"
                  className="iflow-input"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Category</label>
                <select
                  value={projectForm.category}
                  onChange={(e) => setProjectForm((p) => ({ ...p, category: e.target.value }))}
                  className="iflow-input"
                >
                  <option value="Hybrid RAG">Hybrid RAG</option>
                  <option value="ML Prediction">ML Prediction</option>
                  <option value="Document Intelligence">Document Intelligence</option>
                  <option value="Visual Analytics">Visual Analytics</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Description</label>
                <textarea
                  rows={3}
                  value={projectForm.description}
                  onChange={(e) => setProjectForm((p) => ({ ...p, description: e.target.value }))}
                  placeholder="Scope of datasets and analytical goals..."
                  className="iflow-input"
                />
              </div>
              <button
                type="submit"
                disabled={saving}
                className="brand-gradient-btn w-full rounded-xl py-2.5 text-sm font-semibold"
              >
                {saving ? 'Creating...' : 'Create Project'}
              </button>
            </form>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}
