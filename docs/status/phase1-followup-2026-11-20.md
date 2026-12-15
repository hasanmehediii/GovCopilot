# Phase 1 follow-up: remaining engineering and evaluation work

This follows the [initial independent review](phase1-independent-review-2026-11-20.md).
It does not claim human/domain approval or a completed Phase 1 exit gate.

## Completed engineering

- Answer evaluation refuses ordinary application servers before any answer call.
  The isolated runner rejects the application SQLite database and shared Groq key,
  binds API/MCP to loopback, defaults to local inference and preserves old reports.
- Quota/authentication errors stop further requests. Every unrun case remains in
  the report with an explicit failure; the default request budget is ten.
- Local answer model digests are checked before and after generation. Changed
  models are unavailable, without a repair attempt. Reports bind model/prompt,
  corpus metadata and actual text fingerprint, source/dependency versions and
  selected retrieval configuration.
- Partial local model caches no longer count as ready; actual weights and
  tokenizer/config files must be present. Local embedding preprocessing records
  its real truncation behavior in the index profile.
- Backend verification: **408 passed, 11 skipped** locally. Optional-model adapter
  checks and remote CI are recorded below as they complete.

## Source-label review

The original source PDF and reviewed-text hashes match the corpus lock. Relevant
original PDF pages were rendered and inspected; bilingual question equivalence,
page coverage and answerability were checked. Seven bilingual pairs needed
additional pages, more complete conditions or more precise expected points.

[phase1-v3](../../eval/datasets/phase1-v3/REVIEW.md) preserves the v1/v2 history and
contains corrected, hash-bound labels. Its `reviews.ai.json` records **68 AI label
approvals, zero human/domain approvals**. Its untouched `reviews.pending.json`
remains available for the responsible human reviewer. The existing material was
seen before; it is still not an independent unseen holdout.

## Migration and rollback bridge

The separate [compatibility branch](https://github.com/hasanmehediii/GovCopilot/tree/fix/phase1-schema-bridge)
keeps migration head `0004`, accepts the explicitly rehearsed additive `0005`, and
handles rollback startup without asking old Alembic scripts to resolve that newer
revision. Unknown future schemas still fail closed. Its `0005` copy is a test
fixture, not a live migration.

[All nine bridge CI jobs passed](https://github.com/hasanmehediii/GovCopilot/actions/runs/44782927336),
including actual PostgreSQL upgrade/rollback, preserved synthetic documents/audit,
old lexical retrieval, Python 3.11/3.13 and containers. Local full bridge tests:
345 passed / 10 skipped; the additional PostgreSQL rehearsal passed in CI.

This branch must run and expose its compatibility marker on the deployed service
before a shared database is migrated to `0005`. Preparing/pushing the bridge is
not evidence of that deployed check. `dev` has not been changed by this follow-up.

## Local model evaluation

Development measurements completed on **21 November 2026 (Asia/Dhaka)**. On 22
development cases, hybrid and both reranker profiles achieved 100% expected-page
recall in Bangla and English. Lexical recall was 50% overall (Bangla 100%, English
0%). These are source-label retrieval measurements, not answer correctness.

| Development profile | Recall | Warm local p95 |
| --- | --- | --- |
| Hybrid | 100% | 287 ms |
| Reranker: 30 candidates / 512 tokens | 100% | 37,794 ms |
| Reranker: 10 candidates / 256 tokens | 100% | 6,286 ms |

The initial development-only answer candidate was **hybrid without reranking**:
equal development recall with lower latency. The smaller reranker profile was
retained unchanged for the full comparison. No production default was changed.
Source-bound development reports are preserved in
`eval/reports/phase1-v3-development*.json`.

The locked optional ML dependencies were provisioned in
`data/local/phase1-ml-venv`; the existing `.venv` and `.env` were preserved. The
pinned BGE-M3 and reranker assets are in the ignored local model cache. A separate
SQLite backup of the public benchmark corpus is used for v3 indexing/evaluation.

Local Torch is CPU-only, using six inference threads. All **136 chunks** have a
validated, explicitly activated local BGE-M3 index. Final full-split and stopped
answer measurements are recorded below; unrun work is not counted as passing.
[All nine earlier follow-up CI jobs passed](https://github.com/hasanmehediii/GovCopilot/actions/runs/44787510845)
on runtime commit `926780c`.

Standalone Ollama was prepared from a checksum-verified official release,
following the [official Windows standalone guidance](https://github.com/ollama/ollama/blob/main/docs/windows.mdx).
It uses its own loopback port and model directory and will be stopped after the
answer benchmark. Runtime: Ollama `0.40.16`; local answer model `qwen2.5:3b`, Q4_K_M,
digest `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`.
No further Groq calls are part of this follow-up.

The first full 68-case comparison, at commit `8edbb40`, found the development-only
hybrid choice did not generalize across this previously seen corpus:

| Fixed profile | Bangla recall | English recall | Overall recall | Warm local p95 |
| --- | --- | --- | --- | --- |
| Lexical | 93.18% | 2.27% | 47.73% | 19 ms |
| Hybrid | 97.73% | 63.64% | 80.68% | 265 ms |
| Reranker: 10 candidates / 256 tokens | 100% | 100% | 100% | 7,703 ms |

All variants completed without retrieval failures/fallbacks. The preserved
`phase1-v3-full-comparison.json` records that earlier source version. Assessing the
existing reranker profile for answers after seeing these results is exploratory;
it does not create an untouched holdout or authorize promotion.

The interrupted CPU answer attempt produced no completed quality report. Elapsed
request times include a long workstation interruption and are not a clean latency
measurement. Local Vulkan mode then successfully loaded the entire cached model
onto the integrated GPU (`size_vram=2411567513`, context 8192). No system service,
driver, deployed model credential or production inference setting was changed.

Commit `69fcebb` adds per-case atomic answer checkpoints, exact-context resume
without retrying completed failures, effective reranker-profile validation and
Windows cleanup of owned child process trees. Health now publishes the same
generation-configuration hash as answer provenance. Local checks: **413 backend
tests passed, 16 environment-dependent tests skipped; all 21 web tests passed**.
[All nine CI jobs passed on this runtime commit](https://github.com/hasanmehediii/GovCopilot/actions/runs/44867593063).

The local answer candidate was stopped once its 90% positive-coverage target was
mathematically unreachable. The preserved
[answer report](../../eval/reports/phase1-v3-local-answers.json) contains seven
completed model outcomes (four withheld validation failures, three abstentions on
answerable questions), one request interrupted during process-tree shutdown, and
60 explicitly unrun cases. No answer was validated. No negative case was executed;
the summary's zero false-confident count does not establish negative-case quality.
This is a failed, stopped candidate evaluation, not a completed 68-case benchmark.

Exact-context resume with a total budget of eight finalized that report without
further generation, preserving the failed prefix and rechecking configuration and
actual corpus text. The
[local smoke report](../../eval/reports/phase1-v3-local-smoke.json) passed readiness,
MCP/search/document/PDF and zero-generation empty-evidence checks. The overall
runner exited nonzero because answer acceptance failed. The
[hash-bound review file](../../eval/reports/phase1-v3-local-review.pending.json)
retains 68 AI label approvals and zero human label/answer approvals. Completed
failures were not retried.

The [final source-bound comparison](../../eval/reports/phase1-v3-full-comparison-final.json)
completed all 204 retrieval requests on clean runtime source `69fcebb`, preserving
the same recall/MRR results as the earlier full run. Every variant was eligible,
with zero retrieval failures or fallback diagnostics. Local p95 was 44 ms lexical,
550 ms hybrid and 13,275 ms reranking. This run overlapped the local answer
workload and a workstation interruption; its latency is not a clean capacity
measurement or a production latency commitment.

The [actual release gate](../../eval/reports/phase1-v3-local-release-gate.json)
returns `release_approved=false`. It records answer failures/insufficient coverage,
pending human label/answer reviews and the missing independent holdout. It also
rejects missing per-row code/model/retrieval attestations in interrupted/unrun
rows; those versions were not fabricated. The seven completed model responses
carry the same runtime/model/prompt/index profile as the reports. The compatibility
bridge still needs a verified staged deployment before any shared live migration.

## Still requires independent evidence

- A genuinely unseen holdout supplied/reviewed independently of development.
- Human/domain approval of the corrected labels and actual answer claims,
  conditions, citation relevance and abstentions.
- A passing, completed answer benchmark and the source-bound release gate;
  current retrieval recall alone does not establish answer correctness.
- Verified deployed compatibility bridge and staged rollout/rollback rehearsal
  before promotion of the Phase 1 feature branch.
