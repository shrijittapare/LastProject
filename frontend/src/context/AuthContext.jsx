import React, { createContext, useContext, useState, useCallback, useEffect } from 'react';
import { authAPI, setAuthToken, clearAuthToken } from '../services/api';

const AuthContext = createContext(null);

const STORAGE_KEY = 'chequeshield_auth';

function loadStoredAuth() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) return JSON.parse(raw);
  } catch (_) {}
  return null;
}

export function AuthProvider({ children }) {
  const [authState, setAuthState] = useState(() => {
    const stored = loadStoredAuth();
    if (stored?.token) {
      setAuthToken(stored.token);
      return stored;
    }
    return null;
  });

  const login = useCallback(async (username, password) => {
    const data = await authAPI.login(username, password);
    const newState = {
      token: data.access_token,
      userId: data.user_id,
      username: data.username,
      role: data.role,
      name: data.name,
      expiresAt: Date.now() + data.expires_in_seconds * 1000,
    };
    setAuthToken(data.access_token);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(newState));
    setAuthState(newState);
    return newState;
  }, []);

  const loginAsDemo = useCallback(async (role) => {
    const data = await authAPI.getDemoToken(role);
    const newState = {
      token: data.access_token,
      userId: data.user_id,
      username: data.username,
      role: data.role,
      name: data.name,
      expiresAt: Date.now() + data.expires_in_seconds * 1000,
    };
    setAuthToken(data.access_token);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(newState));
    setAuthState(newState);
    return newState;
  }, []);

  const logout = useCallback(() => {
    clearAuthToken();
    localStorage.removeItem(STORAGE_KEY);
    setAuthState(null);
  }, []);

  // Auto-logout when token expires
  useEffect(() => {
    if (!authState?.expiresAt) return;
    const ms = authState.expiresAt - Date.now();
    if (ms <= 0) { logout(); return; }
    const t = setTimeout(logout, ms);
    return () => clearTimeout(t);
  }, [authState?.expiresAt, logout]);

  const isAuthenticated = Boolean(authState?.token);

  const hasRole = useCallback((...roles) => {
    if (!authState) return false;
    if (authState.role === 'admin') return true;
    return roles.includes(authState.role);
  }, [authState]);

  return (
    <AuthContext.Provider value={{
      ...authState,
      isAuthenticated,
      login,
      loginAsDemo,
      logout,
      hasRole,
    }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>');
  return ctx;
}
