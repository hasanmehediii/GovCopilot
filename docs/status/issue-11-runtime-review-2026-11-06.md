# Issue #11 runtime fence and integration audit

Date: 2026-11-06 (Asia/Dhaka). Branch: `fix/issue-11`, updated from `origin/dev`
`5509494` before verification. Scope: collector locking, worker failure behavior,
regression tests, runbooks and this audit. No real source downloads or approvals.

## Decision and behavior

Use one runtime family per shared data directory. The first supported CLI/worker
exclusively creates `data/local/acquisition.runtime/` and its `windows` or `posix`
owner directory. Another runtime, an unknown owner or incomplete initialization
fails closed before opening the collector lock, claiming a job or making HTTP calls.
Exclusive directory creation is visible across the Windows/Docker Desktop bind
mount, unlike Windows byte-range locks and Linux `flock`.

Ownership persists after release and crashes, without a staleness timeout that could
admit another runtime during long OCR. The existing OS lock still serializes processes
within the chosen runtime and is released automatically on process death. Multiple
Docker containers remain supported. No database or queue contract changes are needed.
The CLI exits 1 on a conflict; the service worker logs the actionable diagnostic and
exits 0 to avoid a restart loop, while `--once` exits 2.

Before upgrading, stop all old CLI/worker processes, which do not understand the fence.
To switch runtime, stop **all** native and Docker collectors/workers, remove only
`data/local/acquisition.runtime/`, then start the chosen runtime. Never remove
`acquisition.lock`. An interrupted initial fence creation needs the same offline reset.
Direct Python collection functions still require the supported CLI/worker wrapper;
different filesystems or unrelated hosts are outside this serialization guarantee.

## Verification

All required checks passed before integration.

- Native: `.venv\Scripts\python.exe -m pytest -q -rs -o cache_dir=.cache/pytest-issue11`
  — **125 passed, 10 skipped**. Skips: 3 opt-in bind-mount tests, 4 missing-Tesseract
  cases, 1 macOS-font case, 2 opt-in PostgreSQL cases.
- Actual Windows/Docker Desktop bind mount: set `COLLECTOR_DOCKER_TESTS=1`, then run
  `.venv\Scripts\python.exe -m pytest -q apps/api/tests/test_collector_lock_docker.py
  --basetemp=.cache/issue11-docker-bind -o cache_dir=.cache/pytest-issue11-docker`
  — **3 passed**. This uses isolated temporary directories and `python:3.11-slim`
  containers with network disabled. Both ownership directions reject the other runtime
  during and after collection; same-runtime contention blocks and recovers; concurrent
  first use selects one owner.
- Native Ruff (`python -m ruff check apps/api services eval`) passed.
- Docker test/tools images built; `docker compose config --quiet` passed.
- Final Linux suite: `docker compose --profile test run --rm --no-deps test python -m
  pytest -q -rs` — **128 passed, 7 skipped**. Skips: 3 Windows-only bind-mount cases
  (run separately above), 2 macOS-font cases and 2 opt-in PostgreSQL cases. No database
  schema/locking changes were made; optional PostgreSQL tests were not run.
- Docker Ruff: `docker compose --profile test run --rm --no-deps test python -m
  ruff check apps/api services eval` passed. `git diff --check` passed.

An intermediate Docker run mounted the host test tree and reused Windows-generated
bytecode filenames, causing two unrelated log-location assertions. The final run uses
the rebuilt image without that mount; no application changes were made for this artifact.

## Branch audit

Fetched and pruned `origin`; inspected every local and remote branch using ancestry
and `git rev-list --count <target>..<branch>`. At the integration baseline, every
feature/fix branch tip was already reachable from `origin/dev`:

| Branch | Included in dev | Work still awaiting a later main release |
| --- | --- | --- |
| `feat/acquisition-jobs` | Yes | Yes |
| `feat/eval-golden-qa` | Yes | Yes |
| `feat/reviewed-ocr-ingestion` | Yes | No |
| `feat/source-acquisition` | Yes | No |
| `feat/verified-qa-workspace` | Yes | Yes |
| `feat/web-citations-bangla-ui` | Yes | Yes |
| `fix/acquisition-review` | Yes | Yes |
| `fix/citation-quote-length` | Yes | Yes |
| `fix/ingestion-deapproved-and-metadata` | Yes | Yes |

Local feature branches were older tracking copies without unique unintegrated commits.
`dev` contained 28 commits absent from `main` before this fix. `main` has one unique
historical release merge commit (`eceb7f8`), but its tree adds no changes beyond its
merge base with dev. Thus it represents no missing feature to bring into dev.
`main` is outside this task's integration scope and remains at `eceb7f8`.
Delivery uses `fix/issue-11` followed by a merge commit into dev after verification.

## Pull-request audit

GitHub REST API `pulls?state=all&per_page=100` returned ten pull requests, none open.
Each PR's head SHA was verified as an ancestor of the updated development history.

| PR | GitHub state | Included in dev |
| --- | --- | --- |
| [#20](https://github.com/hasanmehediii/GovCopilot/pull/20), golden evaluation dataset | Merged into dev | Yes |
| [#19](https://github.com/hasanmehediii/GovCopilot/pull/19), ingestion reconciliation | Merged into dev | Yes |
| [#18](https://github.com/hasanmehediii/GovCopilot/pull/18), citation length | Merged into dev | Yes |
| [#10](https://github.com/hasanmehediii/GovCopilot/pull/10), acquisition reliability | Merged into dev | Yes |
| [#6](https://github.com/hasanmehediii/GovCopilot/pull/6), web citations/Bangla UI | Closed without a GitHub PR merge | Yes, branch merged in `5cde5af` |
| [#1](https://github.com/hasanmehediii/GovCopilot/pull/1)–[#5](https://github.com/hasanmehediii/GovCopilot/pull/5), earlier release | Merged into main | Yes, all five PR head commits |
