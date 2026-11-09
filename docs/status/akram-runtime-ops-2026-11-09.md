# Runtime and operations record (Akram, tasks 1–4)

Date: 2026-11-09 (Asia/Dhaka). Owner: Akram. Branch: `feat/akram-runtime-ops` from `dev` at `465abd4`.
Allocation: [team work allocation](../../team-work-allocation-bn.md), Akram items 1–4.
Runbook for other members: [runtime, recovery and restore runbook](../guideline/runtime-runbook-bn.md).

Machine: Windows 11, i5-12500H (16 threads), 15.7 GB RAM, Docker Desktop 29.9.2
(VM: 16 CPUs, 7.6 GB), NVIDIA RTX 3050 Laptop 4 GB with driver 516.54 (CUDA 11.7).

## Changes

| File | Change |
| --- | --- |
| `services/ops/corpus_restore.py` (`npm run corpus:restore`) | Restores missing approved PDFs from a shared folder (`--from`, matched by SHA-256) or the official URL (`--download`, existing collector HTTP policy). Saves only bytes whose hash equals the register; never edits the register or overwrites a local PDF. |
| `services/ops/backup.py` (`npm run db:backup`, `db:restore`) | SQLite online backup, or `pg_dump`/`pg_restore` in the Compose `db` container. Stores and restores the audit anchor entries of the chain, checks the manifest hash, refuses while ports 8000/3001 answer (unless `--force`), keeps a pre-restore safety copy. |
| `services/ingestion/collector_lock.py` | A lock file the user cannot open (left by a pre-#30 root container) now raises `CollectorRuntimeError` with the fix, instead of a bare `PermissionError`. |
| `.dockerignore` | The test image includes `eval/results/experiments/reextract/fetch_sources.py`; without it the Docker suite stopped at collection. |
| `docker-compose.gpu.yml` | Opt-in NVIDIA GPU reservation for Ollama. |
| `run.py` | When a port is used by a non-GovCopilot program, names it and says `--restart` will not stop it. |
| `.gitignore`, `package.json` | `data/backups/`; three npm scripts. |
| Tests | `test_ops_tools.py` (7 tests) and a lock-permission test in `test_collector_lock.py`. |

## Task 1: same database/data, migrations, Ollama, models, corpus package

| Check | Result |
| --- | --- |
| Register artifacts | 6/6 PDFs and 6/6 reviewed JSON files match the register SHA-256 (all PDFs are now present locally). |
| Native corpus | `corpus:status` → `ready: true`, 6 approved, 6 indexed, no errors. |
| Docker: API, MCP, worker | Same `DATABASE_URL` (`db:5432/govcopilot`), same `/app/data` mount (same inode), same `OLLAMA_BASE_URL`/`OLLAMA_MODEL`. |
| Migrations | `migrate` exited 0; health `revision: 0004` in API and MCP. |
| Ollama | 0.40.11; `qwen2.5:3b` present, `missing: []`. `bge-m3` is not pulled; `ENABLE_EMBEDDINGS=false`, so search is `lexical`. |
| Docker index | Docker PostgreSQL had 0 documents; indexed with the documented command → 6 documents, 136 chunks (same as native). |
| Restore from shared folder | Empty folder → 6 `missing`; renamed teammate copies → 6 `restored` by hash. |
| Restore from official URLs | 6/6 downloaded and byte-identical to the local files. |

## Task 2: runtime checks, native and Docker commands

Docker, measured: `readiness` → ready 6/6; `/api/mcp/tools` → 13 tools; `/api/search`
(Bangla, via Python) → 5 results. Native: `corpus:status` ready.

- **Not done:** a native live round trip today. Port 8000 is used by another local app (`node server.js`), so `run.py` refuses to start; I did not stop that app. The earlier `run.py` test (PR #70) recorded native health, MCP and `/ask` 200.
- **Pending:** `demo:check` (needs the web service) and **another member's run**. The runbook ends with the record table to fill.

## Task 3: integration, OCR and fencing evidence

| Suite | Result |
| --- | --- |
| Native pytest | 325 passed, 10 skipped (opt-in PostgreSQL, Tesseract, Windows/Docker fencing, macOS font) |
| Docker test image + disposable pgvector PostgreSQL (`TEST_POSTGRES_URL`) | 329 passed, 6 skipped |
| Windows/Docker fencing (`COLLECTOR_DOCKER_TESTS=1`) | 3/3 passed (15/15 with the lock unit tests) |

- **In Docker:** the PostgreSQL and Tesseract OCR tests ran. The 6 skips: 3 fencing tests (they need the Windows host), 2 macOS-font fixtures, and 1 Compose-file check (no Compose files in the image).
- **macOS-font fixtures:** they did not run anywhere; they need macOS.
- **Before the `.dockerignore` fix**, the Docker suite stopped at collection with `ModuleNotFoundError: eval.results`.

## Task 4: drills (Docker stack)

| Drill | Result |
| --- | --- |
| Idle worker killed by the kernel (SIGKILL from host PID namespace) | Auto-restarted (restart count 0 → 1). |
| Worker killed while a job ran (attempt 1, `discovering`) | Restarted; the job was recovered and `succeeded` on attempt 2. |
| `docker kill` | Counts as a manual stop: no restart. Documented. |
| PostgreSQL stopped 27 s | `/ready`, `/documents`, `/jobs` → 503; API/MCP/worker stayed up; worker backoff 4/8/16 s, then `acquisition_database_recovered`; no restarts; a new job succeeded. |
| SQLite backup/restore (copy of the real DB) | 65 events → backup → 68 → restore → 65; counts match; `audit:verify` valid. A plain file copy instead → `anchored_event_missing`. |
| PostgreSQL backup/restore | 19 events, 6 docs/136 chunks → backup → 22 → stop services → restore → 19; counts match; verify valid from host and container; new events chain normally. |

- **Bug found and fixed (from #30):** the Docker worker crash-looped on a root-owned `acquisition.lock`. It now stops once with the remedy.
- **Restore guard:** the guard also counted the other app on `[::]:8000`. It refused correctly; the drill used `--force` after the GovCopilot containers were confirmed stopped.

## Measured limits (for Sojib and Mehedi)

- **Answer latency:** Docker Ollama on CPU only took 150.8 s, 153.1 s and 160.1 s for three golden questions (`QA-MOPA-003-01..03`). Results were `not_found`, `invalid_citations` and `model_unavailable` (`model_timeout`). These are at the `OLLAMA_TIMEOUT_SECONDS=160` limit; one cold run also took 160 s.
  - Two concurrent questions (`ASK_MAX_CONCURRENT=2`) share the same CPU.
  - Answer correctness is not judged here.
- **GPU, old driver:** with driver 516.54 the GPU reached the container, but Ollama ran on CPU (`library=cpu`). This Ollama build needs CUDA 12/13, i.e. driver ≥ 525.
- **GPU, after the driver update** (driver 621.14, CUDA 13.5; `docker-compose.gpu.yml`):
  - Ollama log shows `library=CUDA … cuda_v13`, and `ollama ps` shows `qwen2.5:3b 2.3 GB 100% GPU`. GPU memory used is 2.4 of 4 GB.
  - Same three questions, same Docker stack and PostgreSQL index:

| Question | CPU only | GPU |
| --- | --- | --- |
| `QA-MOPA-003-01` (first, model load) | 150.8 s | 68.3 s |
| `QA-MOPA-003-02` | 153.1 s | 7.6 s |
| `QA-MOPA-003-03` | 160.1 s (timeout) | 4.5 s |
| `QA-MOPA-003-01` again (warm) | — | 11.8 s |
| `-02` and `-03` at the same time | — | 6.5 s and 7.2 s (wall 7.2 s) |

  - No timeouts on the GPU.
  - All GPU answers were `not_found` with 0 citations. Answer correctness is outside this record; it is the same retrieval/answer path as on the CPU. Reported to Sojib in #75.

## Not done / next

- A teammate's reproducible-setup record (task 2) and `demo:check` with the web service.
- Tasks 5–6: login/session, server-side roles and document permissions for API/MCP/PDF; HTTPS, secrets, monitoring and measured concurrency for shared deployment.
