# Runtime, recovery ও restore runbook

হালনাগাদ: ৯ নভেম্বর ২০২৬ (Asia/Dhaka)। Owner: Akram। যাচাইয়ের প্রমাণ:
[runtime ও operations record](../status/akram-runtime-ops-2026-11-09.md)।

এই runbook অন্য সদস্য নিজে চালানোর জন্য। Windows PowerShell-এ `npm` নয়, `npm.cmd` লেখো।
প্রথমবার setup-এর বিস্তারিত: [backend setup checklist](backend-setup-checklist.md)।

## ১. কোন runtime কোন data ব্যবহার করে

| অংশ | Native (Windows/macOS/Linux) | Docker (`--profile app`/`acquisition`) |
| --- | --- | --- |
| Database | `.env`-এর `DATABASE_URL`; default SQLite `data/local/govcopilot.db` | PostgreSQL + pgvector, volume `pgdata`, host `db` |
| API, MCP, worker | তিনটিই একই `.env` পড়ে, তাই একই database | তিনটিই compose-এর একই `DATABASE_URL` ও `./data:/app/data` mount |
| PDF ও reviewed text | `data/raw`, `data/reviewed` | একই folder, `/app/data` হিসেবে |
| Audit anchor | `data/local/audit-anchor.json` | একই file (bind mount) |
| Ollama | `OLLAMA_BASE_URL` (default `127.0.0.1:11434`) | `http://ollama:11434` |
| Collector runtime | `data/local/acquisition.runtime/windows` বা `posix` | `posix` |

Native SQLite ও Docker PostgreSQL **আলাদা database**। একটিতে index করলে অন্যটিতে
document আসে না। Docker-এ index: `docker compose --profile app run --rm migrate python -m services.ingestion.embed_and_index`।

## ২. Corpus package restore (PDF git-এ নেই)

`data/source_register.csv` প্রতিটি approved PDF-এর SHA-256 pin করে; reviewed JSON git-এ আছে।
নতুন checkout-এ PDF ফিরিয়ে আনো:

```powershell
npm.cmd run corpus:restore                                  # শুধু যাচাই; কিছু লেখে না
npm.cmd run corpus:restore -- --from "D:\shared\govcopilot-pdfs"   # সহকর্মীর folder থেকে
npm.cmd run corpus:restore -- --download                    # register-এর official URL থেকে
npm.cmd run corpus:status                                   # ready: true হতে হবে
```

- File নাম নয়, **hash** মিলিয়ে নেয়; নাম বদলানো copy-ও চলে।
- Hash না মিললে কিছুই লেখে না: `publisher_changed` (publisher file বদলেছে) বা
  `local_mismatch` (local file আলাদা)। তখন register-এর hash **বদলাবে না**; Nafisha নতুন
  version review করবেন।
- Register বা existing local PDF এই command কখনো বদলায় না।

## ৩. Runtime যাচাই

| যাচাই | Native | Docker |
| --- | --- | --- |
| চালু করা | `python run.py` (অথবা `npm.cmd run dev`) | `docker compose --profile app up --build -d` |
| Migration | `npm.cmd run db:migrate` | `migrate` service নিজে চালায়; `docker compose --profile app ps -a migrate` → `Exited (0)` |
| Corpus | `npm.cmd run corpus:status` | `docker compose --profile app exec api python -m services.ingestion.readiness` |
| Health | `http://127.0.0.1:8000/api/health` | একই URL |
| MCP round trip | `http://127.0.0.1:8000/api/mcp/tools` এবং `/api/search?q=...` | একই URL |
| Pilot preflight | `npm.cmd run demo:check` (web চালু থাকতে হবে) | `npm.cmd run demo:check` host থেকে |
| Audit | `npm.cmd run audit:verify` | `docker compose --profile app exec api python -m services.mcp_server.audit verify` |

Health-এ দেখো: `database.status` = `ready` ও `revision` = Alembic head; `mcp.status` =
`ready` ও `documents` = 6; `ollama.missing` = `[]`। `migration_required` দেখালে migrate চালাও।

**Git Bash/curl দিয়ে বাংলা query পাঠাবে না**: Windows-এ argument encoding ভেঙে
০টি ফল দেখাতে পারে। Browser, PowerShell বা Python ব্যবহার করো।

## ৪. Worker: restart, crash ও runtime বদল

- Docker worker crash করলে (`OOM`, kernel kill) `restart: on-failure` নিজে চালু করে, এবং
  চলমান job পরের claim-এ recover হয়ে আবার চলে।
- `docker kill`/`docker stop` হাতে থামানো; Docker তখন restart **করে না**। আবার চালাও:
  `docker compose --profile acquisition up -d acquisition-worker`।
- Native ও Docker worker একই `data` folder-এ একসঙ্গে চলতে পারে না। Worker
  `Collector runtime conflict` বলে থামলে, runtime বদলাতে:
  1. সব native ও Docker worker/collector বন্ধ করো।
  2. `data/local/acquisition.runtime` folder মুছে দাও।
  3. শুধু যে runtime চাও সেটি চালু করো।
- `acquisition.lock is not writable by this user` দেখালে: পুরোনো (root হিসেবে চলা)
  container file-টি তৈরি করেছিল। সব worker বন্ধ করে `data/local/acquisition.lock` মুছে দাও;
  পরের start-এ নতুন করে তৈরি হবে।

## ৫. Database বন্ধ হলে

API/MCP/worker চালু থাকে; `/api/ready`, `/api/documents`, `/api/acquisition/jobs` 503 দেয়।
Worker 4, 8, 16 … সেকেন্ড অপেক্ষা করে নিজে আবার চেষ্টা করে। Database ফিরলে কোনো
restart ছাড়াই সব ready হয় (`acquisition_database_recovered` log)। শুধু database চালু করো:
`docker compose start db` (native PostgreSQL হলে সেটির service)।

## ৬. Backup ও restore

Backup-এ database এবং এই database-এর audit anchor entry থাকে। PDF/reviewed text থাকে না
(সেগুলো ধাপ ২ দিয়ে ফেরে)। Default folder `data/backups/` (git-এ যায় না; audit ও job data আছে,
share করো না)।

**Native SQLite:**

```powershell
npm.cmd run db:backup -- --label before-demo      # services চালু থাকলেও চলে
# Restore: আগে web/API/MCP/worker বন্ধ করো (run.py-তে Ctrl+C)
npm.cmd run db:restore -- data\backups\20261109T042843Z-before-demo
npm.cmd run audit:verify
```

**Docker PostgreSQL** (host থেকে; `db` service চালু থাকতে হবে):

```powershell
$pw = (Select-String '^POSTGRES_PASSWORD=' .env).Line.Split('=', 2)[1]
$env:DATABASE_URL = "postgresql+psycopg://govcopilot:$pw@127.0.0.1:5432/govcopilot"
npm.cmd run db:backup -- --label before-demo
docker compose --profile app --profile acquisition stop api mcp acquisition-worker
npm.cmd run db:restore -- data\backups\<folder>
docker compose --profile app --profile acquisition start mcp api acquisition-worker
Remove-Item Env:DATABASE_URL
```

PowerShell 5.1-এ `pg_dump ... > file` লিখবে না: `>` binary dump-কে text হিসেবে নষ্ট করে।
এই command `pg_dump`/`pg_restore` চালায় `db` container-এর ভেতরে।

Restore যা করে:
1. Manifest-এর SHA-256 মিলিয়ে নেয়; না মিললে থামে।
2. Port 8000/3001-এ কিছু সাড়া দিলে থামে। অন্য কোনো program সেই port ব্যবহার করলে এবং
   GovCopilot বন্ধ আছে নিশ্চিত হলে `--force` দাও।
3. বর্তমান database-এর safety copy রাখে (`data/backups/pre-restore-...`)।
4. Database ফেরায়, তারপর backup-এর audit anchor ফেরায়। শুধু database file copy করলে
   `audit:verify` → `anchored_event_missing` দেখাবে (rollback ধরা পড়ে), তাই হাতে file
   copy করবে না।
5. Schema, counts ও audit chain দেখায়। পুরোনো schema হলে `npm.cmd run db:migrate`।

Restore একটি ইচ্ছাকৃত rollback: backup-এর পরের audit event ও job হারায়। কে, কেন চালাল লিখে রাখো।

## ৭. Ollama গতি ও GPU

৯ নভেম্বর এই laptop-এ (i5-12500H, Docker Ollama, শুধু CPU) একটি উত্তর ১৫০–১৬০ সেকেন্ড
নিয়েছে, যা `OLLAMA_TIMEOUT_SECONDS` (160)-এর সীমায়; ফলে `model_unavailable`/`model_timeout`
আসে। একসঙ্গে দুই প্রশ্ন (`ASK_MAX_CONCURRENT=2`) CPU ভাগ করে আরও ধীর হয়।

NVIDIA GPU থাকলে opt-in:

```powershell
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d ollama
docker compose exec ollama ollama ps        # PROCESSOR-এ GPU দেখাতে হবে
```

বর্তমান Ollama-র CUDA 12/13-এর জন্য NVIDIA driver ≥ 525 লাগে। পুরোনো driver-এ GPU
container-এ পৌঁছালেও Ollama CPU-তে চলে (log: `inference compute ... library=cpu`)।

App stack চালানোর সময়ও GPU file দাও। না দিলে `ollama` আবার CPU-তে তৈরি হয়:
`docker compose -f docker-compose.yml -f docker-compose.gpu.yml --profile app up -d`।

একই laptop-এ driver 621.14 (RTX 3050, 4 GB) দিয়ে মাপা হয়েছে:
- প্রথম প্রশ্ন (model load সহ) ৬৮ সেকেন্ড।
- তারপর প্রতি প্রশ্ন ৪–১২ সেকেন্ড।
- একসঙ্গে দুই প্রশ্ন ৭ সেকেন্ড।
- কোনো timeout হয়নি। `ollama ps` → `100% GPU`।

## ৮. অন্য সদস্যের যাচাই record

অন্য একজন সদস্য নিজের machine-এ ধাপ ২–৬ চালিয়ে এই table পূরণ করবেন। Record না থাকলে
"reproducible setup" দাবি করা যাবে না।

| তারিখ | সদস্য | OS / runtime | `corpus:status` | health (db/mcp/ollama) | MCP round trip | `demo:check` | backup→restore | সমস্যা ও trace ID |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| | | | | | | | | |
