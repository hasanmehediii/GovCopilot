# Audit events and checkpoint

Owner: Akram. Allocation: [WORK_ALLOCATION.md](../../WORK_ALLOCATION.md), Akram item 4.

## Rules

- **Metadata only.** An event holds identifiers and counts. It never holds document text, questions, credentials or personal data.
  - `append_event` refuses any string longer than 200 characters, and any nested object.
- **Same transaction.** State changes that need an audit trail, such as publishing a document version or (later) case review, use `audited_session()`. The change and its event commit together.
  - If the audit write fails, the change is rolled back.
- **Checkpoint outside the database.** After each commit, the newest event is written to `AUDIT_ANCHOR_FILE` (default `data/local/audit-anchor.json`).
  - `npm run audit:verify` compares the chain with that checkpoint. Deleted or rewritten events are detected.
  - Keep the file on **durable storage that is separate from the database**: the `./data` bind mount in Docker, or a persistent disk in a hosted deployment. Back it up together with the database (`npm run db:backup` stores the chain's anchor entries; see the [runtime runbook](runtime-runbook-bn.md)).

```python
from services.mcp_server.audit import append_event, audited_session

with audited_session() as session:
    version.status = "published"
    append_event(session, "version_published", {"document_id": doc_id, "version": sha, "user_id": actor})
```

## Operator history

`GET /api/audit/events?limit=50&before=<id>`, for the operator role only:

```json
{"events": [{"id": 42, "created_at": "2026-11-29T15:00:00+00:00", "action": "source_paused",
             "subjects": {"user_id": "u-source-admin", "source": "mopa"}}],
 "next_before": 41}
```

- Newest first.
- Pass `next_before` as `before` to get the next page.
- `subjects` shows only identifier fields: `user_id`, `document_id`, `version`, `source`, `job_id`, `classification`, `status`, `kind`, `method`, `code`, `route`, `from`, `to`. Counts and other fields stay hidden.
- Chain verification (`GET /api/audit/verify`) is separate: integrity is not the same thing as review status.

**Web:** the Audit trail page (`/audit`) shows this history to operators:
- a table of event ID, time in Dhaka, action and subject identifiers;
- *Load older events* for the next page;
- the chain *Verify* panel, kept separate.

Other roles see "only an operator can view the event history", and the page is hidden from their menu.
