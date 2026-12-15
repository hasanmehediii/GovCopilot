# OCR page fixtures

`apps/api/tests/test_ocr_once.py` rebuilds four page kinds as small synthetic PDFs, so CI
needs no source PDF. Each stands for a real page in Nafisha's pilot catalogue (MOPA-001 and
MOPA-002, `data/source_register.csv`). The real PDFs are not committed (`data/raw` is ignored).

| Kind | Synthetic builder | Real page | What it checks |
|---|---|---|---|
| Readable text | `readable_pdf` | none in the pilot catalogue; every MOPA page needs OCR | native text that passes the checks is kept, no OCR |
| Scanned page | `scanned_pdf` | MOPA-001 p1–2 (image only, no text layer) | OCR runs, settings and review items are kept |
| Legacy Bengali font | `legacy_font_pdf` | MOPA-002 p1–40 (Bijoy text layer) | the ASCII glyph layer is kept as `native_text`, page OCR'd as `ben+eng` |
| Table | `table_pdf` | MOPA-002 p30–34, 38–39 | ruled table cells survive extraction |

## Checking the real pages locally

With the PDFs in `data/raw` and Tesseract `ben+eng` installed:

```sh
.venv/bin/python -m services.ingestion.ocr_pipeline data/raw/MOPA-001-528c911ed6970387.pdf \
  --language bn --ocr auto --pages 1
```

On 2026-12-12 (Tesseract 5.5.5, 300 DPI), MOPA-001 p1 OCR'd at mean confidence 92.3 with one
review item: `৮.১২থে)` at confidence 53.5 (likely `৮.১২(খ)`). MOPA-002 p7 OCR'd at 93.5 with
two: `XXVI1.` (52.1) and an exception `তবে,` on a line containing a low-confidence word.
Nafisha should confirm both against the printed page.
