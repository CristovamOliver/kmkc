import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import {
  clearStoredTokens,
  getStoredTokens,
  setStoredTokens,
} from "../services/apiClient";
import { authService } from "../services/authService";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadSession = useCallback(async () => {
    const { accessToken } = getStoredTokens();
    if (!accessToken) {
      setLoading(false);
      return;
    }
    try {
      const me = await authService.getMe();
      setUser(me);
    } catch {
      clearStoredTokens();
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSession();
    const onUnauthorized = () => {
      clearStoredTokens();
      setUser(null);
    };
    window.addEventListener("kmkc:unauthorized", onUnauthorized);
    return () => window.removeEventListener("kmkc:unauthorized", onUnauthorized);
  }, [loadSession]);

  const login = useCallback(async ({ username, password, rememberMe }) => {
    const data = await authService.login({ username, password, rememberMe });
    setStoredTokens({
      accessToken: data.access_token,
      refreshToken: data.refresh_token,
      rememberMe,
    });
    setUser(data.user);
    return data.user;
  }, []);

  const logout = useCallback(async () => {
    const { refreshToken } = getStoredTokens();
    try {
      await authService.logout(refreshToken);
    } catch {
      // Clear local session even if token was already revoked
    } finally {
      clearStoredTokens();
      setUser(null);
    }
  }, []);

  const hasPermission = useCallback(
    (code) => {
      if (!user) return false;
      return user.permissions?.includes(code) || false;
    },
    [user]
  );

  const changePassword = useCallback(async ({ currentPassword, newPassword }) => {
    const { refreshToken } = getStoredTokens();
    const updatedUser = await authService.changePassword({
      currentPassword,
      newPassword,
      currentRefreshToken: refreshToken || null,
    });
    setUser(updatedUser);
    return updatedUser;
  }, []);

  const value = useMemo(
    () => ({
      user,
      loading,
      isAuthenticated: Boolean(user),
      login,
      logout,
      changePassword,
      hasPermission,
    }),
    [user, loading, login, logout, changePassword, hasPermission]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth deve ser utilizado dentro de AuthProvider.");
  return ctx;
}
