"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, ApiError, requestError } from "@/lib/api";
import { selectedVersion, versionPath, type DocumentVersion } from "@/lib/workspace";
import { workspaceMessages } from "@/lib/workspace-messages";
import { useMessages } from "@/components/locale-provider";
import { Button } from "@/components/ui/button";
import { SourceViewer, type SourceSelection } from "@/components/source-viewer";

type ReviewCandidate = Pick<DocumentVersion, "document_id" | "version" | "title" | "publisher" | "has_page_text"> & { previous_version: string | null };

export function SourceReview() {
  const { locale, t: messages } = useMessages();
  const w = workspaceMessages[locale]; const t = w.versions;
  const [queue, setQueue] = useState<ReviewCandidate[] | null>(null);
  const [queueError, setQueueError] = useState<unknown>(null);
  const [refresh, setRefresh] = useState(0);
  const [selected, setSelected] = useState<DocumentVersion | null>(null);
  const [versions, setVersions] = useState<DocumentVersion[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [mutationError, setMutationError] = useState<unknown>(null);
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [source, setSource] = useState<SourceSelection | null>(null);
  const trigger = useRef<HTMLButtonElement | null>(null);
  const controller = useRef<AbortController | null>(null);
  useEffect(() => () => controller.current?.abort(), []);
  useEffect(() => {
    const current = new AbortController();
    api<{ versions: ReviewCandidate[] }>("/versions/review?limit=500", { signal: current.signal })
      .then((data) => { if (!current.signal.aborted) { setQueue(data.versions); setQueueError(null); } })
      .catch((error) => { if (!current.signal.aborted) setQueueError(error); });
    return () => current.abort();
  }, [refresh]);
  async function inspect(documentId: string, version?: Pick<DocumentVersion, "version">) {
    controller.current?.abort(); const current = new AbortController(); controller.current = current;
    setLoading(true); setError(null); setSelected(null); setVersions(null); setSource(null);
    try {
      const data = await api<{ versions: DocumentVersion[] }>(`/documents/${encodeURIComponent(documentId)}/versions`, { signal: current.signal });
      const selected = selectedVersion(data.versions, version?.version);
      if (version && !selected) throw new ApiError("Selected edition unavailable", 404, undefined, [], "version_not_found");
      if (!current.signal.aborted) { setVersions(data.versions); setSelected(selected); }
    } catch (error) { if (!current.signal.aborted) setError(error); }
    finally { if (!current.signal.aborted) setLoading(false); }
  }
  async function review(action: "publish" | "reject") {
    if (!selected || busy || loading || selected.status !== "pending" || (action === "publish" && !selected.has_page_text)) return;
    const item = selected;
    if (!window.confirm(`${action === "publish" ? t.confirmPublish : t.confirmReject}\n${item.document_id}\n${item.version}`)) return;
    setBusy(true); setMutationError(null); setNotice("");
    try {
      const result = await api<DocumentVersion>(`${versionPath(item.document_id, item.version)}/${action}`, { method: "POST" });
      setNotice(`${w.common.success} ${result.document_id} · ${t[result.status]}`);
      setRefresh((value) => value + 1); await inspect(item.document_id, result);
    } catch (error) { setMutationError(error); await inspect(item.document_id, item); }
    finally { setBusy(false); }
  }
  function open(item: DocumentVersion, button: HTMLButtonElement) {
    trigger.current = button;
    setSource({ documentId: item.document_id, title: item.title ?? item.document_id, page: 1,
      pdfSha256: item.version, exactVersion: true, officialUrl: item.original_url ?? undefined });
  }
  function lookup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!busy && !loading) void inspect(String(new FormData(event.currentTarget).get("document")));
  }
  function metadata(item: DocumentVersion) {
    const time = (value: number | null) => value ? new Date(value * 1000).toLocaleString(locale, { timeZone: "Asia/Dhaka" }) : w.common.unknown;
    return <dl className="mt-3 space-y-2 text-sm">{[
      [t.document, item.document_id], [t.documentTitle, item.title], [t.status, t[item.status]], [t.version, item.version], [t.source, item.source], [t.publisher, item.publisher], [t.issuer, item.issuer],
      [t.retrieved, time(item.retrieved_at)], [t.pages, item.page_count], [t.bytes, item.byte_size],
      [t.origin, item.original_url], [t.final, item.final_url], [t.sourcePage, item.source_page_url],
      [t.suppliedBy, item.supplied_by], [t.suppliedAt, time(item.supplied_at)], [t.permitted, item.permitted_use], [t.reviewer, item.reviewed_by], [t.reviewedAt, time(item.reviewed_at)],
    ].map(([label, value]) => <div key={String(label)}><dt className="font-semibold">{label}</dt><dd className="break-all">{value ?? w.common.unknown}</dd></div>)}<div><dt>{item.has_page_text ? t.text : t.noText}</dt></div></dl>;
  }
  const previous = versions?.find((item) => item.version !== selected?.version && item.status === "published")
    ?? versions?.find((item) => item.version !== selected?.version && item.status === "superseded");
  return <section className="panel p-4 sm:p-6" aria-label={t.title}>
    <h2 className="text-xl font-semibold">{t.title}</h2><p className="mt-3 text-sm text-amber-800">{t.indexing}</p>
    <p className="mt-3 text-sm">{t.queue}</p><p className="mt-2 text-xs">{t.limit}</p>
    <Button className="mt-4" variant="outline" disabled={busy || loading} onClick={() => { setQueue(null); setRefresh((value) => value + 1); }}>{w.common.refresh}</Button>
    <div role="status" className="mt-3">{queue === null && !queueError ? w.common.loading : notice}</div>
    <div role="alert" className="mt-3 text-amber-800">{queueError != null && requestError(queueError, messages.errors, w.errors)}{mutationError != null && requestError(mutationError, messages.errors, w.errors)}</div>
    {queue?.length === 0 && <p className="mt-3">{w.common.empty}</p>}
    <ul className="mt-4 space-y-3">{queue?.map((item) => <li key={`${item.document_id}-${item.version}`} className="rounded border p-3">
      <p>{item.title ?? item.document_id} · {t.pending}</p><p className="break-all font-mono text-xs">{item.document_id} · {item.version}</p>
      <Button className="mt-2" variant="outline" disabled={busy || loading} onClick={() => { setMutationError(null); setNotice(""); void inspect(item.document_id, item); }}>{t.inspect}</Button>
    </li>)}</ul>
    <form onSubmit={lookup} className="mt-5 flex flex-wrap items-end gap-3"><label className="min-w-0">{t.document}<input name="document" required maxLength={128} pattern="[A-Za-z0-9_-]+" className="mt-2 block w-full rounded border p-3" /></label><Button disabled={busy || loading}>{t.all}</Button></form>
    <div role="status" className="mt-3">{loading ? w.common.loading : ""}</div><div role="alert" className="text-amber-800">{error != null && requestError(error, messages.errors, w.errors)}</div>
    {versions?.length === 0 && <p>{w.common.empty}</p>}
    {versions && <div className="mt-4 flex flex-wrap gap-2">{versions.map((item) => <Button key={item.version} variant="outline" disabled={busy || loading} onClick={() => { setSelected(item); setSource(null); }}>{t[item.status]} · {item.version.slice(0, 12)}</Button>)}</div>}
    {selected && !error && !loading && <>
      <div className="mt-5 grid min-w-0 gap-5 lg:grid-cols-2"><article className="min-w-0 rounded border p-4"><h3 className="font-semibold">{t.candidate} · {t[selected.status]}</h3>{metadata(selected)}
        <Button className="mt-4" disabled={busy} onClick={(event) => open(selected, event.currentTarget)}>{t.open}</Button>
        {selected.status === "pending" && <div className="mt-4 flex flex-wrap gap-3"><Button disabled={busy || !selected.has_page_text} onClick={() => void review("publish")}>{busy ? w.common.busy : t.publish}</Button><Button variant="outline" disabled={busy} onClick={() => void review("reject")}>{t.reject}</Button></div>}
      </article><article className="min-w-0 rounded border p-4"><h3 className="font-semibold">{t.compare}</h3>{previous ? <>{metadata(previous)}<Button className="mt-4" disabled={busy} onClick={(event) => open(previous, event.currentTarget)}>{t.open}</Button></> : <p className="mt-3">{t.noPrevious}</p>}</article></div>
    </>}
    {source && <SourceViewer source={source} onClose={() => { setSource(null); trigger.current?.focus(); }} />}
  </section>;
}
