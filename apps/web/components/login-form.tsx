"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api, ApiError, requestError } from "@/lib/api";
import { safeNext } from "@/lib/auth";
import { useAuth } from "@/components/auth-provider";
import { useMessages } from "@/components/locale-provider";
import { Button } from "@/components/ui/button";

export function LoginForm({ next, expired }: { next?: string; expired: boolean }) {
  const router = useRouter();
  const { me, loading, refresh } = useAuth();
  const { t: { login: t, errors: errorsT } } = useMessages();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (pending) return;
    setPending(true); setError(null);
    try {
      await api("/auth/login", { method: "POST", body: JSON.stringify({ username, password }) });
      setPassword("");
      if (!await refresh()) throw new ApiError("Session unavailable after sign-in", 503);
      router.replace(safeNext(next));
    } catch (failure) {
      setError(failure);
    } finally {
      setPassword("");
      setPending(false);
    }
  }

  if (!loading && me?.auth_mode === "off") {
    return <section className="panel mx-auto mt-10 max-w-lg p-8">
      <p className="eyebrow mb-3">{t.eyebrow}</p><h1 className="text-2xl font-semibold">{t.offTitle}</h1>
      <p className="mt-4 text-sm leading-7 text-slate-500">{t.offText}</p>
      <Button asChild className="mt-6"><Link href={safeNext(next)}>{t.action}</Link></Button>
    </section>;
  }

  const code = error instanceof ApiError ? error.code : undefined;
  const message = code === "invalid_credentials" ? t.invalid
    : code === "too_many_attempts" ? t.throttled
    : error != null ? requestError(error, errorsT) : null;

  return <section className="panel mx-auto mt-10 max-w-md p-8">
    <p className="eyebrow mb-3">{t.eyebrow}</p>
    <h1 className="text-2xl font-semibold">{t.title}</h1>
    <p className="mt-3 text-sm leading-7 text-slate-500">{t.text}</p>
    {expired && <p role="status" className="mt-4 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{t.expired}</p>}
    {me && me.auth_mode === "required" && <p className="mt-4 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900">{t.signedIn(me.user.display_name)}</p>}
    <form onSubmit={submit} className="mt-6 space-y-4">
      <div><label htmlFor="username" className="block text-sm font-medium">{t.username}</label>
        <input id="username" name="username" autoComplete="username" required maxLength={128} value={username}
          onChange={(event) => setUsername(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 p-3 text-sm" /></div>
      <div><label htmlFor="password" className="block text-sm font-medium">{t.password}</label>
        <input id="password" name="password" type="password" autoComplete="current-password" required maxLength={1024} value={password}
          onChange={(event) => setPassword(event.target.value)} className="mt-1 w-full rounded-lg border border-slate-300 p-3 text-sm" /></div>
      <div role="alert">{message && <p className="text-sm text-amber-800">{message}</p>}</div>
      <Button type="submit" disabled={pending || !username.trim() || !password} className="w-full">{pending ? t.pending : t.submit}</Button>
    </form>
  </section>;
}
