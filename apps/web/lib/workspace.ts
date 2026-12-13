/** Shapes inspected in Akram's sources/versions/audit routes; no new API contract. */
export type SourceDefinition = {
  id: string; publisher: string; method: "discovery" | "external_publisher" | "operator_submitted";
  host: string | null; entry_pages: string[]; attachment_rules: { host: string; path_prefix: string }[];
  document_types: string[]; relevance: string;
};
export type RegisteredSource = SourceDefinition & {
  status: "active" | "paused"; updated_by: string | null; updated_at: number;
};
export type DocumentVersion = {
  document_id: string; version: string; status: "pending" | "published" | "superseded" | "rejected";
  source: string; publisher: string; issuer: string | null; title: string | null;
  original_url: string | null; final_url: string | null; source_page_url: string | null;
  retrieved_at: number; byte_size: number; page_count: number | null; has_page_text: boolean;
  supplied_by: string | null; supplied_at: number | null; permitted_use: string | null;
  created_by: string; reviewed_by: string | null; reviewed_at: number | null;
};
export type AuditEvent = { id: number; created_at: string; action: string; subjects: Record<string, string | number | null> };
export type AuditPage = { events: AuditEvent[]; next_before: number | null };

export function versionPath(documentId: string, sha: string): string {
  return `/documents/${encodeURIComponent(documentId)}/versions/${encodeURIComponent(sha)}`;
}

/** An explicit edition selection must never silently become the newest edition. */
export function selectedVersion(versions: DocumentVersion[], sha?: string): DocumentVersion | null {
  return (sha ? versions.find((item) => item.version === sha) : versions[0]) ?? null;
}

/** Whitelist the backend's identifiers even if an unexpected payload field arrives. */
const identifiers = new Set(["user_id", "document_id", "version", "source", "job_id", "classification", "status", "kind", "method", "code", "route", "from", "to"]);
export function auditSubjects(subjects: AuditEvent["subjects"]): [string, string | number | null][] {
  return Object.entries(subjects).filter(([key, value]) => identifiers.has(key)
    && (value === null || typeof value === "number" || (typeof value === "string" && value.length <= 200)));
}

export function collectionSources(sources: RegisteredSource[], kind: "discover" | "download") {
  return sources.filter((source) => source.status === "active" && (kind === "discover"
    ? source.method === "discovery" : source.method !== "operator_submitted"));
}

export function sourceBody(source: SourceDefinition): SourceDefinition {
  // Never send server-maintained status, actor or timestamps back in a definition.
  const { id, publisher, method, host, entry_pages, attachment_rules, document_types, relevance } = source;
  return { id, publisher, method, host, entry_pages, attachment_rules, document_types, relevance };
}
