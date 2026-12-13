"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowUpRight, X } from "lucide-react";
import { api, ApiError, notifySessionFailure, requestError, type DocumentPage, type EditionLink } from "@/lib/api";
import { useMessages } from "@/components/locale-provider";
import { formatNumber } from "@/lib/i18n";
import { versionPath } from "@/lib/workspace";
import { SectionExplanation } from "@/components/section-explanation";
import { sectionRequest } from "@/lib/simplify";
import type { Locale } from "@/lib/i18n";
import { workspaceMessages } from "@/lib/workspace-messages";

export type SourceSelection = {
  documentId: string; page: number; title: string; officialUrl?: string; section?: string | null; pdfSha256?: string; exactVersion?: boolean; excerpt?: string; explain?: boolean; language?: Locale;
};

export function SourceViewer({ source, onClose, openEdition }: {
  source: SourceSelection; onClose: () => void; openEdition?: (edition: EditionLink, trigger: HTMLButtonElement) => void;
}) {
  const { locale, t: { sourceViewer: t, errors: errorsT, evidenceDetails: detailsT } } = useMessages();
  const [navigation, setNavigation] = useState<{ source: SourceSelection; page: number; excerpt: string } | null>(null);
  const pageNumber = navigation?.source === source ? navigation.page : source.page;
  const excerpt = navigation?.source === source ? navigation.excerpt : source.excerpt;
  const simplify = sectionRequest({ document_id: source.documentId, pdf_sha256: source.pdfSha256, section: source.section, page: source.page }, source.language ?? locale);
  const pageKey = `${source.documentId}:${pageNumber}:${source.pdfSha256 ?? "current"}`;
  const pdfKey = `${source.documentId}:${source.pdfSha256 ?? "current"}`;
  const viewer = useRef<HTMLElement>(null);
  const [refresh, setRefresh] = useState(0);
  const [pageState, setPageState] = useState<{
    key: string; data?: DocumentPage; error?: unknown; historical?: boolean;
  } | null>(null);
  const [pdfState, setPdfState] = useState<{
    id: string; url?: string; error?: unknown;
  } | null>(null);

  useEffect(() => {
    viewer.current?.focus();
    // AskWorkspace creates a new selection for every explicit activation, even
    // when document/page IDs are unchanged. Keep PDF fetching keyed by ID below.
  }, [source]);

  useEffect(() => {
    if (source.exactVersion) return;
    const controller = new AbortController();
    api<DocumentPage>(
      `/documents/${encodeURIComponent(source.documentId)}/pages/${pageNumber}`,
      { signal: controller.signal },
    ).then((data) => {
      if (source.pdfSha256 && data.document.pdf_sha256 !== source.pdfSha256) {
        if (!controller.signal.aborted) setPageState({ key: pageKey, historical: true });
        return;
      }
      if (!controller.signal.aborted) setPageState({ key: pageKey, data });
    }).catch((error) => {
      if (!controller.signal.aborted) {
        setPageState({ key: pageKey, error });
      }
    });
    return () => controller.abort();
  }, [source.documentId, pageNumber, source.pdfSha256, source.exactVersion, pageKey, refresh]);

  useEffect(() => {
    const controller = new AbortController();
    let objectUrl: string | undefined;
    async function loadPdf() {
      try {
        const pdfPath = source.pdfSha256 ? `${versionPath(source.documentId, source.pdfSha256)}/pdf` : `/documents/${encodeURIComponent(source.documentId)}/pdf`;
        const response = await fetch(`/api${pdfPath}`, {
          signal: controller.signal, cache: "no-store",
        });
        if (!response.ok) {
          const body = await response.json().catch(() => null);
          const error = new ApiError(body?.error?.message ?? "Saved PDF unavailable.", response.status, body?.error?.trace_id, [], body?.error?.code);
          notifySessionFailure(error);
          throw error;
        }
        if (!response.headers.get("content-type")?.includes("application/pdf")) {
          throw new ApiError("Expected PDF response.", 200);
        }
        const blob = await response.blob();
        if (source.pdfSha256) {
          const digest = await crypto.subtle.digest("SHA-256", await blob.arrayBuffer());
          const actual = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
          if (actual !== source.pdfSha256) throw new ApiError("Source version changed", 409);
        }
        if (!controller.signal.aborted) {
          objectUrl = URL.createObjectURL(blob);
          setPdfState({ id: pdfKey, url: objectUrl });
        }
      } catch (error) {
        if (!controller.signal.aborted) {
          setPdfState({ id: pdfKey, error: error instanceof TypeError ? new ApiError("Connection failed.", 0) : error });
        }
      }
    }
    void loadPdf();
    return () => {
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [source.documentId, source.pdfSha256, pdfKey, refresh]);

  const page = source.exactVersion ? { key: pageKey, historical: true } : pageState?.key === pageKey ? pageState : null;
  const pdf = pdfState?.id === pdfKey ? pdfState : null;
  const officialUrl = page?.data?.document.official_url ?? source.officialUrl;
  const original = officialUrl ? `${officialUrl.split("#")[0]}#page=${pageNumber}` : undefined;

  return <section ref={viewer} tabIndex={-1} onKeyDown={(event) => { if (event.key === "Escape") { event.stopPropagation(); onClose(); } }} className="panel mt-6 min-w-0 scroll-mt-6 overflow-hidden" aria-label={t.label}>
    <div className="flex items-start justify-between gap-4 border-b border-slate-200 p-5">
      <div className="min-w-0 break-words"><p className="text-xs font-semibold text-emerald-800">{t.heading} · {t.page(formatNumber(locale, pageNumber))}</p><h3 className="mt-2 text-sm font-semibold">{source.title}</h3><p className="mt-2 break-all font-mono text-xs text-slate-500">{source.documentId}</p>
        {source.section && <p className="mt-2 text-xs">{detailsT.section}: {source.section}</p>}
        {(source.pdfSha256 || page?.data?.document.pdf_sha256) && <p className="mt-2 break-all font-mono text-xs">{detailsT.version}: {source.pdfSha256 ?? page?.data?.document.pdf_sha256}</p>}
      </div>
      <button type="button" onClick={onClose} aria-label={t.close} className="flex min-h-11 min-w-11 shrink-0 items-center justify-center rounded hover:bg-slate-100"><X size={18} aria-hidden /></button>
    </div>
    {!source.pdfSha256 && <p className="p-5 text-sm text-amber-800">{workspaceMessages[locale].versions.unpinned}</p>}
    {!pdf && <p role="status" className="p-5 text-sm text-slate-500">{t.loadingPdf}</p>}
    {pdf?.error != null && <p role="alert" className="m-5 rounded-lg bg-amber-50 p-4 text-sm text-amber-900">{t.pdfFailed} {pdf.error instanceof ApiError && pdf.error.status === 409 ? errorsT.sourceChanged : requestError(pdf.error, errorsT, workspaceMessages[locale].errors)} {t.fallback}</p>}
    {pdf?.url && <>
      <iframe key={`${pdf.url}:${pageNumber}`} title={`${source.title}, ${t.page(formatNumber(locale, pageNumber))}`} src={`${pdf.url}#page=${pageNumber}`} className="h-[65svh] min-h-64 w-full bg-slate-100 sm:h-[560px]" />
      <div className="space-y-2 px-5 pt-3"><a className="inline-block py-2 text-sm font-semibold text-emerald-800 underline" href={`${pdf.url}#page=${pageNumber}`} target="_blank" rel="noreferrer">{t.openPdf}</a><p className="text-xs leading-6 text-slate-500">{source.pdfSha256 ? workspaceMessages[locale].versions.verified : t.verified}</p></div>
    </>}
    <div className="space-y-4 p-5">
      {original && <a href={original} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 py-2 text-sm font-semibold text-emerald-800">{t.official} <ArrowUpRight size={12} className="shrink-0" aria-hidden /></a>}
      {!page && <p role="status" className="text-sm text-slate-500">{t.loadingPage}</p>}
      {pdf?.url && !page?.data && excerpt && <details><summary className="cursor-pointer py-2 text-sm font-semibold">{t.text}</summary><p className="mt-3 text-xs text-slate-500">{t.excerpts}</p><p className="mt-4 whitespace-pre-wrap rounded-lg bg-slate-50 p-4 text-sm leading-7">{excerpt}</p></details>}
      {page?.historical && <p className="text-sm text-amber-800">{workspaceMessages[locale].versions.noHistoricalText}</p>}
      {page?.error != null && <p role="alert" className="text-sm text-amber-800">{t.pageFailed} {page.error instanceof ApiError && page.error.status === 409 ? errorsT.sourceChanged : requestError(page.error, errorsT)}</p>}
      {(pdf?.error != null || page?.error != null) && <button type="button" className="block min-h-11 text-sm font-semibold text-emerald-800 underline" onClick={() => { viewer.current?.focus(); setPageState(null); setPdfState(null); setRefresh((value) => value + 1); }}>{t.retry}</button>}
      {page?.data && <details>
        <summary className="cursor-pointer py-2 text-sm font-semibold">{t.text}</summary>
        <p className="mt-3 text-xs text-slate-500">{t.excerpts}</p>
        <div className="mt-4 space-y-3">{page.data.passages.map((passage) => <p key={passage.chunk_id} className="whitespace-pre-wrap rounded-lg bg-slate-50 p-4 text-sm leading-7">{passage.text}</p>)}</div>
      </details>}
    </div>
    {simplify && <SectionExplanation key={`${source.documentId}:${source.pdfSha256}:${source.section}:${simplify.language}:${source.page}:${source.explain ? "explain" : "view"}`} request={simplify} autoStart={source.explain} openEdition={openEdition} openPage={(page, text) => {
      setNavigation({ source, page, excerpt: text }); viewer.current?.focus();
    }} />}
  </section>;
}
