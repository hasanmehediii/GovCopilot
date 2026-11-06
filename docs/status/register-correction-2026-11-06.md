# Source register correction (2026-11-06)

Corrected by Sojib after `852c7be` (Merge feat/nafisha-corpus-and-eval, second pass) replaced
`data/source_register.csv`. Please read before changing the register again.

## What was wrong in the merged register

| Check | Result |
| --- | --- |
| `official_pdf_url` (all 6 rows) | HTTP **404**: e.g. `.../office-mopa/internship-policy-2023.pdf`. The real files have hash names, e.g. `.../office-mopa/2024/12/334a08a899ee4cc7bf5521f742e01a19.pdf` (HTTP 200). |
| `local_filename`, `sha256` | empty, so no row can be tied to a downloaded PDF |
| `npm run corpus:status` | `ready: false`, **0 approved sources**: "approved source has missing provenance" |
| MOPA-002 | missing, although it is one of the 6 indexed documents |
| MOPA-006 | described as সরকারি কর্মচারী (আচরণ) বিধিমালা ১৯৭৯, but `data/raw/MOPA-006-a56a7be51530e0f4.pdf` is **সরকারি টেলিফোন, সেলুলার, ফ্যাক্স ও ইন্টারনেট নীতিমালা, ২০১৮** |
| Review log page ranges | MOPA-001 "১–৩" and CAB-008 "১–৮", but the PDFs have 2 and 6 pages |
| `document_number` values | do not match the numbers printed in the documents (e.g. MOPA-003 prints নং ০৫.০০.০০০০.২০৩.২২.০০২.২২.২৫০) |

Running `npm run ingest` with that register would have found no valid approved source.

## What this commit does

- `data/source_register.csv`: restores the 6 rows that match the indexed documents (real URLs,
  file names, SHA-256, reviewed-text pins). Adds `published_on` only where it was checked on the
  page image today: MOPA-001 2026-01-18, MOPA-003 2023-10-22, MOPA-005 2018-05-08 (these agreed
  with the merged register). Other dates stay blank (unknown). `npm run corpus:status`: ready,
  6 approved, 6 indexed, no errors.
- `eval/golden_qa.jsonl`: the 3 MOPA-006 questions moved to `eval/golden_qa_pending.jsonl`. They
  refer to a document that is not downloaded or indexed, so the evaluator stopped with "selected
  document is not indexed". The set is back to 20 answerable + 10 unanswerable.
- `data/ocr_review_log.md` and `docs/status/nafisha-corpus-review-2026-11-06.md` are unchanged;
  their page ranges and metadata need a re-check against the actual PDFs.

## To add the Conduct Rules 1979 later

Download it from the publisher page with the acquisition tool (it records the real URL, file name
and SHA-256), give it a new source ID (MOPA-006 is taken by the telephone/internet policy file),
review the text, then move its questions back from `eval/golden_qa_pending.jsonl` with the new ID.
