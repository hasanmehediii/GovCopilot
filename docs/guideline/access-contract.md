# Identity and access contract (v1)

Owner: Akram. Status: **contract v1, 27 Nov 2026; backend implemented behind `AUTH_MODE`** (#80).
Consumers: Mehedi (login and citation UI), Farhan (case API and review screens).
Allocation: [team work allocation](../../team-work-allocation-bn.md), Akram, days 1–2.

The backend enforces this contract when `AUTH_MODE=required`. The default stays `off`, which
keeps the pre-login behaviour, until the login UI is ready. Then staging and shared
deployments switch to `required` (§11). UI work can use the fixtures below now.

## 1. Data flow and enforcement points

```mermaid
flowchart LR
    B[Browser] -- "cookie gc_session<br/>(HttpOnly, SameSite=Strict)" --> W[Next.js web<br/>same-origin /api proxy]
    W -- "/api/* + cookie" --> A[FastAPI API]
    A -- "1 session → principal<br/>2 role check per route<br/>3 document scope" --> A
    A -- "tool call + signed scope<br/>(scope argument)" --> M[MCP server<br/>private, no browser]
    M -- "SQL filtered by<br/>allowed document IDs" --> D[(PostgreSQL)]
    A -- "evidence from allowed documents only" --> L{Answer model}
    L -- "local Ollama" --> O[Ollama]
    L -- "public evidence only" --> G[External provider<br/>e.g. Groq]
    A -- "auth/denied events,<br/>no query text" --> AU[(Audit chain)]
```

Enforcement points. Each one must hold on its own.

| # | Where | What is checked | On failure |
| --- | --- | --- | --- |
| E1 | API, every `/api/*` route except `health`, `ready`, `auth/login` | Valid, unexpired, unrevoked session | `401 unauthenticated` / `401 session_expired` |
| E2 | API route | Principal has the role the route needs (matrix in §3) | `403 forbidden` |
| E3 | API, before search/ask | The principal's **allowed document IDs** are computed once per request (§4) | Search runs on the allowed set only. An explicit `document_id` outside it gets `404 document_not_found` |
| E4 | MCP tool | Valid HMAC-signed scope from the API. Every SQL query is restricted to its document IDs | Tool returns `scope_invalid`. API answers `503`, logged as a bug |
| E5 | API, PDF and page routes | Document in the allowed set. PDF hash still matches the pinned version | `404 document_not_found` / `409 source_snapshot_unavailable` |
| E6 | API, before calling the model | Every evidence passage's class is allowed for the configured provider (§6) | Local model, or `model_unavailable` with the evidence still shown |
| E7 | API, case routes (Farhan) | Case office equals the principal's office. Transition rules in §5 | `404 case_not_found` / `403 forbidden` / `409 stale_revision` |

The browser never talks to MCP or the database. MCP has no browser origins and only
listens on the private network. Being on that network is not authorization: E4 still applies.

## 2. Identity and session

**Pilot:** local accounts in the GovCopilot database.
- Passwords are hashed with `scrypt` (standard library): salt per user, parameters stored with the hash.
- **Production:** the ministry-approved OIDC provider (Keycloak is a candidate), with MFA. The endpoints below stay the same. Only `login` changes into an OIDC redirect.

| Rule | Value |
| --- | --- |
| Cookie | `gc_session`, `HttpOnly`, `SameSite=Strict`, `Path=/`, `Secure` when served over HTTPS |
| Token | 32 random bytes (URL-safe). Only its SHA-256 is stored in `sessions` |
| Idle timeout | 30 minutes; each authenticated request extends it |
| Absolute lifetime | 8 hours; then log in again |
| Logout / revocation | Server-side: `revoked_at` is set; disabling a user or removing a role/grant takes effect on the next request |
| CSRF | `SameSite=Strict` plus the existing Fetch-Metadata check, which already refuses cross-site and same-site browser requests to the API |
| Login throttling | 5 failed attempts per username per 15 minutes → `429 too_many_attempts`; response does not say whether the user exists |
| Logs | Never the password, the token or the cookie. User ID only, not username, in request logs |

### Endpoints

`POST /api/auth/login`
```json
{"username": "officer.a", "password": "…"}
```
`200` with a `Set-Cookie: gc_session=…` header:
```json
{"user": {"id": "u-officer-a", "display_name": "Officer A", "office_id": "mopa-training",
          "roles": ["officer"]},
 "session": {"expires_at": "2026-11-27T18:00:00Z", "idle_timeout_seconds": 1800}}
```
Wrong username or password: `401 invalid_credentials`. A disabled user gets the same response.

`GET /api/auth/me` returns `200` with `{"user": {…}, "auth_mode": "required"}`, or `401 unauthenticated`.
With `AUTH_MODE=off` it returns a development user that has every role, and `"auth_mode": "off"`.
The web app calls it on load to decide what to show. **The UI hiding a button is not access control.**

`POST /api/auth/logout` returns `204` and clears the cookie. It is idempotent.

## 3. Roles and route matrix

| Role | Who | Purpose |
| --- | --- | --- |
| `officer` | Case officer | Ask, search, read documents, write case drafts |
| `reviewer` | Second officer | Everything `officer` can do, plus return or approve **other people's** submitted drafts in the same office |
| `source_admin` | Policy curator | Acquisition jobs, document classification/grants, source review queue |
| `operator` | Platform operator | Audit verification and system status. No case or document content beyond public |

A user can hold more than one role. Every route needs a session (E1) unless marked *public*.

| Route | officer | reviewer | source_admin | operator | Notes |
| --- | --- | --- | --- | --- | --- |
| `GET /api/health`, `/api/ready` | public | public | public | public | No document or user data |
| `POST /api/auth/login` | public | public | public | public | |
| `GET /api/auth/me`, `POST /api/auth/logout` | ✓ | ✓ | ✓ | ✓ | |
| `GET /api/documents` | ✓ | ✓ | ✓ | public only | Allowed documents only |
| `GET /api/documents/{id}` `/pages/{n}` `/pdf` | ✓ | ✓ | ✓ | public only | E5 |
| `GET /api/search` | ✓ | ✓ | ✓ | — | E3, E4 |
| `POST /api/ask` | ✓ | ✓ | ✓ | — | E3, E4, E6 |
| `POST /api/pii/redact` | ✓ | ✓ | — | — | Preview only; text is not stored |
| `GET /api/mcp/tools` | — | — | ✓ | ✓ | |
| `GET/POST /api/acquisition/jobs…` | — | — | ✓ | — | |
| `GET /api/audit/verify` | — | — | — | ✓ | |
| `GET /api/audit/events` | — | — | — | ✓ | [Event history](audit-events.md) |
| `GET /api/documents/{id}/versions`, `…/versions/{sha}/pdf` | ✓ | ✓ | ✓ (all statuses) | public only | [Versions](document-versions.md); published/superseded for readers |
| `GET /api/versions/review`, `POST …/versions/{sha}/publish`, `…/reject` | — | — | ✓ | — | Review and publication |
| `GET /api/documents/{id}/access` | — | — | ✓ | — | Read class and active grant IDs (§4) |
| `PUT /api/documents/{id}/access` | — | — | ✓ | — | Set class and grants (§4) |
| `GET /api/sources` | — | — | ✓ | ✓ | [Registered sources](source-registry.md) |
| `PUT /api/sources/{id}`, `POST …/pause`, `…/resume` | — | — | ✓ | — | Register, update, pause |
| Case routes (Farhan) | own office | own office | — | — | §5 |

## 4. Document classification and scope

Each document has exactly one class. The class and its grants live in a new `document_access` table,
not in `data/source_register.csv`, so Nafisha's register stays unchanged.

| Class | Who can read | External model provider (E6) |
| --- | --- | --- |
| `public` | Every signed-in user | Allowed when configured |
| `internal` | Users whose office has a grant | Not allowed |
| `restricted` | Users with an explicit user grant | Not allowed |
| *missing / unknown* | **Nobody** (fail closed) | Not allowed |

- The six current documents (MOPA-001..005, CAB-008) are published government policy, so the migration seeds them as `public`.
- A new document from acquisition starts with no class, so it is invisible until a `source_admin` classifies it. This matches the "manual review after download" boundary.

**Allowed set**, computed in the API per request:
```
allowed = public
        ∪ internal where grant.office_id = principal.office_id
        ∪ restricted where grant.user_id = principal.user_id
```

**Pilot relevance.** When `PILOT_SCOPE_FILE` points to a list (`data/pilot_scope.json`, owned by Nafisha), the allowed set is also limited to the documents on that list.
- Both pilot relevance and the user's grants must allow a document.
- If the configured list can't be read, nothing is allowed.

**New read paths must use the same scope.** This applies to Simplify (Sojib), any cache, and exports:
- call `scope_for(principal)`, then `require_document(id)` for an explicit document;
- pass `scope.args(...)` to MCP;
- include the scope in any cache key, or cache only per document and check access before each read.

The API sends the allowed set to MCP in the signed scope, and MCP filters every query by it:
- `search_laws`, `list_documents`
- `get_passage`
- `get_document_metadata`, `get_document_page`

**Signed scope (E4):**
- Every MCP tool takes an optional `scope` argument carrying `{user_id, office_id, roles, document_ids, exp}`.
- It is an argument, not an HTTP header, so it also works for stdio MCP clients and travels with each call.
- It is signed with HMAC-SHA256 using the `MCP_SCOPE_KEY` secret. The secret is only in API and MCP settings, never in the browser or in git.
- The scope expires 60 seconds after it is issued.
- MCP calls that come from the system itself (not from a user) use the service scope `{"service": "api"}`. It can only call `system_status`, which reports health and never document content.
- With `AUTH_MODE=required`, MCP refuses any call that has no scope. That includes the `passage://` resource, because a resource URI cannot carry a scope.

## 5. Cases and review: rules for Farhan's API

The case schema is Farhan's. Akram reviews the migration and permissions. These rules are fixed:

- Every case has `office_id` (from the creator's session; never from the request body), `created_by`, `revision` (integer) and `state`.
- A case is visible only to users in the same office. Any other case ID gets `404 case_not_found`, so the response does not reveal that the case exists.
- Transitions:

| From → to | Who | Extra rule |
| --- | --- | --- |
| (new) → `draft` | officer, reviewer | |
| `draft` → `submitted` | the draft's author | Body has `revision`; it must equal the current revision |
| `submitted` → `returned` / `reviewed` | reviewer | **Not the author** → `403 own_draft_review` |
| `returned` → `draft` (edit) | the author | Old review stays attached to the old revision |

- Every write sends `revision`. A mismatch gets `409 stale_revision`, which refuses an edit made on top of an old version.
- Submit and review accept an `Idempotency-Key` header. Repeating the same key and body returns the first result; the same key with a different body gets `409 idempotency_conflict`.
- Each transition writes one audit event in the same transaction: `actor`, `case_id`, `from`, `to`, `revision`, `draft_sha256`. The audit event never contains the case text.

## 6. Which data may leave for an external model

| Evidence class in the prompt | Local Ollama | External provider (Groq etc.) |
| --- | --- | --- |
| all `public` | ✓ | ✓ only if `ANSWER_PROVIDER` allows external |
| any `internal`, `restricted` or unknown | ✓ | **✗ zero external calls** |
| case text (Farhan) | ✓ | ✗ until a written data-egress approval exists |

The whole outgoing request is checked, not only the evidence:
- **Evidence:** every passage must come from a `public` document.
- **Question:** it must contain no detected personal data (phone, NID, TIN, email and the other `services/pii` formats).
- **Without login:** the check also applies with `AUTH_MODE=off`, because the hosted demo uses Groq without login. The classification comes from `document_access` in both modes.

If the request is not allowed to leave and no local model is configured:
- `/ask` returns status `model_unavailable` with code `egress_not_allowed`, plus `egress_non_public_evidence` and/or `egress_question_personal_data`;
- the retrieved evidence is still returned, so the officer can read the source, but there are no generated citations;
- the test counts external calls and expects 0.

## 7. Errors

All errors keep the existing shape. `code` is stable and meant for the UI. `message` is for people.

```json
{"error": {"code": "forbidden", "message": "Your role cannot use this action.",
           "trace_id": "4d9c…"}}
```

| Status | `code` | When |
| --- | --- | --- |
| 401 | `unauthenticated` | No cookie, unknown or revoked session |
| 401 | `session_expired` | Idle or absolute timeout passed. UI: go to login and return to the same page afterwards |
| 401 | `invalid_credentials` | Login failed |
| 429 | `too_many_attempts` | Login throttled; `Retry-After` header |
| 403 | `forbidden` | Signed in, but the role does not allow the route |
| 403 | `own_draft_review` | Reviewer tried to review their own draft |
| 404 | `document_not_found` | Document does not exist **or** is outside scope (same answer for both) |
| 404 | `case_not_found` | Case does not exist **or** belongs to another office |
| 409 | `stale_revision` / `idempotency_conflict` | Case writes |

### Denied examples (each one becomes an automated test)

| # | Request | Principal | Expected |
| --- | --- | --- | --- |
| D1 | `GET /api/documents` | no cookie | `401 unauthenticated` |
| D2 | `GET /api/search?q=ছুটি` | session idle for 31 minutes | `401 session_expired` |
| D3 | `POST /api/acquisition/jobs` | officer.a | `403 forbidden` |
| D4 | `GET /api/audit/verify` | source.admin | `403 forbidden` |
| D5 | `GET /api/documents/DEMO-RESTRICTED-B/pdf` | officer.a (office A) | `404 document_not_found` |
| D6 | `GET /api/search?q=…&document_id=DEMO-RESTRICTED-B` | officer.a | `404 document_not_found` |
| D7 | `GET /api/search?q=<text only in DEMO-RESTRICTED-B>` | officer.a | `200`, no result from that document |
| D8 | `POST /api/ask` whose best evidence is in DEMO-RESTRICTED-B | officer.a | Evidence and citations contain no passage from it |
| D9 | Same as D8 but by officer.b (granted) with the external provider configured | officer.b | 0 external calls; local answer or `egress_not_allowed` |
| D10 | Direct MCP call without or with a forged/expired scope | — | `scope_invalid`, no rows |
| D11 | Reviewer submits review on own draft | reviewer.a | `403 own_draft_review` |
| D12 | `GET /api/cases/{case of office B}` | reviewer.a | `404 case_not_found` |
| D13 | Grant to office B revoked, officer.b retries D5 | officer.b | `404 document_not_found` on the next request |
| D14 | Logged out session reused | any | `401 unauthenticated` |

Allowed counterparts (A1–A4): officer.a reads a public PDF; officer.b reads DEMO-RESTRICTED-B;
reviewer.a reviews officer.a's submitted draft; source.admin lists acquisition jobs.

## 8. Test accounts and fixtures

Run `npm run auth:seed-demo` for staging and local runs (after `npm run db:migrate`). It refuses to run when `ENVIRONMENT=production`.
- It creates the accounts below with **random passwords printed once**.
- No password is committed. Mehedi hands passwords to reviewers outside git.
- Re-running rotates the passwords and signs the accounts out.

| Username | Office | Roles | Purpose |
| --- | --- | --- | --- |
| `officer.a` | `mopa-training` | officer | Main case officer |
| `reviewer.a` | `mopa-training` | reviewer | Second officer in the same office |
| `officer.b` | `mopa-admin` | officer | Other office; has the grant to the restricted fixture |
| `source.admin` | `mopa-training` | source_admin | Acquisition and classification |
| `operator` | `platform` | operator | Audit/status |

**Fixture `DEMO-RESTRICTED-B`:**
- One synthetic page of indexed text, marked as fictional. There is no PDF, so its `/pdf` route answers `409 source_snapshot_unavailable` even for `officer.b`.
- Class `restricted`, with a user grant for `officer.b` only.
- It contains a unique phrase used by D7/D8.
- It exists only in test and staging data, never in the public corpus or the register.
- Re-indexing the register (`embed_and_index`) removes it, because it is not a register row. Run the seed again after that.

With `AUTH_MODE=required`, a source administrator can use `/sources` to load an indexed document by ID, review
its classification and active grants, and save changes. The GET response has a nullable
`classification` and an `updated_at` value (zero for an unclassified document).
Send that value as `expected_updated_at` with PUT to receive `409 access_changed` if
another change was saved in the meantime. A successful change and its audit event commit together.

**For UI work:** use the real responses in [apps/api/tests/fixtures/access](../../apps/api/tests/fixtures/access/README.md):
- successful login;
- a permitted read;
- an expired session;
- an out-of-scope document;
- forbidden;
- unauthenticated.

CI checks these files against the API.

## 9. Database changes (migration `0006`)

| Table | Columns |
| --- | --- |
| `offices` | `id`, `name` |
| `users` | `id`, `username` (unique), `display_name`, `office_id`, `password_hash`, `disabled_at`, `created_at` |
| `user_roles` | `user_id`, `role` |
| `sessions` | `token_sha256` (PK), `user_id`, `created_at`, `last_seen_at`, `expires_at`, `revoked_at` |
| `document_access` | `document_id` (PK), `classification`, `updated_by`, `updated_at` |
| `document_grants` | `document_id`, `office_id` or `user_id`, `granted_by`, `granted_at`, `revoked_at` |
| `login_attempts` | `username_sha256`, `attempted_at` (for throttling) |

- **Additive only:** no existing column changes.
  - The migration marks every document that exists at that moment as `public`.
  - The indexer marks register documents `public` when it first indexes them.
  - Anything else (acquisition, fixtures) stays unclassified.
- **Rollback:** an older build refuses a database at `0006`, because unknown schemas fail closed. So roll back with `alembic downgrade 0005` first. This drops the identity tables and their sessions. Back up first (`npm run db:backup`; see the [Phase 1 runbook](phase1-runbook.md)).
- **Database accounts:** a separate migration account (runtime account without DDL rights) is roadmap Phase 2–3. It is **not done yet**.

## 10. Out of scope for v1

- OIDC/SSO, MFA and account self-service. These are production work; this contract keeps the same API.
- PostgreSQL row-level security. Planned as a second layer after application checks.
- Delegation, temporary grants, and PII vault access.

## 11. Switching `AUTH_MODE` to `required`

1. Set `AUTH_MODE=required` and the same `MCP_SCOPE_KEY` (at least 32 characters; `npm run setup` generates one) for **both** API and MCP. Docker Compose passes both.
2. Serve the web app over HTTPS and set `SESSION_COOKIE_SECURE=true`.
3. Run `npm run db:migrate`, then `npm run auth:seed-demo`, and hand out the printed passwords outside git.
   - For the pilot, also set `PILOT_SCOPE_FILE=data/pilot_scope.json`.
   - Give each worker its own `WORKER_ID`; it is recorded as the actor `worker:<id>`.
4. The web app has the sign-in flow:
   - `/login` signs in and returns to the page the user came from;
   - the header shows the user, their roles and a sign-out button;
   - the menu shows only the pages the user's roles can use;
   - a `401 unauthenticated` or `session_expired` from any API call sends the user to `/login?next=…`.

   With `AUTH_MODE=off` the web app behaves as before.

   Browser calls through the web app's `/api` proxy carry the cookie automatically.
   - **Server-side fetches** in Next.js (server components, route handlers) do not carry it.
   - They must forward the incoming `cookie` header to the API, or they get `401`.
5. Check:
   - `GET /api/auth/me` without a cookie gives `401`;
   - after login it shows the right roles;
   - `/api/health` still answers without a cookie.

**Tests:** `apps/api/tests/test_auth.py` runs D1–D10, D13 and D14, plus login, throttling, expiry, egress and the real MCP transport, all with `AUTH_MODE=required`. D11/D12 come with Farhan's case API.
