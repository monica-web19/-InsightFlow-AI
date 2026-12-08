import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../../hooks/useAuth';

export function ProtectedRoute({ children }) {
  const { isAuthenticated, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-plum-950">
        <div className="flex flex-col items-center gap-4">
          <div className="h-11 w-11 rounded-full border-2 border-plum-500/30 border-t-plum-500 animate-spin" />
          <p className="text-sm font-medium text-slate-500 dark:text-slate-400">
            Verifying InsightFlow session...
          </p>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/signin" state={{ from: location }} replace />;
  }

  return children;
}
