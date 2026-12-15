# Phase 1 schema compatibility bridge

Branch: `fix/phase1-schema-bridge`, based on `dev` at `fbba567`.

This release keeps the old API/MCP and Alembic head `0004`. It accepts only the
explicitly rehearsed additive `0005` revision as a forward-compatible schema.
Unknown revisions still fail readiness. Its rollback startup skips old Alembic
resolution when the database is already at that known-compatible newer revision.
The migration copy under `apps/api/tests/fixtures` is a test fixture, not a live
migration; deploying this branch does not advance the database to `0005`.

Verification: local full backend suite 345 passed / 10 skipped before adding the
PostgreSQL rehearsal; subsequent targeted bridge checks 4 passed / 3 PostgreSQL
skipped. Ruff and diff checks pass. Hosted PostgreSQL verification is required.
The rehearsal applies the real Phase 1 migration to synthetic documents/audit
rows and proves old lexical retrieval, audit verification and downgrade preserve
those rows. Tests never target the live database.

Rollout sequence:

1. Run branch CI, including the additional disposable PostgreSQL rehearsal.
2. Deploy this compatibility release before the Phase 1 release. Verify the live
   `/api/health` database dependency reports `compatible_revisions: ["0004", "0005"]`
   and `/api/ready` succeeds. This is the observable proof the bridge is running.
3. Keep this bridge commit as the code rollback target. After Phase 1 migrates to
   `0005`, do not roll back to the original strict `0004` release.
4. Promote the Phase 1 branch only after its independent acceptance evidence is
   complete. Keep optional model features disabled during initial deployment.

This bridge fixes migration compatibility, not model quality or provider quota.
No live deployment or database migration was performed while preparing it.
