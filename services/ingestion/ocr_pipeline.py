"""Page-preserving extraction with optional local Bengali/English OCR and review diagnostics."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import pymupdf

from services.ingestion.tesseract_ocr import recognize_page

MAX_PDF_BYTES = 20 * 1024 * 1024
MAX_PAGES = 1000


def text_diagnostics(text: str, expected_language: str | None) -> dict:
    warnings = []
    if not text:
        warnings.append("no_selectable_text")
    elif len(text) < 40:
        warnings.append("short_text_review")
    if text.count("\ufffd") / max(len(text), 1) > 0.01:
        warnings.append("replacement_characters")
    letters = sum(char.isalpha() for char in text)
    bengali_letters = sum("\u0980" <= char <= "\u09ff" and char.isalpha() for char in text)
    if expected_language == "bn" and letters >= 40 and bengali_letters / letters < 0.05:
        warnings.append("low_bengali_text_review")
    return {"characters": len(text), "bengali_letters": bengali_letters, "warnings": warnings}


def inspect_pdf(
    path: Path,
    expected_language: str | None = None,
    *,
    ocr: str = "off",
    dpi: int = 300,
    selected_pages: set[int] | None = None,
    progress=None,
) -> dict:
    if ocr not in {"off", "auto", "always"}:
        raise ValueError("OCR mode must be off, auto or always.")
    if path.stat().st_size > MAX_PDF_BYTES:
        raise ValueError("PDF exceeds the 20 MiB extraction limit.")
    with path.open("rb") as stream:
        if not stream.read(1024).lstrip().startswith(b"%PDF-"):
            raise ValueError("File does not have a PDF signature.")
    with pymupdf.open(path) as document:
        if document.needs_pass:
            raise ValueError("Encrypted PDFs must be reviewed before ingestion.")
        if not 0 < len(document) <= MAX_PAGES:
            raise ValueError("PDF must contain 1 to 1000 pages.")
        page_count = len(document)
        if selected_pages is not None and (
            not selected_pages or min(selected_pages) < 1 or max(selected_pages) > page_count
        ):
            raise ValueError("Selected pages must exist in the PDF (1-based numbering).")
        pages = []
        for number, page in enumerate(document, 1):
            if selected_pages is not None and number not in selected_pages:
                continue
            text = page.get_text("text", sort=True).strip()
            native_text = text
            diagnostics = text_diagnostics(text, expected_language)
            entry = {"page": number, "extraction_method": "native"}
            if ocr == "always" or (ocr == "auto" and diagnostics["warnings"]):
                if progress:
                    progress(f"OCR page {number}/{page_count}")
                language = "eng" if expected_language == "en" else "ben+eng"
                recognized = recognize_page(page, language=language, dpi=dpi)
                text = recognized["text"]
                diagnostics = text_diagnostics(text, expected_language)
                entry.update(
                    {
                        "extraction_method": "ocr",
                        "native_text": native_text,
                        "native_warnings": text_diagnostics(native_text, expected_language)[
                            "warnings"
                        ],
                        "ocr": {key: value for key, value in recognized.items() if key != "text"},
                    }
                )
                if recognized["mean_confidence"] < 65:
                    diagnostics["warnings"].append("low_ocr_confidence_review")
            pages.append({**entry, "text": text, **diagnostics})
    empty = [page["page"] for page in pages if not page["text"]]
    damaged = any(
        set(page["warnings"]) & {"replacement_characters", "low_bengali_text_review"}
        for page in pages
    )
    status = (
        "needs_ocr"
        if len(empty) == len(pages)
        else ("needs_review" if empty or damaged else "extracted")
    )
    ocr_pages = [page["page"] for page in pages if page["extraction_method"] == "ocr"]
    if ocr_pages and status == "extracted":
        status = "needs_review"
    partial = len(pages) != page_count
    if partial:
        status = "partial"
    return {
        "filename": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "status": status,
        "page_count": page_count,
        "processed_page_count": len(pages),
        "partial": partial,
        "empty_pages": empty,
        "ocr_enabled": ocr != "off",
        "ocr_mode": ocr,
        "ocr_pages": ocr_pages,
        "requires_human_review": bool(ocr_pages) or status != "extracted",
        "expected_language": expected_language,
        "quality_note": "Heuristics only; manually check Bengali glyphs and reading order.",
        "pages": pages,
    }


def write_extraction(
    path: Path, output_dir: Path, expected_language: str | None = None, **options
) -> dict:
    report = inspect_pdf(path, expected_language, **options)
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = path.stem
    (output_dir / f"{stem}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (output_dir / f"{stem}.pages.jsonl").write_text(
        "".join(json.dumps(page, ensure_ascii=False) + "\n" for page in report["pages"]),
        encoding="utf-8",
    )
    (output_dir / f"{stem}.txt").write_text(
        "\n\n".join(f"--- Page {page['page']} ---\n{page['text']}" for page in report["pages"]),
        encoding="utf-8",
    )
    return report


def extract_pages(path: Path, expected_language: str | None = None) -> list[tuple[int, str]]:
    report = inspect_pdf(path, expected_language)
    if report["status"] != "extracted":
        raise ValueError(
            f"Extraction {report['status']}: blank/damaged pages require review; "
            "run the separate OCR review command before deciding whether to index."
        )
    return [(page["page"], page["text"]) for page in report["pages"]]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--language", choices=["bn", "en", "auto"], default="auto")
    parser.add_argument("--ocr", choices=["off", "auto", "always"], default="off")
    parser.add_argument("--dpi", type=int, choices=[150, 200, 300], default=300)
    parser.add_argument(
        "--pages", help="Optional preview pages, e.g. 1,2,3 or 1-3 (not indexable)."
    )
    args = parser.parse_args()
    try:
        language = None if args.language == "auto" else args.language
        selected = None
        if args.pages:
            selected = set()
            for part in args.pages.split(","):
                bounds = [int(value) for value in part.split("-")]
                if len(bounds) == 1:
                    selected.add(bounds[0])
                elif len(bounds) == 2 and 1 <= bounds[0] <= bounds[1] <= MAX_PAGES:
                    selected.update(range(bounds[0], bounds[1] + 1))
                else:
                    raise ValueError("Invalid page selection; use 1,2,3 or 1-3.")
        output_dir = args.output_dir or Path("data/processed") / ("preview" if selected else "")
        report = write_extraction(
            args.file,
            output_dir,
            language,
            ocr=args.ocr,
            dpi=args.dpi,
            selected_pages=selected,
            progress=lambda message: print(message, file=sys.stderr, flush=True),
        )
    except (ValueError, OSError, RuntimeError) as error:
        parser.exit(1, f"Extraction failed: {error}\n")
    print(json.dumps({key: value for key, value in report.items() if key != "pages"}))
    if report["status"] != "extracted":
        parser.exit(2, "Extraction needs human review/OCR; not ready for indexing.\n")


if __name__ == "__main__":
    main()
