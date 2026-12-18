"use client";

import type { Evidence, EditionLink } from "@/lib/api";
import { useMessages } from "@/components/locale-provider";
import { formatNumber } from "@/lib/i18n";

export function EvidenceDetails({ evidence, openEdition }: {
  evidence: Evidence; openEdition?: (edition: EditionLink, trigger: HTMLButtonElement) => void;
}) {
  const { locale, t: { evidenceDetails: t, sourceViewer: viewerT } } = useMessages();
  const applicability = evidence.applicability ?? "no_mapping";
  return <div className="mt-3 space-y-2 text-xs leading-6">
    {evidence.section && <p>{t.section}: {evidence.section}</p>}
    <p>{t.applicability}: {t[applicability]}</p>
    <details><summary className="cursor-pointer py-2">{t.version}</summary>
      <p className="break-all font-mono">{evidence.pdf_sha256 || t.missingVersion}</p>
    </details>
    {!!evidence.editions?.length && <ul className="space-y-3">{evidence.editions.map((edition, index) => <li key={`${edition.document_id}-${edition.section}-${index}`} className="rounded border border-slate-200 p-3">
      <p>{t.related}: {edition.title} · {edition.document_id} · {t.section} {edition.section}</p>
      <p>{edition.relation === "amended_by" ? t.amendedBy : t.amends} · {edition.change === "replaced" ? t.replaced : t.inserted}</p>
      <p>{edition.review_status === "approved" ? t.approved : edition.review_status === "pending" ? t.pending : t.unresolved}</p>
      {edition.effective_on && <p>{t.effective}: {edition.effective_on}</p>}
      {edition.review_status !== "approved" && <p className="text-amber-800">{t.uncertainty}</p>}
      {openEdition && <button type="button" className="min-h-11 text-emerald-800 underline" onClick={(event) => openEdition(edition, event.currentTarget)}>{t.related} · {viewerT.page(formatNumber(locale, edition.page))}</button>}
    </li>)}</ul>}
  </div>;
}
