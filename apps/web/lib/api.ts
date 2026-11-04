export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...options, headers: { "Content-Type": "application/json", ...options?.headers },
    cache: "no-store",
  });
  const data = await response.json();
  if (!response.ok) throw new Error(
    typeof data.error?.message === "string" ? data.error.message : "The service is unavailable. Check the dashboard.",
  );
  return data as T;
}

export type Evidence = {
  chunk_id: string; document_id: string; title: string; agency: string;
  page: number; text: string; official_url: string; score: number; retrieval_methods: string[];
};
export type Answer = {
  answer: string; status: string; language: string; trace_id: string;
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
    retrieval?: string; models?: string[]; missing?: string[]; required?: boolean;
  }>;
};
