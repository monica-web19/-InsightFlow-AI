import { Link } from 'react-router-dom';

export function BrandLogo({ to = '/', size = 'md', showTagline = false }) {
  const iconSize = size === 'sm' ? 'h-8 w-8' : size === 'lg' ? 'h-11 w-11' : 'h-9 w-9';
  const textSize = size === 'sm' ? 'text-lg' : size === 'lg' ? 'text-2xl' : 'text-xl';

  return (
    <Link to={to} className="inline-flex items-center gap-3 group focus:outline-none">
      <div
        className={`${iconSize} relative flex items-center justify-center rounded-xl bg-plum-900 border border-champagne-400/50 shadow-sm transition-transform duration-200 group-hover:scale-105`}
      >
        <svg viewBox="0 0 32 32" className="h-5 w-5" fill="none" aria-hidden="true">
          <path
            d="M6 22L12.5 14.5L17.5 18.5L26 8"
            stroke="#D6AE72"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <circle cx="26" cy="8" r="2.5" fill="#D6AE72" />
          <circle cx="12.5" cy="14.5" r="2" fill="#B895BD" />
          <circle cx="17.5" cy="18.5" r="2" fill="#F6F0E8" />
        </svg>
      </div>
      <div className="flex flex-col leading-tight">
        <span className={`font-display font-bold tracking-tight ${textSize} text-ink-900 dark:text-ivory-100`}>
          InsightFlow <span className="text-champagne-500 dark:text-champagne-400">AI</span>
        </span>
        {showTagline && (
          <span className="text-[11px] font-medium tracking-wide text-ink-500 dark:text-ink-400">
            Agentic Data Analyst
          </span>
        )}
      </div>
    </Link>
  );
}
