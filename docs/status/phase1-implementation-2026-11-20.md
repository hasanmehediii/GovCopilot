# Phase 1 implementation ও যাচাই — ২০ নভেম্বর ২০২৬

**পরবর্তী যাচাই:** [Independent engineering review](phase1-independent-review-2026-11-20.md)
records additional fixes, passing hosted CI and an actual candidate answer run
with provider-limit failures. This file retains the earlier implementation evidence.

**অবস্থা:** Phase 1-এর runtime, index lifecycle, evaluation ও review-gate code বাস্তবায়িত। সম্পূর্ণ Phase 1 release acceptance এখনো হয়নি: বাস্তব BGE comparison, স্বাধীন label/answer review এবং unseen holdout বাকি। সরকারি production readiness দাবি করা হচ্ছে না।

Root [AGENT.md](../../AGENT.md)-এ project context ও architecture আছে। পরিচালনার command [runbook](../guideline/phase1-runbook.md)-এ; পরের সেশনের AI review-এর কাজ [handoff](../guideline/phase1-review-handoff.md)-এ।

## Roadmap অনুযায়ী কাজ ও প্রমাণ

| ক্রম | বাস্তবায়ন | যাচাই/সীমা |
| --- | --- | --- |
| 1. Source/page ও answerability review | ছয়টি approved source-এর PDF/text hash-bound corpus lock; ৬৮টি candidate প্রশ্ন, বাংলা ৩৪ ও ইংরেজি ৩৪; প্রতিটি নথিতে answerable/unanswerable coverage; per-case review hash ও পরিচয়/সময় | Candidate labels প্রস্তুত; review approval ০/৬৮। ব্যবহারকারীর নির্দেশে অন্য সেশনে AI review হবে। |
| 2. Evaluation separation | Source/amendment family ও translation একই split; duplicate/scope/page validation; dev/validation/test metrics আলাদা | MOPA-001 ও MOPA-002 একই family/test split। Material আগে দেখা হয়েছে, তাই `independent_unseen` দাবি করা হয়নি। |
| 3. Retrieval comparison | Lexical/hybrid/hybrid-reranker runner; BGE-M3 ও cross-encoder adapter; pinned candidate revisions; language/split recall, MRR, latency, fallback diagnostics | Lexical baseline বাস্তবে চালানো হয়েছে। Model assets/index না থাকায় hybrid metrics `null`, comparison eligibility false; default lexical অপরিবর্তিত। |
| 4. Index migration | Additive Alembic `0005`; model/backend/revision/dimension/preprocessing/corpus অনুযায়ী পৃথক vectors; staged build → validation → explicit atomic selection; ingestion-এ stale invalidation | SQLite lifecycle tests ও বাস্তব PostgreSQL-এ দুই dimension-এর space isolation test পাস। Live Neon schema migrate করা হয়নি। |
| 5. Failure taxonomy ও provenance | Empty evidence/model abstention, retrieval outage, provider timeout/auth/rate/transport, invalid output/citation/number/claim, embedding/reranker fallback-এর পৃথক code; prompt/model/config/index provenance | Invalid model output প্রকাশ হয় না; HTTP 503-এ safe static code; public diagnostic-এ raw exception/query/provider body নেই। |
| 6. Bounded repair | Opt-in সর্বোচ্চ একটি repair, একই প্রশ্ন/evidence ও মোট generation budget; দ্বিতীয় উত্তরেও সব validation | Mocked-provider runtime tests-এ দুই call-এর সীমা, অপরিবর্তিত evidence, deadline ও repeated rejection পাস। Real repair quality comparison হয়নি; default বন্ধ। |
| 7. Adversarial coverage | Prompt injection isolation, fake quotes, ভুল ID, বাংলা সংখ্যা, একক/সংখ্যা বদল, irrelevant quote, malformed provider envelope | Runtime/guardrail tests পাস। “৩০ দিন” থেকে “৩০ বছর” বদলের ত্রুটি সংশোধিত; এটি পূর্ণ semantic verification নয়। |

## চালানো পরীক্ষা

```text
npm run build
  Compiled successfully
  Generating static pages ... (13/13)

npm run lint
  All checks passed!       [Ruff]
  eslint .                [exit 0]

npm run typecheck
  tsc --noEmit            [exit 0]

npm run test --workspace @govcopilot/web
  tests 21, pass 21, fail 0

npm test -- -p no:cacheprovider --tb=short
  373 passed, 11 skipped in 88.17s

pytest apps/api/tests/test_postgres.py -q -p no:cacheprovider --tb=short
  3 passed in 151.16s
```

PostgreSQL command-এর `TEST_POSTGRES_URL` স্থানীয় `.env` থেকে memory-তে নেওয়া হয়েছে; connection string log/এই নথিতে লেখা হয়নি। প্রতিটি test নিজের temporary schema তৈরি ও finally-তে drop করে। Public schema-তে `0005` চালানো হয়নি। সাধারণ suite-এর skipped tests-কে pass হিসেবে গণনা করা হয়নি; real PostgreSQL-এর তিনটি test আলাদা run-এ পাস করেছে।

## বাস্তব API/MCP/model smoke

```powershell
npm.cmd run eval:phase1:smoke -- --database-url sqlite:///data/local/phase1-benchmark-v2.db --output eval/reports/phase1-smoke.json
```

[সংরক্ষিত output](../../eval/reports/phase1-smoke.json):

```json
{
  "health": "ready",
  "database_revision": "0005",
  "mcp_search_tool": "passed",
  "documents": 6,
  "pdf_hash_match": true,
  "model_sample": {
    "status": "grounded",
    "citations": 1,
    "citation_integrity": true,
    "generation_attempts": 1,
    "duration_ms": 1318
  },
  "empty_evidence": {
    "status": "not_found",
    "generation_attempts": 0,
    "diagnostic_codes": ["no_evidence"]
  }
}
```

এটি বাস্তব Groq `qwen/qwen3.8-27b` call, আলাদা local API/MCP process ও SQLite-এর public corpus দিয়ে চালানো হয়েছে। PostgreSQL migration/search-এর পরীক্ষা আলাদা। এই sample-কে ৬৮টি উত্তরের correctness review বা deployed Render/Vercel release test বলা যাবে না। Script নিজে চালানো process-গুলো বন্ধ করে; `.env` বদলায় না।

## Measured baseline

[পূর্ণ রিপোর্ট](../../eval/reports/phase1-baseline.json) — ৬৮টি প্রশ্ন, ৪৪টি answerable, ছয়টি document, ১৩৬টি chunk; SQLite, `top_k=5`।

| মাপ | Lexical |
| --- | ---: |
| Mean expected-page recall@5 | 47.73% |
| বাংলা recall@5 | 90.91% |
| ইংরেজি recall@5 | 4.55% |
| MRR | 0.3890 |
| Local retrieval p95 | 17 ms |

এগুলো candidate page labels-এর ওপর retrieval ফল। SQLite latency থেকে Neon/production latency অনুমান করা যাবে না। English cross-language retrieval বর্তমান lexical পদ্ধতিতে দুর্বল; উন্নতি প্রমাণ হয়নি। Report-এ test split-এর metric-ও আলাদা আছে; আগে দেখা প্রশ্নকে blind holdout বলা হয়নি।

## যা ব্যর্থ/অসম্পূর্ণ

- `uv sync --frozen --extra ml`-এ network/extraction retry হয়েছিল; দীর্ঘ সময়েও শেষ না হওয়ায় এই task-এর installer বন্ধ করা হয়েছে। পরের offline `sentence-transformers==5.7.0` install-ও প্রয়োজনীয় cached dependency না থাকায় ব্যর্থ। বাস্তব BGE weights download, index build ও three-way comparison হয়নি। Pinned revisions ও provisioning command প্রস্তুত।
- Hybrid ও hybrid-reranker প্রতিটিতে ৬৮টি case comparison-ineligible; `embedding_index_unavailable`, এবং evidence থাকা ৫১টি rerank attempt-এ `reranker_unavailable`। এগুলো successful hybrid score হিসেবে দেখানো হয়নি। Comparison command এই কারণে exit 1 করে।
- Full answer-quality benchmark ও label review pending। Review identity এখন JSON attestation; authentication/RBAC পরের phase-এর scope।
- [Release gate output](../../eval/reports/phase1-release-gate.json)-এ `release_approved=false`। Review, independent holdout, hybrid comparison এবং retrieval quality targets pending বলে release-check exit 1 করেছে।
- Development-এ health check-এর পুরোনো-schema failure, একক বদলের grounding bypass, smoke script-এর ভুল search parameter এবং PostgreSQL test-এর public-schema fallback assertion ধরা পড়ে সংশোধিত হয়েছে। Hash-bound dataset-এ Git-এর LF convention স্পষ্ট করা হয়েছে।

কোনো hosted deployment, production embedding activation বা live-corpus rewrite এই session-এ করা হয়নি। পরবর্তী কাজ: আলাদা model-capable environment-এ actual comparison → অন্য সেশনে AI review → প্রয়োজনীয় human/domain review ও unseen holdout → release gate পুনরায় চালানো।
