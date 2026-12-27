# GovCopilot system design

PolicyLens helps an officer find a rule in a Bangladeshi government publication and check the wording on the original page. The system handles Bangla and English questions. A citation identifies the document, its edition, the page and a passage that the reader can inspect.

## Service boundaries

| Component | Responsibility |
| --- | --- |
| Next.js web app | Collect the question and optional document selection. Show the answer, source passages, PDF viewer and timings. Proxy requests through the same origin. |
| FastAPI gateway | Validate inputs, enforce access, coordinate the LangGraph workflow and serve verified PDFs. |
| MCP server | Expose retrieval, document metadata, page text, source operations and audit tools over Streamable HTTP. |
| Acquisition worker | Process durable SQL jobs for discovery, downloading and extraction. Save candidates for review. |
| SQLite or PostgreSQL | Store documents, chunks, jobs, sessions, version metadata and audit events. PostgreSQL supports pgvector. |
| Ollama | Run local answer generation and optional embeddings. The configured answer provider can also use Groq for eligible public material. |

The [architecture diagram](architecture.md) shows how the services communicate. The [API design](api.md) describes the HTTP and MCP interfaces.

## From a publisher to a searchable page

1. The collector starts at a registered publisher page. It records the discovery URL and linked PDF, applies source restrictions and checks the download.
2. Extraction preserves page boundaries. For scanned or damaged pages, Bengali and English OCR produces text and diagnostics for a reviewer.
3. A reviewer checks the publisher, PDF and extracted text. The register pins the file and reviewed text hashes. A candidate stays outside the searchable corpus until approval and indexing.
4. A document ID identifies a publication. The PDF SHA-256 identifies a specific edition. Versioned storage keeps the bytes and page text available for later verification.
5. Indexing creates searchable passages. An optional dense index has its own model revision, dimensions and preprocessing profile. An operator builds and activates the profile explicitly.

[Source collection](guideline/source-pipeline.md) · [Document versions](guideline/document-versions.md) · [Retrieval and evaluation](guideline/phase1-runbook.md)

## From a question to a citation

The API validates the question, language and optional document ID. The two LangGraph steps retrieve evidence through MCP and generate an answer with citations. The retrieval scope follows the caller’s document permissions.

SQLite supports lexical lookup for a small local corpus. PostgreSQL combines full-text results with optional vector rankings using reciprocal rank fusion. If retrieval finds no evidence, the graph returns `not_found` without calling the answer model.

The model receives selected passages and returns structured statements and citations. The gateway checks chunk IDs, quoted text and grounding signals. It distinguishes missing evidence, invalid citations and model unavailability. The reader can inspect the original PDF after the gateway checks its hash.

The Ask workspace can also request a [plain-language explanation](guideline/simplify-contract.md) of a numbered section. The request pins the edition and page. The response includes source text for review.

## Access and audit

Local development defaults to `AUTH_MODE=off`. With `AUTH_MODE=required`, a session identifies the user and the API and MCP server enforce role and document scope. The [access contract](guideline/access-contract.md) describes the route matrix.

The audit log stores metadata and links events by hash. A separate persistent checkpoint supports verification. Back up the checkpoint with the database and document objects. See [audit events](guideline/audit-events.md) and [recovery](guideline/runtime-runbook-bn.md).

## Evaluation

The evaluator calls the same API and MCP services as the interface. A corpus lock records source versions, reviewed text hashes, page coverage and retrieval settings. The [evaluation report](eval-report.md) records retrieval and abstention outcomes. Human review is required to assess meaning, exceptions and legal applicability.

[Future directions](future-directions.md) outlines the pilot, edition comparison and proposed officer workflows.
