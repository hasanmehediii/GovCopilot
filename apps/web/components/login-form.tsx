"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api, requestError } from "@/lib/api";
import { useAuth } from "@/components/auth-provider";
import { useMessages } from "@/components/locale-provider";
import { Button } from "@/components/ui/button";

export function LoginForm({ next, expired }: { next: string; expired: boolean }) {
  const { session, refresh } = useAuth();
  const { t } = useMessages();
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const form = event.currentTarget;
    const body = new FormData(form);
    setPending(true); setError(null);
    try {
      await api("/auth/login", { method: "POST", body: JSON.stringify({ username: body.get("username"), password: body.get("password") }) });
      form.reset();
      if (await refresh()) { router.replace(next); router.refresh(); }
    } catch (error) {
      setError(error);
      const password = form.elements.namedItem("password") as HTMLInputElement | null;
      if (password) password.value = "";
    } finally { setPending(false); }
  }
  return <section className="panel mx-auto mt-10 max-w-lg p-5 sm:p-8">
    <h1 className="text-2xl font-semibold">{t.auth.title}</h1>
    <p className="mt-3 text-sm leading-7 text-slate-500">{t.auth.intro}</p>
    <div role="status" className="mt-4 text-sm">{session.status === "anonymous" && (expired || session.expired) ? t.auth.expired : ""}</div>
    {session.status === "loading" && <p role="status">{t.auth.checking}</p>}
    {session.status === "error" && <div role="alert" className="mt-4 text-sm text-amber-800">
      {requestError(session.error, t.errors)} <button type="button" className="min-h-11 underline" onClick={() => void refresh()}>{t.auth.retry}</button>
    </div>}
    {session.status === "ready" ? <div className="mt-5">
      <p role="status">{session.identity.auth_mode === "off" ? t.auth.off : `${t.auth.signedIn}: ${session.identity.user.display_name}`}</p>
      <Link className="mt-4 inline-block min-h-11 text-emerald-800 underline" href={next}>{t.auth.continue}</Link>
    </div> : session.status === "anonymous" && <form onSubmit={submit} className="mt-5 space-y-4" aria-busy={pending}>
      <label className="block text-sm font-semibold">{t.auth.username}<input name="username" autoComplete="username" required maxLength={128} disabled={pending} className="mt-2 block w-full rounded-lg border border-slate-300 p-3" /></label>
      <label className="block text-sm font-semibold">{t.auth.password}<input name="password" type="password" autoComplete="current-password" required maxLength={1024} disabled={pending} className="mt-2 block w-full rounded-lg border border-slate-300 p-3" /></label>
      <Button type="submit" disabled={pending}>{pending ? t.auth.signingIn : t.auth.signIn}</Button>
    </form>}
    <div role="alert" className="mt-4 text-sm text-amber-800">{error != null && requestError(error, t.errors, t.auth.errors)}</div>
  </section>;
}
