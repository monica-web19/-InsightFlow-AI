import { Moon, Sun } from 'lucide-react';
import { useTheme } from '../../hooks/useTheme';

export function ThemeToggle({ className = '' }) {
  const { isDark, toggleTheme } = useTheme();

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
      title={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
      className={`inline-flex items-center gap-2 rounded-xl border border-ink-900/15 dark:border-ivory-100/15 bg-ivory-50 dark:bg-plum-850 px-3 py-2 text-xs font-medium text-ink-900 dark:text-ivory-100 hover:border-champagne-400 transition-colors duration-150 ${className}`}
    >
      {isDark ? (
        <>
          <Sun className="h-4 w-4 text-champagne-400" />
          <span className="hidden sm:inline">Light</span>
        </>
      ) : (
        <>
          <Moon className="h-4 w-4 text-plum-500" />
          <span className="hidden sm:inline">Dark</span>
        </>
      )}
    </button>
  );
}
