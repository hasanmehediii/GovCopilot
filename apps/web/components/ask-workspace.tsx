"use client";

import { useState, type FormEvent } from "react";
import { Search, ArrowUpRight, BookOpenText } from "lucide-react";
import { api, type Answer } from "@/lib/api";
import { Button } from "@/components/ui/button";

export function AskWorkspace() {
  const [question, setQuestion] = useState("");
  const [language, setLanguage] = useState("bn");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent) {
    event.preventDefault(); setPending(true); setError(""); setAnswer(null);
    try { setAnswer(await api<Answer>("/ask", { method: "POST", body: JSON.stringify({ question, language }) })); }
    catch (error) { setError(error instanceof Error ? error.message : "Request failed."); }
    finally { setPending(false); }
  }
  return <div className="mt-8 grid items-start gap-6 xl:grid-cols-[1.1fr_1fr]">
    <div className="space-y-5">
      <form onSubmit={submit} className="panel p-6">
        <label htmlFor="question" className="text-sm font-semibold">What would you like to understand?</label>
        <textarea id="question" required minLength={1} maxLength={4000} value={question} onChange={(e) => setQuestion(e.target.value)} rows={5} placeholder="Ask a question about your indexed documents…" className="mt-4 w-full resize-y rounded-lg border border-slate-300 p-4 text-sm leading-relaxed outline-emerald-700" />
        <div className="mt-4 flex flex-wrap justify-between gap-3">
          <select aria-label="Answer language" value={language} onChange={(e) => setLanguage(e.target.value)} className="rounded-lg border border-slate-200 px-3 py-2 text-sm"><option value="bn">বাংলা</option><option value="en">English</option></select>
          <Button disabled={pending || !question.trim()} type="submit"><Search size={16} />{pending ? "Finding evidence…" : "Ask with sources"}</Button>
        </div>
      </form>
      {error && <p role="alert" className="rounded-lg bg-amber-50 p-4 text-sm text-amber-900">{error}</p>}
      {answer && <section aria-live="polite" className="panel p-6"><div className="eyebrow mb-4">{answer.status.replaceAll("_", " ")}</div><p className="whitespace-pre-wrap text-sm leading-7" lang={answer.language}>{answer.answer}</p>{answer.warnings.map((warning) => <p key={warning} className="mt-3 text-xs text-amber-800">{warning}</p>)}<p className="mt-6 break-all text-[11px] text-slate-400">Trace: {answer.trace_id}</p></section>}
    </div>
    <aside className="panel p-6"><div className="flex items-center gap-2"><BookOpenText size={18} className="text-emerald-800" /><h2 className="text-sm font-semibold">Source evidence</h2></div>
      {!answer?.evidence.length ? <div className="py-14 text-center"><BookOpenText size={30} className="mx-auto mb-4 text-slate-300" /><p className="text-sm text-slate-500">Your source passages will appear here.</p><p className="mx-auto mt-2 max-w-xs text-xs leading-relaxed text-slate-400">Start by ingesting verified documents. An empty collection returns an honest “not found”.</p></div> : <div className="mt-5 space-y-4">{answer.evidence.map((item) => <article key={item.chunk_id} className="rounded-lg border border-slate-200 p-4"><p className="eyebrow">Page {item.page} · {item.retrieval_methods.join(" + ")}</p><h3 className="mt-2 text-sm font-semibold">{item.title}</h3><p className="mt-3 whitespace-pre-wrap text-xs leading-6 text-slate-600">{item.text}</p><a href={`${item.official_url}#page=${item.page}`} target="_blank" rel="noreferrer" className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-emerald-800">Original source <ArrowUpRight size={12} /></a></article>)}</div>}
    </aside>
  </div>;
}
