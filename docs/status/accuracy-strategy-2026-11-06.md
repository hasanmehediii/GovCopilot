# Accuracy strategy and OCR findings (2026-11-06)

Owner: Sojib (retrieval, AI, evaluation). Status: experiments done; re-extraction of the 6
indexed sources is 48 of 83 review pages complete. The main database is unchanged.

Principle: the answer model can only be as good as the text it receives. Fix the input first,
then retrieval, then generation; change models last.

## 1. Answer pipeline (measured, merged into `dev`)

Baseline on 6 sources, 30 golden questions: recall@5 0.95; abstention 0/10; 4 of 20 answerable
`grounded`. After `fix/answer-abstention-and-quote-matching`: abstention 10/10, 8 of 20 grounded,
no unanswerable question `grounded`. Details: [eval report](../eval-report.md).
Remaining weakness: `grounded` answers can quote the wrong clause; the model over-abstains (7 of 20).

## 2. Text extraction: what we measured

Seven reference bands (~5,000 characters, AI-transcribed from 300 DPI images; needs a human check).
CER = character error rate. Code and full tables: `eval/results/experiments/ocr/RESULTS.md`.

| Method | CER | Notes |
| --- | --- | --- |
| Tesseract fast (current pipeline) | 0.25 | |
| Tesseract best | 0.15 | CPU only, Apache 2.0 |
| EasyOCR | 0.45 | rejected: misreads Bangla digits |
| Surya 0.17.1 | 0.029 (full page) | GPU; GPL code, restricted weights licence |
| qwen2.5-VL 7B | 0.049 | best on numbers (0.99) |
| qwen3-VL 8B instruct | **0.011** (full page) | Apache 2.0; 10–15 s/page on RTX 5090 |
| Bijoy text layer → Unicode | **0.000** | for SutonnyMJ-style PDFs; library fixes for ক্ষ and reph+ৃ |

Key findings:
- Never OCR a clean Bijoy text layer; convert it.
- Vision models make the fewest errors, but their errors are fluent wrong words
  (প্রজ্ঞাপন→প্রজাপতি, লক্ষণীয়→লক্ষ্মীয়, a memo number copied from another line). Never use one alone.
- Engines with different error types disagree exactly where one is wrong. Voting plus human review
  of disagreements found every error on the reference bands (0 hidden errors in 623 words; the true
  rate can still be up to ~0.5%).
- `detect.py` routes each page automatically (text layer vs OCR) with an orthography check; it
  routed all 84 corpus pages correctly.

## 3. Chosen extraction pipeline

1. Page router: clean Bijoy/Unicode text layer → convert; scans, invisible old OCR layers and
   broken font mappings → OCR.
2. OCR by qwen3-VL + qwen2.5-VL + Surya, word-level vote. Auto-accept only when all agree, or when
   Surya backs the winner and the word has no digit.
3. Human review of the rest (7.1% of words on the 6 sources), with line images.

For deployment without Surya's licence: qwen3-VL + qwen2.5-VL (16% flagged on the bands).
OCR runs once per document, not per question; the serving machine does not need OCR models.

## 4. Re-extraction of the 6 sources (in progress)

84 pages, 18,694 words; CER 0.0054 before review. 48 pages reviewed (153 corrections).
Remaining: 36 pages, 567 words, packaged for a person in
`eval/results/experiments/reextract/review-remaining/` (spreadsheet, one line image per word,
guide in English and Bangla). After that: `import_review.py`, `qa.py`, `finalize.py`, ingest,
evaluation (see `eval/results/experiments/reextract/STATUS.md`). Provenance note in the register
will say the text was reviewed by Claude/the team reviewer, not by Nafisha unless she does it.

Server: all OCR models and environments were removed from cail-5090 after the run to free disk;
reinstalling takes ~20 minutes (scripts in the experiment folder show the steps).

## 5. Options not yet done

| Option | Expected value | Notes |
| --- | --- | --- |
| Own small CPU OCR model (trained, ~3–5 M params, ONNX) | CER < 1% on printed gazettes, 1–3 s/page on CPU | 3–5 days; train on synthetic lines + today's reviewed text, Apache teachers only |
| Tesseract-best + small model vote on CPU | CPU-only flagging | needed only if OCR must run on the deployed server |
| Block Devanagari output in Surya (output-weight edit) | ~half of Surya's errors | cannot make one engine perfect |
| Clause-aware chunking + reranker (`services/rag/reranker.py` exists, unused) | better top-1 clause | measure recall@1/MRR |
| Clause-first answers + relevance check | fewer "quoted but wrong" answers | |
| Stronger answer model on a held-out question set | fewer abstentions | after the above |
| New sources: bdlaws (Unicode HTML), BG Press, other ministries | wider coverage, no OCR for bdlaws | new source adapters |
| Upload: ask about my file / find referenced law / propose as source | officer workflow | needs auth and permissions first |
| Verified answer bank, fact tables, amendment links | near-certain answers for common questions | needs people |
