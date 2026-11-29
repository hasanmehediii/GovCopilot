"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import { AUTH_REQUIRED_EVENT, loginHref, type AuthMe } from "@/lib/auth";

type AuthState = {
  me: AuthMe | null;
  loading: boolean;
  refresh: () => Promise<AuthMe | null>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthState>({
  me: null, loading: true, refresh: async () => null, logout: async () => {},
});

/** Session state from GET /api/auth/me. The API enforces access; this only guides the UI. */
export function AuthProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [me, setMe] = useState<AuthMe | null>(null);
  const [loading, setLoading] = useState(true);

  const toLogin = useCallback((reason?: string) => {
    if (window.location.pathname === "/login") return;
    router.replace(loginHref(window.location.pathname + window.location.search, reason));
  }, [router]);

  // Ask the API who is signed in. State changes only inside promise callbacks.
  const check = useCallback(() => api<AuthMe>("/auth/me").then(
    (result) => { setMe(result); return result; },
    (error: unknown) => {
      setMe(null);
      if (error instanceof ApiError && error.status === 401) toLogin(error.code);
      return null;
    },
  ).finally(() => setLoading(false)), [toLogin]);

  const refresh = useCallback(() => check(), [check]);

  const logout = useCallback(async () => {
    try { await api("/auth/logout", { method: "POST" }); } catch { /* the session ends anyway */ }
    setMe(null);
    router.replace("/login");
  }, [router]);

  // On first load and whenever the page changes while signed out (e.g. after login).
  useEffect(() => { void check(); }, [check, pathname]);

  useEffect(() => {
    function required(event: Event) {
      setMe(null);
      toLogin((event as CustomEvent<{ code?: string }>).detail?.code);
    }
    window.addEventListener(AUTH_REQUIRED_EVENT, required);
    return () => window.removeEventListener(AUTH_REQUIRED_EVENT, required);
  }, [toLogin]);

  return <AuthContext value={{ me, loading, refresh, logout }}>{children}</AuthContext>;
}

export function useAuth() {
  return useContext(AuthContext);
}
