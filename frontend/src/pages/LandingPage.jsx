import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BarChart3,
  Bot,
  CheckCircle2,
  Cpu,
  Database,
  FileSearch,
  Layers,
  ShieldCheck,
  Sparkles,
  UploadCloud,
  Zap,
} from 'lucide-react';
import { PublicLayout } from '../layouts/PublicLayout';
import { PlotlyChart } from '../components/common/PlotlyChart';
import {
  HeroCommandIllustration,
  HybridRagArchitectureDiagram,
} from '../components/landing/ArchitectureGraphics';

const KEY_FEATURES = [
  {
    icon: Bot,
    title: 'Agentic Data Analyst',
    description:
      'Ask complex business questions in plain English. An autonomous Groq-powered planner decomposes queries into verifiable Pandas, SQL, and retrieval steps.',
    accent: 'text-plum-500 bg-plum-500/10 border-plum-500/20',
  },
  {
    icon: Layers,
    title: 'Hybrid RAG Intelligence',
    description:
      'Combines ChromaDB semantic vectors with Hugging Face embeddings, sparse keyword matching, and structured table execution for grounded answers.',
    accent: 'text-champagne-500 bg-champagne-400/10 border-champagne-400/20',
  },
  {
    icon: BarChart3,
    title: 'Interactive Plotly Studio',
    description:
      'Every analytical response can render publication-ready interactive charts—cohorts, anomaly bands, scatter regressions, and distribution matrices.',
    accent: 'text-plum-500 bg-plum-500/10 border-plum-500/20',
  },
  {
    icon: Cpu,
    title: 'Scikit-learn ML Studio',
    description:
      'Run automated churn scoring, customer segmentation, and demand forecasting with feature importance breakdowns and confidence intervals.',
    accent: 'text-status-success bg-status-success/10 border-status-success/20',
  },
  {
    icon: FileSearch,
    title: 'Document Intelligence',
    description:
      'Cross-reference quantitative KPIs against PDF board decks, vendor SLAs, and compliance policies with exact source citations.',
    accent: 'text-amber-500 bg-amber-500/10 border-amber-500/20',
  },
  {
    icon: ShieldCheck,
    title: 'Enterprise Workspace Security',
    description:
      'Isolated per-user SQLite & vector workspaces, bcrypt password security, JWT sessions, and Google OAuth 2.0 authentication.',
    accent: 'text-status-error bg-status-error/10 border-status-error/20',
  },
];

const WORKFLOW_STEPS = [
  {
    step: '01',
    icon: UploadCloud,
    title: 'Ingest Tables & Documents',
    detail: 'Upload CSV, Parquet, Excel, or PDF reports into isolated workspaces.',
  },
  {
    step: '02',
    icon: Database,
    title: 'Profile & Vectorize',
    detail: 'Pandas profiles schemas automatically while Hugging Face models embed text into ChromaDB.',
  },
  {
    step: '03',
    icon: Zap,
    title: 'Agentic Hybrid Reasoning',
    detail: 'Groq orchestrates exact dataframe calculations alongside fused semantic + keyword retrieval.',
  },
  {
    step: '04',
    icon: CheckCircle2,
    title: 'Visualize & Export Reports',
    detail: 'Inspect interactive Plotly visuals, ML predictions, and executive briefs in one click.',
  },
];

const AI_CAPABILITIES = [
  {
    badge: 'Groq LPU Inference',
    metric: '< 500ms',
    title: 'Sub-second Agent Planning',
    detail: 'Ultra-low-latency tool routing and multi-step analytical synthesis without waiting on slow reasoning loops.',
  },
  {
    badge: 'Pandas & NumPy Engine',
    metric: '100% Exact',
    title: 'Zero Hallucinated Math',
    detail: 'All aggregations, ratios, statistical tests, and rolling windows execute directly on Python dataframes.',
  },
  {
    badge: 'Hugging Face + ChromaDB',
    metric: 'Hybrid Fusion',
    title: 'Context-Aware Grounding',
    detail: 'Dense vector similarity meets lexical precision so KPI codes, SKUs, and conceptual questions both resolve accurately.',
  },
  {
    badge: 'Scikit-learn Pipelines',
    metric: 'AutoML Ready',
    title: 'Predictive Modeling',
    detail: 'Train, evaluate, and explain classification, regression, and clustering models directly from your workspace.',
  },
];

export function LandingPage() {
  const [activeChartTab, setActiveChartTab] = useState('forecast');

  const chartPayload = useMemo(() => {
    if (activeChartTab === 'forecast') {
      return {
        title: 'SaaS Net Revenue Retention & ML Forecast Band',
        data: [
          {
            x: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug'],
            y: [114, 118, 117, 121, 124, 127, 131, 135],
            type: 'scatter',
            mode: 'lines+markers',
            name: 'Actual NRR (%)',
            line: { color: '#38BDF8', width: 3, shape: 'spline' },
            marker: { size: 7, color: '#38BDF8' },
            fill: 'tozeroy',
            fillcolor: 'rgba(56, 189, 248, 0.12)',
          },
          {
            x: ['Jun', 'Jul', 'Aug', 'Sep', 'Oct'],
            y: [127, 132, 136, 140, 144],
            type: 'scatter',
            mode: 'lines+markers',
            name: 'Scikit-learn Forecast',
            line: { color: '#A78BFA', width: 3, dash: 'dot', shape: 'spline' },
            marker: { size: 7, color: '#A78BFA' },
          },
        ],
        layout: {
          yaxis: { title: 'NRR (%)' },
        },
      };
    }

    if (activeChartTab === 'rag') {
      return {
        title: 'Hybrid RAG Retrieval Precision vs Single-Channel Baselines',
        data: [
          {
            x: ['Exact SKU Lookup', 'Multi-Doc Policy QA', 'Table + Memo Synthesis', 'Anomaly Root Cause'],
            y: [64, 58, 52, 49],
            name: 'Keyword Only (BM25)',
            type: 'bar',
            marker: { color: '#64748B' },
          },
          {
            x: ['Exact SKU Lookup', 'Multi-Doc Policy QA', 'Table + Memo Synthesis', 'Anomaly Root Cause'],
            y: [71, 84, 76, 73],
            name: 'Dense Vector Only',
            type: 'bar',
            marker: { color: '#7C3AED' },
          },
          {
            x: ['Exact SKU Lookup', 'Multi-Doc Policy QA', 'Table + Memo Synthesis', 'Anomaly Root Cause'],
            y: [96, 94, 93, 91],
            name: 'InsightFlow Hybrid RAG',
            type: 'bar',
            marker: { color: '#38BDF8' },
          },
        ],
        layout: {
          barmode: 'group',
          yaxis: { title: 'Grounded Accuracy (%)', range: [0, 105] },
        },
      };
    }

    return {
      title: 'Churn Feature Importance & Cohort Segment Impact',
      data: [
        {
          y: ['Support Ticket Spike', 'Contract Renewal Window', 'Feature Adoption Depth', 'API Seat Utilization', 'Onboarding Velocity'],
          x: [0.14, 0.19, 0.24, 0.31, 0.42],
          type: 'bar',
          orientation: 'h',
          name: 'Importance Weight',
          marker: {
            color: ['#6366F1', '#818CF8', '#7C3AED', '#38BDF8', '#22D3EE'],
          },
        },
      ],
      layout: {
        margin: { t: 16, r: 20, b: 36, l: 160 },
        xaxis: { title: 'Relative Predictive Impact' },
      },
    };
  }, [activeChartTab]);

  return (
    <PublicLayout>
      {/* HERO SECTION */}
      <section className="relative pt-14 pb-20 sm:pt-20 sm:pb-28">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
            <div className="lg:col-span-6 space-y-7">
              <div className="inline-flex items-center gap-2 rounded-full border border-plum-500/30 bg-plum-500/10 px-4 py-1.5 text-xs font-semibold text-plum-500 dark:text-champagne-300">
                <Sparkles className="h-3.5 w-3.5" />
                Introducing InsightFlow AI — Agentic Data Analyst with Hybrid RAG
              </div>

              <h1 className="font-display text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight leading-[1.08] text-slate-900 dark:text-white">
                Autonomous Analytics.{' '}
                <span className="brand-gradient-text">Verified by Hybrid RAG.</span>
              </h1>

              <p className="text-base sm:text-lg leading-relaxed text-slate-600 dark:text-slate-300 max-w-xl">
                Stop toggling between SQL notebooks, scattered spreadsheets, and PDF reports. InsightFlow AI
                unifies Groq-powered autonomous agents, ChromaDB semantic memory, Pandas computation, and
                Scikit-learn modeling into one cohesive SaaS platform.
              </p>

              <div className="flex flex-wrap items-center gap-4 pt-1">
                <Link
                  to="/signup"
                  className="brand-gradient-btn inline-flex items-center gap-2 rounded-xl px-6 py-3.5 text-sm font-semibold"
                >
                  Start Free Workspace
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  to="/signin"
                  className="inline-flex items-center gap-2 rounded-xl border border-slate-300 dark:border-white/15 bg-white/80 dark:bg-plum-850/80 px-6 py-3.5 text-sm font-semibold text-slate-800 dark:text-slate-100 hover:border-plum-500/50 transition-colors"
                >
                  Sign In to Console
                </Link>
              </div>

              <div className="grid grid-cols-3 gap-4 pt-4 border-t border-slate-200/80 dark:border-white/10 max-w-lg">
                <div>
                  <p className="font-display text-2xl font-bold text-slate-900 dark:text-white">3x</p>
                  <p className="text-xs text-slate-500 dark:text-slate-400">Faster Root-Cause EDA</p>
                </div>
                <div>
                  <p className="font-display text-2xl font-bold text-slate-900 dark:text-white">0%</p>
                  <p className="text-xs text-slate-500 dark:text-slate-400">Metric Hallucination</p>
                </div>
                <div>
                  <p className="font-display text-2xl font-bold text-slate-900 dark:text-white">100%</p>
                  <p className="text-xs text-slate-500 dark:text-slate-400">Cited Doc + SQL Proof</p>
                </div>
              </div>
            </div>

            <div className="lg:col-span-6 animate-float">
              <HeroCommandIllustration />
            </div>
          </div>
        </div>
      </section>

      {/* PRODUCT INTRODUCTION */}
      <section className="py-16 border-y border-slate-200/70 dark:border-white/10 bg-white/50 dark:bg-plum-900/40">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-3xl mx-auto text-center space-y-4">
            <span className="text-xs font-bold uppercase tracking-widest text-plum-500 dark:text-champagne-400">
              Built for Modern Data Teams
            </span>
            <h2 className="font-display text-3xl sm:text-4xl font-bold text-slate-900 dark:text-white">
              One workspace where structured numbers meet unstructured context
            </h2>
            <p className="text-base leading-relaxed text-slate-600 dark:text-slate-300">
              Traditional BI tools only chart rows and columns, while generic AI chatbots hallucinate numbers
              and miss business definitions. InsightFlow AI bridges both worlds—computing exact metrics with
              Pandas and Scikit-learn while retrieving contextual explanations from your documents via Hybrid RAG.
            </p>
          </div>
        </div>
      </section>

      {/* KEY FEATURES */}
      <section id="features" className="py-20 sm:py-24">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-6 mb-12">
            <div className="max-w-2xl space-y-3">
              <span className="text-xs font-bold uppercase tracking-widest text-plum-500 dark:text-champagne-400">
                Core Platform Capabilities
              </span>
              <h2 className="font-display text-3xl sm:text-4xl font-bold text-slate-900 dark:text-white">
                Everything required for end-to-end decision intelligence
              </h2>
            </div>
            <Link
              to="/signup"
              className="inline-flex items-center gap-1.5 text-sm font-semibold text-plum-500 dark:text-champagne-400 hover:underline"
            >
              Launch your workspace <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {KEY_FEATURES.map((feature) => {
              const Icon = feature.icon;
              return (
                <div
                  key={feature.title}
                  className="glass-card p-6 sm:p-7 hover:-translate-y-1 hover:border-plum-500/40"
                >
                  <div
                    className={`h-12 w-12 rounded-2xl border flex items-center justify-center mb-5 ${feature.accent}`}
                  >
                    <Icon className="h-6 w-6" />
                  </div>
                  <h3 className="font-display text-lg font-bold text-slate-900 dark:text-white mb-2">
                    {feature.title}
                  </h3>
                  <p className="text-sm leading-relaxed text-slate-600 dark:text-slate-300">
                    {feature.description}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* HOW IT WORKS */}
      <section
        id="how-it-works"
        className="py-20 sm:py-24 border-y border-slate-200/70 dark:border-white/10 bg-white/45 dark:bg-plum-900/35"
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto space-y-3 mb-14">
            <span className="text-xs font-bold uppercase tracking-widest text-plum-500 dark:text-champagne-400">
              How It Works
            </span>
            <h2 className="font-display text-3xl sm:text-4xl font-bold text-slate-900 dark:text-white">
              From raw upload to verified insight in four steps
            </h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
            {WORKFLOW_STEPS.map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.step} className="glass-card p-6 relative">
                  <div className="flex items-center justify-between mb-5">
                    <div className="h-11 w-11 rounded-xl bg-gradient-to-br from-plum-500/20 to-champagne-400/20 border border-plum-500/30 flex items-center justify-center">
                      <Icon className="h-5 w-5 text-plum-500 dark:text-champagne-400" />
                    </div>
                    <span className="font-display text-2xl font-extrabold text-slate-300 dark:text-white/15">
                      {item.step}
                    </span>
                  </div>
                  <h3 className="font-display text-base font-bold text-slate-900 dark:text-white mb-2">
                    {item.title}
                  </h3>
                  <p className="text-sm leading-relaxed text-slate-600 dark:text-slate-300">
                    {item.detail}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* AI CAPABILITIES */}
      <section className="py-20 sm:py-24">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl space-y-3 mb-12">
            <span className="text-xs font-bold uppercase tracking-widest text-plum-500 dark:text-champagne-400">
              AI & Compute Engine
            </span>
            <h2 className="font-display text-3xl sm:text-4xl font-bold text-slate-900 dark:text-white">
              Engineered on a deterministic + neural stack
            </h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {AI_CAPABILITIES.map((cap) => (
              <div
                key={cap.title}
                className="glass-card p-7 flex flex-col sm:flex-row sm:items-start justify-between gap-5"
              >
                <div className="space-y-2.5">
                  <span className="inline-block rounded-full bg-plum-500/10 border border-plum-500/25 px-3 py-0.5 text-xs font-semibold text-plum-500 dark:text-champagne-300">
                    {cap.badge}
                  </span>
                  <h3 className="font-display text-xl font-bold text-slate-900 dark:text-white">
                    {cap.title}
                  </h3>
                  <p className="text-sm leading-relaxed text-slate-600 dark:text-slate-300">{cap.detail}</p>
                </div>
                <div className="shrink-0 rounded-2xl bg-slate-100 dark:bg-plum-900/90 border border-slate-200 dark:border-white/10 px-4 py-3 text-center min-w-[120px]">
                  <p className="font-display text-lg font-extrabold brand-gradient-text">{cap.metric}</p>
                  <p className="text-[11px] text-slate-500 dark:text-slate-400">Benchmark</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* HYBRID RAG EXPLANATION */}
      <section
        id="hybrid-rag"
        className="py-20 sm:py-24 border-y border-slate-200/70 dark:border-white/10 bg-white/45 dark:bg-plum-900/35"
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 space-y-10">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-end">
            <div className="lg:col-span-7 space-y-3">
              <span className="text-xs font-bold uppercase tracking-widest text-plum-500 dark:text-champagne-400">
                Hybrid RAG Architecture
              </span>
              <h2 className="font-display text-3xl sm:text-4xl font-bold text-slate-900 dark:text-white">
                Why Hybrid RAG outperforms standard vector search
              </h2>
            </div>
            <div className="lg:col-span-5">
              <p className="text-sm leading-relaxed text-slate-600 dark:text-slate-300">
                Standard RAG drops exact metric names, SKU identifiers, and numeric aggregations. InsightFlow
                fuses ChromaDB dense embeddings, BM25 keyword precision, and live Pandas/SQL execution via
                Reciprocal Rank Fusion before Groq synthesizes the answer.
              </p>
            </div>
          </div>

          <HybridRagArchitectureDiagram />
        </div>
      </section>

      {/* DATA VISUALIZATION SHOWCASE */}
      <section id="showcase" className="py-20 sm:py-24">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-6 mb-10">
            <div className="space-y-3 max-w-2xl">
              <span className="text-xs font-bold uppercase tracking-widest text-plum-500 dark:text-champagne-400">
                Interactive Visualization Showcase
              </span>
              <h2 className="font-display text-3xl sm:text-4xl font-bold text-slate-900 dark:text-white">
                Explore live Plotly analytical canvases
              </h2>
              <p className="text-sm text-slate-600 dark:text-slate-300">
                Switch views below to inspect real interactive Plotly charts powered by the InsightFlow theme engine.
              </p>
            </div>

            <div className="inline-flex flex-wrap gap-2 rounded-2xl border border-slate-200 dark:border-white/10 bg-white/80 dark:bg-plum-900/80 p-1.5">
              {[
                { id: 'forecast', label: 'Revenue Forecast' },
                { id: 'rag', label: 'Hybrid RAG Accuracy' },
                { id: 'drivers', label: 'ML Feature Drivers' },
              ].map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveChartTab(tab.id)}
                  className={`rounded-xl px-4 py-2 text-xs font-semibold transition-all ${
                    activeChartTab === tab.id
                      ? 'brand-gradient-btn'
                      : 'text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-white/5'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          </div>

          <div className="glass-card p-6 sm:p-8 border-plum-500/20">
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-display text-lg font-bold text-slate-900 dark:text-white">
                {chartPayload.title}
              </h3>
              <span className="rounded-full bg-champagne-400/15 px-3 py-1 text-xs font-semibold text-champagne-600 dark:text-champagne-300">
                Interactive Plotly.js
              </span>
            </div>
            <PlotlyChart data={chartPayload.data} layout={chartPayload.layout} className="w-full h-80 sm:h-96" />
          </div>
        </div>
      </section>

      {/* FINAL CALL TO ACTION */}
      <section className="py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="relative overflow-hidden rounded-3xl border border-plum-500/30 bg-gradient-to-br from-plum-900 via-plum-850 to-plum-900 p-8 sm:p-14 text-center shadow-elevated">
            <div className="absolute -top-24 left-1/2 -translate-x-1/2 h-64 w-96 rounded-full bg-plum-500/30 blur-3xl pointer-events-none" />
            <div className="relative z-10 max-w-2xl mx-auto space-y-6">
              <h2 className="font-display text-3xl sm:text-4xl font-extrabold text-white">
                Ready to deploy your Agentic Data Analyst?
              </h2>
              <p className="text-sm sm:text-base text-slate-300">
                Create an account in seconds, explore your pre-provisioned analytics workspace, and turn complex
                datasets and documents into decisive answers.
              </p>
              <div className="flex flex-wrap items-center justify-center gap-4">
                <Link
                  to="/signup"
                  className="brand-gradient-btn inline-flex items-center gap-2 rounded-xl px-7 py-3.5 text-sm font-semibold"
                >
                  Create Free Account
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  to="/signin"
                  className="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-white/10 px-7 py-3.5 text-sm font-semibold text-white hover:bg-white/15 transition-colors"
                >
                  Sign In
                </Link>
              </div>
            </div>
          </div>
        </div>
      </section>
    </PublicLayout>
  );
}
