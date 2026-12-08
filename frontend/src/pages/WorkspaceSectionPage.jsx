import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Activity, ArrowLeft, Layers } from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { dashboardService } from '../services/dashboardService';
import { useProject } from '../context/ProjectContext';

export function WorkspaceSectionPage() {
  const { activeProjectId, projects } = useProject();
  const [filterProjectId, setFilterProjectId] = useState('');
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    dashboardService
      .getHistory()
      .then((data) => {
        if (active) setRecords(data || []);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [activeProjectId]);

  const visibleRecords = filterProjectId
    ? records.filter((r) => String(r.project_id) === filterProjectId)
    : records;

  return (
    <DashboardLayout
      title="Activity History"
      subtitle="Chronological audit trail across authentication, datasets, cleaning, RAG, ML, and reports"
    >
      <div className="space-y-6">
        <div className="glass-card p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-2 text-xs font-semibold text-plum-500 dark:text-champagne-400">
              <Layers className="h-4 w-4" />
              <span>Audit Ledger</span>
            </div>
            <h2 className="font-display text-xl font-bold text-slate-900 dark:text-white">Workspace Activity</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              All actions persisted in SQLite for your account.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <select
              value={filterProjectId}
              onChange={(e) => setFilterProjectId(e.target.value)}
              className="rounded-xl border border-slate-200 dark:border-white/10 bg-white dark:bg-plum-900 px-3 py-2 text-xs"
            >
              <option value="">All Projects</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-2 rounded-xl border border-slate-200 dark:border-white/10 px-4 py-2 text-xs font-semibold hover:border-plum-500/40 shrink-0"
            >
              <ArrowLeft className="h-4 w-4" />
              Back to Dashboard
            </Link>
          </div>
        </div>

        {loading ? (
          <div className="glass-card p-8 text-center text-sm text-slate-500">Loading activity history...</div>
        ) : visibleRecords.length === 0 ? (
          <div className="glass-card p-8 text-center text-sm text-slate-500">No activity records found.</div>
        ) : (
          <div className="glass-card p-6 space-y-3">
            {visibleRecords.map((item) => (
              <div
                key={item.id}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-xl border border-slate-200/70 dark:border-white/10 p-3.5"
              >
                <div className="flex items-start gap-3">
                  <Activity className="h-4 w-4 text-plum-500 mt-0.5 shrink-0" />
                  <div>
                    <p className="text-sm font-semibold text-slate-900 dark:text-white">{item.action}</p>
                    {item.detail && <p className="text-xs text-slate-500 dark:text-slate-400">{item.detail}</p>}
                  </div>
                </div>
                <span className="text-xs text-slate-400 shrink-0">
                  {new Date(item.created_at).toLocaleString()}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
