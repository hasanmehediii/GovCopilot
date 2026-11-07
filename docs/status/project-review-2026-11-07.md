# Project review and local LLM improvement plan

Review date: 2026-11-07 (Asia/Dhaka). Checkout: `dev` at `5251b3d` before this
documentation update. Scope: current code, local configuration without exposing
secrets, source-file presence, read-only readiness checks and automated checks.
This review does not measure the friend's machine or establish new answer accuracy.

## Current position

GovCopilot is an implemented development prototype of PolicyLens, with substantial
backend and frontend coverage. Its next milestone is reproducible, human-validated
Q&A on the real reviewed corpus. Production readiness is not established.

| Area | Implemented | Remaining |
| --- | --- | --- |
| Q&A | FastAPI, MCP client/server, LangGraph retrieval/answer flow, document filters, evidence/citations and PDF snapshot viewer | Actual reviewed-corpus integration and claim correctness acceptance |
| Retrieval | Lexical search, optional BGE-M3 dense search, reciprocal rank fusion | Clause-aware chunking; integrate and evaluate the currently unused reranker |
| Generation | Ollama JSON-schema output, temperature 0, short evidence IDs, citation/number/claim heuristics, abstention and timeout handling | Model comparison, bounded context/output settings and fewer wrong-clause answers/false abstentions |
| Sources | Bounded official discovery/download, durable jobs, OCR/extraction, reviewed artifact validation, reconciliation and migrations | Complete local artifacts, accurate human review records, reproducible reindex and new-source/version adapters |
| Web | Bangla/English Q&A, trace/evidence, PDF viewer, source-job interface and security controls | Live backend/model/mobile acceptance; remaining Bangla-only source/viewer copy |
| Security/operations | Host/body/concurrency limits, audit chain/anchor, collector fencing, hardened containers and CI | Authentication, resource permissions, HTTPS/shared deployment, monitoring, restore drill and capacity checks |
| Other product features | Text-based PII preview and audit preview | Cited summaries, PolicyDiff, ActionDesk approval state, full RTI and secure PII/PDF redaction |

`/simplify` and `/login` are informational placeholders. `/rti` is a text masking
preview. `compliance_graph.py` implements cited Q&A, not legal compliance verdicts.

## Actual local findings

- The effective configuration is `qwen2.5:3b`, `bge-m3`, embeddings enabled,
  PostgreSQL and a 160-second model timeout. Repository defaults and `.env.example`
  disable embeddings, so a fresh setup differs from this configured workspace.
- All six register records have approved status and PDF/reviewed-text pins. Five
  referenced PDFs are missing: MOPA-002, MOPA-003, MOPA-004, MOPA-005 and CAB-008.
  MOPA-001's expected PDF exists. All six referenced reviewed JSON files exist;
  this existence check alone does not certify their contents or hashes.
- `corpus:status` reports `ready: false`, database unavailable and a missing source
  PDF. Its `approved_sources: 0` follows manifest validation failure; it does not
  mean the CSV lacks approved rows. Its indexed count is not a reliable inventory
  of an unreachable database.
- `demo:check` reports `technical_ready: false`: artifacts, web routes, API health,
  MCP tools and indexed-corpus checks fail. The 30 golden cases are structurally
  valid; human acceptance remains pending.
- The configured Ollama `/api/tags` endpoint is unreachable (`ConnectError`). No
  installed-model inventory or actual generation benchmark was available here.

The [re-extraction record](../../eval/results/experiments/reextract/STATUS.md)
records finalization of 84 pages with AI-assisted review. This supersedes the
earlier in-progress count in the accuracy strategy. Its zero error measurement is
on seven reference bands; it is not whole-corpus human certification.

The [register correction](register-correction-2026-11-06.md) supersedes conflicting
older inventory/33-question claims. The active set is 20 answerable + 10
unanswerable; three questions remain pending. MOPA-002 needs question coverage.

## What the recorded baseline says about 3B answers

The [2026-11-06 evaluation](../eval-report.md) used `qwen2.5:3b`, BGE-M3,
hybrid retrieval, six sources and 30 Bangla questions on a different runtime:

| Metric after the recorded fixes | Result |
| --- | --- |
| Expected-page recall@5 | 19/20 |
| Answerable questions returning `grounded` | 8/20 |
| Answerable questions returning `not_found` | 7/20 |
| Answerable questions failing citation validation | 4/20 |
| Answerable questions with unavailable model | 1/20 |
| Unanswerable questions correctly abstained | 10/10 |

This points to generation/citation and over-abstention problems in that run.
Finding the expected page does not guarantee the right clause or readable text.
`grounded` checks quotation integrity and heuristics; it is not a measured legal
or semantic correctness rate. The current local failures must be resolved before
comparing answer quality here.

## Recommended steps for the friend's machine

1. Confirm the exact model with `ollama list` and the effective `OLLAMA_MODEL`.
   This project uses **Qwen2.5 3B**, which is different from the Qwen3 family.
   Record RAM, GPU/VRAM, Ollama version, model tag/digest and three failed question
   traces so another teammate can reproduce the problem.
2. Run `npm.cmd run corpus:status` and `npm.cmd run demo:check`. Restore exact PDFs
   and reviewed text through the corpus owner; validate hashes and page mapping.
   Start the intended database/API/MCP/Ollama runtime and migrate if needed.
3. Pull BGE-M3 and enable embeddings if disabled on that machine. Reindex reviewed
   text and verify actual hybrid search. Compare the retrieved passage with the
   PDF before changing prompts or models.
4. Compare `qwen2.5:7b` with the 3B baseline on an unchanged corpus. If hardware
   permits, include `qwen2.5:14b`. These are low-integration-change candidates,
   not a claim that they are the newest or best Bangla models. Select using human
   answer correctness, abstention, failures and latency on held-out questions.
5. Test heading/clause-aware chunks, relevant smaller context and optional reranking.
   The reranker helper exists but is not called by the current retrieval path.
   Change one factor per comparison so gains can be attributed.
6. Keep citation validation, JSON-schema output and abstention. Add configurable
   context/output budgets if measurements require them; the generator currently
   supplies temperature only in `options`. A larger context consumes more memory.
   For thinking models, test explicit supported thinking controls with JSON output
   rather than assuming a model-name switch is sufficient.
7. Create independent held-out questions and review claims against original pages.
   Consider fine-tuning only after these measurements identify a persistent model
   behaviour problem that clean evidence/retrieval and model selection do not solve.

For **native Ollama**, a first comparison setup is:

```powershell
ollama pull bge-m3
ollama pull qwen2.5:7b
```

Set these entries in the local `.env` (not shell variable assignments):

```dotenv
OLLAMA_MODEL=qwen2.5:7b
EMBEDDING_MODEL=bge-m3
ENABLE_EMBEDDINGS=true
```

Restart API/MCP processes after changing settings. Once the original artifacts and
database are ready, run:

```powershell
npm.cmd run db:migrate
npm.cmd run ingest
npm.cmd run corpus:status
npm.cmd run demo:check
npm.cmd run eval:snapshot
npm.cmd run eval:retrieval
node scripts/python.mjs -m eval.run evaluate --mode answers --output eval/results/answers-qwen2.5-7b.json
```

Keep the same corpus lock for model-only comparisons. Save the 3B/14B runs under
different output filenames. Changing only the answer model does not require
re-embedding; changing embedding model or reviewed text does require reindexing.
Reindexing also reconciles withdrawn/de-approved register rows, so use the complete
intended manifest. These are proposed commands; this review did not run ingestion.

For containerized Ollama, use `docker compose exec ollama ollama pull ...` instead;
restart/recreate the affected application services with the updated configuration.
The existing `models:pull` script still pulls the 3B model, so it will not download
the chosen 7B/14B model automatically.

Official references checked for this review:

- [Ollama Qwen2.5 7B](https://ollama.com/library/qwen2.5:7b): default Q4_K_M model download about 4.7 GB.
- [Ollama Qwen2.5 14B](https://ollama.com/library/qwen2.5:14b): default Q4_K_M model download about 9.0 GB.
- [Ollama structured output](https://ollama.com/blog/structured-outputs): schema-constrained responses.
- [Ollama thinking controls](https://docs.ollama.com/capabilities/thinking): supported controls vary by model.

Download size is not total runtime RAM/VRAM. Context cache and other services also
need memory; hardware suitability and answer improvements require actual testing.

## Verification performed

| Check | Current result |
| --- | --- |
| Backend pytest, native Windows | 283 passed, 10 skipped |
| Frontend unit regressions | 14 passed |
| Backend/frontend lint | Passed |
| TypeScript typecheck | Passed |
| Next.js production build | Passed |
| Production web-server regressions | Passed: 3 scenarios plus parent test (4 reported tests) |
| Corpus readiness / demo preflight | Failed for runtime/artifact reasons above |

Backend skips cover three opt-in Windows/Docker tests, one macOS-font fixture,
four Tesseract-dependent tests and two PostgreSQL integration tests. Passing native
tests does not replace those environment checks or a real model/corpus session.

## Next development priorities

1. Restore and verify corpus/runtime; reindex reviewed text and establish fresh results.
2. Improve measured answers, independently review labels/claims and complete real UI/user acceptance.
3. Implement identity/resource access, cited summaries and operational restore/monitoring.
4. Add PolicyDiff and durable ActionDesk review/approval, then full RTI/secure PII and broader sources.

Owners, deliverables and dependencies for all five members are in the replaced
[team allocation](../../team-work-allocation-bn.md). This review changes documentation
only; it does not change model settings, approve sources, deploy, commit or push.
