"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { api, ApiError, requestError } from "@/lib/api";
import { AUTH_REQUIRED_EVENT, canSee, loginHref, type AuthMe } from "@/lib/auth";
import { useMessages } from "@/components/locale-provider";
import { Button } from "@/components/ui/button";

type AuthState = {
  me: AuthMe | null;
  loading: boolean;
  error: unknown;
  refresh: () => Promise<AuthMe | null>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthState>({
  me: null, loading: true, error: null, refresh: async () => null, logout: async () => {},
});

/** Session state from GET /api/auth/me. The API enforces access; this only guides the UI. */
export function AuthProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [me, setMe] = useState<AuthMe | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const controller = useRef<AbortController | null>(null);

  const toLogin = useCallback((reason?: string) => {
    if (window.location.pathname === "/login") return;
    router.replace(loginHref(window.location.pathname + window.location.search, reason));
  }, [router]);

  // Ask the API who is signed in. State changes only inside promise callbacks.
  const check = useCallback(() => {
    controller.current?.abort();
    const current = new AbortController();
    controller.current = current;
    return api<AuthMe>("/auth/me", { signal: current.signal }).then(
    (result) => { if (!current.signal.aborted) { setMe(result); setError(null); } return current.signal.aborted ? null : result; },
    (error: unknown) => {
      if (current.signal.aborted) return null;
      setMe(null);
      setError(error);
      if (error instanceof ApiError && error.status === 401) toLogin(error.code);
      return null;
    },
  ).finally(() => { if (!current.signal.aborted) setLoading(false); });
  }, [toLogin]);

  const refresh = useCallback(() => check(), [check]);

  const logout = useCallback(async () => {
    await api("/auth/logout", { method: "POST" });
    controller.current?.abort();
    setMe(null);
    // Discard mounted sensitive data and cached client routes only after logout succeeds.
    window.location.replace("/login");
  }, []);

  // On first load and whenever the page changes while signed out (e.g. after login).
  useEffect(() => { void check(); return () => controller.current?.abort(); }, [check, pathname]);

  useEffect(() => {
    function required(event: Event) {
      controller.current?.abort();
      setMe(null);
      toLogin((event as CustomEvent<{ code?: string }>).detail?.code);
    }
    window.addEventListener(AUTH_REQUIRED_EVENT, required);
    return () => window.removeEventListener(AUTH_REQUIRED_EVENT, required);
  }, [toLogin]);

  return <AuthContext value={{ me, loading, error, refresh, logout }}>{children}</AuthContext>;
}

/** One page guard, using Akram's session provider; backend permissions remain authoritative. */
export function WorkspaceAccess({ children }: { children: ReactNode }) {
  const { me, loading, error, refresh } = useAuth();
  const { t } = useMessages();
  const pathname = usePathname();
  if (pathname === "/login" || pathname === "/" || pathname === "/docs" || pathname.startsWith("/docs/")) return children;
  if (loading) return <p role="status">{t.auth.checking}</p>;
  if (!me) return <section role="alert" className="panel p-6"><p>{error ? requestError(error, t.errors) : t.errors.signIn}</p><Button className="mt-4" onClick={() => void refresh()}>{t.auth.retry}</Button></section>;
  if (!canSee(pathname, me)) return <section role="alert" className="panel p-6"><h1>{t.errors.forbidden}</h1><p className="mt-3">{t.auth.denied}</p><Link className="mt-4 inline-block py-3 underline" href="/dashboard">{t.notFound.back}</Link></section>;
  return children;
}

export function useAuth() {
  return useContext(AuthContext);
}
