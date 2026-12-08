import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';

export function OAuthCallbackPage() {
  const navigate = useNavigate();
  const { completeOAuthLogin } = useAuth();
  const [error, setError] = useState('');

  useEffect(() => {
    const hash = window.location.hash.startsWith('#') ? window.location.hash.slice(1) : '';
    const params = new URLSearchParams(hash);
    const token = params.get('token');

    if (!token) {
      setError('Missing authentication token from Google OAuth callback.');
      return;
    }

    completeOAuthLogin(token)
      .then(() => {
        navigate('/dashboard', { replace: true });
      })
      .catch(() => {
        setError('Unable to verify Google OAuth session. Please sign in again.');
      });
  }, [completeOAuthLogin, navigate]);

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-plum-950 px-4">
      <div className="glass-card max-w-md w-full p-8 text-center space-y-4">
        {error ? (
          <>
            <p className="text-sm font-medium text-status-error">{error}</p>
            <button
              type="button"
              onClick={() => navigate('/signin', { replace: true })}
              className="brand-gradient-btn rounded-xl px-5 py-2.5 text-sm font-semibold"
            >
              Return to Sign In
            </button>
          </>
        ) : (
          <>
            <div className="mx-auto h-10 w-10 rounded-full border-2 border-plum-500/30 border-t-plum-500 animate-spin" />
            <p className="text-sm font-medium text-slate-600 dark:text-slate-300">
              Completing Google authentication...
            </p>
          </>
        )}
      </div>
    </div>
  );
}
