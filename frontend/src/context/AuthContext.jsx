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

  const signUp = useCallback(async (payload) => {
    const data = await authService.signUp(payload);
    setStoredToken(data.access_token, false);
    setUser(data.user);
    return data.user;
  }, []);

  const signIn = useCallback(async (payload) => {
    const data = await authService.signIn(payload);
    setStoredToken(data.access_token, Boolean(payload.remember_me));
    setUser(data.user);
    return data.user;
  }, []);

  const completeOAuthLogin = useCallback(async (token) => {
    setStoredToken(token, true);
    const profile = await authService.getMe();
    setUser(profile);
    return profile;
  }, []);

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
        completeOAuthLogin,
        refreshUser: hydrateUser,
        updateProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
