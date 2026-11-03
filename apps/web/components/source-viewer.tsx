"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowUpRight, X } from "lucide-react";
import { api, type DocumentPage } from "@/lib/api";

export type SourceSelection = {
  documentId: string; page: number; title: string; officialUrl: string;
};

export function SourceViewer({ source, onClose }: {
  source: SourceSelection; onClose: () => void;
}) {
  const pageKey = `${source.documentId}:${source.page}`;
  const viewer = useRef<HTMLElement>(null);
  const [pageState, setPageState] = useState<{
    key: string; data?: DocumentPage; error?: string;
  } | null>(null);
  const [pdfState, setPdfState] = useState<{
    id: string; url?: string; error?: string;
  } | null>(null);

  useEffect(() => {
    viewer.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [source.documentId, source.page]);

  useEffect(() => {
    const controller = new AbortController();
    api<DocumentPage>(
      `/documents/${encodeURIComponent(source.documentId)}/pages/${source.page}`,
      { signal: controller.signal },
    ).then((data) => setPageState({ key: pageKey, data })).catch((error) => {
      if (!controller.signal.aborted) {
        setPageState({ key: pageKey, error: error instanceof Error ? error.message : "পৃষ্ঠা পাওয়া যায়নি।" });
      }
    });
    return () => controller.abort();
  }, [source.documentId, source.page, pageKey]);

  useEffect(() => {
    const controller = new AbortController();
    let objectUrl: string | undefined;
    async function loadPdf() {
      try {
        const response = await fetch(`/api/documents/${encodeURIComponent(source.documentId)}/pdf`, {
          signal: controller.signal, cache: "no-store",
        });
        if (!response.ok) {
          const body = await response.json().catch(() => null);
          throw new Error(body?.error?.message ?? "এই source version-এর PDF এখন দেখা যাচ্ছে না।");
        }
        if (!response.headers.get("content-type")?.includes("application/pdf")) {
          throw new Error("সার্ভিস থেকে PDF পাওয়া যায়নি।");
        }
        const blob = await response.blob();
        if (!controller.signal.aborted) {
          objectUrl = URL.createObjectURL(blob);
          setPdfState({ id: source.documentId, url: objectUrl });
        }
      } catch (error) {
        if (!controller.signal.aborted) {
          setPdfState({ id: source.documentId, error: error instanceof Error ? error.message : "PDF পাওয়া যায়নি।" });
        }
      }
    }
    void loadPdf();
    return () => {
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [source.documentId]);

  const page = pageState?.key === pageKey ? pageState : null;
  const pdf = pdfState?.id === source.documentId ? pdfState : null;
  const original = `${source.officialUrl.split("#")[0]}#page=${source.page}`;

  return <section ref={viewer} className="panel mt-6 overflow-hidden" aria-label="মূল সূত্রের পৃষ্ঠা">
    <div className="flex items-start justify-between gap-4 border-b border-slate-200 p-5">
      <div><p className="text-xs font-semibold text-emerald-800">মূল সূত্র · পৃষ্ঠা {source.page}</p><h3 className="mt-2 text-sm font-semibold">{source.title}</h3></div>
      <button type="button" onClick={onClose} aria-label="সূত্র বন্ধ করুন" className="rounded p-1 hover:bg-slate-100"><X size={18} /></button>
    </div>
    {!pdf && <p role="status" className="p-5 text-sm text-slate-500">সংরক্ষিত PDF যাচাই করে আনা হচ্ছে…</p>}
    {pdf?.error && <p role="alert" className="m-5 rounded-lg bg-amber-50 p-4 text-sm text-amber-900">{pdf.error} নিচের সরকারি source link ব্যবহার করতে পারেন; সেখানে সংস্করণ বদলে থাকতে পারে।</p>}
    {pdf?.url && <>
      <iframe title={`${source.title}, পৃষ্ঠা ${source.page}`} src={`${pdf.url}#page=${source.page}`} className="h-[560px] w-full bg-slate-100" />
      <p className="px-5 pt-3 text-xs text-slate-500">PDF দেখা না গেলে <a className="underline" href={`${pdf.url}#page=${source.page}`} target="_blank" rel="noreferrer">আলাদা ট্যাবে খুলুন</a>। সংরক্ষিত ফাইলের checksum indexed সংস্করণের সঙ্গে মেলানো হয়েছে।</p>
    </>}
    <div className="space-y-4 p-5">
      <a href={original} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-800">সরকারি website-এ খুলুন <ArrowUpRight size={12} /></a>
      {page?.error && <p role="alert" className="text-sm text-amber-800">{page.error}</p>}
      {page?.data && <details>
        <summary className="cursor-pointer text-sm font-semibold">এই পৃষ্ঠার অনুসন্ধানযোগ্য লেখা</summary>
        <p className="mt-3 text-xs text-slate-500">এগুলো নির্বাচিত অংশ; সম্পূর্ণ পৃষ্ঠা ও বিন্যাসের জন্য PDF দেখুন।</p>
        <div className="mt-4 space-y-3">{page.data.passages.map((passage) => <p key={passage.chunk_id} className="whitespace-pre-wrap rounded-lg bg-slate-50 p-4 text-sm leading-7">{passage.text}</p>)}</div>
      </details>}
    </div>
  </section>;
}
