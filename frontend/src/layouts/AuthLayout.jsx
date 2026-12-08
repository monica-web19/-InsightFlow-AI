import { Link } from 'react-router-dom';
import { ArrowLeft, ShieldCheck, Sparkles, Database } from 'lucide-react';
import { BrandLogo } from '../components/common/BrandLogo';
import { ThemeToggle } from '../components/common/ThemeToggle';

export function AuthLayout({ children, heading, subheading }) {
  return (
    <div className="min-h-screen relative flex flex-col bg-ivory-100 dark:bg-plum-950 text-ink-900 dark:text-ivory-100 overflow-hidden">
      <div className="pointer-events-none fixed inset-0 bg-grid-pattern opacity-60 dark:opacity-30" />

      {/* Top Bar */}
      <header className="relative z-10 mx-auto w-full max-w-7xl px-4 sm:px-6 lg:px-8 py-5 flex items-center justify-between">
        <BrandLogo to="/" showTagline />
        <div className="flex items-center gap-3">
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 rounded-xl border border-ink-900/15 dark:border-ivory-100/15 bg-ivory-50 dark:bg-plum-850 px-3 py-2 text-xs font-medium text-ink-900 dark:text-ivory-100 hover:border-champagne-400 transition-colors"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Home
          </Link>
          <ThemeToggle />
        </div>
      </header>

      {/* Main Split Card Container */}
      <main className="relative z-10 flex-1 flex items-center justify-center px-4 sm:px-6 py-8">
        <div className="w-full max-w-5xl grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
          {/* Left Visual Showcase Panel */}
          <div className="hidden lg:flex lg:col-span-6 flex-col justify-between p-8 rounded-3xl iflow-card border-champagne-400/25 relative overflow-hidden">
            <div className="space-y-6 relative z-10">
              <span className="inline-flex items-center gap-2 rounded-full border border-champagne-400/40 bg-champagne-400/15 px-3 py-1 text-xs font-semibold text-plum-900 dark:text-champagne-300">
                <Sparkles className="h-3.5 w-3.5 text-champagne-500 dark:text-champagne-400" />
                Agentic Hybrid RAG Platform
              </span>

              <h1 className="font-display text-3xl font-extrabold tracking-tight leading-tight text-ink-900 dark:text-ivory-100">
                {heading || 'Turn raw tables and documents into verified decisions.'}
              </h1>
              <p className="text-sm leading-relaxed text-ink-500 dark:text-ink-400">
                {subheading ||
                  'Connect CSVs, Excel workbooks, and PDFs. InsightFlow AI orchestrates Groq reasoning, ChromaDB vectors, and Scikit-learn pipelines automatically.'}
              </p>

              {/* Plum & Champagne Vector Architecture Graphic */}
              <div className="rounded-2xl border border-ink-900/10 dark:border-ivory-100/10 bg-plum-900 p-5">
                <svg viewBox="0 0 420 180" className="w-full h-auto" fill="none" aria-hidden="true">
                  <rect x="8" y="16" width="112" height="58" rx="12" fill="rgba(112,68,119,0.28)" stroke="#704477" strokeWidth="1.4" />
                  <text x="24" y="42" fill="#F6F0E8" fontSize="11" fontWeight="700">Structured Data</text>
                  <text x="24" y="60" fill="#A199A7" fontSize="10">Pandas • NumPy</text>

                  <rect x="8" y="102" width="112" height="58" rx="12" fill="rgba(214,174,114,0.14)" stroke="#D6AE72" strokeWidth="1.4" />
                  <text x="24" y="128" fill="#D6AE72" fontSize="11" fontWeight="700">Vector Memory</text>
                  <text x="24" y="146" fill="#A199A7" fontSize="10">ChromaDB • BM25</text>

                  <path d="M120 45 C160 45, 160 88, 195 88" stroke="#94679B" strokeWidth="2" strokeDasharray="4 3" />
                  <path d="M120 131 C160 131, 160 88, 195 88" stroke="#D6AE72" strokeWidth="2" strokeDasharray="4 3" />

                  <rect x="195" y="46" width="112" height="84" rx="14" fill="rgba(112,68,119,0.35)" stroke="#D6AE72" strokeWidth="1.6" />
                  <text x="214" y="80" fill="#F6F0E8" fontSize="12" fontWeight="700">Groq Agent</text>
                  <text x="214" y="98" fill="#EBD6B4" fontSize="10">Hybrid Fusion</text>
                  <text x="214" y="114" fill="#D6AE72" fontSize="10">Verified Outputs</text>

                  <path d="M307 88 L336 88" stroke="#D6AE72" strokeWidth="2" />
                  <polygon points="336,83 345,88 336,93" fill="#D6AE72" />

                  <rect x="345" y="34" width="67" height="110" rx="12" fill="rgba(57,124,96,0.16)" stroke="#397C60" strokeWidth="1.4" />
                  <rect x="357" y="96" width="10" height="34" rx="3" fill="#704477" />
                  <rect x="373" y="76" width="10" height="54" rx="3" fill="#D6AE72" />
                  <rect x="389" y="54" width="10" height="76" rx="3" fill="#397C60" />
                </svg>
              </div>
            </div>

            <div className="mt-6 pt-5 border-t border-ink-900/10 dark:border-ivory-100/10 grid grid-cols-2 gap-4 text-xs">
              <div className="flex items-center gap-2.5 text-ink-700 dark:text-ivory-200">
                <ShieldCheck className="h-4 w-4 text-status-success shrink-0" />
                <span>Bcrypt + JWT Protected</span>
              </div>
              <div className="flex items-center gap-2.5 text-ink-700 dark:text-ivory-200">
                <Database className="h-4 w-4 text-champagne-500 dark:text-champagne-400 shrink-0" />
                <span>Isolated User Workspaces</span>
              </div>
            </div>
          </div>

          {/* Right Form Card */}
          <div className="lg:col-span-6 w-full max-w-md mx-auto lg:max-w-none">{children}</div>
        </div>
      </main>
    </div>
  );
}
