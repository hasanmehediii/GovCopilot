# Backend setup, migration ও worker checklist

Updated: 2026-11-05 (Asia/Dhaka). Owner: Akram (backend)। Windows 11 + Docker Desktop-এ
যাচাই করা। প্রতিটি ধাপের পরে "যাচাই" লাইনটি মিলিয়ে নাও; না মিললে শেষের
[সমস্যা সমাধান](#সমস্যা-সমাধান) অংশ দেখো। Commands PowerShell-এর জন্য, repository root থেকে চালাতে হবে।

বিস্তারিত: [root README](../../README.md), [acquisition runbook](acquisition-jobs.md),
[verified Q&A runbook](verified-qa.md), [API examples](api-examples.md)।

## ১. প্রথমবার setup (Docker ছাড়া, SQLite)

- [ ] Node.js 20.9 বা নতুন: `node --version`
- [ ] uv install করা আছে: `uv --version`। না থাকলে `winget install astral-sh.uv`, অথবা
      existing Python থাকলে `python -m pip install uv`; তারপর নতুন terminal খোলো।
- [ ] Packages: `npm.cmd ci`
- [ ] Python environment, `.env` ও migration: `npm.cmd run setup`
      - যাচাই: শেষ লাইনে `Setup complete.`; `.venv\` ও `.env` তৈরি হয়েছে।
      - আগের `.env` থাকলে setup সেটি বদলায় না।
- [ ] চালাও: `npm.cmd run dev`
      - যাচাই: http://127.0.0.1:8000/health → `{"status":"ok",...}`
      - যাচাই: http://127.0.0.1:8000/api/health → `database` ও `mcp` = `ready`।
        Ollama/Redis ছাড়া মোট `status` = `degraded` হবে; এটা স্বাভাবিক।
      - যাচাই: http://127.0.0.1:3000 খোলে।

PowerShell `npm.ps1` block করলে সবসময় `npm.cmd` ব্যবহার করো।

## ২. Migration

Database schema বদলালে (নতুন branch pull করার পরে) প্রতিবার:

- [ ] চলমান `npm.cmd run dev` বন্ধ করো (Ctrl+C)।
- [ ] যে database-এ migrate করবে তার backup নাও। Backup/restore tooling এখনো নেই:
      - SQLite: `data\local\govcopilot.db` (সাথে `-wal`/`-shm` থাকলে সেগুলোও) কপি করো।
      - Docker PostgreSQL (PowerShell-এর `>` UTF-16 লেখে, তাই file container-এর ভেতরে লিখে কপি করো):
        `docker compose exec db pg_dump -U govcopilot -f /tmp/backup.sql govcopilot`, তারপর
        `docker compose cp db:/tmp/backup.sql .\backup.sql`
- [ ] `npm.cmd run db:migrate`
- [ ] যাচাই: `node scripts/python.mjs -m alembic -c apps/api/alembic.ini current` →
      সর্বশেষ revision-এর পাশে `(head)` দেখাবে। বর্তমানে `0004 (head)`। Database head-এ না থাকলে
      `/api/health`-এ database `migration_required` দেখায় ([#60](https://github.com/hasanmehediii/GovCopilot/issues/60))।
- [ ] Docker-এ `migrate` service API/MCP/worker-এর আগে নিজে থেকে চলে; যাচাই:
      `docker compose --profile app ps -a migrate` → `Exited (0)`।

Revision ইতিহাস: `0001` documents/chunks/audit, `0002` reviewed text hash,
`0003` acquisition jobs ও idempotency keys, `0004` acquisition jobs-এর `created_at` index। Downgrade শুধু disposable database-এ
পরীক্ষার জন্য; real data-তে downgrade করার আগে backup ও টিমের সম্মতি লাগবে।

## ৩. Docker-এ PostgreSQL দিয়ে চালানো

- [ ] Docker Desktop চালু, নিচে বাঁদিকে **Engine running**।
- [ ] যাচাই: `docker version` ও `docker compose version` কাজ করে। Install-এর পরে
      `docker` না পেলে নতুন terminal খোলো।
- [ ] `.env`-এ `POSTGRES_PASSWORD` ও `REDIS_PASSWORD` আছে কি না দেখো। না থাকলে বা খালি থাকলে
      `npm.cmd run setup` চালাও; এটি random password বানায়, আগের মান বদলায় না
      ([#30](https://github.com/hasanmehediii/GovCopilot/issues/30))। Password ছাড়া `db` ও `redis` চালু হবে না।
      এই দুটো `.env` থেকে কোথাও commit বা share করো না।
- [ ] **আগের Docker database volume থাকলে** (#30-এর আগের setup) সেটিতে পুরোনো password
      `govcopilot_local` থেকে যায়, তাই `migrate` "password authentication failed" দেয়।
      Volume না মুছে `.env`-এর নতুন password বসাও (PowerShell, repository root থেকে):

      ```powershell
      docker compose up -d db
      $pw = (Select-String -Path .env -Pattern '^POSTGRES_PASSWORD=(.+)$').Matches[0].Groups[1].Value
      "ALTER USER govcopilot PASSWORD '$pw';" | docker compose exec -T db psql -U govcopilot -d govcopilot
      ```

      যাচাই: `ALTER ROLE` দেখাবে, তারপর `docker compose run --rm --no-deps migrate` exit 0।
- [ ] Local dev process বন্ধ করো, নাহলে port 3000/3001/8000 আটকে থাকবে।
- [ ] চালাও: `docker compose --profile app up --build -d`
- [ ] যাচাই: `docker compose --profile app ps -a` → `db` healthy, `migrate` Exited (0),
      `mcp`/`api`/`web` running; http://127.0.0.1:8000/api/health-এ `driver` = `postgresql`।
- [ ] বন্ধ করা: `docker compose --profile app down` (data volume থাকে)।
      `down -v` database volume মুছে ফেলে; real data থাকলে চালিও না।
      ইচ্ছাকৃতভাবে database মুছলে audit anchor-এ পুরোনো শেষ event থেকে যায়, তাই
      `/api/audit/verify` `anchored_event_missing` দেখাবে। Anchor file **মুছবে না**
      ([#50](https://github.com/hasanmehediii/GovCopilot/issues/50)); টিমকে জানিয়ে, কে কেন করল লিখে রেখে
      `npm.cmd run audit:reset-anchor` চালাও। এটি broken chain হলে reset করে না।
      Docker database-এর জন্য: `docker compose run --rm --no-deps api python -m services.mcp_server.audit reset-anchor`।

Docker-এর PostgreSQL আর host-এর SQLite আলাদা database। একটিতে ingest করলে অন্যটিতে আসে না।

API, MCP, worker ও tools container এখন root নয়, `app` (UID 1000) user হিসেবে চলে (#30)।
Windows/Docker Desktop-এ কিছু করতে হয় না। Linux host-এ `./data`-তে লিখতে না পারলে (আগে root
container-এর বানানো file থাকলে) একবার `sudo chown -R 1000:1000 data` চালাও। Host থেকে Docker-এর
Redis ব্যবহার করলে `.env`-এ `REDIS_URL=redis://:<REDIS_PASSWORD>@127.0.0.1:6379/0` দাও (Redis optional)।

## ৪. Acquisition worker

- [ ] Feature চালু: `.env`-এ `ENABLE_ACQUISITION_JOBS=true`, তারপর API/MCP restart।
      বন্ধ থাকলে `/api/acquisition/jobs` POST → 503 `acquisition_disabled`।
- [ ] **একটি runtime বেছে নাও** ([#11](https://github.com/hasanmehediii/GovCopilot/issues/11)):
      প্রথম collector `data/local/acquisition.runtime/`-এ runtime ownership রাখে;
      অন্য runtime এখন error দিয়ে থামে। Windows native worker/collector আর Docker
      worker একসঙ্গে চালিও না। Runtime বদলাতে সব collector/worker বন্ধ করে শুধু runtime
      directory reset করো; [runbook](acquisition-jobs.md#worker-recovery-ও-collector-serialization)
      দেখো। Upgrade-এর আগেও সব পুরোনো worker বন্ধ করো।
- [ ] Native: আলাদা terminal-এ `npm.cmd run acquisition:worker`
      (একটি job চালিয়ে থামতে `npm.cmd run acquisition:once`)।
- [ ] Docker: `docker compose --profile app --profile acquisition up --build -d`
      - যাচাই: `docker compose --profile acquisition logs -f acquisition-worker`
- [ ] যাচাই (network ছাড়া): `/sources` বা API দিয়ে job তৈরি করে cancel করো;
      status `queued` → `cancelled` হবে।
      [API examples](api-examples.md#acquisition-jobs) দেখো।

Worker-এর আচরণ (PR #10 থেকে):

| পরিস্থিতি | Worker কী করে |
| --- | --- |
| Database সাময়িকভাবে বন্ধ | থামে না; ৩০ সেকেন্ড পর্যন্ত অপেক্ষা করে আবার চেষ্টা করে, database ফিরলে নিজে চালু হয় ([#7](https://github.com/hasanmehediii/GovCopilot/issues/7)) |
| অন্য crash, Docker | `restart: on-failure` নিজে থেকে আবার চালু করে ([#12](https://github.com/hasanmehediii/GovCopilot/issues/12)) |
| অন্য crash, native | হাতে আবার চালাতে হবে |
| Feature বন্ধ | Service mode exit 0 দিয়ে একবার থামে; `--once` exit 2 |
| Crash-এর সময় চলমান job | পরের claim-এ recover হয়; attempts শেষ হলে `failed` / `worker_interrupted` |

## ৫. PR দেওয়ার আগে যাচাই

- [ ] `npm.cmd test` (native)
- [ ] `npm.cmd run lint` এবং frontend বদলালে `npm.cmd run typecheck` ও `npm.cmd run build`
- [ ] Docker test suite, disposable PostgreSQL দিয়ে (data memory-তে থাকে, শেষে মুছে যায়):

  ```powershell
  docker run -d --rm --name govcopilot-test-pg --tmpfs /var/lib/postgresql/data -e POSTGRES_USER=review -e POSTGRES_PASSWORD=review_only -e POSTGRES_DB=review pgvector/pgvector@sha256:7b822b0aac60967beb1ea5e576b8602c94c300a157d187f385ae3e0da199b90a
  # "accepting connections" না আসা পর্যন্ত আবার চালাও:
  docker exec govcopilot-test-pg pg_isready -U review -d review -h 127.0.0.1
  docker exec govcopilot-test-pg psql -U review -d review -c "CREATE EXTENSION IF NOT EXISTS vector"
  docker compose --profile test build test
  docker run --rm --network container:govcopilot-test-pg -e TEST_POSTGRES_URL=postgresql+psycopg://review:review_only@127.0.0.1:5432/review govcopilot-test python -m pytest -q
  docker stop govcopilot-test-pg
  ```

  2026-11-05-এ ফল: 112 passed, 2 skipped (দুটি skip-এর জন্য macOS font লাগে)।
- [ ] `docker compose --profile test run --rm --no-deps test python -m ruff check apps/api services eval`
- [ ] `docker compose config --quiet` এবং `git diff --check`

## সমস্যা সমাধান

**Port 8000 (বা 3000/3001) busy, অথচ dev বন্ধ করেছ।** Windows-এ uvicorn `--reload`-এর
child process বা Next.js process থেকে যেতে পারে:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 3000,3001,8000 | Select-Object LocalPort, OwningProcess
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*uvicorn*' -or $_.CommandLine -like '*services.mcp_server*' } | Select-Object ProcessId, ParentProcessId, CommandLine
Stop-Process -Id <PID>
```

Port-এর owner process আগেই বন্ধ হয়ে গেলে তার child process-টি বন্ধ করো (`ParentProcessId` মেলাও)।

**Git Bash-এ `docker run ... /var/lib/...` → "mount path must be absolute"।** Git Bash
Linux path-কে Windows path বানিয়ে দেয়। Command-এর আগে `MSYS_NO_PATHCONV=1` দাও,
অথবা PowerShell ব্যবহার করো।

**`/api/health`-এ `mcp` = `unavailable`।** `reachable: false` হলে MCP server চালু নেই
(`npm.cmd run dev:mcp`)। `reachable: true` হলে MCP চলছে কিন্তু database query ব্যর্থ:
database চালু আছে কি না ও migration হয়েছে কি না দেখো।

**`/api/ask` 503।** API log-এ `question_failed` খোঁজো; `error_type` ও `error_at` কারণ
ও জায়গা দেখায় (প্রশ্নের লেখা log হয় না)। `X-Trace-Id` দিয়ে log line মেলাও।

**API `400 Unknown host.`।** API শুধু `127.0.0.1`, `localhost`, `[::1]` ও Docker-এর `api`
নামে সাড়া দেয় (অন্য website থেকে DNS rebinding আটকাতে, [#25](https://github.com/hasanmehediii/GovCopilot/issues/25))।
অন্য নামে app খুললে `.env`-এ `API_ALLOWED_HOSTS`-এ সেই নাম যোগ করো।

**`403 Cross-site requests are not allowed.`।** Browser থেকে শুধু নিজের web app (`/api` proxy,
`same-origin`) বা সরাসরি address bar (`none`) চলে। অন্য website বা localhost-এর অন্য port
(`same-site`) থেকে বন্ধ ([#52](https://github.com/hasanmehediii/GovCopilot/issues/52))। curl/script-এ এটা হয় না।
Docker-এ `API_ALLOWED_HOSTS` বদলালে `"api"` রাখো, নাহলে web container API পাবে না।

**`413 Request body is too large.` বা `/api/ask` `429`।** Body সীমা `API_MAX_BODY_BYTES`
(default 256 KB); একসাথে সর্বোচ্চ `ASK_MAX_CONCURRENT` (default 2) প্রশ্ন
([#27](https://github.com/hasanmehediii/GovCopilot/issues/27))। ধীর CPU-তে একটা উত্তর শেষ হলে আবার চেষ্টা করো।

**Audit verify `anchor_unreadable` / `anchor_mismatch` / `anchored_event_missing` / `anchor_missing`।**
Audit log বদলানো বা মোছা হয়েছে, অথবা anchor file নষ্ট বা মুছে গেছে। ফাইল মুছে সমস্যা ঢেকো না;
আগে টিমকে জানাও। পুরোনো database-এ (anchor তৈরির আগের) `anchor_missing` এলে review শেষে একবার
`npm.cmd run audit:reset-anchor`।

**Worker container `Exited (0)`।** Feature বন্ধ; log-এ
`Worker unavailable: acquisition_disabled` থাকবে। `.env` ঠিক করে আবার `up -d` দাও।

## এখনো নেই

Authentication/permission, monitoring/alerting, automatic backup/restore এবং
production deployment। এগুলো backlog-এ আছে ([roadmap](../status/roadmap.md))।
