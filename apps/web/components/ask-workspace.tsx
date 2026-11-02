"use client";

import { useState, type FormEvent } from "react";
import { Search, ArrowUpRight, BookOpenText, BadgeCheck, CircleSlash, TriangleAlert, type LucideIcon } from "lucide-react";
import { api, type Answer } from "@/lib/api";
import { citationNumbers, quoteSegments } from "@/lib/citations";
import { formatNumber } from "@/lib/i18n";
import { useMessages } from "@/components/locale-provider";
import { Button } from "@/components/ui/button";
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
  const [language, setLanguage] = useState<string>(locale);
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault(); setPending(true); setError(""); setAnswer(null);
    try { setAnswer(await api<Answer>("/ask", { method: "POST", body: JSON.stringify({ question, language }) })); }
    catch (error) { setError(error instanceof Error ? error.message : t.failed); }
    finally { setPending(false); }
  }
  const num = (value: number) => formatNumber(locale, value);
  const notice = answer ? t.statuses[answer.status] : undefined;
  const style = answer ? tones[answer.status] : undefined;
  const cited = citationNumbers(answer?.citations ?? []);
  return <div className="mt-8 grid items-start gap-6 xl:grid-cols-[1.1fr_1fr]">
    <div className="space-y-5">
      <form onSubmit={submit} className="panel p-6">
        <label htmlFor="question" className="text-sm font-semibold">{t.question}</label>
        <textarea id="question" required minLength={1} maxLength={4000} value={question} onChange={(e) => setQuestion(e.target.value)} rows={5} placeholder={t.placeholder} className="mt-4 w-full resize-y rounded-lg border border-slate-300 p-4 text-sm leading-relaxed outline-emerald-700" />
        <div className="mt-4 flex flex-wrap justify-between gap-3">
          <select aria-label={t.answerLanguage} value={language} onChange={(e) => setLanguage(e.target.value)} className="rounded-lg border border-slate-200 px-3 py-2 text-sm"><option value="bn">বাংলা</option><option value="en">English</option></select>
          <Button disabled={pending || !question.trim()} type="submit"><Search size={16} />{pending ? t.pending : t.submit}</Button>
        </div>
      </form>
      {error && <p role="alert" className="rounded-lg bg-amber-50 p-4 text-sm text-amber-900">{error}</p>}
      {answer && <section aria-live="polite" className="panel p-6">
        {notice && style ? <div className={cn("flex gap-3 rounded-lg p-4", style.tone)}><style.icon size={18} className="mt-0.5 shrink-0" aria-hidden /><div><p className="text-sm font-semibold">{notice.label}</p><p className="mt-1 text-xs leading-relaxed opacity-80">{notice.detail}</p></div></div> : <div className="eyebrow">{answer.status.replaceAll("_", " ")}</div>}
        {(!notice || answer.status === "grounded") && <p className="mt-5 whitespace-pre-wrap text-sm leading-7" lang={answer.language}>{answer.answer}</p>}
        {answer.citations.length > 0 && <div className="mt-6"><h3 className="text-sm font-semibold">{t.sources}</h3><ol className="mt-3 space-y-3">{answer.citations.map((citation, index) => {
          const target = answer.evidence.findIndex((item) => item.chunk_id === citation.chunk_id);
          return <li key={`${citation.chunk_id}-${index}`} className="rounded-lg border border-slate-200 p-4">
            <div className="flex flex-wrap items-baseline justify-between gap-2"><p className="text-xs font-semibold"><span className="mr-2 rounded bg-emerald-800 px-1.5 py-0.5 text-white">[{num(index + 1)}]</span>{citation.title} · {t.page(num(citation.page))}</p>{target >= 0 && <a href={`#evidence-${target + 1}`} className="text-xs font-semibold text-emerald-800">{t.showInSource}</a>}</div>
            <blockquote className="mt-3 whitespace-pre-wrap border-l-2 border-emerald-600 pl-3 text-sm leading-7">{citation.quote.trim()}</blockquote>
            <p className="mt-2 flex items-center gap-1 text-[11px] text-emerald-800"><BadgeCheck size={12} aria-hidden />{t.matches}</p>
          </li>;
        })}</ol></div>}
        {answer.warnings.map((warning) => <p key={warning} className="mt-3 text-xs text-amber-800">{warning}</p>)}<p className="mt-6 break-all text-[11px] text-slate-400">{t.trace}: {answer.trace_id}</p>
      </section>}
    </div>
    <aside className="panel p-6"><div className="flex items-center gap-2"><BookOpenText size={18} className="text-emerald-800" /><h2 className="text-sm font-semibold">{t.evidenceTitle}</h2></div>
      {!answer?.evidence.length ? <div className="py-14 text-center"><BookOpenText size={30} className="mx-auto mb-4 text-slate-300" /><p className="text-sm text-slate-500">{t.emptyTitle}</p><p className="mx-auto mt-2 max-w-xs text-xs leading-relaxed text-slate-400">{t.emptyText}</p></div> : <div className="mt-5 space-y-4">{answer.evidence.map((item, index) => {
        const numbers = cited.get(item.chunk_id) ?? [];
        const quotes = answer.citations.filter((citation) => citation.chunk_id === item.chunk_id).map((citation) => citation.quote);
        return <article key={item.chunk_id} id={`evidence-${index + 1}`} className={cn("scroll-mt-6 rounded-lg border p-4 target:ring-2 target:ring-emerald-500", numbers.length ? "border-emerald-300" : "border-slate-200")}>
          <div className="flex flex-wrap items-center justify-between gap-2"><p className="eyebrow">{t.page(num(item.page))} · {item.retrieval_methods.join(" + ")}</p>{numbers.length > 0 && <span className="text-[11px] font-semibold text-emerald-800">{t.cited(numbers.map((number) => `[${num(number)}]`).join(" "))}</span>}</div>
          <h3 className="mt-2 text-sm font-semibold">{item.title}</h3>
          <p className="mt-3 whitespace-pre-wrap text-xs leading-6 text-slate-600">{quoteSegments(item.text, quotes).map((segment, key) => segment.quoted ? <mark key={key} className="rounded bg-emerald-100 px-0.5 text-emerald-950">{segment.text}</mark> : <span key={key}>{segment.text}</span>)}</p>
          <a href={`${item.official_url}#page=${item.page}`} target="_blank" rel="noreferrer" className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-emerald-800">{t.original} <ArrowUpRight size={12} /></a>
        </article>;
      })}</div>}
    </aside>
  </div>;
}
