"use client";

import { useCallback, useEffect, useState } from "react";
import { api, ApiError, requestError } from "@/lib/api";
import { formatNumber } from "@/lib/i18n";
import { canSee } from "@/lib/auth";
import { useAuth } from "@/components/auth-provider";
import { useMessages } from "@/components/locale-provider";
import { Button } from "@/components/ui/button";
import { auditSubjects } from "@/lib/workspace";

type AuditEvent = { id: number; created_at: string; action: string; subjects: Record<string, unknown> };
type Page = { events: AuditEvent[]; next_before: number | null };
const PAGE_SIZE = 25;

/** Operator event history (GET /api/audit/events): identifiers only, newest first. */
export function AuditEvents() {
  const { me, loading } = useAuth();
  const { locale, t: { auditEvents: t, errors: errorsT } } = useMessages();
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [next, setNext] = useState<number | null>(null);
  const [pending, setPending] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const allowed = canSee("/audit", me);

  // Fetch a page; state changes only in the promise callbacks (also when called from an effect).
  const fetchPage = useCallback((before: number | null) => {
    const query = new URLSearchParams({ limit: String(PAGE_SIZE) });
    if (before != null) query.set("before", String(before));
    return api<Page>(`/audit/events?${query}`).then(
      (page) => {
        setError(null);
        setEvents((current) => before == null ? page.events : [...current, ...page.events]);
        setNext(page.next_before);
      },
      (failure: unknown) => setError(failure),
    ).finally(() => setPending(false));
  }, []);

  function load(before: number | null) {
    setPending(true);
    void fetchPage(before);
  }

  useEffect(() => { if (!loading && allowed) void fetchPage(null); }, [loading, allowed, fetchPage]);

  const forbidden = !allowed || (error instanceof ApiError && error.status === 403);
  const time = (value: string) => new Date(value).toLocaleString(locale === "bn" ? "bn-BD" : "en-GB", { timeZone: "Asia/Dhaka" });

  return <section className="panel mt-8 p-6">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><h2 className="font-semibold">{t.title}</h2><p className="mt-2 max-w-3xl text-sm leading-7 text-slate-500">{t.intro}</p></div>
      {!forbidden && <Button variant="outline" onClick={() => load(null)} disabled={pending}>{t.refresh}</Button>}
    </div>
    {forbidden ? <p className="mt-5 rounded-lg bg-amber-50 p-4 text-sm text-amber-900">{t.operatorOnly}</p> : <>
      <div role="alert">{error != null && <p className="mt-4 text-sm text-amber-800">{requestError(error, errorsT)}</p>}</div>
      {events.length === 0 && !pending && error == null && <p className="mt-5 text-sm text-slate-500">{t.empty}</p>}
      {events.length > 0 && <div className="mt-5 overflow-x-auto">
        <table className="w-full min-w-[640px] text-left text-sm">
          <caption className="sr-only">{t.title}</caption>
          <thead className="border-b border-slate-200 text-xs text-slate-500"><tr>
            <th scope="col" className="py-2 pr-4 font-semibold">{t.columns.id}</th>
            <th scope="col" className="py-2 pr-4 font-semibold">{t.columns.time}</th>
            <th scope="col" className="py-2 pr-4 font-semibold">{t.columns.action}</th>
            <th scope="col" className="py-2 font-semibold">{t.columns.subjects}</th>
          </tr></thead>
          <tbody>{events.map((event) => <tr key={event.id} className="border-b border-slate-100 align-top">
            <td className="py-2 pr-4 font-mono text-xs text-slate-500">{formatNumber(locale, event.id)}</td>
            <td className="py-2 pr-4 whitespace-nowrap">{time(event.created_at)}</td>
            <td className="py-2 pr-4"><span className="font-medium">{t.actions[event.action] ?? event.action}</span>
              {t.actions[event.action] && <span className="block font-mono text-xs text-slate-400">{event.action}</span>}</td>
            <td className="py-2"><div className="flex flex-wrap gap-1">{auditSubjects(event.subjects as Record<string, string | number | null>).map(([key, value]) =>
              <span key={key} className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs text-slate-700">{key}: {String(value)}</span>)}
              {Object.keys(event.subjects).length === 0 && <span className="text-xs text-slate-400">—</span>}</div></td>
          </tr>)}</tbody>
        </table>
      </div>}
      <p role="status" className="mt-3 text-xs text-slate-500">{events.length > 0 && t.shown(formatNumber(locale, events.length))}</p>
      {next != null && <Button className="mt-3" variant="outline" disabled={pending} onClick={() => load(next)}>{pending ? t.pending : t.loadMore}</Button>}
      {pending && next == null && events.length === 0 && <p className="mt-3 text-sm text-slate-500">{t.pending}</p>}
    </>}
  </section>;
}
