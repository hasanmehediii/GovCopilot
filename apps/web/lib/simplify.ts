import type { Evidence, EditionLink } from "@/lib/api";
import type { Locale } from "@/lib/i18n";

export type SectionRequest = { document_id: string; version: string; section: string; page: number; language: Locale };
export type ExplanationInfo = { id: number; revision: number; review_status: "draft" | "reviewed" | "rejected"; reviewed_by: string | null; reviewed_at: number | null };
export type SectionExplanationResponse = {
  status: "generated" | "reviewed" | "model_unavailable" | "invalid_output";
  document_id: string; version: string; title: string; section: string; language: Locale;
  source_pages: { page: number; text: string }[]; source_sha256: string; truncated: boolean;
  statements: { text: string; kind: "rule" | "condition" | "exception" | "deadline" | "amount"; quote: string; page: number; chunk_id: string | null }[];
  explanation: ExplanationInfo | null; applicability: NonNullable<Evidence["applicability"]>;
  editions: EditionLink[]; warnings: string[]; diagnostic_codes: string[]; versions: Record<string, string>; trace_id: string;
};

/** Mirror the backend's section_number prefix, accepting Bengali and Latin digits.
 * Do not send the currently displayed/latest version in place of a missing evidence hash. */
export function sectionRequest(evidence: Pick<Evidence, "document_id" | "pdf_sha256" | "section" | "page">, language: Locale): SectionRequest | null {
  const section = typeof evidence.section === "string" ? evidence.section.trim() : undefined;
  if (typeof evidence.document_id !== "string" || !/^[A-Za-z0-9_-]{1,128}$/.test(evidence.document_id)
    || typeof evidence.pdf_sha256 !== "string" || !/^[0-9a-f]{64}$/.test(evidence.pdf_sha256)
    || !section || section.length > 160 || !/^[০-৯0-9]+(?:\.[০-৯0-9]+)*(?:[।.\s(]|$)/u.test(section)
    || !Number.isInteger(evidence.page) || evidence.page < 1 || evidence.page > 1000) return null;
  return { document_id: evidence.document_id, version: evidence.pdf_sha256, section, page: evidence.page, language };
}

/** Transport 'generated' and stored 'draft' describe one user-facing state. */
export function explanationState(result: SectionExplanationResponse) {
  if (result.status === "model_unavailable" || result.status === "invalid_output") return result.status;
  if (result.explanation?.review_status === "rejected") return "rejected";
  return result.status === "reviewed" && result.explanation?.review_status === "reviewed" ? "reviewed" : "draft";
}
