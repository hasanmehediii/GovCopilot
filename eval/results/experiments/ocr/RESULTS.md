# OCR / text-extraction experiment log (2026-11-06)

Reference: 7 bands (one per sample page), ~5,000 characters, hand-transcribed from 300 DPI
page images by Claude (AI-drafted; needs Nafisha's check). Covers all five PDF types in the
corpus. Scorer: `score.py` (NFC, quotes unified, whitespace collapsed). Hidden errors =
wrong output words that the voting step did not flag (`vote.py`).

| Method | Where | CER | WER | Numbers exact | Extra numbers | s/band |
| --- | --- | --- | --- | --- | --- | --- |
| Raw PDF text layer | Mac | 0.647 | 0.942 | 0.657 | 8 | <0.1 |
| Text layer + Bijoy→Unicode (+ ক্ষ fix) | Mac | 0.525 overall; **0.000 on the Bijoy page** | | | | <0.1 |
| Tesseract fast, psm 6 (≈ current pipeline) | server CPU | 0.248 | 0.450 | 0.725 | 17 | ~1 |
| Tesseract best, psm 3 | server CPU | 0.152 | 0.250 | 0.933 | 6 | ~1 |
| Tesseract best + binarize/upscale | server CPU | 0.349 | 0.517 | 0.738 | 12 | ~1 |
| EasyOCR bn+en | GPU | 0.453 | 0.911 | 0.322 | 108 | 0.3 |
| Surya 0.17.1 | GPU | 0.079 | 0.171 | 0.790 | 13 | 1.0 |
| qwen2.5-VL 7B (Ollama) | GPU | 0.049 | 0.120 | 0.986 | 2 | 3.4 |
| qwen3-VL 8B instruct (Ollama) | GPU | **0.025** | **0.069** | 0.927 | 4 | 3.8 |
| Vote qwen3-VL + Surya | GPU | 0.025 | 0.069 | 0.927 | 4 | ~5 |
| Vote qwen3-VL + qwen2.5-VL + Surya + Tesseract-best | GPU | **0.013** | **0.033** | **0.997** | 2 | ~9 |
| **Router**: Bijoy pages → conversion; others → vote qwen3-VL + Surya | | 0.020 | 0.054 | 0.927 | 4 | |

Flagging (words where engines disagree → human review):

| Combination | Words flagged | Wrong words NOT flagged |
| --- | --- | --- |
| qwen3-VL alone | 0% | 43 (6.9% of text) |
| qwen3-VL + qwen2.5-VL | 16% | 1 |
| qwen3-VL + Surya | 17% | **0** |
| Router (Bijoy exact + qwen3-VL/Surya vote) | **15%** | **0** |
| All four engines | 38% | 0 |

Findings:
- Bijoy text layers convert exactly; never OCR them.
- Broken-mapping Unicode layers (MOPA-002 CID fonts, CAB-008 Nikosh) and garbage layers
  (MOPA-003) cannot be repaired simply; OCR them.
- Vision-language models have the lowest error but their errors are fluent wrong words
  (প্রজ্ঞাপন→প্রজাপতি, সপ্তাহ→সংস্থা, a memo number copied from another line, a dropped line).
  Never use one alone for legal text.
- Engines with different error types (VLM vs. Surya/Tesseract) disagree exactly where one is
  wrong, so disagreement is a reliable review signal on this sample.
- Excluded: EasyOCR (digits and words badly wrong); Surya 0.23 (needs vLLM in Docker);
  stock PaddleOCR (no Bengali); Jonaki (gated, CC BY-NC licence: needs owner's decision).
- Sample is small (623 words). "0 hidden errors" must be re-checked on more pages.

## Update after review (same day)

- `vote.py` now also catches dropped text (gaps where another engine read words the pivot
  lacks) and counts missing reference words as hidden errors. Test: one line deleted from the
  qwen3-VL output → flagged, 0 hidden errors.
- Corrected two-engine results on bands: qwen3-VL + Surya 18% flagged / 0 hidden;
  qwen3-VL + qwen2.5-VL 16% / 1 hidden; qwen3-VL + Tesseract-best 27% / 1 hidden.
- **Full pages beat bands** (more context): qwen3-VL CER 0.011 (was 0.025), Surya 0.029
  (was 0.079). Vote qwen3-VL + Surya on full pages: **9% flagged, 0 hidden, flag precision ~51%**.
  No truncation (`done_reason` stop, 1.7–2.9k tokens), qwen3-VL 10–15 s/page, Surya 1.7 s/page.
- Statistical caveat: 0 misses in 623 words still allows a hidden-error rate up to ~0.5%
  (95% confidence). References are AI-drafted.
- **Automatic page router** (`detect.py`): all 84 corpus pages routed as expected (15 Bijoy
  pages → text at 0% bad words; scans, invisible old-OCR layers and broken Unicode → OCR at
  22–57% bad words). On 14 unseen PDFs (~400 pages) it sends clean Bijoy pages to text and
  pages with 3–10% leftover junk to OCR (safe side).
- Licences: Surya code GPL-3.0, weights free only for research/personal/startups < $2M
  (commercial use needs a Datalab licence). Qwen2.5-VL / Qwen3-VL and Tesseract: Apache 2.0.
  Jonaki: gated, CC BY-NC.
- Deployability: qwen3-VL 8B (6 GB Q4) can run on Apple Silicon via Ollama (slow but OCR is
  one-time); Surya is practical on GPU only; Tesseract runs anywhere.
