import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiClient, AuthUser, setUnauthorizedHandler } from "../api/client";
import { UILanguage } from "../i18n/translations";

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  uiLang: UILanguage;
  setUiLang: (lang: UILanguage) => void;
  refreshUser: () => Promise<void>;
  setUser: (user: AuthUser | null) => void;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [uiLang, setUiLang] = useState<UILanguage>("en");

  const refreshUser = useCallback(async () => {
    try {
      const me = await apiClient.me();
      setUser(me);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setUser(null);
    });
    void refreshUser();
    return () => {
      setUnauthorizedHandler(null);
    };
  }, [refreshUser]);

  const logout = useCallback(async () => {
    try {
      await apiClient.logout();
    } finally {
      setUser(null);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, loading, uiLang, setUiLang, refreshUser, setUser, logout }}
    >
      <div dir={uiLang === "ur" ? "rtl" : "ltr"} className="min-h-screen flex flex-col">
        {children}
      </div>
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
