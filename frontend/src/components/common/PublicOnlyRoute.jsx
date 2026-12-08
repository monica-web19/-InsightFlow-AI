import { Navigate } from 'react-router-dom';
import { useAuth } from '../../hooks/useAuth';

export function PublicOnlyRoute({ children }) {
  const { isAuthenticated, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-plum-950">
        <div className="h-10 w-10 rounded-full border-2 border-plum-500/30 border-t-plum-500 animate-spin" />
      </div>
    );
  }

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  return children;
}
