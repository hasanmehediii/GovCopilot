"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { api, ApiError, requestError } from "@/lib/api";
import { canOpen, loginPath, type Identity } from "@/lib/auth";
import { useMessages } from "@/components/locale-provider";
import { Button } from "@/components/ui/button";

type Session = { status: "loading" } | { status: "ready"; identity: Identity }
  | { status: "anonymous"; expired: boolean } | { status: "error"; error: unknown };
type Auth = { session: Session; refresh: () => Promise<boolean>; logout: () => Promise<void> };
const Context = createContext<Auth | null>(null);

async function readSession(signal: AbortSignal): Promise<Session> {
  try {
    const identity = await api<Identity>("/auth/me", { signal });
    if (!identity || !["off", "required"].includes(identity.auth_mode) || !identity.user || !Array.isArray(identity.user.roles)) {
      throw new ApiError("Invalid identity response", 200);
    }
    return { status: "ready", identity };
  } catch (error) {
    return error instanceof ApiError && error.status === 401
      ? { status: "anonymous", expired: error.code === "session_expired" }
      : { status: "error", error };
  }
}

export function useAuth() {
  const value = useContext(Context);
  if (!value) throw new Error("AuthProvider required");
  return value;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session>({ status: "loading" });
  const controller = useRef<AbortController | null>(null);
  const refresh = useCallback(async () => {
    controller.current?.abort();
    const current = new AbortController();
    controller.current = current;
    const result = await readSession(current.signal);
    if (current.signal.aborted) return false;
    setSession(result);
    return result.status === "ready";
  }, []);

  useEffect(() => {
    const initial = new AbortController();
    controller.current = initial;
    void readSession(initial.signal).then((result) => { if (!initial.signal.aborted) setSession(result); });
    const required = (event: Event) => {
      controller.current?.abort();
      setSession({ status: "anonymous", expired: (event as CustomEvent<ApiError>).detail?.code === "session_expired" });
    };
    const visible = () => { if (document.visibilityState === "visible") void refresh(); };
    window.addEventListener("govcopilot-session-required", required);
    document.addEventListener("visibilitychange", visible);
    return () => {
      controller.current?.abort();
      window.removeEventListener("govcopilot-session-required", required);
      document.removeEventListener("visibilitychange", visible);
    };
  }, [refresh]);

  async function logout() {
    await api<void>("/auth/logout", { method: "POST" });
    controller.current?.abort();
    setSession({ status: "anonymous", expired: false });
    // A full navigation also discards mounted workspace data and cached client routes.
    window.location.replace("/login");
  }
  return <Context value={{ session, refresh, logout }}>{children}</Context>;
}

export function AuthControls() {
  const { session, logout } = useAuth();
  const { t } = useMessages();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  if (session.status !== "ready" || session.identity.auth_mode === "off") return null;
  return <div className="flex min-w-0 flex-wrap items-center gap-2 text-xs">
    <span className="max-w-44 break-words">{session.identity.user.display_name}</span>
    <button type="button" disabled={pending} className="min-h-11 font-semibold text-emerald-800 underline" onClick={async () => {
      setPending(true); setError(null);
      try { await logout(); } catch (error) { setError(error); setPending(false); }
    }}>{pending ? t.auth.signingOut : t.auth.signOut}</button>
    <span role="alert">{error != null && requestError(error, t.errors)}</span>
  </div>;
}

export function WorkspaceAccess({ children }: { children: ReactNode }) {
  const { session, refresh } = useAuth();
  const { t } = useMessages();
  const pathname = usePathname();
  const router = useRouter();
  const publicPage = pathname === "/login" || pathname === "/docs" || pathname === "/";
  useEffect(() => {
    if (!publicPage && session.status === "anonymous") {
      router.replace(loginPath(`${window.location.pathname}${window.location.search}${window.location.hash}`, session.expired));
    }
  }, [pathname, publicPage, session, router]);
  if (publicPage) return children;
  if (session.status === "loading") return <p role="status">{t.auth.checking}</p>;
  if (session.status === "error") return <section role="alert" className="panel p-6">
    <p>{requestError(session.error, t.errors)}</p><Button className="mt-4" onClick={() => void refresh()}>{t.auth.retry}</Button>
  </section>;
  if (session.status === "anonymous") return <p role="status">{session.expired ? t.auth.expired : t.errors.unauthenticated}</p>;
  if (!canOpen(pathname, session.identity)) return <section className="panel p-6" role="alert">
    <h1 className="font-semibold">{t.errors.forbidden}</h1><p className="mt-3">{t.auth.denied}</p>
    <Link href="/dashboard" className="mt-4 inline-block min-h-11 text-emerald-800 underline">{t.notFound.back}</Link>
  </section>;
  return children;
}
