import { useCallback, useEffect, useMemo, useState } from 'react';
import { BookOpen, Bug, CheckCircle2, HelpCircle, MessageSquare, Search, Send } from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { supportService } from '../services/analystService';
import { extractErrorMessage } from '../services/api';

const HELP_GUIDES = [
  {
    id: 'getting-started',
    category: 'Onboarding',
    title: '1. Getting Started',
    summary: 'Set up your first workspace, project, and dataset in under two minutes.',
    steps: [
      'Open "My Workspaces" from the sidebar and create a workspace (or use your default workspace).',
      'Create a project inside the workspace with a descriptive name and analytical category.',
      'Open the project or go to "My Datasets" to upload a CSV, XLSX, or XLS file.',
      'Once uploaded, inspect data quality, run Auto-Clean if needed, or launch the AI Analyst.',
    ],
  },
  {
    id: 'platform-overview',
    category: 'Onboarding',
    title: '2. Platform Overview',
    summary: 'How InsightFlow AI isolates projects and coordinates specialized agents.',
    steps: [
      'Every workspace holds isolated projects. Datasets, documents, AI chats, charts, ML models, and reports never leak across projects or users.',
      'The Main Orchestrator routes your natural-language requests to the Data Analysis Agent, RAG Agent, Visualization Agent, Report Agent, and Validation Layer.',
      'All state is persisted in SQLite and project-scoped filesystem & ChromaDB storage.',
    ],
  },
  {
    id: 'dataset-upload',
    category: 'Data Management',
    title: '3. Dataset Upload Guide',
    summary: 'Supported formats, size limits, schema profiling, and table exploration.',
    steps: [
      'Supported formats: CSV (.csv), Excel (.xlsx and .xls) up to 50 MB.',
      'Drag and drop or browse to upload. Your original file is preserved untouched.',
      'Click "Open" on any dataset to search across rows, sort by any column, paginate, and inspect column-level statistics.',
    ],
  },
  {
    id: 'data-cleaning',
    category: 'Data Management',
    title: '4. Data Cleaning Guide',
    summary: 'Automatic quality inspection and non-destructive preprocessing.',
    steps: [
      'Open any dataset and select the "Auto-Clean & Quality" tab.',
      'Review detected issues: missing values, duplicates, numeric/date type mismatches, invalid tokens, outliers, empty columns, whitespace, and inconsistent categories.',
      'Configure cleaning strategies (e.g., Smart Imputation, IQR Outlier Capping) and click "Apply Cleaning".',
      'A separate cleaned dataset is created while your original file remains intact.',
    ],
  },
  {
    id: 'ai-analyst',
    category: 'AI & Agents',
    title: '5. AI Analyst Guide',
    summary: 'Ask natural-language questions powered by Groq and verified Pandas/NumPy tools.',
    steps: [
      'Select your active Project and Dataset in the AI Analyst sidebar.',
      'Ask questions such as "What are the important insights?" or "Compare sales by region".',
      'Calculations are executed on verified backend Pandas/NumPy tools—never invented by the LLM.',
      'Expand "Agent Execution Trace" on any response to inspect agents, tools, validation checks, and timings.',
    ],
  },
  {
    id: 'hybrid-rag',
    category: 'AI & Agents',
    title: '6. Hybrid RAG Guide',
    summary: 'Upload PDFs and search with ChromaDB semantic vectors + BM25 keyword fusion.',
    steps: [
      'Go to "Document Intelligence" and upload PDF (or DOCX/TXT/MD) files into your project.',
      'Pages are extracted, chunked, embedded into ChromaDB, and indexed for BM25 keyword search.',
      'Ask questions in AI Document Q&A to receive grounded answers with document names, page numbers, and source excerpts.',
    ],
  },
  {
    id: 'visualization',
    category: 'Analytics Studio',
    title: '7. Visualization Guide',
    summary: 'Build 10 interactive Plotly chart types with recommendations, filters, and PNG export.',
    steps: [
      'Open "Visualizations" and choose a dataset to see automatic chart recommendations.',
      'Compose Bar, Line, Area, Pie, Donut, Scatter, Histogram, Box, Heatmap, or Correlation Matrix charts.',
      'Use Grouping and Filters to slice data, zoom/pan interactively, download PNGs, or export chart data to CSV.',
    ],
  },
  {
    id: 'ml-predictions',
    category: 'Analytics Studio',
    title: '8. ML Predictions Guide',
    summary: 'Train and compare Scikit-learn Classification, Regression, and Clustering models.',
    steps: [
      'Select a dataset and task type (Regression, Classification, or K-Means Clustering).',
      'Choose a target column and algorithm (Linear/Logistic Regression, Decision Tree, Random Forest, SVM, or K-Means).',
      'Preprocessing runs inside leakage-free pipelines fitted strictly on training data.',
      'Use "Compare All Models" to benchmark algorithms side-by-side with Confusion Matrices, Actual vs. Predicted plots, and R²/Accuracy/F1 scores.',
    ],
  },
  {
    id: 'report-generation',
    category: 'Reporting',
    title: '9. Report Generation Guide',
    summary: 'Compile multi-page PDF, Excel, Markdown, HTML, and JSON intelligence reports.',
    steps: [
      'Open "Reports" or ask the AI Analyst to "generate a PDF report".',
      'Reports automatically assemble project info, datasets, quality summaries, cleaning operations, EDA stats, AI insights, charts, ML results, conclusions, and recommendations.',
      'Preview any report inline and download as PDF, XLSX, Markdown, HTML, or JSON.',
    ],
  },
  {
    id: 'faq',
    category: 'FAQ',
    title: '10. Frequently Asked Questions',
    summary: 'Common questions about Groq API keys, data privacy, and persistence.',
    steps: [
      'Q: Where do I configure my Groq API key? A: Set GROQ_API_KEY in your backend .env file and restart the backend.',
      'Q: Does cleaning overwrite my uploaded file? A: No. Cleaning always creates a separate cleaned dataset and preserves the original file.',
      'Q: Are my projects and chats saved across restarts? A: Yes, all records are persisted in SQLite, local project storage, and ChromaDB.',
    ],
  },
];

export function HelpPage() {
  const [search, setSearch] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('All');

  const [tickets, setTickets] = useState([]);
  const [form, setForm] = useState({ category: 'support', subject: '', message: '' });
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  const loadTickets = useCallback(async () => {
    try {
      const list = await supportService.list();
      setTickets(list || []);
    } catch {
      // ignore if initial load fails
    }
  }, []);

  useEffect(() => {
    loadTickets();
  }, [loadTickets]);

  const categories = ['All', ...new Set(HELP_GUIDES.map((g) => g.category))];

  const filteredGuides = useMemo(() => {
    const q = search.trim().toLowerCase();
    return HELP_GUIDES.filter((g) => {
      if (selectedCategory !== 'All' && g.category !== selectedCategory) return false;
      if (!q) return true;
      return (
        g.title.toLowerCase().includes(q) ||
        g.summary.toLowerCase().includes(q) ||
        g.steps.some((s) => s.toLowerCase().includes(q))
      );
    });
  }, [search, selectedCategory]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await supportService.submit({ ...form, page_context: '/help' });
      setForm({ category: 'support', subject: '', message: '' });
      setNotice('Your request has been saved and logged to your support history.');
      await loadTickets();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <DashboardLayout
      title="Help & Support Center"
      subtitle="Search documentation guides, FAQs, and submit support requests, feedback, or bug reports"
    >
      <div className="space-y-7">
        {/* Search & Category Filter */}
        <section className="glass-card p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="relative flex-1 max-w-md">
            <Search className="h-4 w-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search help guides, features, or FAQs..."
              className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 pl-9 pr-3 py-2 text-xs"
            />
          </div>
          <div className="flex flex-wrap gap-2">
            {categories.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setSelectedCategory(cat)}
                className={`rounded-xl px-3 py-1.5 text-xs font-semibold ${
                  selectedCategory === cat
                    ? 'brand-gradient-btn'
                    : 'border border-slate-200 dark:border-white/10 text-slate-600 dark:text-slate-300'
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        </section>

        {/* Documentation Guides Grid */}
        <section className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {filteredGuides.map((guide) => (
            <div key={guide.id} className="glass-card p-6 space-y-3">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-plum-500">
                  <BookOpen className="h-4 w-4" />
                  {guide.category}
                </span>
              </div>
              <h3 className="font-display text-base font-bold text-slate-900 dark:text-white">{guide.title}</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">{guide.summary}</p>
              <ul className="space-y-1.5 text-xs text-slate-700 dark:text-slate-300 list-disc pl-4">
                {guide.steps.map((step, i) => (
                  <li key={i}>{step}</li>
                ))}
              </ul>
            </div>
          ))}
        </section>

        {/* Contact Support / Feedback / Bug Reporting */}
        <section className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <form onSubmit={handleSubmit} className="lg:col-span-7 glass-card p-6 space-y-4 text-xs">
            <div className="flex items-center gap-2 border-b border-slate-200 dark:border-white/10 pb-3">
              <HelpCircle className="h-5 w-5 text-champagne-500" />
              <h2 className="font-display text-base font-bold">Submit Support Request, Feedback, or Bug Report</h2>
            </div>

            {error && (
              <div className="rounded-xl border border-status-error/30 bg-status-error/10 px-4 py-2.5 text-status-error">
                {error}
              </div>
            )}
            {notice && (
              <div className="rounded-xl border border-status-success/30 bg-status-success/10 px-4 py-2.5 text-status-success dark:text-status-success flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4" />
                <span>{notice}</span>
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block font-semibold mb-1">Request Type</label>
                <select
                  value={form.category}
                  onChange={(e) => setForm((f) => ({ ...f, category: e.target.value }))}
                  className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2"
                >
                  <option value="support">General Support</option>
                  <option value="feedback">Product Feedback</option>
                  <option value="bug">Bug Report</option>
                </select>
              </div>
              <div>
                <label className="block font-semibold mb-1">Subject</label>
                <input
                  type="text"
                  required
                  minLength={3}
                  value={form.subject}
                  onChange={(e) => setForm((f) => ({ ...f, subject: e.target.value }))}
                  placeholder="Brief summary..."
                  className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2"
                />
              </div>
            </div>

            <div>
              <label className="block font-semibold mb-1">Details</label>
              <textarea
                rows={4}
                required
                minLength={10}
                value={form.message}
                onChange={(e) => setForm((f) => ({ ...f, message: e.target.value }))}
                placeholder="Describe your question, feedback, or steps to reproduce a bug..."
                className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-950 px-3 py-2"
              />
            </div>

            <button
              type="submit"
              disabled={busy}
              className="brand-gradient-btn rounded-xl px-5 py-2.5 font-semibold inline-flex items-center gap-1.5"
            >
              <Send className="h-3.5 w-3.5" />
              {busy ? 'Submitting...' : 'Submit Request'}
            </button>
          </form>

          <div className="lg:col-span-5 glass-card p-6 space-y-4">
            <h3 className="font-display text-base font-bold">Your Submitted Requests ({tickets.length})</h3>
            {tickets.length === 0 ? (
              <p className="text-xs text-slate-400">No support requests or bug reports submitted yet.</p>
            ) : (
              <div className="space-y-3 max-h-80 overflow-y-auto pr-1">
                {tickets.map((t) => (
                  <div key={t.id} className="rounded-xl border border-slate-200/80 dark:border-white/10 p-3 text-xs space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="inline-flex items-center gap-1 font-bold text-plum-500 uppercase text-[10px]">
                        {t.category === 'bug' ? <Bug className="h-3 w-3" /> : <MessageSquare className="h-3 w-3" />}
                        {t.category}
                      </span>
                      <span className="rounded-full bg-status-success/15 px-2 py-0.5 text-[10px] font-semibold text-status-success">
                        {t.status}
                      </span>
                    </div>
                    <p className="font-semibold text-slate-900 dark:text-white">{t.subject}</p>
                    <p className="text-slate-500 line-clamp-2">{t.message}</p>
                    <p className="text-[10px] text-slate-400">{new Date(t.created_at).toLocaleString()}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>
      </div>
    </DashboardLayout>
  );
}
