import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Menu, X, ArrowRight } from 'lucide-react';
import { BrandLogo } from '../components/common/BrandLogo';
import { ThemeToggle } from '../components/common/ThemeToggle';
import { useAuth } from '../hooks/useAuth';

export function PublicLayout({ children }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const { isAuthenticated } = useAuth();

  const navItems = [
    { label: 'Features', href: '#features' },
    { label: 'How It Works', href: '#how-it-works' },
    { label: 'Hybrid RAG', href: '#hybrid-rag' },
    { label: 'Visualizations', href: '#showcase' },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-ivory-100 dark:bg-plum-950 text-ink-900 dark:text-ivory-100 relative overflow-x-hidden">
      {/* Navbar */}
      <header className="sticky top-0 z-40 border-b border-ink-900/10 dark:border-ivory-100/10 bg-ivory-50/90 dark:bg-plum-950/90 backdrop-blur-md">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <BrandLogo to="/" />

          <nav className="hidden md:flex items-center gap-7 text-sm font-medium text-ink-700 dark:text-ink-400">
            {navItems.map((item) => (
              <a
                key={item.href}
                href={item.href}
                className="hover:text-plum-500 dark:hover:text-champagne-400 transition-colors"
              >
                {item.label}
              </a>
            ))}
          </nav>

          <div className="hidden md:flex items-center gap-3">
            <ThemeToggle />
            {isAuthenticated ? (
              <Link
                to="/dashboard"
                className="brand-gradient-btn inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold"
              >
                Open Dashboard
                <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <>
                <Link
                  to="/signin"
                  className="rounded-xl px-4 py-2 text-sm font-semibold text-ink-700 dark:text-ivory-100 hover:bg-ivory-200 dark:hover:bg-plum-850 transition-colors"
                >
                  Sign In
                </Link>
                <Link
                  to="/signup"
                  className="brand-gradient-btn inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-sm font-semibold"
                >
                  Get Started
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </>
            )}
          </div>

          <div className="flex md:hidden items-center gap-2">
            <ThemeToggle />
            <button
              type="button"
              onClick={() => setMobileOpen((prev) => !prev)}
              aria-label="Toggle navigation menu"
              className="rounded-xl p-2 border border-ink-900/15 dark:border-ivory-100/15 text-ink-900 dark:text-ivory-100"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {mobileOpen && (
          <div className="md:hidden border-t border-ink-900/10 dark:border-ivory-100/10 bg-ivory-50 dark:bg-plum-900 px-4 py-4 space-y-3">
            {navItems.map((item) => (
              <a
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className="block py-2 text-sm font-medium text-ink-900 dark:text-ivory-100"
              >
                {item.label}
              </a>
            ))}
            <div className="pt-2 flex flex-col gap-2 border-t border-ink-900/10 dark:border-ivory-100/10">
              {isAuthenticated ? (
                <Link
                  to="/dashboard"
                  onClick={() => setMobileOpen(false)}
                  className="brand-gradient-btn text-center rounded-xl px-4 py-2.5 text-sm font-semibold"
                >
                  Open Dashboard
                </Link>
              ) : (
                <>
                  <Link
                    to="/signin"
                    onClick={() => setMobileOpen(false)}
                    className="text-center rounded-xl border border-ink-900/15 dark:border-ivory-100/15 px-4 py-2.5 text-sm font-semibold"
                  >
                    Sign In
                  </Link>
                  <Link
                    to="/signup"
                    onClick={() => setMobileOpen(false)}
                    className="brand-gradient-btn text-center rounded-xl px-4 py-2.5 text-sm font-semibold"
                  >
                    Create Free Account
                  </Link>
                </>
              )}
            </div>
          </div>
        )}
      </header>

      <main className="flex-1 relative z-10">{children}</main>

      {/* Footer */}
      <footer className="relative z-10 border-t border-ink-900/10 dark:border-ivory-100/10 bg-ivory-50 dark:bg-plum-900">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 py-12">
          <div className="grid grid-cols-1 md:grid-cols-4 gap-8">
            <div className="md:col-span-2 space-y-4">
              <BrandLogo to="/" showTagline />
              <p className="max-w-md text-sm leading-relaxed text-ink-500 dark:text-ink-400">
                InsightFlow AI unifies autonomous data agents, Hybrid RAG retrieval, Scikit-learn modeling, and
                interactive Plotly telemetry into one enterprise analytics command center.
              </p>
            </div>
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-ink-500 dark:text-ink-400 mb-3">
                Platform
              </h4>
              <ul className="space-y-2 text-sm text-ink-700 dark:text-ivory-200">
                <li><a href="#features" className="hover:text-champagne-500 transition-colors">AI Capabilities</a></li>
                <li><a href="#hybrid-rag" className="hover:text-champagne-500 transition-colors">Hybrid RAG Engine</a></li>
                <li><a href="#showcase" className="hover:text-champagne-500 transition-colors">Visual Analytics</a></li>
                <li><Link to="/dashboard" className="hover:text-champagne-500 transition-colors">Analytics Workspace</Link></li>
              </ul>
            </div>
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-ink-500 dark:text-ink-400 mb-3">
                Account
              </h4>
              <ul className="space-y-2 text-sm text-ink-700 dark:text-ivory-200">
                <li><Link to="/signin" className="hover:text-champagne-500 transition-colors">Sign In</Link></li>
                <li><Link to="/signup" className="hover:text-champagne-500 transition-colors">Create Account</Link></li>
                <li><a href="#how-it-works" className="hover:text-champagne-500 transition-colors">Architecture</a></li>
              </ul>
            </div>
          </div>
          <div className="mt-10 pt-6 border-t border-ink-900/10 dark:border-ivory-100/10 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-ink-500 dark:text-ink-400">
            <p>© {new Date().getFullYear()} InsightFlow AI. Built for agentic data intelligence.</p>
            <p>FastAPI • React • Groq • ChromaDB • Scikit-learn • Plotly</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
