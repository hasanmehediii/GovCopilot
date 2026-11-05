"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Search, BookOpenText, RefreshCw, BadgeCheck, CircleSlash, TriangleAlert, type LucideIcon } from "lucide-react";
import { api, type Answer, type SourceDocument } from "@/lib/api";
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
  const { locale, t: { ask: t } } = useMessages();
  const [question, setQuestion] = useState("");
  const [askedQuestion, setAskedQuestion] = useState("");
  const [language, setLanguage] = useState<string>(locale);
  const [documentId, setDocumentId] = useState("");
  const [documents, setDocuments] = useState<SourceDocument[] | null>(null);
  const [documentsError, setDocumentsError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [source, setSource] = useState<SourceSelection | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    api<{ documents: SourceDocument[] }>("/documents", { signal: controller.signal })
      .then((data) => {
        setDocuments(data.documents); setDocumentsError("");
        setDocumentId((current) => data.documents.some((item) => item.id === current) ? current : "");
      })
      .catch((error) => {
        if (!controller.signal.aborted) setDocumentsError(error instanceof Error ? error.message : t.documentsFailed);
      });
    return () => controller.abort();
  }, [refresh, t.documentsFailed]);

  function openSource(item: { document_id: string; page: number; title: string; official_url: string }) {
    setSource({ documentId: item.document_id, page: item.page, title: item.title, officialUrl: item.official_url });
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setPending(true); setError(""); setAnswer(null); setSource(null); setAskedQuestion(question.trim());
    try {
      setAnswer(await api<Answer>("/ask", { method: "POST", body: JSON.stringify({
        question: question.trim(), language, document_id: documentId || null,
      }) }));
    } catch (error) { setError(error instanceof Error ? error.message : t.failed); }
    finally { setPending(false); }
  }

  const num = (value: number) => formatNumber(locale, value);
  const notice = answer ? t.statuses[answer.status] : undefined;
  const style = answer ? tones[answer.status] : undefined;
  const cited = citationNumbers(answer?.citations ?? []);
  return <div className="mt-8 grid grid-cols-1 items-start gap-6 xl:grid-cols-[1.1fr_1fr]">
    <div className="min-w-0 space-y-5">
      <form onSubmit={submit} className="panel p-6">
        <div className="mb-5">
          <label htmlFor="source-document" className="text-sm font-semibold">{t.documentLabel}</label>
          <div className="mt-3 flex gap-2">
            <select id="source-document" disabled={pending} value={documentId} onChange={(event) => {
              setDocumentId(event.target.value); setAnswer(null); setSource(null);
            }} className="min-w-0 flex-1 rounded-lg border border-slate-200 p-3 text-sm">
              <option value="">{t.allDocuments}</option>
              {documents?.map((document) => <option key={document.id} value={document.id}>{document.title} · {document.agency}</option>)}
            </select>
            <button type="button" aria-label={t.refreshDocuments} disabled={pending} onClick={() => setRefresh((value) => value + 1)} className="rounded-lg border border-slate-200 px-3 hover:bg-slate-50"><RefreshCw size={16} /></button>
          </div>
          {!documents && !documentsError && <p role="status" className="mt-2 text-xs text-slate-500">{t.documentsLoading}</p>}
          {documentsError && <p role="alert" className="mt-3 text-sm text-amber-800">{documentsError} {t.documentsRetry}</p>}
          {documents?.length === 0 && <p className="mt-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{t.noDocuments}</p>}
        </div>
        <label htmlFor="question" className="text-sm font-semibold">{t.question}</label>
        <textarea id="question" required maxLength={4000} disabled={pending} value={question} onChange={(event) => setQuestion(event.target.value)} rows={5} placeholder={t.placeholder} className="mt-4 w-full resize-y rounded-lg border border-slate-300 p-4 text-sm leading-relaxed outline-emerald-700" />
        <div className="mt-4 flex flex-wrap justify-between gap-3">
          <select aria-label={t.answerLanguage} disabled={pending} value={language} onChange={(event) => setLanguage(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2 text-sm"><option value="bn">বাংলা</option><option value="en">English</option></select>
          <Button disabled={pending || !question.trim()} type="submit"><Search size={16} />{pending ? t.pending : t.submit}</Button>
        </div>
      </form>
      {error && <p role="alert" className="rounded-lg bg-amber-50 p-4 text-sm text-amber-900">{error}</p>}
      {answer && <section aria-live="polite" className="panel p-6">
        {notice && style ? <div className={cn("flex gap-3 rounded-lg p-4", style.tone)}><style.icon size={18} className="mt-0.5 shrink-0" aria-hidden /><div><p className="text-sm font-semibold">{notice.label}</p><p className="mt-1 text-xs leading-relaxed opacity-80">{notice.detail}</p></div></div> : <div className="eyebrow">{answer.status.replaceAll("_", " ")}</div>}
        <p className="mt-4 border-l-2 border-emerald-200 pl-3 text-xs leading-6 text-slate-500">{askedQuestion}</p>
        {(!notice || answer.status === "grounded") && <p className="mt-4 whitespace-pre-wrap text-sm leading-7" lang={answer.language}>{answer.answer}</p>}
        {answer.status === "not_found" && <p className="mt-3 text-xs leading-6 text-slate-500">{t.notFoundHint}</p>}
        {answer.citations.length > 0 && <div className="mt-6"><h3 className="text-sm font-semibold">{t.sources}</h3><ol className="mt-3 space-y-3">{answer.citations.map((citation, index) => {
          const target = answer.evidence.findIndex((item) => item.chunk_id === citation.chunk_id);
          const evidence = target >= 0 ? answer.evidence[target] : undefined;
          return <li key={`${citation.chunk_id}-${index}`} className="rounded-lg border border-slate-200 p-4">
            <div className="flex flex-wrap items-baseline justify-between gap-2"><p className="text-xs font-semibold"><span className="mr-2 rounded bg-emerald-800 px-1.5 py-0.5 text-white">[{num(index + 1)}]</span>{citation.title} · {t.page(num(citation.page))}</p>{target >= 0 && <a href={`#evidence-${target + 1}`} className="text-xs font-semibold text-emerald-800">{t.showInSource}</a>}</div>
            <blockquote className="mt-3 whitespace-pre-wrap border-l-2 border-emerald-600 pl-3 text-sm leading-7">{citation.quote.trim()}</blockquote>
            <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
              <p className="flex items-center gap-1 text-[11px] text-emerald-800"><BadgeCheck size={12} aria-hidden />{t.matches}</p>
              {evidence && <button type="button" onClick={() => openSource({ ...evidence, page: citation.page })} className="text-xs font-semibold text-emerald-800 underline underline-offset-4">{t.viewPage}</button>}
            </div>
          </li>;
        })}</ol></div>}
        {answer.warnings.map((warning) => <p key={warning} className="mt-3 text-xs text-amber-800">{warning}</p>)}
        {answer.trace?.length > 0 && <details className="mt-5 border-t border-slate-100 pt-4">
          <summary className="cursor-pointer text-xs font-semibold">{t.traceTitle}</summary>
          <ol className="mt-3 space-y-2 text-xs text-slate-600">{answer.trace.map((step, index) => <li key={`${step.action}-${index}`}>
            {t.traceSteps[step.action] ?? step.action} · {t.seconds(num(Number((step.duration_ms / 1000).toFixed(2))))} · {step.action === "retrieve_via_mcp" ? t.passages(num(step.result_count)) : t.quotes(num(step.result_count))}
          </li>)}</ol>
        </details>}
        <p className="mt-5 break-all text-[11px] text-slate-400">{t.requestId}: {answer.trace_id}</p>
      </section>}
      {source && <SourceViewer key={source.documentId} source={source} onClose={() => setSource(null)} />}
    </div>
    <aside className="panel min-w-0 p-6"><div className="flex items-center gap-2"><BookOpenText size={18} className="text-emerald-800" /><h2 className="text-sm font-semibold">{t.evidenceTitle}</h2></div>
      {!answer?.evidence.length ? <div className="py-14 text-center"><BookOpenText size={30} className="mx-auto mb-4 text-slate-300" /><p className="text-sm text-slate-500">{t.emptyTitle}</p><p className="mx-auto mt-2 max-w-xs text-xs leading-relaxed text-slate-400">{t.emptyText}</p></div> : <div className="mt-5 space-y-4">{answer.evidence.map((item, index) => {
        const numbers = cited.get(item.chunk_id) ?? [];
        const quotes = answer.citations.filter((citation) => citation.chunk_id === item.chunk_id).map((citation) => citation.quote);
        return <article key={item.chunk_id} id={`evidence-${index + 1}`} className={cn("scroll-mt-6 rounded-lg border p-4 target:ring-2 target:ring-emerald-500", numbers.length ? "border-emerald-300" : "border-slate-200")}>
          <div className="flex flex-wrap items-center justify-between gap-2"><p className="eyebrow">{t.page(num(item.page))} · {item.retrieval_methods.join(" + ")}</p>{numbers.length > 0 && <span className="text-[11px] font-semibold text-emerald-800">{t.cited(numbers.map((number) => `[${num(number)}]`).join(" "))}</span>}</div>
          <h3 className="mt-2 text-sm font-semibold">{item.title}</h3>
          <p className="mt-1 text-xs text-slate-500">{item.agency}</p>
          <p className="mt-3 whitespace-pre-wrap text-xs leading-6 text-slate-600">{quoteSegments(item.text, quotes).map((segment, key) => segment.quoted ? <mark key={key} className="rounded bg-emerald-100 px-0.5 text-emerald-950">{segment.text}</mark> : <span key={key}>{segment.text}</span>)}</p>
          <button type="button" onClick={() => openSource(item)} className="mt-4 text-xs font-semibold text-emerald-800 underline underline-offset-4">{t.viewPage}</button>
        </article>;
      })}</div>}
    </aside>
  </div>;
}
