"use client";

import { useEffect, useRef, useState } from "react";
import { api, ApiError, requestError, type EditionLink } from "@/lib/api";
import { explanationState, type ExplanationInfo, type SectionExplanationResponse, type SectionRequest } from "@/lib/simplify";
import { simplifyMessages } from "@/lib/simplify-messages";
import { formatNumber } from "@/lib/i18n";
import { useAuth } from "@/components/auth-provider";
import { useMessages } from "@/components/locale-provider";
import { EvidenceDetails } from "@/components/evidence-details";
import { Button } from "@/components/ui/button";

/** Mounted per exact evidence/language selection; aborts on navigation or replacement. */
export function SectionExplanation({ request, autoStart = false, openPage, openEdition }: {
  request: SectionRequest; autoStart?: boolean; openPage: (page: number, text: string) => void;
  openEdition?: (edition: EditionLink, trigger: HTMLButtonElement) => void;
}) {
  const { locale, t: messages } = useMessages();
  const t = simplifyMessages[locale];
  const { me } = useAuth();
  const [attempt, setAttempt] = useState(autoStart ? 1 : 0);
  const [result, setResult] = useState<SectionExplanationResponse | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [reviewError, setReviewError] = useState<unknown>(null);
  const [reviewing, setReviewing] = useState(false);
  const [completed, setCompleted] = useState(0);
  const reviewController = useRef<AbortController | null>(null);
  const { document_id, version, section, page, language } = request;
  useEffect(() => {
    if (!attempt) return;
    const controller = new AbortController();
    api<SectionExplanationResponse>("/simplify", { method: "POST", signal: controller.signal,
      body: JSON.stringify({ document_id, version, section, page, language }),
    }).then((value) => {
      if (value.document_id !== document_id || value.version !== version || value.language !== language) throw new ApiError("Mismatched section response", 200);
      if (!controller.signal.aborted) setResult(value);
    }).catch((failure) => { if (!controller.signal.aborted) setError(failure); })
      .finally(() => { if (!controller.signal.aborted) setCompleted(attempt); });
    return () => controller.abort();
  }, [attempt, document_id, version, section, page, language]);
  useEffect(() => () => reviewController.current?.abort(), []);
  const pending = attempt > completed;
  const state = result ? explanationState(result) : null;
  const reviewer = !!me && (me.auth_mode === "off" || me.user.roles.includes("reviewer"));
  async function review(decision: "approve" | "reject") {
    if (!reviewer || !result?.explanation || state !== "draft" || reviewing || pending) return;
    if (!window.confirm(decision === "approve" ? t.confirmApprove : t.confirmReject)) return;
    const controller = new AbortController(); reviewController.current = controller;
    setReviewing(true); setReviewError(null);
    try {
      const info = await api<ExplanationInfo>(`/simplify/explanations/${result.explanation.id}/review`, {
        method: "POST", signal: controller.signal, body: JSON.stringify({ decision }),
      });
      if (!controller.signal.aborted) setResult({ ...result, status: info.review_status === "reviewed" ? "reviewed" : result.status, explanation: info });
    } catch (failure) { if (!controller.signal.aborted) setReviewError(failure); }
    finally { if (!controller.signal.aborted) setReviewing(false); }
  }
  return <section className="space-y-4 border-t border-slate-200 p-4 sm:p-5" aria-label={t.action} aria-busy={pending || reviewing}>
    <Button variant="outline" disabled={pending || reviewing} className="h-auto min-h-11 whitespace-normal py-3" onClick={() => {
      setResult(null); setError(null); setReviewError(null); setAttempt((value) => value + 1);
    }}>{pending ? t.loading : attempt ? t.retry : t.action}</Button>
    <p role="status" aria-live="polite" aria-atomic="true">{pending ? t.loading : state ? t[state] : ""}</p>
    <div role="alert">{error != null && <p className="text-sm text-amber-800">{requestError(error, messages.errors, t.errors)}</p>}{reviewError != null && <p className="text-sm text-amber-800">{requestError(reviewError, messages.errors, t.errors)}</p>}</div>
    {result && <>
      <p className="text-xs leading-6 text-slate-600">{t.boundary}</p>
      {(state === "draft" || state === "reviewed") && <ol className="space-y-4" lang={result.language}>{result.statements.map((item, index) => <li key={index} className="rounded-lg border border-slate-200 p-4 text-sm leading-7">
        <p className="text-xs font-semibold">{t.kinds[item.kind]}</p><p>{item.text}</p>
        <p className="mt-2 text-xs font-semibold">{t.quote}</p><blockquote className="whitespace-pre-wrap border-l-2 border-emerald-700 pl-3">{item.quote}</blockquote>
        <button className="min-h-11 text-emerald-800 underline" type="button" onClick={() => openPage(item.page, result.source_pages.find((value) => value.page === item.page)?.text ?? item.quote)}>{t.page} · {formatNumber(locale, item.page)}</button>
      </li>)}</ol>}
      {reviewer && state === "draft" && result.explanation && <div className="flex flex-wrap gap-3"><Button disabled={reviewing || pending || reviewError != null} onClick={() => void review("approve")}>{reviewing ? t.reviewing : t.approve}</Button><Button variant="outline" disabled={reviewing || pending || reviewError != null} onClick={() => void review("reject")}>{t.reject}</Button></div>}
      {result.truncated && <p className="text-sm text-amber-800">{t.truncated}</p>}
      <h4 className="font-semibold">{t.original} · {result.section}</h4>
      <div className="space-y-4" lang={result.language}>{result.source_pages.map((item) => <div key={item.page}><p className="whitespace-pre-wrap text-sm leading-7">{item.text}</p><button type="button" className="min-h-11 text-sm text-emerald-800 underline" onClick={() => openPage(item.page, item.text)}>{t.page} · {formatNumber(locale, item.page)}</button></div>)}</div>
      <EvidenceDetails evidence={{ document_id, pdf_sha256: version, section: result.section, page, title: result.title, chunk_id: "", agency: "", official_url: "", score: 0, text: "", retrieval_methods: [], applicability: result.applicability, editions: result.editions }} openEdition={openEdition} />
      <details className="text-xs leading-6"><summary className="cursor-pointer py-2">{t.diagnostics}</summary><p className="break-all">{t.pdfHash}: {version}</p><p className="break-all">{t.sourceHash}: {result.source_sha256}</p><p>{result.explanation && `#${result.explanation.id} · ${result.explanation.revision}`}</p><p className="break-words">{[...result.warnings, ...result.diagnostic_codes].join(" · ")}</p><p className="break-all">{messages.errors.trace}: {result.trace_id}</p></details>
    </>}
  </section>;
}
