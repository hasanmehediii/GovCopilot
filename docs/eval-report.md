# Evaluation report

Updated: 2026-11-06. Owner: Sojib (retrieval, AI, evaluation).

Status: **development baseline measured** on the first real corpus. Not verified: the
golden labels, the corpus approval and the answers still need the human reviews listed
under [Limits](#limits). Quote matching is not answer correctness.

## Setup

| Item | Value |
| --- | --- |
| Corpus | 6 indexed sources: MOPA-001, MOPA-002, MOPA-003, MOPA-004, MOPA-005, CAB-008 (84 pages, 129 chunks) |
| Corpus lock | `eval/results/baseline-2026-11-06-corpus-lock.json` (file SHA-256 prefix `b00a28de14c90940`). Both runs below used this lock unchanged. |
| Golden set | `eval/golden_qa.jsonl`, 20 answerable + 10 unanswerable, all Bangla, SHA-256 prefix `23aa29ea420f` |
| Answer model | `qwen2.5:3b`, temperature 0, JSON-schema output |
| Embeddings | `bge-m3`, 1024 dimensions; hybrid retrieval (lexical + dense), `top_k` 5 |
| Runtime | API and MCP native on the Mac with SQLite. Ollama 0.40.14 on the shared RTX 5090 server, reached through an SSH tunnel |
| Commands | `npm run eval:snapshot`, `npm run eval:retrieval`, `npm run eval:answers` ([runbook](guideline/verified-qa.md)) |

Raw result files are git-ignored (`eval/results/`). Kept locally as
`baseline-2026-11-06-*.json` and `after-2026-11-06-*.json`.

## Results

| Metric | Baseline (`dev` at `be2fb05`) | After fix branch `fix/answer-abstention-and-quote-matching` |
| --- | --- | --- |
| Expected-page recall@5 (answerable) | 0.95 (19 of 20) | 0.95 (unchanged; retrieval not modified) |
| Answerable → `grounded` | 4 of 20 | 8 of 20 |
| Answerable → `not_found` (model abstained) | 0 | 7 |
| Answerable → `invalid_citations` | 16 | 4 |
| Answerable → `model_unavailable` | 0 | 1 (one 120 s timeout; the retry answered in 11 s) |
| Unanswerable → `not_found` (correct abstention) | 0 of 10 | 10 of 10 |
| Unanswerable → `grounded` | 1 (invented allowance amount) | 0 |
| Citation integrity of `grounded` answers | 1.0 | 1.0 |
| Search latency p50 / p95 | 145 / 326 ms | 119 / 422 ms |
| Answer latency p50 / p95 | 4.8 / 10.8 s | 1.0 / 7.6 s |

Each run is one pass. Ollama is not fully deterministic at temperature 0 on GPU: a
replay of the same 30 cases changed one answerable case (QA-MOPA-003-05) between
`grounded` and `invalid_citations`. Treat differences of one or two cases as noise.

Latency was measured through an SSH tunnel to an RTX 5090. It says nothing about the
planned on-premises machine. Answer latency fell mostly because abstentions are short.

## Failure analysis

Retrieval is not the bottleneck. 19 of 20 answerable questions had the labelled page in
the top 5. The one miss, QA-CAB-008-03 (expected page 6), returned pages 2–5 of the
same document.

Generation caused nearly all baseline failures. Each case was replayed through the same
prompt and the model's raw JSON classified:

| Cause (baseline, 30 cases) | Cases | Category |
| --- | --- | --- |
| Quote not verbatim: added `“ ”`, `;` changed to `।` at the end, or one wrong quote among correct ones | 22 | generation / citation |
| Model abstained in text but returned no citations, so the answer was marked `invalid_citations` instead of `not_found` | 2 | generation (no abstention path) |
| Chunk ID copied wrongly (64-character hash) | 1 | generation |
| Passed validation | 5 | one of them unanswerable: the answer invented "টাকা ১২:০০" while quoting whole chunks |

Root causes in the code:

1. The answer schema had no way to say "not in the excerpts". For unanswerable
   questions the model could only invent an answer or fail validation, so correct
   abstention was 0 by design.
2. Validation rejected the whole answer when a quote differed only in punctuation or
   quotation marks at its edges.
3. A citation check proves a quote exists, not that the answer's claims come from it.
   Numbers were the clearest gap.

OCR quality is visible but was not the main cause in this run. Retrieved text still
contains errors such as `ঘ্লাতক` for স্নাতক and `৩ তিন)` for ৩ (তিন). Extractive answers
copy these errors to the user. This needs the OCR text review (Nafisha's task) before
answers are shown to officers.

## Changes to citation checks

All in `services/rag/`, covered by `apps/api/tests/test_answer_guardrails.py`. The API
contract (fields and the four statuses) is unchanged.

- **Abstention.** The prompt allows `{"answer": "NOT_FOUND", "citations": []}`. An
  answer with no citations becomes `not_found`. The model's free text is not shown,
  because it is unsupported by definition. `not_found` can now carry retrieved
  `evidence` ([API examples](guideline/api-examples.md) updated). The web UI's
  `not_found` text still says no passage was found; Farhan to adjust.
- **Quote edges.** If a quote is not found verbatim, quotation marks and punctuation
  at its two ends are trimmed and it is checked again. The inside must still match
  exactly. The stored citation is the verbatim span, so the UI and evaluator find it.
- **Short evidence IDs.** The model sees excerpts as `E1`…`E5` with title, page and
  text only. IDs are mapped back to chunk IDs before validation. Real chunk IDs are
  still accepted.
- **Number check.** Every number in the answer (Bangla or ASCII digits) must appear in
  a cited quote, the question or a cited title. Otherwise the answer is rejected as
  `invalid_citations`. In a replay of all 30 cases it rejected none. It will reject
  correct answers that write numbers as words or convert dates.

Trade-off: the model now over-abstains. 7 answerable questions became `not_found`,
including QA-CAB-008-02, which was `grounded` at baseline. Wrong `grounded` answers are
worse than abstentions for this use case. Lowering over-abstention needs a stronger
model, measured on held-out questions, not prompt tuning against these 30.

## Limits

- **Golden labels.** All 30 questions and labels were committed by Sojib (`3dfd47a`).
  There is no recorded cross-check by Nafisha. MOPA-002 (40 pages) has no questions. There is no held-out set.
  The fixes above were checked on the same 30 questions they were diagnosed on.
- **Corpus approval.** The local register marks the 6 sources `approved`. The OCR
  artifacts still say `needs_review`, and `license_status` is `to-review`. Human review
  of the text is not confirmed.
- **Answer correctness.** No human has reviewed the `grounded` answers against
  `expected_points`. Claim-level review with Nafisha and a domain reviewer is still
  open (task 5).
- **Model.** `qwen2.5:3b` is a weak Bangla model and is used here as a baseline only.

## Next steps

1. Nafisha cross-checks the golden labels and confirms the OCR review. Add questions for
   MOPA-002 and a separate held-out set.
2. Human review of the 8 `grounded` answers against `expected_points`.
3. Compare a stronger answer model from the [model candidates](../eval/datasets/phase1-v3/model-candidates.json) on the
   same corpus lock, then confirm on the held-out set.
4. Investigate the one retrieval miss (QA-CAB-008-03, page 6).
