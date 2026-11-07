# Re-extraction of the 6 indexed documents: status (completed 2026-11-06)

Goal: near-zero-error text for MOPA-001..005 and CAB-008 (84 pages), then re-index the main
database. Review and finalization completed. Backup taken prior to re-extraction:
`data/local/backup-2026-11-06-before-reextract/`.

## Done
- Page router (`../ocr/detect.py`): 15 MOPA-005 pages → Bijoy text layer (exact, with a reph fix
  `তৃর্`→`র্তৃ`, 14 cases); 69 pages → OCR.
- OCR on all 84 pages on cail-5090: qwen3-VL 8B instruct, qwen2.5-VL 7B, Surya 0.17.1 (+ line boxes).
  qwen2.5-VL looped on MOPA-002-p5 (output discarded, file kept as `.looped`).
- Merge (`merge.py build`): 18,694 words, 1,321 review items (7.1%). Policy validated on the 7
  reference bands: 16% flagged there, 0 hidden errors.
- Before review, merged text on the 7 reference bands: **CER 0.0054** (old pipeline: ~0.25).
- Review (AI assistance, rules in `REVIEW_RULES.md` against 300 DPI page images):
  - 48 pages decided (153 corrections) by Claude (AI) in `decisions-A..E.json`.
  - Remaining 36 pages (567 review items) decided (112 corrections) by Gemini (AI) in `decisions-F.json`.
  - All 84 pages decided, total 265 corrections applied in `decisions.json`.
- Validation via `qa.py`:
  - Applied to `final/<page>.txt`.
  - Scored on all 7 reference bands: **CER 0.0000, WER 0.0000, numbers 1.00** (target zero-error met).
- Finalization via `finalize.py`:
  - Written artifacts to `data/reviewed/*.json`.
  - Pinned reviewed SHA-256 hashes and provenance note in `data/source_register.csv`.
- Test suite: `npm run test` passed (152 passed, 7 skipped).

## Next Steps
1. When Ollama and GPU service / tunnel are running:
   - Run `npm run ingest` to embed (BGE-M3) and index the 6 reviewed documents into the database.
   - Run `npm run corpus:status` to verify indexing readiness.
2. Run evaluation pipeline:
   - `npm run eval:snapshot`
   - `npm run eval:retrieval`
   - `npm run eval:answers`
   - Compare results with the 2026-11-06 baseline in `docs/eval-report.md`.
