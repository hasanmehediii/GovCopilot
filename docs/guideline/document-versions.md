# Document versions, review and restore

Owner: Akram. Allocation: [WORK_ALLOCATION.md](../../WORK_ALLOCATION.md), Akram item 2.
Related: [registered sources](source-registry.md) · [audit events](audit-events.md) · [access contract](access-contract.md).

## Model

- **Work and version.** A work keeps a stable document ID (for example `MOPA-002`). Each distinct file is a **version**, identified by its SHA-256.
- **Immutable storage.** PDF bytes and page text are stored once in `OBJECT_STORE_DIR` (default `data/objects`), under content-addressed paths such as `pdf/ab/cd/<sha>.pdf`.
  - An object is never replaced. A tampered object is reported (`object_corrupt`) and not overwritten.
- **Provenance.** Each version records:
  - the publisher and issuer;
  - the original and final URL, and the source page;
  - the retrieval time, size and page count;
  - for a supplied document: who supplied it, when, and its permitted use.

| Event | Result |
| --- | --- |
| A repeat download of the same bytes | `duplicate`: the existing version is reused and no new row is written |
| A changed file for a known document ID (same URL) | `new_edition`: a **pending** version |
| A first download, or a supplied document | `new_document`: **pending** |
| A source_admin publishes a pending version | It becomes `published`, and the previous published version becomes `superseded` |
| A source_admin rejects it | `rejected` |

- **Same transaction.** Recording and review append their audit event in the same database transaction. If the audit write fails, the publication is rolled back.
- **Old citations.** `GET /api/documents/{id}/versions/{sha}/pdf` opens the original bytes of a published or superseded version. The response is digest-checked.
- **Search publication.** Approval validates the stored PDF and complete page text, then updates searchable passages, the active edition and the audit event in one database transaction. New passages are available to keyword search immediately. Rebuild a versioned semantic index using its normal procedure after a corpus change. Existing document grants and pilot scope still apply. Metadata-only legacy versions can still be reached by their original PDF links.
- Use `/sources` as a source admin to open the candidate and previous PDFs, then publish or reject the candidate. The browser pins PDFs opened from Ask to the digest of the selected evidence.
- **Repair older indexes.** Run `npm run index:published` after backfill or if a restored index is missing passages. It checks only published editions and preserves existing grants. It uses checksum-pinned register text, or stored page text that covers the PDF and has no extraction warnings. If a legacy published edition lacks usable text, the command withdraws the old passages and reports `needs_text_review`. The version PDF remains available.
- **Register ingestion.** `npm run ingest` skips superseded register rows and retains editions managed through the version store.

## API

| Route | Role | Notes |
| --- | --- | --- |
| `GET /api/versions/review` | source_admin | Pending versions, oldest first |
| `GET /api/documents/{id}/versions` | readers in scope; source_admin sees all statuses | Newest first |
| `GET /api/documents/{id}/versions/{sha}/pdf` | readers in scope | Original bytes; `X-Document-Version` header |
| `POST /api/documents/{id}/versions/{sha}/publish` | source_admin | `409 not_pending` if already reviewed |
| `POST /api/documents/{id}/versions/{sha}/reject` | source_admin | |

A reader asking for a version of a document outside their scope gets `404 document_not_found`. A pending version gets `404 version_not_found`.

## Entry paths

- **Discovery** (worker):
  - Each candidate has `known_document_id` and `known_version`; `null` means a previously unknown document.
  - The job result has `unknown_candidate_count`.
- **Download** (worker): the job result has `version`, `version_outcome` (`new_document`, `new_edition` or `duplicate`) and `version_status`.
- **Supplied document** (operator shell). The source must be registered as `operator_submitted`:

```powershell
npm.cmd run source:submit -- --source mopa-supplied --document-id MOPA-SUP-1 --file D:\docs\circular.pdf `
  --title "…" --issuer "MoPA Training Wing" --supplied-by "Deputy Secretary" --supplied-on 2026-11-28 `
  --permitted-use "Store and display for the pilot" --submitted-by akram
```

## Migration and restore procedure (for Mehedi)

1. **Back up first:** `npm run db:backup -- --label before-0008`.
   - The backup now also copies every version object into the backup folder (`objects/`).
2. **Migrate:** `npm run db:migrate`, which runs `0006` identity, `0007` registered sources and `0008` document versions. All three are additive.
3. **Load configuration:**
   - `npm run sources:sync` applies `data/source_registry.json`;
   - `npm run versions:backfill` records the approved register PDFs as **published** versions, so current citations have their original bytes;
   - `npm run auth:seed-demo` creates staging accounts;
   - `npm run index:published` indexes each document's published version (all `current` right after a backfill).
4. **Restore into a fresh environment:** run `npm run db:restore -- data\backups\<folder>` with the services stopped. It restores:
   - the database;
   - the audit checkpoint entries;
   - the missing version objects, each PDF checked against its digest and never overwriting an existing one.

   The command exits `2` if the schema, counts, audit chain or any object fails its check.
5. **Check after restore:**
   - `npm run audit:verify`;
   - open an old citation's version PDF and compare its digest;
   - log in with two accounts that have different grants.
6. **Rollback:** an older build refuses newer schemas. Restore the backup from step 1, or run `alembic downgrade` to the build's revision, which drops the newer tables.
