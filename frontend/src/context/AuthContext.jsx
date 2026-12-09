import { createContext, useCallback, useEffect, useState } from 'react';
import { clearStoredToken, getStoredToken, setStoredToken } from '../services/api';
import { authService } from '../services/authService';

export const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const hydrateUser = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }

    try {
      const profile = await authService.getMe();
      setUser(profile);
    } catch {
      clearStoredToken();
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    hydrateUser();
  }, [hydrateUser]);

  const activateSession = useCallback((data, rememberMe = false) => {
    if (!data?.access_token || !data?.user) {
      throw new Error('Unexpected authentication response. Verify VITE_API_BASE_URL points to the FastAPI backend.');
    }
    setStoredToken(data.access_token, rememberMe);
    setUser(data.user);
    return data.user;
  }, []);

  const signUp = useCallback(async (payload, { deferSession = false } = {}) => {
    const data = await authService.signUp(payload);
    if (!data?.access_token || !data?.user) {
      throw new Error('Unexpected registration response. Verify VITE_API_BASE_URL points to the FastAPI backend.');
    }
    if (deferSession) {
      return data;
    }
    return activateSession(data, false);
  }, [activateSession]);

  const signIn = useCallback(async (payload) => {
    const data = await authService.signIn(payload);
    return activateSession(data, Boolean(payload.remember_me));
  }, [activateSession]);

  const signOut = useCallback(async () => {
    try {
      if (getStoredToken()) {
        await authService.logout();
      }
    } catch {
      // Clear local session regardless of network errors
    } finally {
      clearStoredToken();
      setUser(null);
    }
  }, []);

  const updateProfile = useCallback(async (payload) => {
    const updated = await authService.updateMe(payload);
    setUser(updated);
    return updated;
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        isAuthenticated: Boolean(user),
        signUp,
        signIn,
        signOut,
        activateSession,
        refreshUser: hydrateUser,
        updateProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
