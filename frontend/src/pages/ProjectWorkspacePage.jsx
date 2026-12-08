import { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Activity,
  ArrowLeft,
  BarChart3,
  Bot,
  Calendar,
  Cpu,
  Database,
  Download,
  FileText,
  Layers,
  MessageSquare,
  Sparkles,
  UploadCloud,
} from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { PlotlyChart } from '../components/common/PlotlyChart';
import { useProject } from '../context/ProjectContext';
import { workspaceService } from '../services/workspaceService';
import { analystService } from '../services/analystService';
import { extractErrorMessage } from '../services/api';

const TABS = [
  { id: 'datasets', label: 'Datasets', icon: Database },
  { id: 'conversations', label: 'AI Conversations', icon: MessageSquare },
  { id: 'documents', label: 'Knowledge Base (RAG)', icon: Sparkles },
  { id: 'visualizations', label: 'Visualizations', icon: BarChart3 },
  { id: 'predictions', label: 'ML Predictions', icon: Cpu },
  { id: 'reports', label: 'Reports', icon: FileText },
];

export function ProjectWorkspacePage() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const { selectProject, refreshAll } = useProject();

  const [detail, setDetail] = useState(null);
  const [activeTab, setActiveTab] = useState('datasets');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [generatingReport, setGeneratingReport] = useState(false);

  const loadDetail = useCallback(async () => {
    setLoading(true);
    try {
      const data = await workspaceService.getProjectDetail(Number(projectId));
      setDetail(data);
      selectProject(Number(projectId));
      setError('');
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to load project workspace.'));
    } finally {
      setLoading(false);
    }
  }, [projectId, selectProject]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const handleCompileReport = async () => {
    if (!detail) return;
    setGeneratingReport(true);
    try {
      await analystService.generateReport({
        project_id: detail.project.id,
        format: 'Markdown',
      });
      await loadDetail();
      await refreshAll();
      setActiveTab('reports');
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setGeneratingReport(false);
    }
  };

  const proj = detail?.project;

  return (
    <DashboardLayout
      title={proj ? proj.name : 'Project Workspace'}
      subtitle={proj ? `${proj.workspace_name || 'Workspace'} • ${proj.category}` : 'Loading isolated project hub'}
    >
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={() => navigate('/workspaces')}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-200 dark:border-white/10 px-3.5 py-2 text-xs font-semibold hover:border-plum-500/40"
          >
            <ArrowLeft className="h-4 w-4" />
            All Workspaces & Projects
          </button>

          {proj && (
            <div className="flex flex-wrap items-center gap-2.5">
              <button
                type="button"
                onClick={() => navigate(`/datasets?projectId=${proj.id}`)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-champagne-400/30 bg-champagne-400/10 px-3.5 py-2 text-xs font-semibold text-champagne-600 dark:text-champagne-300"
              >
                <UploadCloud className="h-4 w-4" />
                Upload Dataset
              </button>
              <button
                type="button"
                onClick={() => navigate(`/analyst?projectId=${proj.id}`)}
                className="brand-gradient-btn inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold"
              >
                <Bot className="h-4 w-4" />
                Open AI Analyst
              </button>
            </div>
          )}
        </div>

        {error && (
          <div className="rounded-xl border border-status-error/30 bg-status-error/10 px-4 py-3 text-sm text-status-error">
            {error}
          </div>
        )}

        {loading ? (
          <div className="glass-card p-12 text-center text-sm text-slate-500">Loading project workspace...</div>
        ) : (
          proj && (
            <>
              {/* Project Summary Banner */}
              <section className="glass-card p-6 space-y-4">
                <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="inline-flex items-center gap-1 rounded-full bg-plum-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-plum-500 dark:text-champagne-300">
                        <Layers className="h-3 w-3" />
                        {proj.workspace_name || 'Workspace'}
                      </span>
                      <span className="rounded-full bg-champagne-400/15 px-2.5 py-0.5 text-[11px] font-semibold text-champagne-600 dark:text-champagne-300">
                        {proj.category}
                      </span>
                      <span className="inline-flex items-center gap-1 text-[11px] text-slate-400">
                        <Calendar className="h-3 w-3" />
                        Created {new Date(proj.created_at).toLocaleDateString()}
                      </span>
                    </div>
                    <h2 className="font-display text-2xl font-bold text-slate-900 dark:text-white">{proj.name}</h2>
                    <p className="text-sm text-slate-600 dark:text-slate-300 max-w-3xl">
                      {proj.description || 'Isolated analytical project workspace.'}
                    </p>
                  </div>

                  <div className="grid grid-cols-3 sm:grid-cols-6 gap-3 shrink-0">
                    {[
                      { label: 'Datasets', count: detail.datasets.length },
                      { label: 'Chats', count: detail.conversations.length },
                      { label: 'Docs', count: detail.documents.length },
                      { label: 'Charts', count: detail.visualizations.length },
                      { label: 'ML Runs', count: detail.predictions.length },
                      { label: 'Reports', count: detail.reports.length },
                    ].map((stat) => (
                      <div
                        key={stat.label}
                        className="rounded-xl border border-slate-200/80 dark:border-white/10 bg-slate-50/70 dark:bg-plum-900/60 px-3 py-2 text-center"
                      >
                        <p className="font-display text-lg font-bold text-slate-900 dark:text-white">{stat.count}</p>
                        <p className="text-[10px] text-slate-500 uppercase tracking-wider">{stat.label}</p>
                      </div>
                    ))}
                  </div>
                </div>
              </section>

              {/* Tab Navigation */}
              <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-white/10 pb-3">
                {TABS.map((tab) => {
                  const Icon = tab.icon;
                  const isActive = activeTab === tab.id;
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => setActiveTab(tab.id)}
                      className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold transition-all ${
                        isActive
                          ? 'brand-gradient-btn'
                          : 'border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-900 text-slate-600 dark:text-slate-300 hover:border-plum-500/40'
                      }`}
                    >
                      <Icon className="h-3.5 w-3.5" />
                      {tab.label}
                    </button>
                  );
                })}
              </div>

              {/* Tab Content */}
              {activeTab === 'datasets' && (
                <div className="glass-card p-6 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="font-display text-base font-bold">Project Datasets</h3>
                    <button
                      type="button"
                      onClick={() => navigate(`/datasets?projectId=${proj.id}`)}
                      className="text-xs font-semibold text-plum-500 dark:text-champagne-400 hover:underline"
                    >
                      Manage & Upload Datasets →
                    </button>
                  </div>
                  {detail.datasets.length === 0 ? (
                    <p className="text-sm text-slate-500">No datasets in this project yet. Upload CSV or Excel files to begin.</p>
                  ) : (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      {detail.datasets.map((ds) => (
                        <div
                          key={ds.id}
                          className="rounded-xl border border-slate-200/80 dark:border-white/10 p-4 flex items-center justify-between gap-3"
                        >
                          <div className="min-w-0">
                            <div className="flex items-center gap-2">
                              <p className="truncate text-sm font-bold">{ds.name}</p>
                              {ds.is_cleaned && (
                                <span className="rounded-full bg-status-success/15 px-2 py-0.5 text-[10px] font-semibold text-status-success">
                                  Cleaned
                                </span>
                              )}
                            </div>
                            <p className="text-xs text-slate-500 mt-0.5">
                              {ds.row_count.toLocaleString()} rows × {ds.column_count} cols • {ds.file_type} • {ds.size_label}
                            </p>
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            <button
                              type="button"
                              onClick={() => navigate(`/datasets/${ds.id}`)}
                              className="rounded-lg border border-slate-200 dark:border-white/10 px-3 py-1.5 text-xs font-semibold hover:border-plum-500/40"
                            >
                              Open
                            </button>
                            <button
                              type="button"
                              onClick={() => navigate(`/analyst?projectId=${proj.id}&datasetId=${ds.id}`)}
                              className="rounded-lg bg-plum-500/15 px-3 py-1.5 text-xs font-semibold text-plum-500 dark:text-champagne-300"
                            >
                              Analyze
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {activeTab === 'conversations' && (
                <div className="glass-card p-6 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="font-display text-base font-bold">AI Analysis Conversations</h3>
                    <button
                      type="button"
                      onClick={() => navigate(`/analyst?projectId=${proj.id}`)}
                      className="brand-gradient-btn rounded-xl px-3.5 py-2 text-xs font-semibold"
                    >
                      New AI Conversation
                    </button>
                  </div>
                  {detail.conversations.length === 0 ? (
                    <p className="text-sm text-slate-500">No AI conversations in this project yet.</p>
                  ) : (
                    <div className="space-y-2.5">
                      {detail.conversations.map((conv) => (
                        <div
                          key={conv.id}
                          onClick={() => navigate(`/analyst?projectId=${proj.id}&sessionId=${conv.id}`)}
                          className="cursor-pointer rounded-xl border border-slate-200/80 dark:border-white/10 p-4 flex items-center justify-between hover:border-plum-500/40"
                        >
                          <div>
                            <p className="text-sm font-semibold">{conv.title}</p>
                            <p className="text-xs text-slate-500">
                              Updated {new Date(conv.updated_at).toLocaleString()}
                            </p>
                          </div>
                          <span className="text-xs font-semibold text-plum-500">Resume →</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {activeTab === 'documents' && (
                <div className="glass-card p-6 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="font-display text-base font-bold">Document Knowledge Base</h3>
                    <button
                      type="button"
                      onClick={() => navigate(`/documents?projectId=${proj.id}`)}
                      className="text-xs font-semibold text-plum-500 dark:text-champagne-400 hover:underline"
                    >
                      Upload & Search Documents →
                    </button>
                  </div>
                  {detail.documents.length === 0 ? (
                    <p className="text-sm text-slate-500">No RAG documents indexed in this project yet.</p>
                  ) : (
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      {detail.documents.map((doc) => (
                        <div key={doc.id} className="rounded-xl border border-slate-200/80 dark:border-white/10 p-4">
                          <p className="text-sm font-semibold">{doc.name}</p>
                          <p className="text-xs text-slate-500 mt-1">
                            {doc.file_type} • {doc.size_label} • {doc.chunk_count} indexed chunks
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {activeTab === 'visualizations' && (
                <div className="space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="font-display text-base font-bold">Project Visualizations</h3>
                    <button
                      type="button"
                      onClick={() => navigate(`/visualizations?projectId=${proj.id}`)}
                      className="text-xs font-semibold text-plum-500 dark:text-champagne-400 hover:underline"
                    >
                      Open Visualization Studio →
                    </button>
                  </div>
                  {detail.visualizations.length === 0 ? (
                    <div className="glass-card p-6 text-sm text-slate-500">No charts saved in this project yet.</div>
                  ) : (
                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                      {detail.visualizations.map((viz) => (
                        <div key={viz.id} className="glass-card p-5 space-y-2">
                          <div className="flex items-center justify-between">
                            <p className="text-sm font-bold">{viz.title}</p>
                            <span className="rounded-full bg-champagne-400/15 px-2.5 py-0.5 text-[10px] font-semibold text-champagne-500">
                              {viz.chart_type}
                            </span>
                          </div>
                          {viz.insight && <p className="text-xs text-slate-500">{viz.insight}</p>}
                          {viz.figure?.data && (
                            <PlotlyChart data={viz.figure.data} layout={viz.figure.layout || {}} className="w-full h-64" />
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {activeTab === 'predictions' && (
                <div className="glass-card p-6 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="font-display text-base font-bold">ML Predictions</h3>
                    <button
                      type="button"
                      onClick={() => navigate(`/predictions?projectId=${proj.id}`)}
                      className="text-xs font-semibold text-plum-500 dark:text-champagne-400 hover:underline"
                    >
                      Train New ML Model →
                    </button>
                  </div>
                  {detail.predictions.length === 0 ? (
                    <p className="text-sm text-slate-500">No Scikit-learn prediction runs recorded in this project yet.</p>
                  ) : (
                    <div className="space-y-3">
                      {detail.predictions.map((m) => (
                        <div key={m.id} className="rounded-xl border border-slate-200/80 dark:border-white/10 p-4">
                          <div className="flex items-center justify-between">
                            <p className="text-sm font-bold">{m.title}</p>
                            <span className="text-xs font-semibold text-plum-500">{m.algorithm}</span>
                          </div>
                          <p className="text-xs text-slate-500 mt-1">
                            Metrics: {Object.entries(m.metrics || {}).map(([k, v]) => `${k}: ${v}`).join(' • ')}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {activeTab === 'reports' && (
                <div className="glass-card p-6 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="font-display text-base font-bold">Generated Reports</h3>
                    <button
                      type="button"
                      disabled={generatingReport}
                      onClick={handleCompileReport}
                      className="brand-gradient-btn rounded-xl px-4 py-2 text-xs font-semibold"
                    >
                      {generatingReport ? 'Compiling...' : 'Compile Project Report'}
                    </button>
                  </div>
                  {detail.reports.length === 0 ? (
                    <p className="text-sm text-slate-500">No reports generated yet. Click "Compile Project Report" to create one.</p>
                  ) : (
                    <div className="space-y-3">
                      {detail.reports.map((rep) => (
                        <div
                          key={rep.id}
                          className="rounded-xl border border-slate-200/80 dark:border-white/10 p-4 flex items-center justify-between gap-4"
                        >
                          <div>
                            <p className="text-sm font-bold">{rep.title}</p>
                            <p className="text-xs text-slate-500">
                              {rep.format} • {new Date(rep.created_at).toLocaleString()}
                            </p>
                          </div>
                          <button
                            type="button"
                            onClick={() => analystService.downloadReport(rep.id, rep.title, rep.format)}
                            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 dark:border-white/10 px-3 py-1.5 text-xs font-semibold hover:border-plum-500/40"
                          >
                            <Download className="h-3.5 w-3.5" />
                            Download
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* Project Activity History */}
              <section className="glass-card p-6 space-y-3">
                <div className="flex items-center gap-2">
                  <Activity className="h-4 w-4 text-status-success" />
                  <h3 className="font-display text-sm font-bold uppercase tracking-wider">Project History</h3>
                </div>
                {detail.recent_activity.length === 0 ? (
                  <p className="text-xs text-slate-500">No activity logged for this project yet.</p>
                ) : (
                  <div className="space-y-2">
                    {detail.recent_activity.map((act) => (
                      <div key={act.id} className="flex items-center justify-between text-xs py-1.5 border-b border-slate-200/50 dark:border-white/5 last:border-0">
                        <div>
                          <span className="font-semibold text-slate-900 dark:text-white">{act.action}</span>
                          {act.detail && <span className="text-slate-500 ml-2">— {act.detail}</span>}
                        </div>
                        <span className="text-slate-400 shrink-0">{new Date(act.created_at).toLocaleString()}</span>
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </>
          )
        )}
      </div>
    </DashboardLayout>
  );
}
