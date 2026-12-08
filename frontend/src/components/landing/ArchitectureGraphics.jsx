export function HeroCommandIllustration() {
  return (
    <div className="relative w-full rounded-3xl glass-card p-4 sm:p-6 border-plum-500/25 shadow-elevated overflow-hidden">
      <div className="absolute -top-24 -right-24 h-64 w-64 rounded-full bg-plum-500/20 blur-3xl pointer-events-none" />
      <div className="absolute -bottom-24 -left-24 h-64 w-64 rounded-full bg-champagne-400/20 blur-3xl pointer-events-none" />

      {/* Browser / App Chrome Header */}
      <div className="relative z-10 flex items-center justify-between border-b border-slate-200/80 dark:border-white/10 pb-3 mb-4">
        <div className="flex items-center gap-2">
          <span className="h-3 w-3 rounded-full bg-rose-400/80" />
          <span className="h-3 w-3 rounded-full bg-amber-400/80" />
          <span className="h-3 w-3 rounded-full bg-emerald-400/80" />
          <span className="ml-2 text-xs font-medium text-slate-500 dark:text-slate-400">
            InsightFlow AI — Autonomous Analyst Workspace
          </span>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full bg-status-success/15 px-2.5 py-0.5 text-[11px] font-semibold text-status-success dark:text-status-success">
          <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
          Groq + Hybrid RAG Live
        </span>
      </div>

      {/* Large Vector Dashboard Canvas */}
      <svg viewBox="0 0 760 410" className="relative z-10 w-full h-auto" fill="none" aria-hidden="true">
        {/* Sidebar Rail */}
        <rect x="8" y="8" width="136" height="394" rx="16" fill="rgba(15, 23, 42, 0.55)" stroke="rgba(148,163,184,0.18)" />
        <rect x="24" y="28" width="96" height="14" rx="6" fill="rgba(139,92,246,0.45)" />
        <rect x="24" y="60" width="104" height="28" rx="8" fill="rgba(124,58,237,0.28)" stroke="#7C3AED" strokeWidth="1" />
        <rect x="24" y="98" width="92" height="12" rx="5" fill="rgba(148,163,184,0.25)" />
        <rect x="24" y="124" width="84" height="12" rx="5" fill="rgba(148,163,184,0.2)" />
        <rect x="24" y="150" width="98" height="12" rx="5" fill="rgba(148,163,184,0.2)" />
        <rect x="24" y="176" width="88" height="12" rx="5" fill="rgba(148,163,184,0.2)" />
        <rect x="24" y="202" width="94" height="12" rx="5" fill="rgba(148,163,184,0.2)" />
        <rect x="24" y="346" width="104" height="38" rx="10" fill="rgba(56,189,248,0.14)" stroke="rgba(56,189,248,0.3)" />
        <text x="36" y="369" fill="#38BDF8" fontSize="11" fontWeight="700">99.4% Grounded</text>

        {/* Top KPI Cards */}
        <rect x="160" y="8" width="140" height="82" rx="14" fill="rgba(15,23,42,0.55)" stroke="rgba(148,163,184,0.18)" />
        <text x="176" y="34" fill="#94A3B8" fontSize="11">Net Retention</text>
        <text x="176" y="66" fill="#F8FAFC" fontSize="22" fontWeight="800">128.4%</text>
        <text x="256" y="66" fill="#34D399" fontSize="11" fontWeight="700">+6.2%</text>

        <rect x="312" y="8" width="140" height="82" rx="14" fill="rgba(15,23,42,0.55)" stroke="rgba(148,163,184,0.18)" />
        <text x="328" y="34" fill="#94A3B8" fontSize="11">Indexed Vectors</text>
        <text x="328" y="66" fill="#F8FAFC" fontSize="22" fontWeight="800">1.42M</text>
        <text x="404" y="66" fill="#38BDF8" fontSize="11" fontWeight="700">Chroma</text>

        <rect x="464" y="8" width="140" height="82" rx="14" fill="rgba(15,23,42,0.55)" stroke="rgba(148,163,184,0.18)" />
        <text x="480" y="34" fill="#94A3B8" fontSize="11">Agent Latency</text>
        <text x="480" y="66" fill="#F8FAFC" fontSize="22" fontWeight="800">0.42s</text>
        <text x="544" y="66" fill="#A78BFA" fontSize="11" fontWeight="700">Groq LPU</text>

        <rect x="616" y="8" width="136" height="82" rx="14" fill="rgba(15,23,42,0.55)" stroke="rgba(148,163,184,0.18)" />
        <text x="632" y="34" fill="#94A3B8" fontSize="11">Forecast R²</text>
        <text x="632" y="66" fill="#F8FAFC" fontSize="22" fontWeight="800">0.946</text>
        <text x="698" y="66" fill="#34D399" fontSize="11" fontWeight="700">Sklearn</text>

        {/* Main Analytical Area Chart */}
        <rect x="160" y="106" width="386" height="202" rx="16" fill="rgba(15,23,42,0.55)" stroke="rgba(148,163,184,0.18)" />
        <text x="180" y="132" fill="#E2E8F0" fontSize="13" fontWeight="700">Revenue Trajectory & Anomaly Detection</text>
        <line x1="180" y1="170" x2="526" y2="170" stroke="rgba(148,163,184,0.1)" />
        <line x1="180" y1="210" x2="526" y2="210" stroke="rgba(148,163,184,0.1)" />
        <line x1="180" y1="250" x2="526" y2="250" stroke="rgba(148,163,184,0.1)" />

        <path
          d="M180 264 C225 256, 250 220, 295 224 C340 228, 365 182, 412 174 C455 166, 485 138, 526 128 L526 284 L180 284 Z"
          fill="url(#heroArea)"
        />
        <path
          d="M180 264 C225 256, 250 220, 295 224 C340 228, 365 182, 412 174 C455 166, 485 138, 526 128"
          stroke="#38BDF8"
          strokeWidth="3"
          strokeLinecap="round"
        />
        <path
          d="M180 274 C225 268, 260 250, 305 246 C355 242, 390 218, 438 205 C475 196, 500 184, 526 176"
          stroke="#A78BFA"
          strokeWidth="2.4"
          strokeDasharray="5 4"
        />
        <circle cx="412" cy="174" r="5" fill="#38BDF8" stroke="#0B1120" strokeWidth="2" />
        <circle cx="526" cy="128" r="5" fill="#A78BFA" stroke="#0B1120" strokeWidth="2" />

        {/* Right Agentic Reasoning Panel */}
        <rect x="560" y="106" width="192" height="296" rx="16" fill="rgba(15,23,42,0.55)" stroke="rgba(124,58,237,0.32)" />
        <text x="576" y="132" fill="#E2E8F0" fontSize="13" fontWeight="700">Agent Execution Trace</text>

        <rect x="576" y="150" width="160" height="48" rx="10" fill="rgba(124,58,237,0.16)" stroke="rgba(124,58,237,0.35)" />
        <text x="588" y="170" fill="#C4B5FD" fontSize="10" fontWeight="700">1. Hybrid Retrieval</text>
        <text x="588" y="186" fill="#94A3B8" fontSize="10">Chroma + BM25 (k=8)</text>

        <rect x="576" y="210" width="160" height="48" rx="10" fill="rgba(56,189,248,0.14)" stroke="rgba(56,189,248,0.35)" />
        <text x="588" y="230" fill="#7DD3FC" fontSize="10" fontWeight="700">2. Pandas Code Sandbox</text>
        <text x="588" y="246" fill="#94A3B8" fontSize="10">df.groupby('cohort').agg()</text>

        <rect x="576" y="270" width="160" height="48" rx="10" fill="rgba(16,185,129,0.14)" stroke="rgba(16,185,129,0.35)" />
        <text x="588" y="290" fill="#6EE7B7" fontSize="10" fontWeight="700">3. Sklearn Forecast</text>
        <text x="588" y="306" fill="#94A3B8" fontSize="10">GradientBoosting CI 95%</text>

        <rect x="576" y="332" width="160" height="54" rx="10" fill="rgba(99,102,241,0.22)" />
        <text x="588" y="352" fill="#E2E8F0" fontSize="10" fontWeight="700">Synthesized Insight</text>
        <text x="588" y="368" fill="#CBD5E1" fontSize="9.5">Enterprise churn dropped 4.1%</text>
        <text x="588" y="380" fill="#CBD5E1" fontSize="9.5">after onboarding automation.</text>

        {/* Bottom Matrix / Cohort Row */}
        <rect x="160" y="322" width="386" height="80" rx="16" fill="rgba(15,23,42,0.55)" stroke="rgba(148,163,184,0.18)" />
        <text x="180" y="348" fill="#E2E8F0" fontSize="12" fontWeight="700">Top Feature Drivers (SHAP / Sklearn)</text>
        <rect x="180" y="364" width="210" height="10" rx="5" fill="#7C3AED" />
        <text x="400" y="373" fill="#CBD5E1" fontSize="10">Activation Velocity (0.42)</text>
        <rect x="180" y="382" width="155" height="10" rx="5" fill="#38BDF8" />
        <text x="345" y="391" fill="#CBD5E1" fontSize="10">API Seat Utilization (0.31)</text>

        <defs>
          <linearGradient id="heroArea" x1="353" y1="128" x2="353" y2="284" gradientUnits="userSpaceOnUse">
            <stop stopColor="#38BDF8" stopOpacity="0.38" />
            <stop offset="1" stopColor="#7C3AED" stopOpacity="0.02" />
          </linearGradient>
        </defs>
      </svg>
    </div>
  );
}

export function HybridRagArchitectureDiagram() {
  return (
    <div className="glass-card p-6 sm:p-8 border-plum-500/20">
      <svg viewBox="0 0 880 340" className="w-full h-auto" fill="none" aria-hidden="true">
        {/* Input Sources */}
        <rect x="18" y="26" width="180" height="78" rx="14" fill="rgba(124,58,237,0.15)" stroke="#7C3AED" strokeWidth="1.5" />
        <text x="36" y="54" fill="#C4B5FD" fontSize="13" fontWeight="700">Unstructured Docs</text>
        <text x="36" y="75" fill="#94A3B8" fontSize="11">PDFs, Reports, SLAs, Memos</text>
        <text x="36" y="92" fill="#A78BFA" fontSize="10">Hugging Face MiniLM Embeddings</text>

        <rect x="18" y="131" width="180" height="78" rx="14" fill="rgba(56,189,248,0.14)" stroke="#38BDF8" strokeWidth="1.5" />
        <text x="36" y="159" fill="#7DD3FC" fontSize="13" fontWeight="700">Structured Datasets</text>
        <text x="36" y="180" fill="#94A3B8" fontSize="11">CSV, Parquet, Excel, SQLite</text>
        <text x="36" y="197" fill="#38BDF8" fontSize="10">Pandas + NumPy Profiling</text>

        <rect x="18" y="236" width="180" height="78" rx="14" fill="rgba(99,102,241,0.16)" stroke="#818CF8" strokeWidth="1.5" />
        <text x="36" y="264" fill="#A5B4FC" fontSize="13" fontWeight="700">Natural Language Query</text>
        <text x="36" y="285" fill="#94A3B8" fontSize="11">Intent + Metric Extraction</text>
        <text x="36" y="302" fill="#818CF8" fontSize="10">Groq Router Agent</text>

        {/* Connectors to Retrieval Layer */}
        <path d="M198 65 L278 65" stroke="#8B5CF6" strokeWidth="2" strokeDasharray="5 4" />
        <path d="M198 170 L278 170" stroke="#38BDF8" strokeWidth="2" strokeDasharray="5 4" />
        <path d="M198 275 L278 275" stroke="#818CF8" strokeWidth="2" strokeDasharray="5 4" />

        {/* Dual/Triple Retrieval Engines */}
        <rect x="278" y="26" width="210" height="78" rx="14" fill="rgba(15,23,42,0.75)" stroke="rgba(167,139,250,0.45)" strokeWidth="1.5" />
        <text x="298" y="54" fill="#F8FAFC" fontSize="13" fontWeight="700">Dense Vector Search</text>
        <text x="298" y="74" fill="#94A3B8" fontSize="11">ChromaDB Cosine Similarity</text>
        <text x="298" y="91" fill="#A78BFA" fontSize="10">Captures semantic meaning</text>

        <rect x="278" y="131" width="210" height="78" rx="14" fill="rgba(15,23,42,0.75)" stroke="rgba(56,189,248,0.45)" strokeWidth="1.5" />
        <text x="298" y="159" fill="#F8FAFC" fontSize="13" fontWeight="700">Sparse Keyword & Schema</text>
        <text x="298" y="179" fill="#94A3B8" fontSize="11">BM25 Lexical + Column Index</text>
        <text x="298" y="196" fill="#38BDF8" fontSize="10">Exact IDs, SKUs & KPI names</text>

        <rect x="278" y="236" width="210" height="78" rx="14" fill="rgba(15,23,42,0.75)" stroke="rgba(52,211,153,0.45)" strokeWidth="1.5" />
        <text x="298" y="264" fill="#F8FAFC" fontSize="13" fontWeight="700">Deterministic Compute</text>
        <text x="298" y="284" fill="#94A3B8" fontSize="11">Pandas, NumPy & Scikit-learn</text>
        <text x="298" y="301" fill="#34D399" fontSize="10">Zero hallucinated arithmetic</text>

        {/* Converging Arrows to Fusion */}
        <path d="M488 65 C530 65, 530 170, 568 170" stroke="#A78BFA" strokeWidth="2.2" />
        <path d="M488 170 L568 170" stroke="#38BDF8" strokeWidth="2.2" />
        <path d="M488 275 C530 275, 530 170, 568 170" stroke="#34D399" strokeWidth="2.2" />

        {/* Rank Fusion + Groq Synthesis */}
        <rect x="568" y="88" width="142" height="164" rx="18" fill="rgba(124,58,237,0.22)" stroke="#8B5CF6" strokeWidth="1.8" />
        <text x="586" y="128" fill="#FFFFFF" fontSize="13" fontWeight="800">Reciprocal</text>
        <text x="586" y="146" fill="#FFFFFF" fontSize="13" fontWeight="800">Rank Fusion</text>
        <text x="586" y="174" fill="#C4B5FD" fontSize="10.5">+ Groq LLM</text>
        <text x="586" y="192" fill="#C4B5FD" fontSize="10.5">Verification</text>
        <rect x="586" y="210" width="106" height="24" rx="8" fill="rgba(56,189,248,0.2)" />
        <text x="597" y="226" fill="#7DD3FC" fontSize="10" fontWeight="700">Cited Evidence</text>

        <path d="M710 170 L748 170" stroke="#38BDF8" strokeWidth="2.4" />
        <polygon points="748,164 760,170 748,176" fill="#38BDF8" />

        {/* Verified Outputs */}
        <rect x="760" y="54" width="104" height="232" rx="16" fill="rgba(15,23,42,0.75)" stroke="rgba(56,189,248,0.45)" strokeWidth="1.5" />
        <text x="774" y="88" fill="#E2E8F0" fontSize="12" fontWeight="700">Outputs</text>
        <rect x="774" y="106" width="76" height="36" rx="8" fill="rgba(56,189,248,0.18)" />
        <text x="784" y="128" fill="#7DD3FC" fontSize="10" fontWeight="600">Plotly UI</text>
        <rect x="774" y="154" width="76" height="36" rx="8" fill="rgba(124,58,237,0.2)" />
        <text x="784" y="176" fill="#C4B5FD" fontSize="10" fontWeight="600">Forecasts</text>
        <rect x="774" y="202" width="76" height="36" rx="8" fill="rgba(16,185,129,0.18)" />
        <text x="784" y="224" fill="#6EE7B7" fontSize="10" fontWeight="600">Reports</text>
      </svg>
    </div>
  );
}
