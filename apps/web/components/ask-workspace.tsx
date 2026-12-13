"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { Search, BookOpenText, RefreshCw, BadgeCheck, CircleSlash, TriangleAlert, type LucideIcon } from "lucide-react";
import { api, requestError, type Answer, type SourceDocument, type SearchResult } from "@/lib/api";
import { sectionRequest } from "@/lib/simplify";
import { simplifyMessages } from "@/lib/simplify-messages";
import { EvidenceDetails } from "@/components/evidence-details";
import { citationNumbers, quoteSegments } from "@/lib/citations";
import { formatNumber } from "@/lib/i18n";
import { useMessages } from "@/components/locale-provider";
import { Button } from "@/components/ui/button";
import { SourceViewer, type SourceSelection } from "@/components/source-viewer";
import { cn } from "@/lib/utils";

const tones: Record<string, { icon: LucideIcon; tone: string }> = {
  grounded: { icon: BadgeCheck, tone: "bg-emerald-50 text-emerald-950" },
  not_found: { icon: CircleSlash, tone: "bg-slate-100 text-slate-700" },
  model_unavailable: { icon: TriangleAlert, tone: "bg-amber-50 text-amber-900" },
  invalid_citations: { icon: TriangleAlert, tone: "bg-amber-50 text-amber-900" },
};

export function AskWorkspace() {
  const { locale, t: { ask: t, errors: errorsT, evidenceDetails: detailsT } } = useMessages();
  const [question, setQuestion] = useState("");
  const [askedQuestion, setAskedQuestion] = useState("");
  const [languageChoice, setLanguageChoice] = useState<{ locale: string; value: string } | null>(null);
  const language = languageChoice?.locale === locale ? languageChoice.value : locale;
  const [documentId, setDocumentId] = useState("");
  const [documents, setDocuments] = useState<SourceDocument[] | null>(null);
  const [documentsError, setDocumentsError] = useState<unknown>(null);
  const [documentsLoading, setDocumentsLoading] = useState(true);
  const [refresh, setRefresh] = useState(0);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [searchResult, setSearchResult] = useState<SearchResult | null>(null);
  const [searching, setSearching] = useState(false);
  const [source, setSource] = useState<SourceSelection | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const sourceTrigger = useRef<HTMLButtonElement | null>(null);
  const askController = useRef<AbortController | null>(null);
  if (languageChoice && languageChoice.locale !== locale) setLanguageChoice(null);
  useEffect(() => () => askController.current?.abort(), []);

  useEffect(() => {
    const controller = new AbortController();
    api<{ documents: SourceDocument[] }>("/documents", { signal: controller.signal })
      .then((data) => {
        if (controller.signal.aborted) return;
        setDocuments(data.documents); setDocumentsError(null);
        setDocumentId((current) => data.documents.some((item) => item.id === current) ? current : "");
      })
      .catch((error) => {
        if (!controller.signal.aborted) setDocumentsError(error);
      }).finally(() => { if (!controller.signal.aborted) setDocumentsLoading(false); });
    return () => controller.abort();
  }, [refresh]);

  function openSource(item: { document_id: string; page: number; title: string; official_url?: string; section?: string | null; pdf_sha256?: string; text?: string }, trigger: HTMLButtonElement, explain = false) {
    sourceTrigger.current = trigger;
    setSource({ documentId: item.document_id, page: item.page, title: item.title, officialUrl: item.official_url, section: item.section, pdfSha256: item.pdf_sha256, excerpt: item.text, explain, language: language === "en" ? "en" : "bn" });
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (askController.current) return;
    const controller = new AbortController();
    const searchOnly = (event.nativeEvent as SubmitEvent).submitter?.getAttribute("value") === "search";
    askController.current = controller;
    setPending(true); setSearching(searchOnly); setError(null); setAnswer(null);
    if (searchOnly || askedQuestion !== question.trim()) setSearchResult(null);
    setSource(null); setAskedQuestion(question.trim());
    try {
      if (searchOnly) {
        const query = new URLSearchParams({ q: question.trim() });
        if (documentId) query.set("document_id", documentId);
        const result = await api<SearchResult>(`/search?${query}`, { signal: controller.signal });
        if (!controller.signal.aborted) setSearchResult(result);
      } else {
        const result = await api<Answer>("/ask", { method: "POST", signal: controller.signal, body: JSON.stringify({
          question: question.trim(), language, document_id: documentId || null,
        }) });
        if (!controller.signal.aborted) {
          setAnswer(result);
          // Retain searched passages on request failure, but a successful Ask
          // response owns the answer/evidence and must replace search-only notices.
          setSearchResult(null);
        }
      }
    } catch (error) {
      if (!controller.signal.aborted) setError(error);
    } finally {
      askController.current = null;
      if (!controller.signal.aborted) setPending(false);
    }
  }

  const num = (value: number) => formatNumber(locale, value);
  const notice = answer?.status === "not_found" && answer.evidence.length > 0
    ? t.abstained : answer ? t.statuses[answer.status] : undefined;
  const style = answer ? tones[answer.status] : undefined;
  const cited = citationNumbers(answer?.citations ?? []);
  const selectedDocument = documents?.find((document) => document.id === documentId);
  const evidence = answer?.evidence ?? searchResult?.evidence ?? [];
  return <div className="workflow-content mt-8 grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
    <div className="min-w-0 space-y-5">
      <form onSubmit={submit} aria-busy={pending} className="panel p-4 sm:p-6">
        <div className="mb-5">
          <label htmlFor="source-document" className="text-sm font-semibold">{t.documentLabel}</label>
          <div className="mt-3 flex gap-2">
            <select id="source-document" aria-describedby={selectedDocument ? "selected-document" : undefined} disabled={pending || documentsLoading} value={documentId} onChange={(event) => {
              setDocumentId(event.target.value); setAnswer(null); setSearchResult(null); setSource(null);
            }} className="min-w-0 flex-1 rounded-lg border border-slate-200 p-3 text-sm">
              <option value="">{t.allDocuments}</option>
              {documents?.map((document) => <option key={document.id} value={document.id}>{document.title} · {document.agency}</option>)}
            </select>
            <button type="button" aria-label={t.refreshDocuments} disabled={pending || documentsLoading} onClick={() => { setDocumentsLoading(true); setDocumentsError(null); setRefresh((value) => value + 1); }} className="min-h-11 min-w-11 shrink-0 rounded-lg border border-slate-200 px-3 hover:bg-slate-50"><RefreshCw size={16} aria-hidden /></button>
          </div>
          <p role="status" className="mt-2 text-xs text-slate-500">{documentsLoading ? t.documentsLoading : ""}</p>
          {selectedDocument && <p id="selected-document" className="mt-3 text-sm leading-6 text-slate-600"><span className="font-semibold">{t.selectedDocument}: </span>{selectedDocument.title} · {selectedDocument.agency}<span className="mt-1 block font-mono text-xs">{selectedDocument.id}</span></p>}
          {documentsError != null && <p role="alert" className="mt-3 text-sm text-amber-800">{t.documentsFailed} {requestError(documentsError, errorsT)} {t.documentsRetry}</p>}
          {documents?.length === 0 && <p className="mt-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{t.noDocuments}</p>}
        </div>
        <label htmlFor="question" className="text-sm font-semibold">{t.question}</label>
        <textarea id="question" required maxLength={4000} disabled={pending} value={question} onChange={(event) => setQuestion(event.target.value)} rows={5} placeholder={t.placeholder} className="mt-4 w-full resize-y rounded-lg border border-slate-300 p-4 text-sm leading-relaxed outline-emerald-700" />
        <div className="mt-4 flex flex-col justify-between gap-3 sm:flex-row">
          <select aria-label={t.answerLanguage} disabled={pending} value={language} onChange={(event) => setLanguageChoice({ locale, value: event.target.value })} className="rounded-lg border border-slate-200 px-3 py-2 text-sm"><option value="bn">বাংলা</option><option value="en">English</option></select>
          <div className="flex flex-wrap gap-2">
            <Button disabled={pending || !question.trim()} type="submit" name="action" value="search" variant="outline" className="h-auto min-h-11 whitespace-normal py-3">{pending && searching ? detailsT.searching : detailsT.search}</Button>
            <Button disabled={pending || !question.trim()} type="submit" name="action" value="ask" className="h-auto min-h-11 whitespace-normal py-3"><Search size={16} className="shrink-0" aria-hidden />{pending && !searching ? t.pending : t.submit}</Button>
          </div>
        </div>
      </form>
      <p role="status" aria-live="polite" className={pending || searchResult ? "text-sm text-slate-600" : "sr-only"}>{pending ? (searching ? detailsT.searching : t.loadingEvidence) : searchResult ? (searchResult.evidence.length ? detailsT.searchOnly : detailsT.noResults) : notice?.label ?? ""}</p>
      {searchResult?.warnings.map((warning) => <p key={warning} className="text-xs text-amber-800">{errorsT.warnings[warning] ?? warning}</p>)}
      {searchResult && <p className="text-sm leading-7">{askedQuestion}</p>}
      {error != null && <p role="alert" className="rounded-lg bg-amber-50 p-4 text-sm text-amber-900">{requestError(error, errorsT)}</p>}
      {answer && <section aria-label={notice?.label} className="panel p-4 sm:p-6">
        {notice && style ? <div className={cn("flex gap-3 rounded-lg p-4", style.tone)}><style.icon size={18} className="mt-0.5 shrink-0" aria-hidden /><div><p className="text-sm font-semibold">{notice.label}</p><p className="mt-1 text-xs leading-relaxed opacity-80">{notice.detail}</p></div></div> : <div className="eyebrow">{answer.status.replaceAll("_", " ")}</div>}
        <p className="mt-4 border-l-2 border-emerald-200 pl-3 text-xs leading-6 text-slate-500">{askedQuestion}</p>
        {(!notice || answer.status === "grounded") && <p className="mt-4 whitespace-pre-wrap text-sm leading-7" lang={answer.language}>{answer.answer}</p>}
        {answer.status === "not_found" && <p className="mt-3 text-xs leading-6 text-slate-500">{t.notFoundHint}</p>}
        {answer.citations.length > 0 && <div className="mt-6"><h3 className="text-sm font-semibold">{t.sources}</h3><ol className="mt-3 space-y-3">{answer.citations.map((citation, index) => {
          const target = answer.evidence.findIndex((item) => item.chunk_id === citation.chunk_id);
          const evidence = target >= 0 ? answer.evidence[target] : undefined;
          return <li key={`${citation.chunk_id}-${index}`} className="rounded-lg border border-slate-200 p-4">
            <div className="flex flex-wrap items-baseline justify-between gap-2"><p className="min-w-0 text-sm font-semibold"><span className="mr-2 rounded bg-emerald-800 px-1.5 py-0.5 text-white">[{num(index + 1)}]</span>{citation.title} · {t.page(num(citation.page))}</p>{target >= 0 && <a href={`#evidence-${target + 1}`} onClick={() => document.getElementById(`evidence-${target + 1}`)?.focus()} className="py-2 text-xs font-semibold text-emerald-800">{t.showInSource}</a>}</div>
            <blockquote className="mt-3 whitespace-pre-wrap border-l-2 border-emerald-600 pl-3 text-sm leading-7">{citation.quote.trim()}</blockquote>
            <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
              <p className="flex items-center gap-1 text-[11px] text-emerald-800"><BadgeCheck size={12} aria-hidden />{t.matches}</p>
              {evidence && <button type="button" onClick={(event) => openSource({ ...evidence, page: citation.page }, event.currentTarget)} className="min-h-11 text-sm font-semibold text-emerald-800 underline underline-offset-4">{t.viewPage}</button>}
            </div>
          </li>;
        })}</ol></div>}
        {answer.warnings.map((warning) => <p key={warning} className="mt-3 text-xs text-amber-800">{errorsT.warnings[warning] ?? warning}</p>)}
        {answer.trace?.length > 0 && <details className="mt-5 border-t border-slate-100 pt-4">
          <summary className="cursor-pointer text-xs font-semibold">{t.traceTitle}</summary>
          <ol className="mt-3 space-y-2 text-xs text-slate-600">{answer.trace.map((step, index) => <li key={`${step.action}-${index}`}>
            {t.traceSteps[step.action] ?? step.action} · {t.seconds(num(Number((step.duration_ms / 1000).toFixed(2))))} · {step.action === "retrieve_via_mcp" ? t.passages(num(step.result_count)) : t.quotes(num(step.result_count))}
          </li>)}</ol>
        </details>}
        <p className="mt-5 break-all text-[11px] text-slate-400">{t.requestId}: {answer.trace_id}</p>
      </section>}
      {source && <SourceViewer key={source.documentId} source={source} onClose={() => { setSource(null); sourceTrigger.current?.focus(); }} openEdition={(edition, trigger) => {
        const partner = evidence.find((value) => value.document_id === edition.document_id);
        // The in-viewer link disappears when the edition changes. Return to the
        // original evidence action when the replacement viewer is closed.
        openSource({ ...partner, document_id: edition.document_id, page: edition.page, title: edition.title, section: edition.section }, sourceTrigger.current ?? trigger);
      }} />}
    </div>
    <aside className="panel min-w-0 p-4 sm:p-6"><div className="flex items-center gap-2"><BookOpenText size={18} className="shrink-0 text-emerald-800" aria-hidden /><h2 className="text-sm font-semibold">{t.evidenceTitle}</h2></div>
      {!evidence.length ? <div className="py-14 text-center"><BookOpenText size={30} className="mx-auto mb-4 text-slate-300" /><p className="text-sm text-slate-500">{t.emptyTitle}</p><p className="mx-auto mt-2 max-w-xs text-xs leading-relaxed text-slate-400">{t.emptyText}</p></div> : <div className="mt-5 space-y-4">{evidence.map((item, index) => {
        const numbers = cited.get(item.chunk_id) ?? [];
        const quotes = answer?.citations.filter((citation) => citation.chunk_id === item.chunk_id).map((citation) => citation.quote) ?? (item.quote ? [item.quote] : []);
        return <article key={item.chunk_id} id={`evidence-${index + 1}`} tabIndex={-1} aria-label={`${item.title} · ${t.page(num(item.page))}`} className={cn("scroll-mt-6 rounded-lg border p-4 target:ring-2 target:ring-emerald-500", numbers.length ? "border-emerald-300" : "border-slate-200")}>
          <div className="flex flex-wrap items-center justify-between gap-2"><p className="eyebrow">{t.page(num(item.page))} · {item.retrieval_methods.map((method) => t.retrievalMethods[method] ?? method).join(" + ")}</p>{numbers.length > 0 && <span className="text-[11px] font-semibold text-emerald-800">{t.cited(numbers.map((number) => `[${num(number)}]`).join(" "))}</span>}</div>
          <h3 className="mt-2 text-sm font-semibold">{item.title}</h3>
          <p className="mt-1 text-xs text-slate-500">{item.agency}</p>
          <EvidenceDetails evidence={item} openEdition={(edition, trigger) => {
            const partner = evidence.find((value) => value.document_id === edition.document_id);
            openSource({ ...partner, document_id: edition.document_id, page: edition.page, title: edition.title, section: edition.section }, trigger);
          }} />
          <p className="mt-3 whitespace-pre-wrap text-sm leading-7 text-slate-600">{quoteSegments(item.text, quotes).map((segment, key) => segment.quoted ? <mark key={key} className="rounded bg-emerald-100 px-0.5 text-emerald-950">{segment.text}</mark> : <span key={key}>{segment.text}</span>)}</p>
          {sectionRequest(item, language === "en" ? "en" : "bn") && <button type="button" className="mt-3 mr-4 min-h-11 text-sm font-semibold text-emerald-800 underline" onClick={(event) => openSource(item, event.currentTarget, true)}>{simplifyMessages[locale].action}</button>}
          <button type="button" onClick={(event) => openSource(item, event.currentTarget)} className="mt-4 min-h-11 text-sm font-semibold text-emerald-800 underline underline-offset-4">{t.viewPage}</button>
        </article>;
      })}</div>}
    </aside>
  </div>;
}
