"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { RefreshCw, FolderDown, ArrowUpRight } from "lucide-react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";

type Candidate = { title: string; source_page_url: string; official_pdf_url: string };
type AcquisitionJob = {
  id: string; kind: "discover" | "download"; site: string; status: string; stage: string;
  attempts: number; max_attempts: number; updated_at: number; error_code: string | null;
  result: { candidates?: Candidate[]; candidate_count?: number; truncated?: boolean;
    source_id?: string; page_count?: number; extraction_status?: string } | null;
};
type QueueState = { enabled: boolean; jobs: AcquisitionJob[]; max_pending: number; active_count: number };

const stages: Record<string, string> = {
  queued: "Worker-এর অপেক্ষায়", retry_wait: "পুনরায় চেষ্টা করার অপেক্ষায়",
  discovering: "সরকারি প্রকাশনা খোঁজা হচ্ছে", fetching_publisher: "প্রকাশকের page যাচাই হচ্ছে",
  downloading_pdf: "PDF download হচ্ছে", extracting_text: "PDF থেকে লেখা উদ্ধার হচ্ছে",
  ocr: "বাংলা OCR চলছে", needs_review: "মানব review প্রয়োজন", succeeded: "অনুসন্ধান সম্পূর্ণ",
  failed: "কাজটি সম্পন্ন হয়নি", cancelled: "বাতিল করা হয়েছে",
};
const errors: Record<string, string> = {
  acquisition_disabled: "Source collection চালু করা হয়নি। Operator configuration পরীক্ষা করুন।",
  queue_full: "Queue পূর্ণ। কিছু কাজ শেষ হলে আবার চেষ্টা করুন।",
  idempotency_conflict: "এই request key অন্য কাজের জন্য ব্যবহৃত হয়েছে। নতুন অনুরোধ দিন।",
  job_not_queued: "চলমান বা সম্পূর্ণ কাজ বাতিল করা যায় না।",
  source_unavailable: "উৎসে সংযোগ পাওয়া যায়নি। সীমিত সংখ্যকবার পুনরায় চেষ্টা করা হবে।",
  source_validation_failed: "উৎসের নিয়ম, PDF link, source ID বা extraction যাচাই ব্যর্থ হয়েছে।",
  processing_failed: "Download/extraction/OCR সম্পন্ন হয়নি। Worker-এর dependencies ও output পরীক্ষা করুন।",
  worker_interrupted: "আগের worker বন্ধ হয়েছে; কাজ recover করা হচ্ছে।",
};

export function AcquisitionWorkspace() {
  const [queue, setQueue] = useState<QueueState | null>(null);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [busy, setBusy] = useState(false);
  const [kind, setKind] = useState<"discover" | "download">("discover");
  const [site, setSite] = useState("cabinet");
  const [maxPages, setMaxPages] = useState(3);
  const [pageUrl, setPageUrl] = useState("");
  const [pdfUrl, setPdfUrl] = useState("");
  const [sourceId, setSourceId] = useState("");
  const [runOcr, setRunOcr] = useState(false);
  const [notice, setNotice] = useState("");
  const requestKey = useRef<{ fingerprint: string; key: string } | null>(null);
  const form = useRef<HTMLFormElement>(null);

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    async function load() {
      try {
        const data = await api<QueueState>("/acquisition/jobs", { signal: controller.signal });
        if (controller.signal.aborted) return;
        setQueue(data); setError("");
        if (data.enabled && data.active_count > 0) {
          timer = setTimeout(load, 2500);
        }
      } catch (error) {
        if (!controller.signal.aborted) setError(error instanceof Error ? error.message : "Queue দেখা যাচ্ছে না।");
      }
    }
    void load();
    return () => { controller.abort(); if (timer) clearTimeout(timer); };
  }, [refresh]);

  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setNotice(""); setError("");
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
      setNotice(result.created ? "কাজটি queue-তে যোগ হয়েছে। নিচে অগ্রগতি দেখুন।" : "এই অনুরোধের কাজ আগে থেকেই আছে। সেটির অগ্রগতি নিচে দেখুন।");
      requestKey.current = null;
      setRefresh((value) => value + 1);
    } catch (error) {
      const message = error instanceof Error ? error.message : "অনুরোধটি সম্পন্ন হয়নি।";
      setError(errors[message] ?? message);
    } finally { setBusy(false); }
  }

  async function cancel(id: string) {
    setBusy(true); setError("");
    try {
      await api(`/acquisition/jobs/${encodeURIComponent(id)}/cancel`, { method: "POST" });
      setRefresh((value) => value + 1);
    } catch (error) {
      const message = error instanceof Error ? error.message : "কাজ বাতিল হয়নি।";
      setError(errors[message] ?? message);
    } finally { setBusy(false); }
  }

  function choose(candidate: Candidate, candidateSite: string) {
    setKind("download"); setSite(candidateSite); setPageUrl(candidate.source_page_url);
    setPdfUrl(candidate.official_pdf_url); setSourceId(""); setNotice("");
    form.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  return <div className="mt-8 grid grid-cols-1 items-start gap-6 xl:grid-cols-[0.9fr_1.1fr]">
    <div className="min-w-0 space-y-4">
      {queue && !queue.enabled && <div className="rounded-lg border border-amber-200 bg-amber-50 p-5 text-sm leading-7 text-amber-900">
        <p className="font-semibold">Source collection বন্ধ আছে</p>
        <p>Local operator ব্যবহারের জন্য migration চালিয়ে <code>ENABLE_ACQUISITION_JOBS=true</code> সেট করুন এবং MCP/API restart করুন। তারপর আলাদা terminal-এ <code>npm run acquisition:worker</code> চালান।</p>
      </div>}
      <form ref={form} onSubmit={submit} className="panel min-w-0 space-y-5 p-6">
        <fieldset disabled={busy || !queue?.enabled} className="min-w-0 space-y-5 disabled:opacity-60">
          <div><label className="text-sm font-semibold" htmlFor="acquisition-kind">কী করতে চান?</label>
            <select id="acquisition-kind" value={kind} onChange={(event) => setKind(event.target.value as "discover" | "download")} className="mt-2 w-full rounded-lg border border-slate-200 p-3 text-sm"><option value="discover">সরকারি archive-এ নথি খুঁজুন</option><option value="download">একটি linked PDF সংগ্রহ করুন</option></select></div>
          <div><label className="text-sm font-semibold" htmlFor="source-site">সরকারি উৎস</label>
            <select id="source-site" value={site} onChange={(event) => setSite(event.target.value)} className="mt-2 w-full rounded-lg border border-slate-200 p-3 text-sm"><option value="cabinet">মন্ত্রিপরিষদ বিভাগ</option><option value="mopa">জনপ্রশাসন মন্ত্রণালয়</option></select></div>
          {kind === "discover" ? <div><label className="text-sm font-semibold" htmlFor="discovery-pages">সর্বোচ্চ কতটি web page দেখবে?</label><input id="discovery-pages" type="number" min={1} max={100} required value={maxPages} onChange={(event) => setMaxPages(Number(event.target.value))} className="mt-2 w-full rounded-lg border border-slate-200 p-3 text-sm" /></div> : <>
            <div><label className="text-sm font-semibold" htmlFor="source-id">Source ID / নতুন edition ID</label><input id="source-id" required maxLength={128} pattern="[A-Za-z0-9_-]+" value={sourceId} onChange={(event) => setSourceId(event.target.value)} className="mt-2 w-full rounded-lg border border-slate-200 p-3 text-sm" /><p className="mt-2 text-xs leading-6 text-slate-500">একই ID-তে বদলানো নথি রাখা যাবে না। নতুন edition-এর জন্য নতুন ID দিন।</p></div>
            <div><label className="text-sm font-semibold" htmlFor="publisher-page">সরকারি detail page URL</label><input id="publisher-page" type="url" required maxLength={2048} value={pageUrl} onChange={(event) => setPageUrl(event.target.value)} className="mt-2 w-full rounded-lg border border-slate-200 p-3 text-sm" /></div>
            <div><label className="text-sm font-semibold" htmlFor="source-pdf">ওই page-এর linked PDF URL</label><input id="source-pdf" type="url" required maxLength={2048} value={pdfUrl} onChange={(event) => setPdfUrl(event.target.value)} className="mt-2 w-full rounded-lg border border-slate-200 p-3 text-sm" /></div>
            <label className="flex items-start gap-3 text-sm leading-6"><input type="checkbox" checked={runOcr} onChange={(event) => setRunOcr(event.target.checked)} className="mt-1" />প্রয়োজনে বাংলা OCR চালান; worker-এ Tesseract ben+eng লাগবে।</label>
          </>}
          <Button type="submit"><FolderDown size={16} />{busy ? "অনুরোধ পাঠানো হচ্ছে…" : "কাজটি queue-তে দিন"}</Button>
        </fieldset>
        <p className="text-xs leading-6 text-slate-500">Download বা OCR সম্পূর্ণ হওয়া মানে approval নয়। এই workspace কোনো নথি স্বয়ংক্রিয়ভাবে index করে না।</p>
      </form>
      {notice && <p role="status" className="rounded-lg bg-emerald-50 p-4 text-sm leading-6 text-emerald-900">{notice}</p>}
      {error && <p role="alert" className="rounded-lg bg-amber-50 p-4 text-sm leading-6 text-amber-900">{error}</p>}
    </div>
    <section className="panel min-w-0 p-6" aria-label="সংগ্রহের কাজের তালিকা">
      <div className="flex items-center justify-between gap-3"><h2 className="font-semibold">সাম্প্রতিক কাজ</h2><button type="button" aria-label="কাজের তালিকা হালনাগাদ করুন" onClick={() => setRefresh((value) => value + 1)} className="rounded-lg border border-slate-200 p-2"><RefreshCw size={16} /></button></div>
      {queue?.enabled && <p className="mt-3 text-xs text-slate-500">চলমান ও অপেক্ষমান: {queue.active_count}টি</p>}
      {!queue && !error && <p role="status" className="mt-5 text-sm text-slate-500">Queue আনা হচ্ছে…</p>}
      {queue?.jobs.length === 0 && <p className="mt-5 text-sm leading-7 text-slate-500">এখনো কোনো কাজ নেই। একটি অনুসন্ধানের অনুরোধ দিয়ে শুরু করুন।</p>}
      <div className="mt-5 space-y-5">{queue?.jobs.map((job) => <article key={job.id} className="min-w-0 rounded-lg border border-slate-200 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2"><h3 className="text-sm font-semibold">{job.site === "cabinet" ? "মন্ত্রিপরিষদ বিভাগ" : "জনপ্রশাসন মন্ত্রণালয়"} · {job.kind === "discover" ? "অনুসন্ধান" : "PDF সংগ্রহ"}</h3><span className="rounded bg-slate-100 px-2 py-1 text-xs">{stages[job.stage] ?? job.stage}</span></div>
        <p className="mt-3 text-xs text-slate-500">চেষ্টা {job.attempts}/{job.max_attempts} · {new Date(job.updated_at * 1000).toLocaleString("bn-BD", { timeZone: "Asia/Dhaka" })}</p>
        {job.status === "queued" && <p className="mt-2 text-xs leading-6 text-slate-500">আলাদা worker চালু থাকলে কাজটি শুরু হবে।</p>}
        {job.error_code && <p className="mt-3 text-xs leading-6 text-amber-800">{job.status === "failed" && job.error_code === "source_unavailable" ? "সীমিত পুনরায় চেষ্টার পরেও উৎসে সংযোগ পাওয়া যায়নি। পরে নতুন অনুরোধ দিতে পারেন।" : job.status === "failed" && job.error_code === "worker_interrupted" ? "Worker বারবার বন্ধ হওয়ায় কাজটি থেমেছে। পরে নতুন অনুরোধ দিতে পারেন।" : errors[job.error_code] ?? job.error_code}</p>}
        {job.status === "needs_review" && <p className="mt-3 break-words text-sm leading-7 text-emerald-900">Source: {job.result?.source_id} · {job.result?.page_count} পৃষ্ঠা। মূল PDF ও extracted/OCR text যাচাই করে register-এ অনুমোদন দিন।</p>}
        {job.result?.extraction_status && <p className="mt-2 text-xs text-slate-500">লেখার অবস্থা: {({ extracted: "লেখা পাওয়া গেছে", needs_ocr: "OCR প্রয়োজন", needs_review: "লেখা যাচাই প্রয়োজন" } as Record<string, string>)[job.result.extraction_status] ?? job.result.extraction_status}</p>}
        {job.result?.candidate_count !== undefined && <p className="mt-3 text-sm">{job.result.candidate_count}টি সম্ভাব্য PDF পাওয়া গেছে।{job.result.truncated ? " সম্পূর্ণ তালিকা extraction output-এ আছে।" : ""}</p>}
        {job.result?.candidates && <details className="mt-3"><summary className="cursor-pointer text-sm font-semibold">সম্ভাব্য নথি দেখুন</summary><div className="mt-3 space-y-4">{job.result.candidates.slice(0, 20).map((candidate) => <div key={`${candidate.source_page_url}:${candidate.official_pdf_url}`} className="min-w-0 border-t border-slate-100 pt-3">
          <p className="break-words text-sm leading-7">{candidate.title || "শিরোনাম যাচাই প্রয়োজন"}</p><a href={candidate.source_page_url} target="_blank" rel="noreferrer" className="mt-2 inline-flex items-center gap-1 text-xs text-emerald-800">সরকারি page <ArrowUpRight size={12} /></a><button type="button" disabled={busy || !queue.enabled} onClick={() => choose(candidate, job.site)} className="ml-4 text-xs font-semibold text-emerald-800 underline">এই PDF সংগ্রহ করুন</button>
        </div>)}</div><p className="mt-3 text-xs text-slate-500">সর্বোচ্চ প্রথম ২০টি candidate এখানে দেখানো হচ্ছে।</p></details>}
        {job.status === "queued" && <button type="button" disabled={busy} onClick={() => cancel(job.id)} className="mt-3 text-xs text-rose-700 underline">কাজটি বাতিল করুন</button>}
        <p className="mt-3 break-all text-[10px] text-slate-400">Job ID: {job.id}</p>
      </article>)}</div>
    </section>
  </div>;
}
