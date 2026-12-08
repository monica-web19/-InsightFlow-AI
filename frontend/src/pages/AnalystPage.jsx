import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import Plotly from 'plotly.js-dist-min';
import {
  AlertCircle,
  BarChart3,
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Cpu,
  Database,
  Download,
  Edit3,
  FileDown,
  FileText,
  Lightbulb,
  Loader2,
  MessageSquarePlus,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  Terminal,
  Trash2,
  User,
} from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { PlotlyChart } from '../components/common/PlotlyChart';
import { useProject } from '../context/ProjectContext';
import { datasetService } from '../services/datasetService';
import { analystService } from '../services/analystService';
import { extractErrorMessage } from '../services/api';

const EXAMPLE_QUESTIONS = [
  'What are the important insights in this dataset?',
  'Create a bar chart showing totals by category or product.',
  'Show monthly trends using a line chart.',
  'Generate a correlation heatmap across numeric columns.',
  'Find unusual patterns and anomalies.',
  'Generate a downloadable PDF report of the findings.',
];

const AGENTIC_STAGES = [
  'Understand Request',
  'Plan Tasks & Select Agents',
  'Execute Pandas / RAG / Visualization Tools',
  'Validation Layer Audit',
  'Synthesize Grounded Response',
];

function CalculatedResultTable({ result }) {
  const rows = result?.table;
  if (!rows || rows.length === 0) {
    if (result?.summary) {
      return (
        <div className="rounded-xl border border-slate-200 dark:border-white/10 p-3 text-xs space-y-1">
          <p className="font-semibold text-plum-500">Filter: {result.filter}</p>
          <div className="flex flex-wrap gap-3">
            {Object.entries(result.summary).map(([k, v]) => (
              <span key={k} className="rounded-lg bg-slate-100 dark:bg-plum-900 px-2.5 py-1">
                <span className="text-slate-500">{k}:</span> <span className="font-bold">{String(v)}</span>
              </span>
            ))}
          </div>
        </div>
      );
    }
    return null;
  }

  const cols = Object.keys(rows[0]);
  return (
    <div className="rounded-xl border border-slate-200/80 dark:border-white/10 overflow-hidden">
      <div className="px-3 py-1.5 bg-slate-100/80 dark:bg-plum-900/90 border-b border-slate-200 dark:border-white/10 flex items-center justify-between text-[11px]">
        <span className="font-semibold text-champagne-600 dark:text-champagne-400">
          Verified Tool: {result.tool}
        </span>
        <span className="text-slate-400">{rows.length} row(s)</span>
      </div>
      <div className="overflow-x-auto max-h-60">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 dark:bg-plum-950/60 border-b border-slate-200/70 dark:border-white/10">
            <tr>
              {cols.map((c) => (
                <th key={c} className="px-3 py-2 font-semibold whitespace-nowrap">
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200/50 dark:divide-white/5">
            {rows.slice(0, 15).map((r, i) => (
              <tr key={i}>
                {cols.map((c) => (
                  <td key={c} className="px-3 py-1.5 whitespace-nowrap">
                    {r[c] === null || r[c] === undefined ? '—' : String(r[c])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AnalystPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { projects, activeProjectId, selectProject } = useProject();

  const urlProjectId = searchParams.get('projectId');
  const urlDatasetId = searchParams.get('datasetId');
  const urlSessionId = searchParams.get('sessionId');
  const effectiveProjectId = urlProjectId ? Number(urlProjectId) : activeProjectId;

  const [statusInfo, setStatusInfo] = useState(null);
  const [datasets, setDatasets] = useState([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState(urlDatasetId ? Number(urlDatasetId) : '');
  const [sessions, setSessions] = useState([]);
  const chartRefs = useRef({});

  const handleDownloadChartPng = async (key, chartTitle) => {
    const el = chartRefs.current[key];
    if (!el) return;
    try {
      await Plotly.downloadImage(el, {
        format: 'png',
        width: 1200,
        height: 680,
        scale: 2,
        filename: String(chartTitle || 'analyst_chart').replace(/[^a-z0-9_-]/gi, '_'),
      });
    } catch {
      // ignore unsupported browser download errors
    }
  };

  const handleDownloadChartCsv = (rows, chartTitle) => {
    if (!Array.isArray(rows) || rows.length === 0) return;
    const cols = Object.keys(rows[0]);
    const esc = (v) => {
      const s = v === null || v === undefined ? '' : String(v);
      return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
    };
    const csv = `${cols.map(esc).join(',')}\n${rows.map((r) => cols.map((c) => esc(r[c])).join(',')).join('\n')}`;
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${String(chartTitle || 'chart_data').replace(/[^a-z0-9_-]/gi, '_')}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  };
  const [sessionSearch, setSessionSearch] = useState('');
  const [renamingSessionId, setRenamingSessionId] = useState(null);
  const [renameTitle, setRenameTitle] = useState('');
  const [activeSessionId, setActiveSessionId] = useState(urlSessionId ? Number(urlSessionId) : null);
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState('');
  const [sending, setSending] = useState(false);
  const [stageIdx, setStageIdx] = useState(0);
  const [error, setError] = useState('');
  const [expandedLogs, setExpandedLogs] = useState({});

  const messagesEndRef = useRef(null);

  useEffect(() => {
    if (urlProjectId && Number(urlProjectId) !== activeProjectId) {
      selectProject(Number(urlProjectId));
    }
  }, [urlProjectId, activeProjectId, selectProject]);

  useEffect(() => {
    analystService.getStatus().then(setStatusInfo).catch(() => {});
  }, []);

  const loadProjectContext = useCallback(async () => {
    if (!effectiveProjectId) {
      setDatasets([]);
      setSessions([]);
      return;
    }
    try {
      const [dsList, sessList] = await Promise.all([
        datasetService.listDatasets({ projectId: effectiveProjectId }),
        analystService.listSessions(effectiveProjectId, sessionSearch),
      ]);
      setDatasets(dsList || []);
      setSessions(sessList || []);

      if (urlDatasetId && dsList.some((d) => d.id === Number(urlDatasetId))) {
        setSelectedDatasetId(Number(urlDatasetId));
      } else if (dsList.length > 0 && !dsList.some((d) => d.id === Number(selectedDatasetId))) {
        setSelectedDatasetId(dsList[0].id);
      } else if (dsList.length === 0) {
        setSelectedDatasetId('');
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, [effectiveProjectId, urlDatasetId, selectedDatasetId, sessionSearch]);

  useEffect(() => {
    loadProjectContext();
  }, [loadProjectContext]);

  const loadSessionMessages = useCallback(async (sessionId) => {
    if (!sessionId) {
      setMessages([]);
      return;
    }
    try {
      const detail = await analystService.getSessionDetail(sessionId);
      setMessages(detail.messages || []);
      if (detail.dataset_id) {
        setSelectedDatasetId(detail.dataset_id);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  }, []);

  useEffect(() => {
    if (activeSessionId) {
      loadSessionMessages(activeSessionId);
    } else {
      setMessages([]);
    }
  }, [activeSessionId, loadSessionMessages]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  useEffect(() => {
    if (!sending) {
      setStageIdx(0);
      return;
    }
    const timer = setInterval(() => {
      setStageIdx((prev) => (prev < AGENTIC_STAGES.length - 1 ? prev + 1 : prev));
    }, 1100);
    return () => clearInterval(timer);
  }, [sending]);

  const handleNewConversation = () => {
    setActiveSessionId(null);
    setMessages([]);
    setError('');
  };

  const handleDeleteSession = async (e, sid) => {
    e.stopPropagation();
    try {
      await analystService.deleteSession(sid);
      if (activeSessionId === sid) {
        setActiveSessionId(null);
        setMessages([]);
      }
      const sessList = await analystService.listSessions(effectiveProjectId);
      setSessions(sessList || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleRenameSession = async (e, sid) => {
    e.preventDefault();
    if (!renameTitle.trim()) return;
    try {
      await analystService.renameSession(sid, renameTitle.trim());
      setRenamingSessionId(null);
      const sessList = await analystService.listSessions(effectiveProjectId, sessionSearch);
      setSessions(sessList || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const handleSend = async (promptText = null) => {
    const text = (promptText ?? question).trim();
    if (!text || !effectiveProjectId || sending) return;

    setError('');
    setSending(true);
    setQuestion('');

    const optimisticUser = {
      id: `temp-${Date.now()}`,
      role: 'user',
      content: text,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUser]);

    try {
      const res = await analystService.sendMessage({
        project_id: effectiveProjectId,
        session_id: activeSessionId,
        dataset_id: selectedDatasetId ? Number(selectedDatasetId) : null,
        question: text,
      });

      setActiveSessionId(res.session_id);
      setMessages((prev) => [
        ...prev.filter((m) => m.id !== optimisticUser.id),
        res.user_message,
        res.assistant_message,
      ]);
      const sessList = await analystService.listSessions(effectiveProjectId);
      setSessions(sessList || []);
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== optimisticUser.id));
      setError(extractErrorMessage(err, 'Failed to get AI Analyst response.'));
    } finally {
      setSending(false);
    }
  };

  const selectedDataset = datasets.find((d) => d.id === Number(selectedDatasetId));

  return (
    <DashboardLayout
      title="AI Data Analyst (Multi-Agent Groq)"
      subtitle="Orchestrated Data Analysis, Hybrid RAG, Visualization, Report, and Validation agents"
    >
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 min-h-[calc(100vh-11rem)]">
        {/* Left Sidebar: Project, Dataset, Status & Conversation Threads */}
        <aside className="lg:col-span-3 glass-card p-4 flex flex-col gap-4 max-h-[82vh]">
          <div className="space-y-3">
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-1">
                Project
              </label>
              <select
                value={effectiveProjectId || ''}
                onChange={(e) => {
                  selectProject(Number(e.target.value));
                  setActiveSessionId(null);
                  setMessages([]);
                }}
                className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2 text-xs font-medium"
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  Dataset Context
                </label>
                {datasets.length === 0 && (
                  <button
                    type="button"
                    onClick={() => navigate('/datasets')}
                    className="text-[11px] font-semibold text-plum-500 hover:underline"
                  >
                    + Upload
                  </button>
                )}
              </div>
              <select
                value={selectedDatasetId}
                onChange={(e) => setSelectedDatasetId(e.target.value ? Number(e.target.value) : '')}
                className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2 text-xs font-medium"
              >
                <option value="">No dataset (RAG / Docs only)</option>
                {datasets.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name} ({d.row_count.toLocaleString()} rows)
                  </option>
                ))}
              </select>
              {selectedDataset && (
                <p className="mt-1 text-[10px] text-slate-400">
                  {selectedDataset.column_count} cols • {selectedDataset.file_type} •{' '}
                  {selectedDataset.is_cleaned ? 'Cleaned' : 'Original'}
                </p>
              )}
            </div>

            {/* Groq Status Badge */}
            <div
              className={`rounded-xl border px-3 py-2 text-[11px] flex items-center gap-2 ${
                statusInfo?.groq_configured
                  ? 'border-status-success/30 bg-status-success/10 text-status-success dark:text-status-success'
                  : 'border-amber-500/30 bg-amber-500/10 text-amber-600 dark:text-amber-300'
              }`}
            >
              <Cpu className="h-3.5 w-3.5 shrink-0" />
              <div className="min-w-0">
                <p className="font-semibold truncate">
                  {statusInfo?.groq_configured ? 'Groq Engine Ready' : 'GROQ_API_KEY Needed'}
                </p>
                <p className="text-[10px] opacity-80 truncate">{statusInfo?.model || 'openai/gpt-oss-120b'}</p>
              </div>
            </div>
          </div>

          <button
            type="button"
            onClick={handleNewConversation}
            className="brand-gradient-btn w-full rounded-xl py-2.5 px-3 text-xs font-semibold inline-flex items-center justify-center gap-2"
          >
            <MessageSquarePlus className="h-4 w-4" />
            New Conversation
          </button>

          <div className="flex-1 overflow-y-auto space-y-1.5 pr-1">
            <div className="relative mb-2">
              <Search className="h-3 w-3 absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={sessionSearch}
                onChange={(e) => setSessionSearch(e.target.value)}
                placeholder="Search chat history..."
                className="w-full rounded-lg border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 pl-7 pr-2.5 py-1.5 text-[11px]"
              />
            </div>
            <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400 px-1">
              Project Conversations
            </p>
            {sessions.length === 0 ? (
              <p className="text-xs text-slate-400 px-1 py-2">No matching conversations.</p>
            ) : (
              sessions.map((s) => (
                <div
                  key={s.id}
                  onClick={() => setActiveSessionId(s.id)}
                  className={`group cursor-pointer rounded-xl px-3 py-2 text-xs flex items-center justify-between gap-2 transition-colors ${
                    activeSessionId === s.id
                      ? 'bg-plum-500/15 border border-plum-500/30 text-plum-900 dark:text-white font-semibold'
                      : 'hover:bg-slate-100 dark:hover:bg-white/5 text-slate-600 dark:text-slate-300'
                  }`}
                >
                  {renamingSessionId === s.id ? (
                    <form
                      onSubmit={(e) => handleRenameSession(e, s.id)}
                      onClick={(e) => e.stopPropagation()}
                      className="flex-1 flex gap-1"
                    >
                      <input
                        type="text"
                        autoFocus
                        value={renameTitle}
                        onChange={(e) => setRenameTitle(e.target.value)}
                        onBlur={() => setRenamingSessionId(null)}
                        className="w-full rounded px-1.5 py-0.5 text-xs bg-white dark:bg-plum-950 border border-plum-500"
                      />
                    </form>
                  ) : (
                    <>
                      <span className="truncate">{s.title}</span>
                      <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 shrink-0">
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            setRenamingSessionId(s.id);
                            setRenameTitle(s.title);
                          }}
                          title="Rename conversation"
                          className="text-slate-400 hover:text-plum-500 p-0.5"
                        >
                          <Edit3 className="h-3 w-3" />
                        </button>
                        <button
                          type="button"
                          onClick={(e) => handleDeleteSession(e, s.id)}
                          title="Delete conversation"
                          className="text-slate-400 hover:text-status-error p-0.5"
                        >
                          <Trash2 className="h-3 w-3" />
                        </button>
                      </div>
                    </>
                  )}
                </div>
              ))
            )}
          </div>
        </aside>

        {/* Main Chat Interface */}
        <section className="lg:col-span-9 glass-card flex flex-col max-h-[82vh] overflow-hidden">
          {error && (
            <div className="m-4 mb-0 rounded-xl border border-status-error/30 bg-status-error/10 px-4 py-3 text-xs text-status-error dark:text-status-error flex items-start gap-2">
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {/* Chat Message Stream */}
          <div className="flex-1 overflow-y-auto p-5 space-y-5">
            {messages.length === 0 && !sending ? (
              <div className="h-full flex flex-col items-center justify-center text-center max-w-2xl mx-auto py-8 space-y-6">
                <div className="h-14 w-14 rounded-2xl bg-gradient-to-br from-plum-500 to-champagne-400 flex items-center justify-center text-white shadow-elevated">
                  <Bot className="h-7 w-7" />
                </div>
                <div className="space-y-2">
                  <h2 className="font-display text-xl font-bold text-slate-900 dark:text-white">
                    Multi-Agent AI Data Analyst
                  </h2>
                  <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400">
                    Ask natural-language questions about your datasets and project documents. Calculations run on
                    verified Pandas & NumPy tools, audited by the Validation Layer, and visualized with Plotly.
                  </p>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 w-full">
                  {EXAMPLE_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => handleSend(q)}
                      className="text-left rounded-xl border border-slate-200 dark:border-white/10 bg-slate-50/70 dark:bg-plum-900/60 px-3.5 py-2.5 text-xs hover:border-plum-500/50 transition-colors flex items-center gap-2"
                    >
                      <Sparkles className="h-3.5 w-3.5 text-plum-500 shrink-0" />
                      <span>{q}</span>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg) => {
                const isUser = msg.role === 'user';
                const meta = msg.metadata || {};
                const logsOpen = !!expandedLogs[msg.id];

                return (
                  <div key={msg.id} className={`flex gap-3 ${isUser ? 'justify-end' : 'justify-start'}`}>
                    {!isUser && (
                      <div className="h-8 w-8 rounded-xl bg-plum-900 border border-champagne-400/50 flex items-center justify-center text-champagne-400 shrink-0 mt-1">
                        <Bot className="h-4 w-4" />
                      </div>
                    )}

                    <div
                      className={`max-w-[90%] rounded-2xl p-4 space-y-4 ${
                        isUser
                          ? 'bg-plum-500 text-ivory-50 shadow-sm'
                          : 'border border-ink-900/10 dark:border-ivory-100/10 bg-ivory-50 dark:bg-plum-850 text-ink-900 dark:text-ivory-100 w-full shadow-card dark:shadow-card-dark'
                      }`}
                    >
                      {/* Narrative Explanation */}
                      <div className="text-sm whitespace-pre-wrap leading-relaxed">{msg.content}</div>

                      {/* Assistant Rich Agentic Outputs */}
                      {!isUser && (
                        <>
                          {/* Agents & Validation Badges */}
                          {(meta.agents_used?.length > 0 || meta.validation) && (
                            <div className="flex flex-wrap items-center gap-2 pt-1">
                              {(meta.agents_used || []).map((ag) => (
                                <span
                                  key={ag}
                                  className="rounded-full bg-plum-500/15 px-2.5 py-0.5 text-[10px] font-semibold text-plum-500 dark:text-champagne-300"
                                >
                                  {ag}
                                </span>
                              ))}
                              {meta.validation && (
                                <span
                                  className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[10px] font-semibold ${
                                    meta.validation.status === 'passed'
                                      ? 'bg-status-success/15 text-status-success dark:text-status-success'
                                      : 'bg-amber-500/15 text-amber-600 dark:text-amber-300'
                                  }`}
                                >
                                  <ShieldCheck className="h-3 w-3" />
                                  Validated ({meta.validation.verified_facts_count} verified)
                                </span>
                              )}
                              {meta.duration_ms && (
                                <span className="text-[10px] text-slate-400">{meta.duration_ms} ms</span>
                              )}
                            </div>
                          )}

                          {/* Important Observations */}
                          {meta.observations?.length > 0 && (
                            <div className="rounded-xl bg-white/80 dark:bg-plum-950/60 border border-slate-200/70 dark:border-white/10 p-3.5 space-y-1.5">
                              <p className="text-xs font-bold flex items-center gap-1.5 text-champagne-600 dark:text-champagne-400">
                                <Lightbulb className="h-3.5 w-3.5" />
                                Key Observations
                              </p>
                              <ul className="list-disc pl-4 space-y-1 text-xs text-slate-700 dark:text-slate-300">
                                {meta.observations.map((obs, i) => (
                                  <li key={i}>{obs}</li>
                                ))}
                              </ul>
                            </div>
                          )}

                          {/* Calculated Results Tables */}
                          {meta.calculated_results?.length > 0 && (
                            <div className="space-y-2.5">
                              <p className="text-xs font-bold flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
                                <Database className="h-3.5 w-3.5 text-plum-500" />
                                Verified Calculated Results
                              </p>
                              {meta.calculated_results.map((res, i) => (
                                <CalculatedResultTable key={i} result={res} />
                              ))}
                            </div>
                          )}

                          {/* Embedded Plotly Charts */}
                          {meta.charts?.length > 0 && (
                            <div className="grid grid-cols-1 gap-4">
                              {meta.charts.map((ch, i) => (
                                <div
                                  key={i}
                                  className="rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950/70 p-4 space-y-2"
                                >
                                  <div className="flex items-center justify-between gap-2">
                                    <p className="text-xs font-bold flex items-center gap-1.5">
                                      <BarChart3 className="h-3.5 w-3.5 text-champagne-500" />
                                      {ch.title}
                                    </p>
                                    <div className="flex items-center gap-1.5 shrink-0">
                                      <span className="text-[10px] text-slate-400">{ch.chart_type}</span>
                                      <button
                                        type="button"
                                        onClick={() => handleDownloadChartPng(`${msg.id}-${i}`, ch.title)}
                                        title="Download PNG"
                                        className="p-1 rounded text-slate-400 hover:text-champagne-500 hover:bg-champagne-400/10"
                                      >
                                        <Download className="h-3.5 w-3.5" />
                                      </button>
                                      {ch.export_data?.length > 0 && (
                                        <button
                                          type="button"
                                          onClick={() => handleDownloadChartCsv(ch.export_data, ch.title)}
                                          title="Export CSV"
                                          className="p-1 rounded text-slate-400 hover:text-status-success hover:bg-status-success/10"
                                        >
                                          <FileDown className="h-3.5 w-3.5" />
                                        </button>
                                      )}
                                    </div>
                                  </div>
                                  {ch.insight && <p className="text-[11px] text-ink-500 dark:text-ink-400">{ch.insight}</p>}
                                  {ch.error ? (
                                    <p className="text-xs text-status-error">{ch.error}</p>
                                  ) : (
                                    ch.figure?.data && (
                                      <PlotlyChart
                                        chartRef={(el) => {
                                          if (el) chartRefs.current[`${msg.id}-${i}`] = el;
                                        }}
                                        data={ch.figure.data}
                                        layout={ch.figure.layout || {}}
                                        config={
                                          ch.config || {
                                            displayModeBar: true,
                                            displaylogo: false,
                                            responsive: true,
                                          }
                                        }
                                        className="w-full h-72"
                                      />
                                    )
                                  )}
                                </div>
                              ))}
                            </div>
                          )}

                          {/* RAG Source Citations */}
                          {meta.citations?.length > 0 && (
                            <div className="rounded-xl border border-plum-500/25 bg-plum-500/5 p-3.5 space-y-2">
                              <p className="text-xs font-bold text-plum-500 dark:text-champagne-300">
                                Document Knowledge Base Citations (RAG Agent)
                              </p>
                              <div className="space-y-2">
                                {meta.citations.map((cit, i) => (
                                  <div key={i} className="text-xs border-l-2 border-plum-500 pl-2.5">
                                    <p className="font-semibold">
                                      {cit.document_name}{' '}
                                      <span className="text-[10px] text-slate-400">
                                        ({cit.page_number ? `Page ${cit.page_number}` : `Chunk ${cit.chunk_index}`} • Score{' '}
                                        {cit.score})
                                      </span>
                                    </p>
                                    <p className="text-[11px] text-slate-600 dark:text-slate-300 mt-0.5">
                                      {cit.excerpt}
                                    </p>
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}

                          {/* Generated Report Badge */}
                          {meta.generated_report && (
                            <div className="rounded-xl border border-status-success/30 bg-status-success/10 p-3 flex items-center justify-between text-xs">
                              <div className="flex items-center gap-2">
                                <FileText className="h-4 w-4 text-status-success" />
                                <span className="font-semibold">
                                  Report Generated: {meta.generated_report.title}
                                </span>
                              </div>
                              <button
                                type="button"
                                onClick={() =>
                                  analystService.downloadReport(
                                    meta.generated_report.id,
                                    meta.generated_report.title,
                                    meta.generated_report.format
                                  )
                                }
                                className="inline-flex items-center gap-1 font-semibold text-status-success dark:text-status-success hover:underline"
                              >
                                <Download className="h-3.5 w-3.5" />
                                Download
                              </button>
                            </div>
                          )}

                          {/* Visualization Recommendations */}
                          {meta.visualization_recommendations?.length > 0 && (
                            <div className="text-xs space-y-1">
                              <p className="font-semibold text-slate-500">Visualization Recommendations:</p>
                              <div className="flex flex-wrap gap-2">
                                {meta.visualization_recommendations.map((rec, i) => (
                                  <span
                                    key={i}
                                    className="rounded-lg border border-slate-200 dark:border-white/10 px-2.5 py-1 text-[11px]"
                                  >
                                    <span className="font-semibold text-champagne-500">{rec.chart_type}:</span> {rec.title}
                                  </span>
                                ))}
                              </div>
                            </div>
                          )}

                          {/* Suggested Next Questions */}
                          {meta.suggested_questions?.length > 0 && (
                            <div className="flex flex-wrap gap-2 pt-1">
                              {meta.suggested_questions.map((sq, i) => (
                                <button
                                  key={i}
                                  type="button"
                                  onClick={() => handleSend(sq)}
                                  className="rounded-full border border-plum-500/30 bg-plum-500/10 px-3 py-1 text-[11px] font-medium text-plum-900 dark:text-champagne-300 hover:bg-plum-500/20"
                                >
                                  {sq}
                                </button>
                              ))}
                            </div>
                          )}

                          {/* Expandable Execution Trace */}
                          {meta.execution_logs?.length > 0 && (
                            <div className="pt-1 border-t border-slate-200/70 dark:border-white/10">
                              <button
                                type="button"
                                onClick={() =>
                                  setExpandedLogs((prev) => ({ ...prev, [msg.id]: !prev[msg.id] }))
                                }
                                className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-slate-500 hover:text-plum-500"
                              >
                                <Terminal className="h-3 w-3" />
                                Agent Execution Trace ({meta.execution_logs.length} tool calls)
                                {logsOpen ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
                              </button>
                              {logsOpen && (
                                <div className="mt-2 space-y-1.5 text-[11px] font-mono bg-slate-900 text-slate-200 rounded-xl p-3">
                                  {(meta.workflow_steps || []).map((st, idx) => (
                                    <div key={`st-${idx}`} className="flex items-center justify-between text-champagne-300">
                                      <span>
                                        [{st.stage}] {st.detail}
                                      </span>
                                      <span>{st.duration_ms}ms</span>
                                    </div>
                                  ))}
                                  <div className="border-t border-white/10 my-1.5" />
                                  {meta.execution_logs.map((log, idx) => (
                                    <div key={`lg-${idx}`} className="flex items-center justify-between">
                                      <span>
                                        • {log.agent} → {log.tool} ({log.status})
                                      </span>
                                      <span>{log.duration_ms}ms</span>
                                    </div>
                                  ))}
                                </div>
                              )}
                            </div>
                          )}
                        </>
                      )}
                    </div>

                    {isUser && (
                      <div className="h-8 w-8 rounded-xl bg-slate-200 dark:bg-plum-800 flex items-center justify-center shrink-0 mt-1">
                        <User className="h-4 w-4" />
                      </div>
                    )}
                  </div>
                );
              })
            )}

            {/* Live Multi-Agent Progress Indicator */}
            {sending && (
              <div className="flex gap-3 items-start">
                <div className="h-8 w-8 rounded-xl bg-gradient-to-br from-plum-500 to-champagne-400 flex items-center justify-center text-white shrink-0">
                  <Loader2 className="h-4 w-4 animate-spin" />
                </div>
                <div className="rounded-2xl border border-plum-500/30 bg-plum-500/5 p-4 space-y-2 w-full max-w-lg">
                  <p className="text-xs font-bold text-plum-500 dark:text-champagne-300">
                    Multi-Agent Orchestrator Running...
                  </p>
                  <div className="space-y-1.5">
                    {AGENTIC_STAGES.map((label, idx) => (
                      <div key={label} className="flex items-center gap-2 text-xs">
                        {idx < stageIdx ? (
                          <CheckCircle2 className="h-3.5 w-3.5 text-status-success" />
                        ) : idx === stageIdx ? (
                          <Loader2 className="h-3.5 w-3.5 text-plum-500 animate-spin" />
                        ) : (
                          <span className="h-3.5 w-3.5 rounded-full border border-slate-400/50 inline-block" />
                        )}
                        <span className={idx <= stageIdx ? 'font-medium' : 'text-slate-400'}>{label}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Chat Input Footer */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
            className="p-4 border-t border-slate-200 dark:border-white/10 bg-white/60 dark:bg-plum-950/60 flex items-center gap-3"
          >
            <input
              type="text"
              value={question}
              disabled={sending || !effectiveProjectId}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder={
                effectiveProjectId
                  ? 'Ask a question about your dataset, trends, anomalies, or project documents...'
                  : 'Select or create a project first...'
              }
              className="flex-1 rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-900 px-4 py-3 text-sm focus:outline-none focus:border-plum-500"
            />
            <button
              type="submit"
              disabled={sending || !question.trim() || !effectiveProjectId}
              className="brand-gradient-btn rounded-xl px-5 py-3 text-sm font-semibold inline-flex items-center gap-2 disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
              Analyze
            </button>
          </form>
        </section>
      </div>
    </DashboardLayout>
  );
}
