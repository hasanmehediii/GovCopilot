# Official-source collection and PDF extraction

Collection is available as an operator CLI and an optional
[background queue](acquisition-jobs.md), not a general public URL-fetch endpoint. It uses static
HTML links, a sequential request rate of at most one per second (slower if robots
requests it), robots.txt checks, timeouts, connection retries, redirect validation
and bounded downloads. HTTP 429/500/502/503/504 responses are retried at most twice,
waiting the server's `Retry-After` seconds or 2 s then 4 s; a `Retry-After` above
60 s is not waited for. No database, model or application service is needed.

## Supported sources

| Key | Publisher archive |
| --- | --- |
| `cabinet` | https://cabinet.gov.bd/pages/policies/ |
| `mopa` | https://mopa.gov.bd/pages/policies |

On 2026-11-02 these publishers' detail pages linked PDFs under
`https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com/n/axvjbnqprylg/b/V2Ministry/o/`.
The policy allows only the matching `office-cabinet/` or `office-mopa/` prefix for
that publisher, alongside HTTPS `.gov.bd` attachments. It is not permission to fetch
other cloud storage URLs. Downloads must appear on the fetched publisher page.
If the delivery host/path changes, review the new relationship and update
`services/ingestion/source_policy.py` with tests.

Other Bangladesh sources in the design (BG Press, Bangladesh Laws, MoPA notices)
remain future adapters. JavaScript-only listings, general HTML document indexing and
scheduled crawling are not implemented here. On-demand background jobs are available.
Archive pages are followed through
`?page=N`, which both archives serve as HTML although their page links are
script-driven, until the listed total ("মোট N এন্ট্রি") is reached. Discovery saves
HTML and visible-text snapshots for inspection; these are not approved RAG evidence.

## Run in Docker

PDF extraction on Linux requires an x86-64 or arm64 kernel with Landlock ABI 3
or newer and libseccomp. The parser can read the input PDF and its runtime
dependencies and write its per-job directory. Its network and process-group
restrictions also apply to OCR subprocesses. Windows and macOS callers use
Docker Desktop with Linux containers and the local `govcopilot-tools:latest`
image. Build that image with the first command below before downloading a PDF.

```powershell
docker compose --profile tools build tools
docker compose --profile tools run --rm --no-deps tools python -m services.ingestion.acquire discover --site cabinet --max-pages 40
docker compose --profile tools run --rm --no-deps tools python -m services.ingestion.acquire discover --site mopa --max-pages 40
```

Discovery visits at most 1–100 pages (default 3), archive pages included; on
2026-11-02 the complete archives took 29 (Cabinet, 26 entries) and 26 (MoPA, 23)
pages. It reports PDF candidates without downloading them. Each candidate carries
the archive row's `listed_memo_number` (when shown) and `listed_on_site`, the date
the item was posted, which is not its issue date and must not fill `published_on`.
Results are written under
`data/processed/<publisher>.discovery.json`. Zero results can indicate a layout or
JavaScript change, not an empty official archive. Robots denial or an unreadable
robots policy stops collection; do not bypass the denial.

Choose one actual candidate's exact URLs from that JSON:

```powershell
$sourcePage = 'PASTE_EXACT_OFFICIAL_DETAIL_PAGE_URL'
$sourcePdf = 'PASTE_EXACT_LINKED_PDF_URL'
docker compose --profile tools run --rm --no-deps tools python -m services.ingestion.acquire download --site cabinet --page-url $sourcePage --pdf-url $sourcePdf --source-id CAB-001
```

These placeholders intentionally do not identify invented government documents.
Source IDs use letters, numbers, underscores or hyphens. Use a new ID for a new
edition. Repeating unchanged content retains a single candidate row. The download
limit is 20 MiB; extraction is limited to 1000 pages. HTML disguised as PDF, encrypted
PDF and invalid files fail explicitly. PDFs are written to a `.part` file and renamed,
so an interrupted download never leaves a partial PDF. Supported CLI/worker writers
serialize with a shared OS lock; direct concurrent writes to the candidate CSV remain unsupported.

## Output and review

- `data/raw/<source-id>-<hash>.pdf`: original downloaded file.
- `data/processed/source_snapshots/`: publisher HTML/text, keyed by HTML SHA-256.
- `data/processed/<file>.provenance.json`: source/requested/resolved URLs, checksums,
  UTC download timestamp and extraction summary (`downloaded_on` uses Asia/Dhaka).
- `data/processed/<file>.json`: extraction report with 1-based pages and warnings.
- `data/processed/<file>.pages.jsonl` and `.txt`: page-preserving extracted text.
- `data/processed/source_candidates.csv`: compatible source-register columns with
  `pending_review` and unknown dates left blank.

The approved `data/source_register.csv` is never modified by the collector. Manually
compare PDF pages and extracted Bengali text, verify title/agency/dates/source links,
check reuse terms and whether private information is present, then copy the reviewed
candidate row into that register and explicitly set `verification_status=verified`
or `approved`. Unknown publication/effective dates must remain unknown. Review status
is an operator attestation; this prototype has no authenticated approval UI yet.

`extracted` means selectable text was obtained, not that its Bengali meaning, table
layout or legal interpretation is correct. `needs_ocr` means no selectable text;
`needs_review` flags partial/possibly damaged extraction, including unusually low
Bengali-letter counts when the publisher title is Bengali. English pages in a Bengali
publication may trigger this heuristic too; it is a review prompt, not a diagnosis.
Archive-only candidates have no inferred document title; detail-page metadata takes
precedence when the same PDF appears in both places. Blank pages may be legitimate
but require review. Indexing rejects partial/damaged extraction rather than silently
omitting pages. Optional local OCR is now available in the tools image; Bijoy-specific
conversion and rich table reconstruction remain pending.

To inspect an existing local PDF independently:

```powershell
docker compose --profile tools run --rm --no-deps tools python -m services.ingestion.ocr_pipeline data/raw/YOUR_FILE.pdf --language bn
```

Extraction exits 0 for extracted text, 2 for OCR/review required, and 1 on failure.
All source files and generated artifacts above are git-ignored. No PDF is committed.

## Collector resource limits and safe retries

The acquisition CLI and worker reject a new source ID when the same PDF SHA-256
already exists in the candidate register, approved register or raw files. Reuse the
original ID to retry: complete stored PDFs/exports are reused after checking the PDF
hash. Changed bytes require a new edition ID. Candidate CSV cells are escaped for
spreadsheet formula safety; provenance JSON retains the original title. Source IDs
and filenames are decoded when reading the CSV for retries or approved ingestion.

Each HTTP request has a 120-second monotonic deadline across redirects/retry waits,
including the wait for response headers. Individual reads also have a 30-second timeout;
robots requests have their own budget. Public DNS checks run before every hop,
including robots requests. Deployment egress restrictions remain necessary against
DNS rebinding because the check does not pin the connection's address.

Collector PDF extraction and worker OCR run in a child process: 180 seconds elapsed,
120 seconds CPU and 1 GiB of address space per parser process, with 64 MiB reports.
The desktop extraction container also limits total memory to 1 GiB.
Failed/unsupported isolation is terminal and leaves existing exports untouched.
These limits apply to acquisition, queued OCR and native-text extraction by the indexer.
The direct review CLI below runs in the operator's environment.

## Repair scanned or garbled Bengali text with OCR

The Docker tools/test images include Tesseract and `ben`/`eng` language data. API
runtime images do not install this extra system dependency. OCR is local and opt-in.
It renders page pixels and ignores the existing text layer, which matters when a
PDF looks correct but has a broken or incorrect hidden OCR layer.

```powershell
docker compose --profile tools --profile test build tools test

# Small preview first; defaults to data/processed/preview, leaving full exports intact.
docker compose --profile tools run --rm --no-deps tools python -m services.ingestion.ocr_pipeline data/raw/CAB-001-d901cb1be66389eb.pdf --language bn --ocr auto --pages 1-3

# Complete document; replaces the extracted text/report, retaining native text in JSON.
docker compose --profile tools run --rm --no-deps tools python -m services.ingestion.ocr_pipeline data/raw/CAB-001-d901cb1be66389eb.pdf --language bn --ocr auto
```

`--ocr auto` processes pages with missing, short or suspicious extracted text.
`--ocr always` processes every selected page, including apparently valid text.
`--ocr off` is the existing native-extraction default. `--dpi` accepts 150/200/300
(default 300). `--pages 1,2,3` or `--pages 1-3` selects a preview; original page
numbers are retained and the report is explicitly `partial` when pages are omitted.
Use `--output-dir` to choose a separate output location when comparing runs.
`--workers` sets parallel single-threaded Tesseract processes (1-16, default
`min(4, CPU count)`); pages are rendered sequentially and results keep page order.

Before OCR starts, every requested language must appear in `tesseract --list-langs`
(respecting `TESSDATA_PREFIX`). Tesseract itself drops a missing language from
`ben+eng`, prints a warning and still exits 0, so a missing `ben` would otherwise
produce English-only output for Bengali pages.

Native text is also checked for `broken_bengali_text_review`: vowel signs, hasanta or
nukta without a valid base; non-ASCII letters or `@^~` touching Bengali letters; and
ASCII letters with Bengali on both sides (acronym + suffix such as `ICTর` is allowed). These
appear when a font maps glyphs in visual order, for example নির্দেশিকা extracted as
`িনেjদিকাশ`, while the Bengali-letter ratio still looks normal. Pages with this
warning are OCR candidates in `--ocr auto` and block indexing until reviewed.

Each OCR page reports its method, original native text/warnings, recognition
confidence and corrected text. The engine has a 90-second per-page timeout and
25-megapixel render limit. Recognition confidence is a heuristic, not accuracy.
All OCR output remains `needs_review` (or `partial` for previews) until a human
compares it against the original pages, especially tables, names and numbers.
Exit 2 after a completed review-required OCR run is expected, not an engine crash.
Engine failures exit 1 and leave earlier complete exports unchanged.

OCR does not approve sources or update the approved register. Acquisition provenance
records the initial download/extraction; the latest extraction JSON records subsequent
OCR results. OCR alone does not change the index: the indexer reads native PDF text
unless a register row pins a reviewed text artifact, as described below.

## After human review

Start the app stack/models as described in the root README, then index the approved
register inside Docker:

```powershell
docker compose --profile app run --rm migrate python -m services.ingestion.embed_and_index
```

Downloaded files alone do not enter the database. Unapproved manifest rows are skipped.
Keep embeddings enabled consistently when building a dense index. Citation quality
and answer correctness need separate real-corpus evaluation.

### Index reviewed OCR text

When native text is unusable, index a reviewed extraction report instead:

1. Run a complete extraction (no `--pages`), for this corpus with `--ocr always`.
2. Copy `data/processed/<file>.json` to `data/reviewed/<file>.json`. Later OCR runs
   overwrite the processed copy; `data/reviewed/` is git-ignored.
3. Compare every page with the PDF. Correct errors in `pages[].text` only;
   `native_text` is never indexed.
4. In the register row set `reviewed_text_file` (relative to `data/`, e.g.
   `reviewed/<file>.json`) and `reviewed_text_sha256` (SHA-256 of that file, e.g.
   `shasum -a 256`), then set `verification_status=verified`.

Ingestion rejects the artifact if its bytes no longer match the pinned hash, its
`sha256`/`filename` do not match the row's PDF, it is a partial preview, or it does
not list every PDF page exactly once. The reviewer's attestation covers the pinned
bytes, so page warnings inside it do not block indexing. Editing the file requires a
new review and hash; a new hash re-indexes the document with new chunk IDs. Rows
without these columns use native extraction as before.

### Record an amendment

`data/amendment_map.csv` has one row per amended clause. Search uses it to return the
original clause beside the clause that amends it (see
[backend contract](backend-contract.md)).

- `original_clause` and `amending_clause` are copied verbatim from the reviewed text of
  the page named in `*_page`; line breaks may become single spaces. Each side names the
  PDF version in `*_pdf_sha256`. A test checks every clause against
  `data/reviewed/<id>-<sha16>.json`.
- `change` is `replaced` or `inserted`. For `inserted`, `original_clause` is the heading
  of the section that receives the new clause.
- `effective_on` and `effective_evidence` record the effective date and where the
  document states it. A website listing date is not evidence of either.
- `review_status` starts as `pending`. Set `approved` (or `verified`, the same thing)
  only with `reviewer` and `reviewed_on` filled; the loader refuses an approval without
  them. Use `unresolved`
  for a pair whose applicability is still open, and `rejected` to keep a wrong
  candidate on file without serving it.

The `MOPA-002` → `MOPA-001` rows were reviewed against the page images on 2026-11-29:
eight are `verified`, and `MOPA-001-v` is deliberately `unresolved`, so search shows that
pair with its uncertainty.

`data/` is not committed, and OCR output differs between Tesseract installations, so
a register row is only usable where the same reviewed file exists. Share reviewed
artifacts together with their PDFs. Apply migration `0002` (`npm run db:migrate`, or
the Docker `migrate` service) before indexing.
