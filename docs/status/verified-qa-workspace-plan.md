# Verified Q&A workspace implementation plan

Date: 2026-11-04 (Asia/Dhaka). Branch: `feat/verified-qa-workspace`, based on `dev`.
Status: code implemented and engineering checks verified. Real-corpus acceptance still
requires human-reviewed sources and labels. See the [verification report](verified-qa-workspace-review-2026-11-04.md).

## লক্ষ্য

একজন কর্মকর্তা indexed নথি নির্বাচন করে প্রশ্ন করবেন, উত্তর ও উদ্ধৃতি দেখবেন,
এবং একই source version-এর PDF পৃষ্ঠা খুলে যাচাই করবেন। টিম একটি version-pinned
golden set দিয়ে retrieval ও answer behaviour পরীক্ষা করে JSON report তৈরি করতে পারবে।

## Implementation slices

1. **নথি নির্বাচন ও MCP evidence tools**
   - Add optional `document_id` to the Q&A/search contracts and pass it through the graph.
   - Extend the existing MCP server with document metadata and page-passage tools.
   - Keep document content access behind MCP; serve only an indexed PDF whose path,
     size and SHA-256 match the stored version. Do not accept arbitrary fetch URLs.
2. **Reviewable answers**
   - Display validated citations separately from retrieved excerpts.
   - Add a source-page viewer with an official-source fallback.
   - Show distinct empty-corpus, missing-evidence, invalid-citation and unavailable-model states.
   - Add a compact retrieval/answer timing trace, without private model reasoning.
3. **Corpus readiness and evaluation**
   - Provide a read-only readiness CLI identifying approval/artifact/indexing prerequisites.
   - Add a validated golden-set format and an API/MCP-backed evaluator with pinned source hashes.
   - Report retrieval page recall, abstention, citation checks, failures and latency separately.
   - Do not manufacture official answers, approve real sources, or report synthetic tests as
     real-corpus accuracy. Human review remains a prerequisite for real-corpus acceptance.
4. **Verification and handoff**
   - Test document filtering across the real HTTP MCP boundary and the API.
   - Test PDF integrity/path failures, page evidence, traces and evaluation error accounting.
   - Run backend tests/lint, frontend lint/typecheck/build and available Docker checks.
   - Update runbooks/status with actual evidence and the next human-review dependency.

## Acceptance criteria

- Existing callers without a document filter continue working.
- A selected document cannot retrieve evidence from another document.
- Every displayed citation identifies the retrieved chunk and original page.
- Missing/tampered/outside-root files never become source downloads; errors preserve trace IDs.
- Evaluation distinguishes wrong answers, abstention and unavailable dependencies; empty or
  stale golden sets cannot produce a misleading successful report.
- Tests use isolated synthetic documents and databases; the approved register is unchanged.

## Follow-up after the baseline is measured

Background acquisition jobs, conditional HTTP updates, authenticated source review,
bounded agentic retrieval, summaries and ActionDesk approvals remain subsequent slices.
The current change makes the Q&A baseline measurable before those additions.
