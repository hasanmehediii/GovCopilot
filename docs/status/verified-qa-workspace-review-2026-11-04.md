# Verified Q&A workspace: implementation and verification

Date: 2026-11-04 (Asia/Dhaka). Branch: `feat/verified-qa-workspace`, based on `dev`.
Status: code implemented and engineering checks verified; real-corpus acceptance pending.
No release merge, deployment, source approval or runtime database migration was performed.

Subsequent integration: committed as `7aa4f74`, merged into `dev` as `76674fc` and
pushed to origin on 2026-11-04. The original implementation verification below is retained.

## Delivered behaviour

- Optional document selection reaches the API, LangGraph, MCP and retriever.
- The existing MCP server exposes `get_document_metadata` and `get_document_page`.
  The page tool returns indexed excerpts, not a reconstructed full-page transcription.
- The API serves only a bounded, inside-root source PDF whose bytes match the indexed
  SHA-256. Missing, changed and invalid snapshots return a traced 409; missing indexed
  documents/pages return 404. Public metadata omits local filenames.
- The Bengali Q&A UI separates validated citations from retrieval results, opens a
  verified source PDF page, preserves evidence when generation fails, and shows action timings.
- Citation matching permits canonical Unicode and whitespace differences while rejecting
  changed words/numbers. This does not establish answer entailment or legal correctness.
- PostgreSQL keyword search uses a parameterized OR tsquery and an `@@` predicate compatible
  with the existing GIN expression index, retaining matching passages in longer questions.
- `corpus:status` diagnoses approval/artifact/index prerequisites without promoting sources.
- Evaluation snapshots the indexed corpus, validates reviewed page labels, drives the same
  API/MCP path, checks for corpus changes and reports failures alongside recall/abstention,
  citation integrity and latency. Semantic answer review remains a human task.

## Files to review

| Area | Main files |
| --- | --- |
| Contracts and graph | `services/common/contracts.py`, `apps/api/app/agents/compliance_graph.py` |
| MCP | `services/mcp_server/server.py`, `services/mcp_server/tools/law_tools.py` |
| Source serving | `services/common/source_files.py`, `apps/api/app/routers/api.py` |
| Retrieval/citations | `services/rag/retriever.py`, `services/rag/guardrails.py` |
| UI | `apps/web/components/ask-workspace.tsx`, `source-viewer.tsx`, `apps/web/lib/api.ts` |
| Readiness/evaluation | `services/ingestion/readiness.py`, `eval/run.py`, `package.json` |
| Tests | `test_qa_workspace.py`, `test_evaluation.py`, `test_readiness.py`, `test_postgres.py` |

## Executed checks

| Check | Actual result |
| --- | --- |
| Native Windows pytest | 80 passed, 6 skipped; unavailable Tesseract, PostgreSQL test URL and macOS font account for skips |
| Docker `tools` and `test` builds | Passed with locked dependencies and Bengali/English OCR packages |
| Full Docker suite with a disposable pgvector PostgreSQL container | **84 passed, 2 skipped**, 13.75 seconds; both skips require the macOS Kohinoor font |
| Docker backend Ruff | Passed |
| Docker Compose configuration | Passed |
| Frontend ESLint, TypeScript and production build | Passed |
| Headless Chrome workflow | Selected document B, submitted a question, received only B evidence and a Bengali answer, opened a hash-verified PDF blob and action trace |
| Responsive browser check | Desktop and 390px mobile; horizontal overflow found during review was fixed and the check rerun |

The PostgreSQL review container had no published ports or mounted project database,
used temporary in-memory data, and was removed after the suite. Browser checks used a
separate temporary SQLite database, synthetic PDFs and a fake local model. All started
browser/test services were terminated. Screenshots and tooling stay in ignored `.cache/`.

## Remaining dependency and limits

The real register still has zero approved rows, two acquisition candidates remain pending
review, and the golden set remains empty. Therefore no official-corpus accuracy number,
real-model answer evaluation or completed production workflow is claimed.

The source endpoint shares local public/synthetic files with the MCP service and buffers
at most the existing PDF size limit for integrity checks. Production auth, per-resource
permissions, object storage/range serving, durable acquisition jobs and scheduled freshness
checks remain follow-up work. The graph is still deterministic search → answer.

Next operator action: review and pin source artifacts, approve the corresponding register
rows, ingest, write reviewed golden questions, then follow the
[verified Q&A runbook](../guideline/verified-qa.md) to record real results.
