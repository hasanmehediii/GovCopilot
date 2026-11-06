# Ordered implementation backlog

Updated: 2026-11-06 (Nafisha corpus pass). Tasks advance from pending to implemented to verified with evidence.

| Priority | Work | Acceptance criteria | Status |
| --- | --- | --- | --- |
| P1 | Issues #23/#34: local web proxy reliability and security | Slow CPU answers survive the old 30s cutoff; deny untrusted Hosts before API rewrites; nonce CSP/anti-framing/MIME/referrer headers; host-side loopback bind with explicit Docker override; real Next server regression tests | Implemented on `fix/issues-23-34`; verification and runtime limits recorded in [issue review](issues-23-34-web-review-2026-11-06.md) |
| P1 | Issue #11: Windows/Docker collector fencing | Exclusive filesystem runtime ownership before CLI/worker writes; incompatible runtimes fail closed; same-runtime crash recovery preserved; native and real bind-mount regression checks | Verified on `fix/issue-11`: native 125 passed/10 skipped, Docker 128 passed/7 skipped, actual cross-runtime checks 3 passed; Ruff/build/config passed. See [review](issue-11-runtime-review-2026-11-06.md); no real sources required |
| P1 | Background acquisition queue | Durable discover/download jobs, source restrictions, deduplication, restart recovery, status UI and human-review boundary | Implemented on `feat/acquisition-jobs`; Docker 101 passed, 2 font tests skipped; see [review](acquisition-jobs-review-2026-11-04.md) |
| P0 | Verified Q&A workspace | Document-scoped Q&A, MCP page/metadata tools, source-version checks, visible citations/trace, readiness CLI and version-pinned evaluation runner | Implemented on `feat/verified-qa-workspace`; Docker 84 passed, 2 font tests skipped; frontend/browser checks passed. Real-corpus acceptance pending; see [review](verified-qa-workspace-review-2026-11-04.md) |
| P0 | Review and release PRs #1-#5 | Inspect combined changes, fix review findings, verify Docker/OCR/PostgreSQL migrations and frontend; integrate through `dev` into `main`; remove only merged `fix/*` branches | Code verified: 71 passed, 2 macOS-font tests skipped; lint/typecheck/build/config passed; see [release review](release-review-2026-11-03.md) for evidence and scope |
| P0 | Source collector/extraction foundation | Publisher-linked download; safe failure boundaries; page exports; pending approval; Docker tests | Verified: 37 tests passed, lint/build/config passed; live downloads succeeded |
| P0 | Real source verification | At least 6 manually inspected official PDFs, accurate metadata and SHA-256; readable Bengali text | Implemented on `feat/nafisha-corpus-and-eval`: 6 official PDFs registered (MOPA-001, 003, 004, 005, 006; CAB-008); metadata verified per document; 42 pages of extracted text reviewed; 5 extraction errors corrected; OCR review log in `data/ocr_review_log.md`. SHA-256 and reviewed_text columns pending Docker acquisition pipeline run; see [Nafisha status](nafisha-corpus-review-2026-11-06.md) |
| P0 | Bengali PDF quality/OCR | Local ben/eng OCR, page provenance and review reports; inspect actual text | OCR implemented: 45 Cabinet + 2 MoPA pages processed; 45 tests passed; human quality review remains |
| P0 | Reviewed OCR ingestion | Consume a complete reviewed OCR artifact only when its source hash/pages match; reject previews/stale/unreviewed output | Implemented on `feat/reviewed-ocr-ingestion`: hash-pinned register columns, migration 0002, 14 tests; no human-reviewed real artifact yet |
| P0 | Retrieval evaluation | 20 answerable + 10 unanswerable questions with actual source/page labels and recorded metrics | 33 human-reviewed labels ready on `feat/nafisha-corpus-and-eval`: 23 answerable + 10 unanswerable covering all 6 registered sources; source/page and answer points per question in `eval/golden_qa.jsonl`; passes `test_production_golden_set_is_valid`. Development baseline measured 2026-11-06: recall@5 0.95; abstention 0→1.0; grounded 4→8 of 20 after `fix/answer-abstention-and-quote-matching`. Cross-check with Sojib and human answer review pending; see [eval report](../eval-report.md) and [Nafisha status](nafisha-corpus-review-2026-11-06.md) |
| P0 | End-to-end Docker Q&A | Approved PDF -> index -> actual MCP call -> local model -> verified page citation; dependency failures visible | Baseline code exists; real-corpus verification pending |
| P1 | Evidence viewer and summaries | Click-to-page evidence and Bangla/English drafts with claim/source checks | Source PDF viewer and citation cards implemented; summaries pending |
| P1 | Identity/access control | Authenticated users; role/resource permissions tested in API and tools | Pending |
| P1 | PolicyDiff | Verified pair; deterministic changes; both page references; uncertain alignments marked | Pending |
| P1 | ActionDesk | Cited JSON checklist/memo; durable draft/review state; only authorized human approval; audit | Pending |
| P1 | Production foundation | Durable jobs/retries; migrations; secrets; limits; HTTPS; backup/restore drill; monitoring; load test | Pending |
| P2 | PII vault / RTI | Synthetic-data tests first; true PDF redaction; secure storage/access; human review; sourced deadline rules | Regex preview exists; complete feature pending |
| P2 | More source adapters | BG Press/bdlaws/notices; pagination/layout fixtures; refresh/version-change handling | Pending |
| P3 | Workload prediction | Obtain suitable lawful historical data; baseline/backtest; staffing review workflow | Pending; dataset absent |
| P3 | Legislative drafting | Review-only drafts, conflict research, evidence and legal review | Pending |

For every new task record: objective, inputs/outputs, files, source IDs where relevant,
acceptance criteria, validation command/output and known limitations. Never manufacture
official metadata or benchmark numbers to move a task to verified.
