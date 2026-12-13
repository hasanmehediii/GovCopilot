"use client";

import { useEffect, useState } from "react";
import { api, requestError } from "@/lib/api";
import { auditSubjects, type AuditPage } from "@/lib/workspace";
import { workspaceMessages } from "@/lib/workspace-messages";
import { useMessages } from "@/components/locale-provider";
import { Button } from "@/components/ui/button";

export function AuditHistory() {
  const { locale, t: messages } = useMessages(); const w = workspaceMessages[locale]; const t = w.history;
  const [limit, setLimit] = useState(50);
  const [before, setBefore] = useState<number | null>(null);
  const [page, setPage] = useState<{ key: string; data?: AuditPage; error?: unknown } | null>(null);
  const [refresh, setRefresh] = useState(0);
  const key = `${limit}:${before ?? "newest"}:${refresh}`;
  useEffect(() => {
    const current = new AbortController(); const query = new URLSearchParams({ limit: String(limit) });
    if (before !== null) query.set("before", String(before));
    api<AuditPage>(`/audit/events?${query}`, { signal: current.signal }).then((data) => {
      if (!current.signal.aborted) setPage({ key, data });
    }).catch((error) => { if (!current.signal.aborted) setPage({ key, error }); });
    return () => current.abort();
  }, [before, limit, refresh, key]);
  const state = page?.key === key ? page : null;
  return <section className="panel mt-8 p-4 sm:p-6 workflow-content" aria-label={t.title}>
    <h2 className="text-xl font-semibold">{t.title}</h2><p className="mt-3 text-sm leading-7">{t.intro}</p>
    <div className="mt-4 flex flex-wrap items-end gap-3"><label>{t.limit}<select className="ml-2 rounded border p-3" value={limit} disabled={!state} onChange={(event) => { setLimit(Number(event.target.value)); setBefore(null); }}>{[10, 25, 50, 100].map((size) => <option key={size}>{size}</option>)}</select></label><Button variant="outline" disabled={!state} onClick={() => { setBefore(null); setRefresh((value) => value + 1); }}>{t.first}</Button><Button variant="outline" disabled={!state} onClick={() => setRefresh((value) => value + 1)}>{w.common.refresh}</Button></div>
    <p role="status" className="mt-3">{!state ? w.common.loading : state.data?.events.length === 0 ? t.empty : ""}</p>
    <div role="alert" className="mt-3 text-amber-800">{state?.error != null && <>{t.unavailable} {requestError(state.error, messages.errors)} <button className="min-h-11 underline" onClick={() => setRefresh((value) => value + 1)}>{w.common.retry}</button></>}</div>
    <ol className="mt-5 space-y-4">{state?.data?.events.map((event) => <li key={event.id} className="rounded border p-4"><h3 className="font-semibold">{t.id}: {event.id} · {t.action}: {event.action}</h3><p className="mt-2 text-sm">{w.common.time}: {new Date(event.created_at).toLocaleString(locale, { timeZone: "Asia/Dhaka" })}</p><dl className="mt-3 space-y-2">{auditSubjects(event.subjects).map(([name, value]) => <div key={name}><dt className="font-mono text-xs">{name}</dt><dd className="break-all text-sm">{value ?? w.common.unknown}</dd></div>)}</dl></li>)}</ol>
    {state?.data?.next_before != null && <Button className="mt-5" onClick={() => setBefore(state.data!.next_before)}>{t.next}</Button>}
  </section>;
}
