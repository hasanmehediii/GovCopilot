import type { Messages } from "@/lib/i18n";

// Frontend transport errors only; the backend response contract is unchanged.
export class ApiError extends Error {
  constructor(message: string, public status: number, public traceId?: string, public fieldMessages: string[] = [], public code?: string) {
    super(message);
    this.name = "ApiError";
  }
}

export function notifySessionFailure(error: ApiError) {
  if (error.status === 401 && ["unauthenticated", "session_expired"].includes(error.code ?? "") && typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("govcopilot:auth-required", { detail: { code: error.code } }));
  }
}

export function requestError(error: unknown, t: Messages["errors"], codes?: Record<string, string>): string {
  if (error instanceof ApiError) {
    const key = error.code ?? error.message;
    const translated = codes && Object.hasOwn(codes, key) ? codes[key] : undefined;
    const message = translated ?? (error.status === 0 ? t.network
      : error.code === "session_expired" ? t.sessionExpired
      : error.status === 401 ? t.signIn
      : error.status >= 500 ? t.unavailable
      : error.status === 429 ? t.busy
      : error.status === 413 ? t.tooLarge
      : error.status === 403 ? t.forbidden
      : error.status === 422 && error.fieldMessages.length ? error.fieldMessages.join(" ")
      : error.status === 404 ? t.notFound
      : error.status === 200 ? t.invalidResponse : t.request);
    return error.traceId ? `${message} ${t.trace}: ${error.traceId}` : message;
  }
  return t.request;
}

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      ...options, credentials: "same-origin", headers: { "Content-Type": "application/json", ...options?.headers },
      cache: "no-store",
    });
  } catch (error) {
    if (options?.signal?.aborted) throw error;
    throw new ApiError("Cannot connect to the service.", 0);
  }
  if (response.status === 204 && response.ok) return undefined as T;
  const data = await response.json().catch(() => null);
  const traceId = data?.error?.trace_id ?? response.headers.get("X-Trace-Id") ?? undefined;
  if (!response.ok) {
    const error = new ApiError(
      typeof data?.error?.message === "string" ? data.error.message : "The service is unavailable. Check the dashboard.",
      response.status, traceId, response.status === 422 && Array.isArray(data?.error?.fields)
        ? data.error.fields.flatMap((field: { message?: unknown } | null) =>
          typeof field?.message === "string" && field.message.trim() ? [field.message.trim()] : [])
        : [], typeof data?.error?.code === "string" ? data.error.code : undefined,
    );
    if (!path.startsWith("/auth/")) notifySessionFailure(error);
    throw error;
  }
  if (data === null) throw new ApiError("The service returned an unreadable response.", 200, traceId);
  return data as T;
}

export type Evidence = {
  chunk_id: string; document_id: string; title: string; agency: string;
  page: number; text: string; official_url: string; score: number; retrieval_methods: string[];
  pdf_sha256?: string; reviewed_text_sha256?: string | null; section?: string | null; quote?: string | null;
  applicability?: "no_mapping" | "unresolved" | "superseded" | "amended" | "amending";
  editions?: EditionLink[];
};
export type EditionLink = {
  relation: "amended_by" | "amends"; document_id: string; title: string; section: string;
  page: number; chunk_id: string | null; change: "replaced" | "inserted";
  review_status: "approved" | "pending" | "unresolved"; effective_on: string | null;
};
export type SearchResult = { evidence: Evidence[]; mode: string; warnings: string[]; diagnostic_codes: string[]; versions: Record<string, string> };
export type Answer = {
  answer: string; status: "grounded" | "not_found" | "model_unavailable" | "invalid_citations"; language: string; trace_id: string;
  citations: { chunk_id: string; title: string; page: number; quote: string; official_url: string }[];
  evidence: Evidence[]; warnings: string[];
  trace: { action: "retrieve_via_mcp" | "answer_with_citations"; duration_ms: number; result_count: number; status: string }[];
};
export type SourceDocument = {
  id: string; title: string; agency: string; official_url: string;
  pdf_sha256: string; reviewed_text_sha256: string | null; indexed_pages: number[];
};
export type DocumentPage = {
  document: SourceDocument; page: number; passages: { chunk_id: string; text: string }[];
};
export type Health = {
  status: string; service: string; version: string;
  dependencies: Record<string, {
    status: string; detail?: string; driver?: string; documents?: number; chunks?: number;
    retrieval?: string; models?: string[]; missing?: string[]; required?: boolean; provider?: string;
  }>;
};
