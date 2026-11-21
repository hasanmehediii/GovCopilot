# Phase 1: retrieval, diagnostics এবং reproducible evaluation

এটি implementation ও যাচাইয়ের runbook। [Production roadmap-এর Phase 1](../product/government-production-roadmap-bn.md) অনুযায়ী কাজ; সরকারি production approval নয়।

## 1. কী পরিবর্তন হয়েছে

- Runtime-এর চারটি পুরোনো answer status অপরিবর্তিত। Additive `diagnostic_codes`, `generation_attempts` ও `versions` পাওয়া যায়।
- Empty evidence-এ generation চলে না; MCP/retrieval ব্যর্থ হলে HTTP 503 ও `retrieval_unavailable` পাওয়া যায়।
- Repair opt-in; সর্বোচ্চ একটি অতিরিক্ত call, একই প্রশ্ন/evidence এবং মূল generation deadline-এর মধ্যে। প্রতিবার সম্পূর্ণ grounding checks চলে। Rejected model text বা exception message diagnostic feedback/log-এ যায় না।
- Versioned index build, validate ও explicit activation আলাদা। Model/backend/revision/dimension/preprocessing বদলালে আলাদা space হয়। Legacy vectors সংরক্ষিত থাকে, কিন্তু runtime নতুন ও পুরোনো space মেশায় না।
- Main ingestion default-এ source text প্রস্তুত করে; embedding তৈরি করে `index:build`। `LEGACY_EMBEDDING_INGEST=true` শুধু পুরোনো 1024-dimensional পথের explicit compatibility option।
- Optional reranker candidate order বদলাতে পারে; source text বা candidate membership বদলাতে পারে না। Failure/timeout-এ আগের ranking ও diagnostic থাকে।
- `phase1-v3` dataset-এ ৬৮টি candidate প্রশ্ন: বাংলা ৩৪, ইংরেজি ৩৪; approved ছয়টি নথির প্রতিটিতে answerable ও unanswerable প্রশ্ন আছে। `v1` সংরক্ষিত প্রাথমিক candidate সংস্করণ।
- Amendment/source family ও translation একই split-এ থাকে। Existing material আগে দেখা হয়েছে বলে split-কে provisional বলা হয়েছে; এটি blind holdout নয়।
- Label review, AI review, human/domain review ও actual answer review আলাদা রেকর্ড। Review ছাড়া release gate pass করবে না।

## 2. প্রথমে isolated benchmark database

Live Neon URL-এ অনিচ্ছাকৃত migration বা indexing চালাবেন না। নিচের shell variables শুধু এই terminal-এর জন্য; root `.env` পরিবর্তন করবেন না।

```powershell
$env:DATABASE_URL='sqlite:///data/local/phase1-benchmark-v3.db'
$env:ENABLE_EMBEDDINGS='false'
npm.cmd run db:migrate
npm.cmd run corpus:restore -- --download
npm.cmd run ingest
npm.cmd run eval:phase1:validate
```

Migration `0005` তিনটি table যোগ করে: `retrieval_indexes`, `chunk_vectors`, `retrieval_selection`। পুরোনো `chunks.embedding` মুছে ফেলা হয় না। Production-এ নেওয়ার আগে staging-এ migration/rollback এবং backup যাচাই করুন।

## 3. Lexical baseline চালানো

```powershell
npm.cmd run eval:phase1:compare -- --database-url sqlite:///data/local/phase1-benchmark-v3.db --variants lexical --split all --output eval/reports/phase1-lexical.json
```

Default split `dev`। `validation`/`test` ফল দিয়ে prompt বা retrieval tune করলে সেটি record করে নতুন independent release holdout প্রস্তুত করতে হবে। `--split all` final comparison/diagnosis-এর জন্য deliberate action।

Report-এ corpus content hash, dataset/lock hash, Git commit, actual source-file hashes, model/index/preprocessing এবং ভাষাভিত্তিক recall ও MRR থাকে। Retrieval metrics দিয়ে answer correctness বা সঠিক abstention প্রমাণ হয় না।

## 4. Real local model candidates প্রস্তুত করা

আগে locked optional ML dependencies ইনস্টল করুন:

```powershell
uv sync --frozen --extra ml
```

এটি বড় package/model download ও উপযুক্ত RAM/CPU/GPU চাইতে পারে। Render Free-তে model load করার নির্দেশ নয়। Torch বা model download ব্যর্থ হলে candidate-কে unavailable report করতে হবে। Model ছাড়া mock score-কে real benchmark হিসেবে ব্যবহার করা যাবে না।

`eval/datasets/phase1-v3/model-candidates.json`-এ public candidate-এর pinned Hugging Face revisions আছে। এটি model quality approval নয়।

```powershell
$env:EMBEDDING_BACKEND='sentence_transformers'
$env:EMBEDDING_MODEL='BAAI/bge-m3'
$env:EMBEDDING_MODEL_REVISION='5617a9f61b028005a4858fdac845db406aefb181'
$env:EMBEDDING_DIMENSIONS='1024'
$env:EMBEDDING_MAX_TOKENS='1024'
$env:EMBEDDING_TIMEOUT_SECONDS='60'
$env:RERANKER_MODEL='BAAI/bge-reranker-v2-m3'
$env:RERANKER_REVISION='953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e'
$env:RERANKER_MAX_TOKENS='512'
$env:RERANKER_TIMEOUT_SECONDS='60'
npm.cmd run models:prepare-local -- --download
```

Request handling-এ download disabled। Explicit provisioning-এর পরে private cache থেকে load হবে। Local model backend-এ source text স্থানীয় process-এ থাকে; answer provider Groq হলে প্রশ্ন ও উদ্ধৃত অংশ তখনও Groq-এ যায়।

Ollama backend ব্যবহার করলে `EMBEDDING_BACKEND=ollama`, model নাম ও `/api/tags`-এর exact `sha256:...` digest pin করুন। Embedding call-এর আগে/পরে digest যাচাই হয়।

## 5. আলাদা embedding space build এবং activate

```powershell
npm.cmd run index:build
npm.cmd run index:status
npm.cmd run index:activate -- --index-id BUILD_COMMAND_RETURNED_ID
```

- `build` active index বদলায় না। Partial/invalid/failed build activate হয় না।
- Activate করার আগে corpus hash ও প্রত্যেক chunk-এর coverage যাচাই হয়।
- অন্য model/revision/dimension/preprocessing হলে নতুন index ID হবে।
- নতুন corpus content/metadata ingestion বা source withdrawal পুরোনো ready index stale করে।
- Runtime-এর configured profile active profile-এর সঙ্গে না মিললে lexical fallback ও explicit diagnostic হয়।
- আগের compatible ready index-এ ফিরে যেতে তার ID দিয়ে explicit activation করা যায়, যদি corpus অপরিবর্তিত থাকে।

## 6. একই corpus-এ candidate comparison

Models provision ও index activation-এর পরে:

```powershell
$env:RETRIEVAL_CANDIDATE_K='30'
npm.cmd run eval:phase1:compare -- --database-url sqlite:///data/local/phase1-benchmark-v3.db --split all --output eval/reports/phase1-comparison.json
```

Variants: `lexical`, `hybrid`, `hybrid_rerank`। Main server configuration বদলানো হয় না। Index unavailable, dimension mismatch বা reranker failure হলে সেই variant comparison-eligible হয় না; তার score প্রকাশ করা হয় না। আংশিক report লেখা হলেও command exit 1 হতে পারে। এটি সফল hybrid evaluation নয়।

Model/index/prompt বদলেছে এমন runs তুলনা করার আগে provenance মিলিয়ে দেখুন। Defaults স্বয়ংক্রিয়ভাবে promote করা হয় না। Review ও language-specific improvement দেখে operator সিদ্ধান্ত নেবেন।

## 7. Answer evaluation এবং review handoff

Use the isolated process runner. It refuses the application's database and Groq
key, binds API/MCP to loopback, and preserves existing reports. API answer
evaluation requires `evaluation_isolated=true`; ordinary/deployed servers are
rejected before the first model request. Snapshot/retrieval evaluation stays read-only.

```powershell
$env:OLLAMA_MODEL_REVISION='sha256:EXACT_DIGEST_FROM_LOCAL_OLLAMA_TAGS'
npm.cmd run eval:phase1:smoke -- --database-url sqlite:///data/local/phase1-benchmark-v3.db --answer-provider ollama --answers-output eval/results/phase1-answers.json --output eval/results/phase1-answer-smoke.json --max-answer-requests 68
npm.cmd run eval:phase1:review -- --answers-report eval/results/phase1-answers.json --output eval/results/phase1-review.json
```

For hosted evaluation, provision `EVAL_GROQ_API_KEY` separately from the application
account and pass `--answer-provider groq`. Never paste keys into review records.
The runner stops after the first model/API rate-limit or authentication failure
and marks remaining cases `not_run`, retaining their failure/coverage denominators.
The default budget is 10 answer requests; raise it deliberately only on the isolated
provider. `--min-interval-seconds` defaults to 3. There are no automatic model retries.
Local answers pin and verify the Ollama digest before and after each generation.
The answer report also pins actual corpus text, code, model, prompt and retrieval
configuration; mixing reports from different runs cannot pass the release gate.

Long local answer runs write `<answers-output>.partial.json` after each completed
case. An interrupted run can use `--resume path/to/answers.partial.json` with the
same configuration and a new, unused final output path (or the original final
path if it was never written). Resume verifies the dataset, corpus text, runtime,
model/prompt/retrieval configuration and runner source. Completed failures remain;
only the unrun suffix is continued. The request budget includes completed cases.
Partial files retain every unrun case in the denominator and are not release
evidence. The runner stops its own Windows child process trees on normal cleanup.

Review files:

- `eval/datasets/phase1-v3/REVIEW.md`: case, split, expected page এবং source references।
- `reviews.pending.json`: untouched pending label-review template।
- `reviews.ai.json`: source-checked AI labels for v3; **not human/domain approval**.
- `phase1-review.json`: label ও নির্দিষ্ট answer report-এর hash-bound review template।

Reviewer প্রতিটি source/page, answerability, answer correctness ও unsupported claim পরীক্ষা করবেন। `reviewer_id`, `reviewer_kind` (`ai`/`human`), timezone-aware `reviewed_at`, decision ও notes বাস্তব তথ্য দিয়ে পূরণ করতে হবে। AI approval human/domain sign-off হয় না। JSON record একটি attestation; এটি authenticated reviewer identity-এর সম্পূর্ণ production ব্যবস্থা নয়।

Case/answer বদলালে পুরোনো review hash আর মেলে না। Existing review file overwrite করার পরিবর্তে নতুন output ব্যবহার করুন।

## 8. Release readiness পরীক্ষা

```powershell
npm.cmd run eval:phase1:release -- --reviews eval/results/phase1-review.json --report eval/reports/phase1-comparison.json --answers-report eval/results/phase1-answers.json --output eval/results/phase1-release-gate.json
```

Gate provisional holdout, missing model comparison, incomplete human label/answer review এবং quality target ব্যর্থতা আলাদাভাবে জানাবে। `recommended_variant` review field দিয়ে নির্বাচিত candidate লিখতে পারেন। Gate pass হলেও production promotion/সরকারি approval স্বয়ংক্রিয় নয়।

The v3 AI review corrects missing pages/conditions while preserving v1/v2 history.
Human/domain label and actual-answer review remain required. The previously seen
questions cannot become an independent unseen holdout through a status edit.

## 9. Safe diagnostic taxonomy

| Code | অর্থ |
| --- | --- |
| `no_evidence` | retrieval সফল; ফল নেই; model call হয়নি |
| `model_abstained` | evidence আছে; মডেল উত্তর থেকে বিরত |
| `retrieval_unavailable` | evidence acquisition ব্যর্থ; HTTP 503 |
| `workflow_unavailable` | অন্য workflow failure; HTTP 503 |
| `model_timeout` | মূল generation budget শেষ |
| `model_authentication_failed` / `model_rate_limited` | provider access/limit problem |
| `model_revision_mismatch` | pinned local answer model changed; rejected without repair |
| `model_transport_error` / `model_http_error` | provider request failure |
| `model_invalid_output` | JSON/schema/output invalid |
| `citation_unknown_id` / `citation_quote_invalid` | citation retrieved evidence-এর সঙ্গে মেলে না |
| `unsupported_number` / `unsupported_claim` | grounding checks ব্যর্থ |
| `answer_repaired` | একমাত্র repair attempt পুনঃযাচাইয়ে পাস |
| `embedding_index_unavailable` / `embedding_index_mismatch` | selected vector space অনুপস্থিত/অসামঞ্জস্য |
| `embedding_timeout` / `embedding_unavailable` | embedding provider ব্যর্থ |
| `reranker_timeout` / `reranker_unavailable` | ranking fallback হয়েছে |

## 10. Verification ও বর্তমান সীমা

```powershell
npm.cmd test
npm.cmd run lint
npm.cmd run typecheck
npm.cmd run build
npm.cmd run test --workspace @govcopilot/web
npm.cmd run eval:phase1:smoke -- --database-url sqlite:///data/local/phase1-benchmark-v3.db --output eval/reports/phase1-smoke.json
```

`test_phase1_runtime.py`, `test_versioned_indexes.py`, `test_phase1_evaluation.py` নতুন failure/repair/index/dataset behavior যাচাই করে। `test_postgres.py` isolated schema-তে PostgreSQL semantics যাচাইয়ের জন্য ব্যবহার করুন; SQLite ফলকে PostgreSQL performance proof বলা যাবে না।

বর্তমান claim-grounding checks heuristic। বাংলা উৎসের ইংরেজি paraphrase-এ অতিরিক্ত rejection হতে পারে। এটি আলাদাভাবে evaluate ও review করতে হবে; score বাড়াতে checks বন্ধ করা যাবে না। Case-count কম হলে confidence intervals ও release quality দাবির সীমা স্পষ্ট রাখতে হবে।

## 11. Staging থেকে rollout

**Deployment hold:** [Independent review](../status/phase1-independent-review-2026-11-20.md)
records failed acceptance gates and an exact-schema readiness hazard. Do not merge
to deployment-connected `dev` until the comparison/reviews and staged compatibility
rollout pass. Before `0005` reaches a shared database, deploy and verify an old-code
compatibility release that explicitly accepts the verified `0004`/`0005` schemas;
the original `0004` code is not a safe rollback target after migration.

1. Backup নিয়ে staging database-এ `npm.cmd run db:migrate` চালান; নতুন head `0005`। Migration নতুন versioned-index tables যোগ করে; পুরোনো document chunks/vectors সংরক্ষণ করে।
2. একই release-এর API ও MCP deploy করুন। প্রথম rollout-এ `ENABLE_EMBEDDINGS=false`, `ENABLE_RERANKER=false`, `ANSWER_REPAIR_ENABLED=false` রাখুন। Live Neon-এ migration এই implementation session-এ চালানো হয়নি।
3. `/api/health`, documents/PDF, একটি grounded answer ও no-evidence abstention পরীক্ষা করুন। পুরোনো schema-তে নতুন release ready দেখাবে না।
4. আলাদা resource-এ pinned model provision, index build এবং approved comparison শেষ করে operator explicit activation করবেন। API/MCP-এর embedding profile একই হতে হবে। Candidate enable করলেই model download বা default promotion হয় না।
5. Revision/profile পাল্টালে নতুন index build করুন; rollback-এ matching profile ও আগে সংরক্ষিত index বেছে নিন। Corpus বদলালে পুরোনো index stale হয় এবং rebuild প্রয়োজন।

Local CPU inference প্রতি process-এ একটি embedding ও একটি reranker কাজ একসঙ্গে চালায়। Timeout-এর পরে চলমান native inference thread শেষ না হওয়া পর্যন্ত একই worker নতুন কাজ নেয় না; request safe fallback পায়। এটি GPU capacity/load-test-এর বিকল্প নয়। বর্তমান Render Free demo-তে এই বড় model-গুলো enable করা হয়নি।
