"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Search, BookOpenText, RefreshCw } from "lucide-react";
import { api, type Answer, type SourceDocument } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { SourceViewer, type SourceSelection } from "@/components/source-viewer";

const statuses: Record<string, string> = {
  grounded: "সূত্রসহ উত্তর", not_found: "প্রাসঙ্গিক তথ্য পাওয়া যায়নি",
  model_unavailable: "উত্তর তৈরির model এখন পাওয়া যাচ্ছে না",
  invalid_citations: "তৈরি করা উত্তর সূত্র যাচাইয়ে উত্তীর্ণ হয়নি",
};

export function AskWorkspace() {
  const [question, setQuestion] = useState("");
  const [askedQuestion, setAskedQuestion] = useState("");
  const [language, setLanguage] = useState("bn");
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
        if (!controller.signal.aborted) setDocumentsError(error instanceof Error ? error.message : "নথির তালিকা পাওয়া যায়নি।");
      });
    return () => controller.abort();
  }, [refresh]);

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
    } catch (error) { setError(error instanceof Error ? error.message : "অনুরোধটি সম্পন্ন হয়নি।"); }
    finally { setPending(false); }
  }

  return <div lang="bn" className="mt-8 grid grid-cols-1 items-start gap-6 xl:grid-cols-[1.1fr_1fr]">
    <div className="min-w-0 space-y-5">
      <form onSubmit={submit} className="panel p-6">
        <div className="mb-5">
          <label htmlFor="source-document" className="text-sm font-semibold">কোন নথিতে খুঁজবেন?</label>
          <div className="mt-3 flex gap-2">
            <select id="source-document" disabled={pending} value={documentId} onChange={(event) => {
              setDocumentId(event.target.value); setAnswer(null); setSource(null);
            }} className="min-w-0 flex-1 rounded-lg border border-slate-200 p-3 text-sm">
              <option value="">সব indexed নথি</option>
              {documents?.map((document) => <option key={document.id} value={document.id}>{document.title} · {document.agency}</option>)}
            </select>
            <button type="button" aria-label="নথির তালিকা হালনাগাদ করুন" disabled={pending} onClick={() => setRefresh((value) => value + 1)} className="rounded-lg border border-slate-200 px-3 hover:bg-slate-50"><RefreshCw size={16} /></button>
          </div>
          {!documents && !documentsError && <p role="status" className="mt-2 text-xs text-slate-500">নথির তালিকা আনা হচ্ছে…</p>}
          {documentsError && <p role="alert" className="mt-3 text-sm text-amber-800">{documentsError} সার্ভিস চালু করে তালিকা হালনাগাদ করুন।</p>}
          {documents?.length === 0 && <p className="mt-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">এখনো কোনো নথি index করা হয়নি। যাচাইকৃত নথি যোগ হলে সূত্রসহ প্রশ্নোত্তর ব্যবহার করতে পারবেন।</p>}
        </div>
        <label htmlFor="question" className="text-sm font-semibold">কী জানতে চান?</label>
        <textarea id="question" required maxLength={4000} disabled={pending} value={question} onChange={(event) => setQuestion(event.target.value)} rows={5} placeholder="নির্বাচিত নথি সম্পর্কে প্রশ্ন লিখুন…" className="mt-4 w-full resize-y rounded-lg border border-slate-300 p-4 text-sm leading-relaxed outline-emerald-700" />
        <div className="mt-4 flex flex-wrap justify-between gap-3">
          <select aria-label="উত্তরের ভাষা" disabled={pending} value={language} onChange={(event) => setLanguage(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2 text-sm"><option value="bn">বাংলা</option><option value="en">English</option></select>
          <Button disabled={pending || !question.trim()} type="submit"><Search size={16} />{pending ? "সূত্র খোঁজা ও উত্তর তৈরি হচ্ছে…" : "সূত্রসহ উত্তর খুঁজুন"}</Button>
        </div>
      </form>
      {error && <p role="alert" className="rounded-lg bg-amber-50 p-4 text-sm text-amber-900">{error}</p>}
      {answer && <section aria-live="polite" className="panel p-6">
        <h2 className="mb-3 font-semibold">{statuses[answer.status] ?? answer.status}</h2>
        <p className="mb-4 border-l-2 border-emerald-200 pl-3 text-xs leading-6 text-slate-500">{askedQuestion}</p>
        <p className="whitespace-pre-wrap text-sm leading-7" lang={answer.language}>{answer.answer}</p>
        {answer.status === "not_found" && <p className="mt-3 text-xs leading-6 text-slate-500">প্রশ্নের শব্দ বদলে বা অন্য নথি বেছে আবার খুঁজতে পারেন। এই ফল পুরো সরকারি প্রকাশনার সংগ্রহ সম্পর্কে সিদ্ধান্ত নয়।</p>}
        {answer.warnings.map((warning) => <p key={warning} className="mt-3 text-xs text-amber-800">{warning}</p>)}
        {answer.trace?.length > 0 && <details className="mt-5 border-t border-slate-100 pt-4">
          <summary className="cursor-pointer text-xs font-semibold">উত্তরটি কীভাবে পাওয়া গেল</summary>
          <ol className="mt-3 space-y-2 text-xs text-slate-600">{answer.trace.map((step, index) => <li key={`${step.action}-${index}`}>
            {step.action === "retrieve_via_mcp" ? "নথিতে অনুসন্ধান" : "উত্তর ও সূত্র যাচাই"} · {(step.duration_ms / 1000).toFixed(2)} সেকেন্ড · {step.result_count}টি {step.action === "retrieve_via_mcp" ? "অংশ" : "উদ্ধৃতি"}
          </li>)}</ol>
        </details>}
        <p className="mt-5 break-all text-[11px] text-slate-400">Request ID: {answer.trace_id}</p>
      </section>}
      {source && <SourceViewer key={source.documentId} source={source} onClose={() => setSource(null)} />}
    </div>
    <aside className="panel min-w-0 p-6">
      <div className="flex items-center gap-2"><BookOpenText size={18} className="text-emerald-800" /><h2 className="text-sm font-semibold">উত্তরের সূত্র</h2></div>
      {!answer?.evidence.length ? <div className="py-14 text-center"><BookOpenText size={30} className="mx-auto mb-4 text-slate-300" /><p className="text-sm text-slate-500">প্রাসঙ্গিক নথির অংশ এখানে দেখা যাবে।</p></div> : <>
        {answer.citations.length > 0 && <section className="mt-5 space-y-4" aria-label="যাচাইকৃত উদ্ধৃতি">
          <p className="text-xs leading-6 text-slate-500">উদ্ধৃতিগুলো পাওয়া লেখার সঙ্গে মেলানো হয়েছে। সিদ্ধান্ত নেওয়ার আগে মূল পৃষ্ঠা যাচাই করুন।</p>
          {answer.citations.map((citation, index) => {
            const evidence = answer.evidence.find((item) => item.chunk_id === citation.chunk_id);
            return <article key={`${citation.chunk_id}-${index}`} className="rounded-lg border border-emerald-200 bg-emerald-50/40 p-4">
              <p className="text-xs font-semibold text-emerald-800">উদ্ধৃতি {index + 1} · পৃষ্ঠা {citation.page}</p>
              <h3 className="mt-2 text-sm font-semibold">{citation.title}</h3>
              <blockquote className="mt-3 whitespace-pre-wrap border-l-2 border-emerald-300 pl-3 text-sm leading-7">{citation.quote}</blockquote>
              {evidence && <button type="button" onClick={() => openSource(evidence)} className="mt-4 text-xs font-semibold text-emerald-800 underline underline-offset-4">মূল পৃষ্ঠা দেখুন</button>}
            </article>;
          })}
        </section>}
        <details className="mt-5" open={answer.citations.length === 0}>
          <summary className="cursor-pointer text-sm font-semibold">পাওয়া সব অংশ ({answer.evidence.length})</summary>
          <div className="mt-4 space-y-4">{answer.evidence.map((item) => <article key={item.chunk_id} className="rounded-lg border border-slate-200 p-4">
            <p className="text-xs text-slate-500">পৃষ্ঠা {item.page} · {item.agency}</p><h3 className="mt-2 text-sm font-semibold">{item.title}</h3>
            <p className="mt-3 whitespace-pre-wrap text-xs leading-6 text-slate-600">{item.text}</p>
            <button type="button" onClick={() => openSource(item)} className="mt-4 text-xs font-semibold text-emerald-800 underline underline-offset-4">মূল পৃষ্ঠা দেখুন</button>
          </article>)}</div>
        </details>
      </>}
    </aside>
  </div>;
}
