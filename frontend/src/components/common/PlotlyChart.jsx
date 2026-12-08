import { useCallback, useEffect, useRef, useState } from 'react';
import { useTheme } from '../../hooks/useTheme';

let plotlyPromise = null;
function loadPlotly() {
  if (!plotlyPromise) {
    plotlyPromise = import('plotly.js-dist-min').then((mod) => mod.default || mod);
  }
  return plotlyPromise;
}

const PLUM_CHAMPAGNE_COLORWAY = ['#D6AE72', '#704477', '#397C60', '#94679B', '#C4944E', '#C65B65'];

export function PlotlyChart({ data, layout = {}, config = {}, className = 'w-full h-72', chartRef = null }) {
  const internalRef = useRef(null);
  const { isDark } = useTheme();
  const [ready, setReady] = useState(false);
  const [renderError, setRenderError] = useState('');

  const setRefs = useCallback(
    (node) => {
      internalRef.current = node;
      if (typeof chartRef === 'function') {
        chartRef(node);
      } else if (chartRef && typeof chartRef === 'object') {
        chartRef.current = node;
      }
    },
    [chartRef],
  );

  useEffect(() => {
    let active = true;
    const el = internalRef.current;
    if (!el) return undefined;

    if (!Array.isArray(data) || data.length === 0) {
      setReady(true);
      setRenderError('No data available for this chart.');
      return undefined;
    }

    setRenderError('');
    let handleResize = null;

    loadPlotly()
      .then((Plotly) => {
        if (!active || !internalRef.current) return;

        const textColor = isDark ? '#F6F0E8' : '#29212D';
        const mutedColor = isDark ? '#A199A7' : '#817887';
        const gridColor = isDark ? 'rgba(246, 240, 232, 0.09)' : 'rgba(41, 33, 45, 0.08)';

        const mergedLayout = {
          paper_bgcolor: 'rgba(0,0,0,0)',
          plot_bgcolor: 'rgba(0,0,0,0)',
          colorway: PLUM_CHAMPAGNE_COLORWAY,
          font: {
            family: 'Inter, system-ui, sans-serif',
            color: textColor,
            size: 12,
          },
          margin: { t: 36, r: 20, b: 48, l: 52 },
          xaxis: {
            gridcolor: gridColor,
            zerolinecolor: gridColor,
            tickfont: { color: mutedColor },
            titlefont: { color: textColor },
            automargin: true,
            ...(layout.xaxis || {}),
          },
          yaxis: {
            gridcolor: gridColor,
            zerolinecolor: gridColor,
            tickfont: { color: mutedColor },
            titlefont: { color: textColor },
            automargin: true,
            ...(layout.yaxis || {}),
          },
          legend: {
            orientation: 'h',
            y: -0.22,
            x: 0,
            font: { color: textColor, size: 11 },
            ...(layout.legend || {}),
          },
          hoverlabel: {
            bgcolor: '#21152B',
            bordercolor: '#D6AE72',
            font: { color: '#F6F0E8', family: 'Inter, sans-serif', size: 12 },
          },
          ...layout,
          ...(layout.xaxis
            ? {
                xaxis: {
                  gridcolor: gridColor,
                  zerolinecolor: gridColor,
                  tickfont: { color: mutedColor },
                  automargin: true,
                  ...layout.xaxis,
                },
              }
            : {}),
          ...(layout.yaxis
            ? {
                yaxis: {
                  gridcolor: gridColor,
                  zerolinecolor: gridColor,
                  tickfont: { color: mutedColor },
                  automargin: true,
                  ...layout.yaxis,
                },
              }
            : {}),
        };

        const mergedConfig = {
          responsive: true,
          displayModeBar: false,
          ...config,
        };

        try {
          Plotly.react(internalRef.current, data, mergedLayout, mergedConfig);
          setReady(true);
        } catch (err) {
          setReady(true);
          setRenderError(err?.message || 'Failed to render chart.');
          return;
        }

        handleResize = () => {
          if (internalRef.current) {
            Plotly.Plots.resize(internalRef.current);
          }
        };
        window.addEventListener('resize', handleResize);
      })
      .catch((err) => {
        if (!active) return;
        setReady(true);
        setRenderError(err?.message || 'Failed to load charting engine.');
      });

    return () => {
      active = false;
      if (handleResize) {
        window.removeEventListener('resize', handleResize);
      }
    };
  }, [data, layout, config, isDark]);

  useEffect(() => {
    const el = internalRef.current;
    return () => {
      if (el) {
        loadPlotly().then((Plotly) => Plotly.purge(el)).catch(() => {});
      }
    };
  }, []);

  return (
    <div className={`relative ${className}`}>
      {!ready && !renderError && (
        <div className="absolute inset-0 flex items-center justify-center rounded-xl bg-ivory-200/40 dark:bg-plum-900/40 text-xs text-ink-500 dark:text-ink-400">
          Loading visualization...
        </div>
      )}
      {renderError && (
        <div className="absolute inset-0 flex items-center justify-center rounded-xl border border-dashed border-slate-300 dark:border-white/10 bg-ivory-200/30 dark:bg-plum-900/30 px-4 text-center text-xs text-ink-500 dark:text-ink-400">
          {renderError}
        </div>
      )}
      <div ref={setRefs} className="w-full h-full" />
    </div>
  );
}
