# GovCopilot implementation guide

Updated: 2026-11-02 (Asia/Dhaka).

Branch flow: feature/fix branches start from `dev` and merge back into `dev`;
tested release milestones merge `dev` into `main`. `main` is the GitHub default branch.

This guide records current implementation decisions. The three original design/build
plans are useful background, but contain conflicting stacks and feature lists.
Follow this guide, the actual code and lockfiles for new work.

## Challenge fit and product boundary

GovCopilot supports the challenge's **faster, auditable service delivery** through
document RAG and reviewable workflows for Bangladesh public servants. The challenge
lists example prompts and international sources; this implementation adapts that
idea to official Bangladesh publications. Confirm any separate judging rules before
claiming that a particular feature, dataset or fine-tuning requirement is mandatory.

| Challenge example | Project treatment |
| --- | --- |
| Document-grounded compliance research | PolicyLens: cited evidence and answers first; legal verdicts require separate validation |
| Simplified multilingual summaries | Planned evidence-linked Bangla/English drafts; no custom model training claimed |
| PII vault for record requests | Existing synthetic-text regex preview; secure vault, PDF redaction and reviewer flow remain planned |
| Predictive staffing/workload balancing | Later work; requires an appropriate historical permit dataset that is not present |
| Legislative amendment drafting | Later, review-only research feature; no autonomous legal publication |

PolicyDiff (document comparison) and ActionDesk (cited checklist/memo with human
approval) support the same goal. They do not constitute a completed legislative
drafter or a complete RTI system.

## Current stack

- Keep `apps/web`, `apps/api` and `services`; do not add parallel `frontend/backend` trees.
- Next.js/TypeScript frontend; FastAPI/Pydantic/SQLAlchemy/Alembic backend.
- PostgreSQL + pgvector + full-text search in Docker. SQLite is a small-corpus/test fallback.
- Python MCP server **and client** in the answer path; LangGraph for orchestration.
- Local Ollama `qwen2.5:3b`, BGE-M3 embeddings, 1024-dimensional schema.
- Keep generation, embeddings and PDF extraction as distinct responsibilities.
- Docker Compose is the local runtime. Use locked dependencies; no paid AI API dependency.
- Authentication, approval state, document access and audit rules belong in backend code.

## Delivery order

1. Bounded official-source collection, provenance, page text and extraction diagnostics.
2. Human-verified corpus, indexing, retrieval evaluation and reliable cited Q&A.
3. Source viewer and evidence-linked bilingual summaries.
4. Authentication/authorization, then PolicyDiff and durable ActionDesk approvals.
5. PII vault/RTI expansion, production operations and deployment validation.

Ship a working slice before adding more agents or infrastructure. A successful test
using synthetic fixtures is engineering evidence, not evidence of legal accuracy.

## Working documents

- [Branching, commits and review](development-workflow.md)
- [Backend setup, migration and worker checklist](backend-setup-checklist.md)
- [Runtime, recovery and backup/restore runbook](runtime-runbook-bn.md)
- [ফ্রি ডেমো হোস্টিং ও AI মডেলের পরিকল্পনা](free-deployment-bn.md)
- [API request, response and error examples](api-examples.md)
- [Backend contract for retrieval, evaluation and Q&A tools](backend-contract.md) (draft, for Sojib to confirm)
- [Identity and access contract: roles, sessions, document scope, denied examples](access-contract.md) (v1, for Mehedi and Farhan)
- [Registered sources: publishers, entry pages, attachment rules, pause](source-registry.md)
- [Audit events, same-transaction rule and checkpoint](audit-events.md)
- [Document versions, review, old citations and restore procedure](document-versions.md)
- [Collection/extraction Docker runbook](source-pipeline.md)
- [Proposal: bounded agentic RAG](agent-design.md) (for review; not implemented)
- [Current status and verification](../status/README.md)
- [Ordered backlog](../status/roadmap.md)
- [Current service architecture](../architecture.md)

Free hosting is suitable for a constrained demo where provider limits permit it.
Production hosting must be chosen against actual capacity, uptime, access and recovery
requirements. A framework choice or a Docker image does not establish production readiness.
