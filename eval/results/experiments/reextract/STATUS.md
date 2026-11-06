# Re-extraction of the 6 indexed documents: status (stopped 2026-11-06 ~17:45)

Goal: near-zero-error text for MOPA-001..005 and CAB-008 (84 pages), then re-index the main
database. Stopped on request before the review finished. **The main database, `data/reviewed/`
and `data/source_register.csv` were not changed.** Backup taken anyway:
`data/local/backup-2026-11-06-before-reextract/`.

## Done
- Page router (`../ocr/detect.py`): 15 MOPA-005 pages → Bijoy text layer (exact, with a reph fix
  `তৃর্`→`র্তৃ`, 14 cases); 69 pages → OCR.
- OCR on all 84 pages on cail-5090: qwen3-VL 8B instruct, qwen2.5-VL 7B, Surya 0.17.1 (+ line boxes).
  qwen2.5-VL looped on MOPA-002-p5 (output discarded, file kept as `.looped`).
- Merge (`merge.py build`): 18,694 words, 1,321 review items (7.1%). Policy validated on the 7
  reference bands: 16% flagged there, 0 hidden errors.
- Before review, merged text on the 7 reference bands: **CER 0.0054** (old pipeline: ~0.25).
- Human-style review (Claude subagents, rules in `REVIEW_RULES.md`): **48 of 83 pages decided,
  153 corrections** in `decisions-*.json`:
  A MOPA-002 p1–6 (6/20) · B1 MOPA-002 p21–26 (6/10) · B2 MOPA-002 p31–39 (9/10) ·
  C MOPA-004 p1–6 (6/13) · D MOPA-003 p1–5 (5/10 incl. MOPA-001) · E MOPA-005 + CAB-008 (16/21).
  Check the exact page keys in each file before resuming.

## Remaining
1. Review the 36 undecided pages (567 items) with the human pack in `review-remaining/`
   (`remaining_review.csv`, one line image per word, `REVIEWER_GUIDE.md`), then
   `python import_review.py` → `decisions-human.json`.
2. `python qa.py` → combine decisions, apply, re-score the 7 reference bands (target CER 0).
3. `python finalize.py` (from repo root) → writes `data/reviewed/*.json`, pins hashes and an honest
   provenance note in `data/source_register.csv` (reviewed by Claude at Sojib's request, not Nafisha).
4. Start Ollama + tunnel, `npm run ingest`, `npm run corpus:status`, then `eval:snapshot`,
   `eval:retrieval`, `eval:answers`; compare with the 2026-11-06 baseline in `docs/eval-report.md`.

Tracked in git: `merged/` (voted text and review items, needed by `qa.py`), `review-remaining/`
(human pack), decisions, scripts. Local-only (git-ignored, on Sojib's Mac): `pages/` (pdftoppm -r 300),
`out/` (engine outputs), `review/` (strips). The copies on cail-5090 were deleted on 2026-11-06.
Before `finalize.py`, update its `REVIEW_NOTE` to name who reviewed the remaining pages.
