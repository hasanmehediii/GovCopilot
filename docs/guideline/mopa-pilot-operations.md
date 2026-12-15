# MoPA pilot staging and recovery

Mehedi owns this procedure under [Work allocation](../../WORK_ALLOCATION.md). Use the [pilot evidence record](../status/mehedi-mopa-pilot-2026-11-29.md) for the build, refresh, recovery, officer sessions and demonstration results.

## 1. Stage one build

Use the team's Docker machine and a clean checkout of the candidate. Create `data/local/mopa-staging` and a separate durable `data/local/mopa-staging-audit` directory writable by the containers. Copy the candidate's tracked `data` tree into `mopa-staging` (for example, extract `git archive HEAD data` into its parent and move the extracted tree into the empty directory). Restore the six pinned PDFs into the staging raw directory using the team's approved PDF package:

```powershell
npm.cmd run corpus:restore -- --register data/local/mopa-staging/source_register.csv `
  --raw data/local/mopa-staging/raw --from D:\approved-pdfs
```

Create `.env.staging` at the repository root. Use dedicated random values for the three secrets. Keep the database/Redis passwords URL-safe because Compose uses them in connection URLs. Set the image tag to one that contains the scheduler and evidence-only switch.

```dotenv
STAGING_DATA_DIR=./data/local/mopa-staging
STAGING_AUDIT_DIR=./data/local/mopa-staging-audit
GOVCOPILOT_VERSION=<candidate image tag>
POSTGRES_PASSWORD=<staging database password>
REDIS_PASSWORD=<staging Redis password>
MCP_SCOPE_KEY=<staging scope signing key, minimum 32 characters>
WORKER_ID=staging-1
ACQUISITION_MAX_DAILY=10
ACQUISITION_AUTO_DOWNLOAD_LIMIT=5
```

For separate PostgreSQL accounts, provision both roles in the staging database first.
Set `STAGING_MIGRATION_DATABASE_URL` to the migration owner's DSN and
`STAGING_RUNTIME_DATABASE_URL` to the non-owner login used by the API, MCP and
acquisition worker. The migration role needs privileges to apply Alembic changes.
The runtime role requires schema usage, access to the application's data tables and
sequences, and read access to `alembic_version`. Keep schema ownership and DDL
privileges with the migration role. Both DSNs must target the same database and
schema. The disposable local rehearsal can omit both values to use the Compose
database account.

Also set `STAGING_RUNTIME_DB_ROLE` to the runtime login's role name. After
`alembic upgrade`, the staging `migrate` service runs
`python -m services.ops.db_roles grant --role <runtime role>` as the migration role. It
grants schema usage, `SELECT, INSERT, UPDATE, DELETE` on every table, sequence usage and
read-only `alembic_version`, and sets default privileges so tables that later migrations
create (for example `section_explanations` in `0009`) are covered without a manual grant.
Before the API, MCP and worker start, the `db-grants-check` service runs
`python -m services.ops.db_roles check` as the runtime role. If any table or sequence is
unreachable, it fails and lists each one. Leave `STAGING_RUNTIME_DB_ROLE` empty
when both DSNs use the same account. For a database restored from backup, run the `grant`
command once against the restored database before starting the services.

Open a PowerShell in the repository. Start the API, web and private MCP with the worker stopped. The overlay uses a separate Compose project and PostgreSQL volume. The web UI is on `http://127.0.0.1:13000`.

```powershell
$stage = @('--env-file','.env.staging','-f','docker-compose.yml','-f','docker-compose.ghcr.yml',
  '-f','docker-compose.staging.yml','--profile','app','--profile','acquisition')
docker compose @stage config --quiet
docker compose @stage pull db redis ollama api mcp migrate web acquisition-worker
docker compose @stage up --no-build -d redis ollama api web
docker compose @stage ps -a
```

For a pre-release with no published images, set `GOVCOPILOT_VERSION` to `sha-<candidate commit>` and build `api`, `web` and `acquisition-worker` with `docker compose @stage build api web acquisition-worker` from the same clean candidate commit. Pull only `db`, `redis` and `ollama` for this path. Record the commit and each image ID from `docker compose @stage images` after creating the containers. For a published build, also compare the API, web and OCR images' `org.opencontainers.image.revision` labels to the commit returned by `git rev-parse '<release-tag>^{commit}'`. Verify `migrate` exited `0` before importing any data.

```powershell
docker compose @stage exec -T api python -m services.ingestion.source_registry
docker compose @stage exec -T api python -m services.ingestion.embed_and_index
docker compose @stage exec -T api python -m services.ingestion.versions backfill
docker compose @stage exec -T api python -m services.auth.seed_demo
```

Check all six PDFs were indexed and backfilled. Keep the printed demo passwords in the team's credential store. Use `source.admin` for acquisition and `operator` for audit. Confirm an officer can open an in-scope PDF and cannot see the fictional restricted test document. For generated-answer work, load the configured local model in Ollama and record its revision. For an evidence-only session, set `ENABLE_ANSWER_GENERATION=false` in `.env.staging` and recreate the API from the same image with `docker compose @stage up --no-build -d api`. Confirm Ask shows passages and `generation_attempts=0`. The `/api/search` route is also available with an officer session.

## 2. Verify one refresh and register the schedule

On an empty staging queue, create a bounded MoPA discovery job from an authenticated `source.admin` account using `/api/acquisition/jobs` or enqueue with the machine-local staging command below. Use one of the two paths for the first run. A budget of 12 pages covers the six configured entry pages and leaves six slots for details or pagination. The daily command uses the UTC date as its idempotency slot. Its credentials come from the staging service configuration.

```powershell
docker compose @stage exec -T api python -m services.ops.staging_refresh enqueue --source mopa --max-pages 12
docker compose @stage exec -T api python -m services.ops.staging_refresh status
docker compose @stage run --rm --no-deps acquisition-worker python -m services.ingestion.worker --once
docker compose @stage exec -T api python -m services.ops.staging_refresh status
```

The one-shot command is the container form of `npm.cmd run acquisition:once`. Match the worker's processed job ID to the enqueued ID and verify its terminal status with `GET /api/acquisition/jobs/{id}` as `source.admin`. Record the last successful discovery, oldest active job age and terminal failures in the last 24 hours for each source. A successful discovery can return zero candidates. A queued retry or an idle worker does not complete the rehearsal. Leave any new candidate pending review.

Discovery also queues up to `ACQUISITION_AUTO_DOWNLOAD_LIMIT` PDF checks in staging, subject to the shared active and daily limits. The worker visits previously unchecked or least recently checked URLs first and reuses the document ID for a known URL. Identical bytes reuse their version. Review new versions in `/sources` as a source admin. Approval indexes searchable text immediately. Add the new document's ID to the stage's `pilot_scope.json` when it belongs in the officer pilot.

Once the rehearsal job succeeds, start the dedicated worker and register the daily discovery task on the same machine. This example uses 06:15 local time on the team machine in Asia/Dhaka and catches a missed run when the machine next becomes available.

```powershell
docker compose @stage up --no-build -d acquisition-worker
$taskArgs = @('compose') + $stage + @('exec', '-T', 'api', 'python', '-m',
  'services.ops.staging_refresh', 'enqueue', '--source', 'mopa', '--max-pages', '12')
$action = New-ScheduledTaskAction -Execute (Get-Command docker.exe).Source `
  -WorkingDirectory $PWD.Path -Argument ($taskArgs -join ' ')
$trigger = New-ScheduledTaskTrigger -Daily -At '06:15'
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId (whoami.exe).Trim() -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName 'GovCopilot MoPA staging discovery' `
  -Action $action -Trigger $trigger -Settings $settings -Principal $principal
```

Run the scheduled task once with `Start-ScheduledTask`, check `Get-ScheduledTaskInfo`, then check the queue status and worker logs. A successful scheduler exit means the daily job was accepted or already existed. Confirm it finished separately. Keep the task running under a user with access to Docker and the staging checkout.

## 3. Rehearse recovery and degraded reads

Follow Akram's [version migration and restore procedure](document-versions.md#migration-and-restore-procedure-for-mehedi). Stop staging API, MCP and worker before backup so the SQL snapshot, version objects, counts and audit checkpoint describe the same moment. Keep the DB running.

```powershell
docker compose @stage stop acquisition-worker api mcp
$env:COMPOSE_FILE = 'docker-compose.yml;docker-compose.ghcr.yml;docker-compose.staging.yml'
$env:COMPOSE_ENV_FILES = '.env.staging'
$env:COMPOSE_PROJECT_NAME = 'govcopilot-staging'
```

In that shell set `DATABASE_URL` to the staging PostgreSQL DSN at `127.0.0.1:15432/govcopilot`, `OBJECT_STORE_DIR` to the absolute staging `objects` path, and `AUDIT_ANCHOR_FILE` to the absolute checkpoint path. Use PowerShell's `Read-Host -MaskInput` or the local credential store for the password. Run `npm.cmd run db:backup -- --label mopa-staging`. Inspect the manifest for missing objects and a checkpoint if the audit has events. Keep the backup outside the staging database volume and retain the pinned PDF package separately.

For the restore, use another Compose project (for example `govcopilot-staging-restore`), a separate env file, new data and audit directories, second credentials and unused ports, such as `25432`, `28000`, `23001` and `23000` for DB, API, MCP and web. Restore the candidate's tracked data and pinned raw PDF package there. Start only its DB. In a fresh shell select the second project and env file with `COMPOSE_PROJECT_NAME` and `COMPOSE_ENV_FILES`, set the three host paths/DSN for that project, and run `npm.cmd run db:restore -- <backup-folder>`. Start the restored API, MCP and web with the same image tag. Compare counts, verify the audit chain, and open and hash an old versioned PDF from the restored web proxy. Test an allowed and denied direct link as an officer. Keep migration, restore, startup and verification times and the jobs or versions created since the snapshot that would have to be replayed.

For failures use a disposable stack. If no jobs were created in the last 24 hours, set `ACQUISITION_MAX_DAILY=1`. Otherwise use the count of jobs created in the past 24 hours plus one. Recreate API and MCP from the same image and stop the worker. Queue one job as `source.admin` and expect HTTP `429` with `daily_limit` on a distinct job. As an officer, search and open a published PDF while the first job stays queued. Confirm the officer cannot inspect jobs or audit; verifying the chain requires `operator`. Return the staging quota to its previous value and resume the worker after recording results.
