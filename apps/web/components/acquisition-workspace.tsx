"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { RefreshCw, FolderDown, ArrowUpRight } from "lucide-react";
import { api, ApiError, requestError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { useMessages } from "@/components/locale-provider";
import { formatNumber } from "@/lib/i18n";
import { collectionSources, type RegisteredSource } from "@/lib/workspace";
import { workspaceMessages } from "@/lib/workspace-messages";

type Candidate = { title: string; source_page_url: string; official_pdf_url: string };
type AcquisitionJob = {
  id: string; kind: "discover" | "download"; site: string; status: string; stage: string;
  attempts: number; max_attempts: number; updated_at: number; error_code: string | null;
  result: { candidates?: Candidate[]; candidate_count?: number; truncated?: boolean;
    source_id?: string; page_count?: number; extraction_status?: string } | null;
};
type QueueState = { enabled: boolean; jobs: AcquisitionJob[]; max_pending: number; active_count: number };

export function AcquisitionWorkspace({ sources }: { sources: RegisteredSource[] }) {
  const { locale, t: { sources: t, errors: errorsT } } = useMessages();
  const num = (value: number) => formatNumber(locale, value);
  const describeError = (error: unknown) => requestError(error, errorsT, t.errors);
  const [queue, setQueue] = useState<QueueState | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loadError, setLoadError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const [refresh, setRefresh] = useState(0);
  const [busy, setBusy] = useState(false);
  const [kind, setKind] = useState<"discover" | "download">("discover");
  const [siteChoice, setSite] = useState("");
  const available = collectionSources(sources, kind);
  const site = available.some((item) => item.id === siteChoice) ? siteChoice : available[0]?.id ?? "";
  const [maxPages, setMaxPages] = useState(3);
  const [pageUrl, setPageUrl] = useState("");
  const [pdfUrl, setPdfUrl] = useState("");
  const [sourceId, setSourceId] = useState("");
  const [runOcr, setRunOcr] = useState(false);
  const [notice, setNotice] = useState<"created" | "existing" | "selected" | "cancelled" | null>(null);
  const requestKey = useRef<{ fingerprint: string; key: string } | null>(null);
  const form = useRef<HTMLFormElement>(null);
  const sourceIdInput = useRef<HTMLInputElement>(null);
  const jobsHeading = useRef<HTMLHeadingElement>(null);
  const hasActiveJobs = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let retryDelay = 2500;
    async function load() {
      try {
        const data = await api<QueueState>("/acquisition/jobs", { signal: controller.signal });
        if (controller.signal.aborted) return;
        setQueue(data); setLoadError(null);
        hasActiveJobs.current = data.enabled && data.active_count > 0;
        retryDelay = 2500;
        if (!data.enabled) setNotice(null);
        if (data.enabled && data.active_count > 0) {
          timer = setTimeout(load, 2500);
        }
      } catch (error) {
        if (controller.signal.aborted) return;
        setLoadError(error);
        if (hasActiveJobs.current) {
          retryDelay = Math.min(retryDelay * 2, 30_000);
          timer = setTimeout(load, retryDelay);
        }
      } finally { if (!controller.signal.aborted) setLoading(false); }
    }
    void load();
    return () => { controller.abort(); if (timer) clearTimeout(timer); };
  }, [refresh]);

  async function submit(event: FormEvent) {
    event.preventDefault(); if (!site || busy) return; setBusy(true); setNotice(null); setError(null);
    const payload = kind === "discover" ? { kind, site, max_pages: maxPages } : {
      kind, site, source_page_url: pageUrl.trim(), pdf_url: pdfUrl.trim(),
      source_id: sourceId.trim(), run_ocr: runOcr,
    };
    const fingerprint = JSON.stringify(payload);
    if (requestKey.current?.fingerprint !== fingerprint) {
      requestKey.current = { fingerprint, key: crypto.randomUUID() };
    }
    try {
      const result = await api<{ created: boolean; job: AcquisitionJob }>("/acquisition/jobs", {
        method: "POST", body: JSON.stringify({ ...payload, idempotency_key: requestKey.current.key }),
      });
      setNotice(result.created ? "created" : "existing");
      requestKey.current = null;
      hasActiveJobs.current = true;
      setRefresh((value) => value + 1);
    } catch (error) {
      setError(error);
    } finally { setBusy(false); }
  }

  async function cancel(id: string) {
    setBusy(true); setError(null); setNotice(null);
    try {
      await api(`/acquisition/jobs/${encodeURIComponent(id)}/cancel`, { method: "POST" });
      setNotice("cancelled");
      jobsHeading.current?.focus();
      setRefresh((value) => value + 1);
    } catch (error) {
      setError(error);
      if (error instanceof ApiError && error.status === 409 && error.message === "job_not_queued") {
        setLoading(true);
        jobsHeading.current?.focus();
        setRefresh((value) => value + 1);
      }
    } finally { setBusy(false); }
  }

  function choose(candidate: Candidate, candidateSite: string) {
    setKind("download"); setSite(candidateSite); setPageUrl(candidate.source_page_url);
    setPdfUrl(candidate.official_pdf_url); setSourceId(""); setNotice("selected"); setError(null);
    // The download field mounts on the next render; focus it after React commits.
    requestAnimationFrame(() => sourceIdInput.current?.focus());
  }

  return <div className="workflow-content mt-8 grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
    <div className="min-w-0 space-y-4">
      {queue && !queue.enabled && <div className="rounded-lg border border-amber-200 bg-amber-50 p-5 text-sm leading-7 text-amber-900">
        <p className="font-semibold">{t.disabledTitle}</p><p>{t.disabledText}</p>
        <details className="mt-3"><summary className="cursor-pointer py-2 font-semibold">{t.operator}</summary><p>{t.operatorBefore} <code>ENABLE_ACQUISITION_JOBS=true</code> {t.operatorAfter} <code>npm run acquisition:worker</code></p></details>
      </div>}
      <form ref={form} onSubmit={submit} aria-busy={busy} className="panel min-w-0 space-y-5 p-4 sm:p-6">
        <fieldset disabled={busy || !queue?.enabled || loadError != null} className="min-w-0 space-y-5 disabled:opacity-60">
          <div><label className="text-sm font-semibold" htmlFor="acquisition-kind">{t.kind}</label>
            <select id="acquisition-kind" value={kind} onChange={(event) => setKind(event.target.value as "discover" | "download")} className="mt-2 w-full rounded-lg border border-slate-200 p-3 text-sm"><option value="discover">{t.discover}</option><option value="download">{t.download}</option></select></div>
          <div><label className="text-sm font-semibold" htmlFor="source-site">{t.site}</label>
            <select id="source-site" value={site} onChange={(event) => setSite(event.target.value)} disabled={!available.length} className="mt-2 w-full rounded-lg border border-slate-200 p-3 text-sm">{!available.length && <option value="">{workspaceMessages[locale].registry.noCollectable}</option>}{available.map((source) => <option key={source.id} value={source.id}>{source.publisher} · {source.id}</option>)}</select></div>
          {kind === "discover" ? <div><label className="text-sm font-semibold" htmlFor="discovery-pages">{t.maxPages}</label><input id="discovery-pages" type="number" min={1} max={100} required value={maxPages} onChange={(event) => setMaxPages(Number(event.target.value))} className="mt-2 w-full rounded-lg border border-slate-200 p-3 text-sm" /></div> : <>
            <div><label className="text-sm font-semibold" htmlFor="source-id">{t.sourceId}</label><input ref={sourceIdInput} id="source-id" aria-describedby="source-id-hint" required maxLength={128} pattern="[A-Za-z0-9_-]+" value={sourceId} onChange={(event) => setSourceId(event.target.value)} className="mt-2 w-full rounded-lg border border-slate-200 p-3 text-sm" /><p id="source-id-hint" className="mt-2 text-xs leading-6 text-slate-500">{t.idHint}</p></div>
            <div><label className="text-sm font-semibold" htmlFor="publisher-page">{t.publisher}</label><input id="publisher-page" type="url" required maxLength={2048} value={pageUrl} onChange={(event) => setPageUrl(event.target.value)} className="mt-2 w-full rounded-lg border border-slate-200 p-3 text-sm" /></div>
            <div><label className="text-sm font-semibold" htmlFor="source-pdf">{t.pdf}</label><input id="source-pdf" type="url" required maxLength={2048} value={pdfUrl} onChange={(event) => setPdfUrl(event.target.value)} className="mt-2 w-full rounded-lg border border-slate-200 p-3 text-sm" /></div>
            <label className="flex items-start gap-3 text-sm leading-6"><input type="checkbox" checked={runOcr} onChange={(event) => setRunOcr(event.target.checked)} className="mt-1" />{t.ocr}</label>
          </>}
          <Button type="submit" disabled={!site} className="h-auto min-h-11 w-full whitespace-normal py-3 sm:w-auto"><FolderDown size={16} className="shrink-0" aria-hidden />{busy ? t.pending : t.submit}</Button>
        </fieldset>
        <p className="text-xs leading-6 text-slate-500">{t.boundary}</p>
      </form>
      <p role="status" className={notice || busy ? "rounded-lg bg-emerald-50 p-4 text-sm leading-6 text-emerald-900" : "sr-only"}>{busy ? t.pending : notice ? t[notice] : ""}</p>
      {error != null && <p role="alert" className="rounded-lg bg-amber-50 p-4 text-sm leading-6 text-amber-900">{describeError(error)}</p>}
    </div>
    <section className="panel min-w-0 p-4 sm:p-6" aria-label={t.jobs}>
      <div className="flex items-center justify-between gap-3"><h2 ref={jobsHeading} tabIndex={-1} className="min-w-0 font-semibold">{t.jobs}</h2><button type="button" disabled={loading} aria-label={t.refresh} onClick={() => { setLoading(true); setLoadError(null); setRefresh((value) => value + 1); }} className="flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded-lg border border-slate-200"><RefreshCw size={16} aria-hidden /></button></div>
      <p role="status" className="mt-3 text-xs text-slate-500">{loading ? (queue ? t.refreshing : t.loading) : queue?.enabled ? t.active(num(queue.active_count)) : ""}</p>
      {loadError != null && <p role="alert" className="mt-3 text-sm leading-7 text-amber-800">{describeError(loadError)} <button type="button" className="min-h-11 font-semibold underline" onClick={() => { setLoading(true); setLoadError(null); setRefresh((value) => value + 1); }}>{t.refresh}</button></p>}
      {queue?.jobs.length === 0 && <p className="mt-5 text-sm leading-7 text-slate-500">{queue.enabled ? t.empty : t.disabledEmpty}</p>}
      <div className="mt-5 space-y-5">{queue?.jobs.map((job) => <article key={job.id} className="min-w-0 rounded-lg border border-slate-200 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="min-w-0 text-sm font-semibold">{sources.find((source) => source.id === job.site)?.publisher ?? job.site} · {job.kind === "discover" ? t.discover : t.download}</h3><span className="rounded bg-slate-100 px-2 py-1 text-xs">{t.stages[job.stage] ?? `${t.unknownStage}: ${job.stage}`}</span></div>
        <p className="mt-3 text-xs text-slate-500">{t.attempts(num(job.attempts), num(job.max_attempts))} · {new Date(job.updated_at * 1000).toLocaleString(locale === "bn" ? "bn-BD" : "en-GB", { timeZone: "Asia/Dhaka" })}</p>
        {job.status === "queued" && <p className="mt-2 text-xs leading-6 text-slate-500">{t.queued}</p>}
        {job.error_code && <p className="mt-3 text-xs leading-6 text-amber-800">{job.status === "failed" && job.error_code === "source_unavailable" ? t.failedSource : job.status === "failed" && job.error_code === "worker_interrupted" ? t.failedWorker : t.errors[job.error_code] ?? t.unknownError}</p>}
        {job.status === "needs_review" && <p className="mt-3 text-sm leading-7 text-emerald-900">{t.source}: {job.result?.source_id} · {job.result?.page_count !== undefined ? t.pages(num(job.result.page_count)) : ""}. {t.review}</p>}
        {job.result?.extraction_status && <p className="mt-2 text-xs text-slate-500">{t.extraction}: {t.extractionStates[job.result.extraction_status] ?? job.result.extraction_status}</p>}
        {job.result?.candidate_count !== undefined && <p className="mt-3 text-sm">{t.candidates(num(job.result.candidate_count))} {job.result.truncated ? t.truncated : ""}</p>}
        {job.result?.candidates && <details className="mt-3"><summary className="cursor-pointer py-2 text-sm font-semibold">{t.showCandidates}</summary><div className="mt-3 space-y-4">{job.result.candidates.slice(0, 20).map((candidate) => <div key={`${candidate.source_page_url}:${candidate.official_pdf_url}`} className="min-w-0 border-t border-slate-100 pt-3">
          <p className="text-sm leading-7">{candidate.title || t.untitled}</p><div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-2"><a href={candidate.source_page_url} target="_blank" rel="noreferrer" className="inline-flex min-h-11 items-center gap-1 text-sm text-emerald-800">{t.official} <ArrowUpRight size={12} className="shrink-0" aria-hidden /></a><button type="button" aria-label={`${t.choose}: ${candidate.title || t.untitled}`} disabled={busy || !queue.enabled || loadError != null} onClick={() => choose(candidate, job.site)} className="min-h-11 text-left text-sm font-semibold text-emerald-800 underline">{t.choose}</button></div>
        </div>)}</div><p className="mt-3 text-xs text-slate-500">{t.firstCandidates}</p></details>}
        {job.status === "queued" && <button type="button" aria-label={`${t.cancel}: ${job.id}`} disabled={busy || loading || loadError != null} onClick={() => cancel(job.id)} className="mt-3 min-h-11 text-left text-sm text-rose-700 underline">{t.cancel}</button>}
        <p className="mt-3 font-mono text-xs text-slate-500">{t.jobId}: {job.id}</p>
      </article>)}</div>
    </section>
  </div>;
}
