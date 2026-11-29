# Registered sources

Owner: Akram. Allocation: [WORK_ALLOCATION.md](../../WORK_ALLOCATION.md), Akram item 1.

The collector only reads registered sources. Each source ID resolves to:
- its publisher;
- its host;
- its entry (listing) pages;
- the hosts and paths its attachments may come from;
- its document types;
- its collection method;
- why it applies to MoPA.

The two existing IDs, `mopa` and `cabinet`, stay as they are, because queued jobs and old citations refer to them.

| Method | Use | Collection |
| --- | --- | --- |
| `discovery` | The ministry website (and Cabinet Division) | Discovery jobs read every entry page, follow `?page=N` and detail pages, then download on request |
| `external_publisher` | Another issuer, such as the gazette or a circular that a MoPA policy cites | Explicit download requests only; the page must be on that source's host |
| `operator_submitted` | A document the ministry supplies with permission to use it | No web collection; provenance is recorded when it is submitted |

## Configuration

`data/source_registry.json` is the configuration:
- The `mopa` entry pages are the tier-A policy, circular, rule and guidance listings from `data/source_inventory/mopa.gov.bd.csv`.
- To apply it, run `npm run db:migrate` and then `npm run sources:sync`.

Adding a second publisher:
1. Add an entry to the file (example below).
2. Run `npm run sources:sync`.
3. Request a download with `"site": "<id>"`.

Syncing never resumes a source that a source_admin paused.

```json
{
  "id": "dpp-gazette",
  "publisher": "Department of Printing and Publications (Bangladesh Gazette)",
  "method": "external_publisher",
  "host": "dpp.gov.bd",
  "document_types": ["gazette"],
  "relevance": "Official gazette editions of rules that MoPA policies cite."
}
```

## API

Requires a session with the right role (see the [access contract](access-contract.md)):

| Route | Role | Effect |
| --- | --- | --- |
| `GET /api/sources` | source_admin, operator | List with status |
| `PUT /api/sources/{id}` | source_admin | Register or update; the body is the definition above |
| `POST /api/sources/{id}/pause` | source_admin | Refuses new jobs; queued jobs fail on their next validation |
| `POST /api/sources/{id}/resume` | source_admin | Accepts jobs again |

Every change writes an audit event that contains the actor, source and method, and no other data.

## Safety rules

These rules are unchanged:
- robots, redirects, deadlines, size limits and public-address checks still apply;
- a source's pages cannot use another source's attachment rules;
- an unknown or paused source is refused before any network call.
