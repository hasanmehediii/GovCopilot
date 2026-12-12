"""Page-preserving extraction with optional local Bengali/English OCR and review diagnostics."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import unicodedata
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import pymupdf

from services.ingestion.ocr_review import review_items
from services.ingestion.stamp_signature_detector import analyze_page_stamps_and_signatures
from services.ingestion.table_extractor import extract_page_with_table_awareness
from services.ingestion.tesseract_ocr import (
    check_languages,
    recognize_image,
    render_page,
    resolve_tessdata_dir,
    tesseract_binary,
    two_pass_voting_ocr,
)

MAX_PDF_BYTES = 20 * 1024 * 1024
MAX_PAGES = 1000
MAX_OCR_WORKERS = 16
MAX_REPORT_BYTES = 64 * 1024 * 1024
# Bump when extraction output changes, so cached reports of an unchanged PDF are redone.
PIPELINE_VERSION = "2"
OCR_ENGINE_MODE = 1


def _chars(first: int, last: int) -> frozenset[str]:
    return frozenset(map(chr, range(first, last + 1)))


CONSONANTS = _chars(0x0995, 0x09B9) | set("\u09ce\u09dc\u09dd\u09df\u09f0\u09f1")
LETTERS = CONSONANTS | _chars(0x0985, 0x0994) | {"\u09e0", "\u09e1"}
VOWEL_SIGNS = _chars(0x09BE, 0x09C4) | set("\u09c7\u09c8\u09cb\u09cc\u09d7\u09e2\u09e3")
VIRAMA, NUKTA = "\u09cd", "\u09bc"
JOINERS = frozenset("\u200c\u200d")
MODIFIERS = frozenset("\u0981\u0982\u0983")
MARKS = VOWEL_SIGNS | MODIFIERS | {VIRAMA, NUKTA}
SIGN_BASES = CONSONANTS | JOINERS | {NUKTA}
# Virama after অ/এ is the conventional spelling of অ্যা and এ্যা.
VIRAMA_BASES = SIGN_BASES | {"\u0985", "\u098f"}
SUSPECT_SYMBOLS = frozenset("@^~`")


def broken_bengali_sequences(text: str) -> int:
    """Count marks without a valid base and foreign letters fused to Bengali letters.

    Fonts that map glyphs in visual order extract, for example, নির্দেশিকা as িনেjদিকাশ.
    Well-formed Unicode Bengali contains neither pattern.
    """
    text = unicodedata.normalize("NFC", text)
    count = 0
    for index, char in enumerate(text):
        previous = text[index - 1] if index else ""
        if char in VOWEL_SIGNS:
            valid = previous in SIGN_BASES
        elif char == VIRAMA:
            valid = previous in VIRAMA_BASES
        elif char == NUKTA:
            valid = previous in CONSONANTS
        elif char in MODIFIERS:
            valid = previous in LETTERS or previous in MARKS
        elif char in SUSPECT_SYMBOLS or (char.isalpha() and not "\u0980" <= char <= "\u09ff"):
            following = text[index + 1] if index + 1 < len(text) else ""
            touches = [near in LETTERS or near in MARKS for near in (previous, following)]
            # An ASCII letter may end where a Bengali suffix begins (acronym + suffix);
            # only one with Bengali on both sides is inside a broken word.
            valid = not (all(touches) if char.isascii() and char.isalpha() else any(touches))
        else:
            continue
        count += not valid
    return count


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
    broken = broken_bengali_sequences(text)
    if broken >= 3 and broken / max(bengali_letters, 1) >= 0.005:
        warnings.append("broken_bengali_text_review")
    return {
        "characters": len(text),
        "bengali_letters": bengali_letters,
        "broken_bengali_sequences": broken,
        "warnings": warnings,
    }


def detect_page_script(text: str) -> str:
    """Classify page script: 'bn', 'en', or 'mixed'."""
    bn = sum(1 for c in text if "\u0980" <= c <= "\u09ff" and c.isalpha())
    en = sum(1 for c in text if "a" <= c.lower() <= "z")
    total = bn + en
    if total < 15:
        return "mixed"
    if en / total >= 0.80 and bn / total < 0.15:
        return "en"
    if bn / total >= 0.80 and en / total < 0.15:
        return "bn"
    return "mixed"


def is_bijoy_like(text: str) -> bool:
    """Detect Bijoy-encoded or legacy font glyph strings masquerading as ASCII."""
    if not text:
        return False
    bijoy_markers = set(
        "†‡‰Š‹ŒŽ‘’“”•–—˜™š›œžŸ¡¢£¤¥¦§¨©ª«¬®¯°±²³´µ¶·¸¹º»¼½¾¿"
        "ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖ×ØÙÚÛÜÝÞß"
    )
    marker_count = sum(1 for c in text if c in bijoy_markers)
    if marker_count >= 2:
        return True
    bijoy_signatures = ("Avgv‡", "wb‡", "cÖ", "‡K", "wU", "RvZxq", "evsjv", "cÖavb")
    return any(pat in text for pat in bijoy_signatures)


def resolve_ocr_language(expected_language: str | None, native_text: str = "") -> str:
    """Determine OCR language, ensuring Bengali documents are never degraded to eng."""
    if expected_language in {"en", "eng"}:
        return "eng"
    if expected_language in {"bn", "ben"}:
        return "ben+eng"
    if native_text:
        # Bijoy text layers or broken Bengali sequences must not be mistaken for English
        if is_bijoy_like(native_text) or broken_bengali_sequences(native_text) > 0:
            return "ben+eng"
        script = detect_page_script(native_text)
        if script == "en":
            return "eng"
    return "ben+eng"


def tesseract_version() -> str | None:
    """First line of `tesseract --version`, or None when Tesseract is not installed."""
    try:
        result = subprocess.run(
            [tesseract_binary(), "--version"], capture_output=True, timeout=10, check=False
        )
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        return None
    output = (result.stdout or result.stderr).decode("utf-8", errors="replace")
    return output.splitlines()[0].strip() if output.strip() else None


@lru_cache(maxsize=8)
def _file_sha256(path: str, mtime_ns: int, size: int) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        while block := stream.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def _default_tessdata_dir() -> Path | None:
    """Where Tesseract looks without TESSDATA_PREFIX, from `tesseract --list-langs`."""
    try:
        result = subprocess.run(
            [tesseract_binary(), "--list-langs"], capture_output=True, timeout=10, check=False
        )
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        return None
    output = (result.stdout or result.stderr).decode("utf-8", errors="replace")
    match = re.search(r'languages in "([^"]+)"', output)
    return Path(match.group(1)) if match else None


def tessdata_models() -> dict | None:
    """SHA-256 of the ben/eng models Tesseract will load, or None when they cannot be read.

    A swapped model (fast to best, a retrained ben) changes OCR output while the binary
    stays the same, so it belongs in the extraction profile.
    """
    directory = resolve_tessdata_dir()
    directory = Path(directory) if directory else _default_tessdata_dir()
    if directory is None:
        return None
    models = {}
    for language in ("ben", "eng"):
        model = directory / f"{language}.traineddata"
        try:
            stat = model.stat()
            models[language] = _file_sha256(str(model), stat.st_mtime_ns, stat.st_size)
        except OSError:
            return None
    return models


def extraction_profile(
    expected_language: str | None, ocr: str, dpi: int, enable_two_pass: bool
) -> dict:
    """Everything besides the PDF bytes that decides the extracted text."""
    return {
        "pipeline_version": PIPELINE_VERSION,
        "expected_language": expected_language,
        "ocr_mode": ocr,
        "dpi": dpi if ocr != "off" else None,
        "two_pass": enable_two_pass if ocr != "off" else False,
        "oem": OCR_ENGINE_MODE if ocr != "off" else None,
        "tesseract": tesseract_version() if ocr != "off" else None,
        "tessdata": tessdata_models() if ocr != "off" else None,
        "pymupdf": pymupdf.VersionBind,
    }


def profile_sha256(profile: dict) -> str:
    return hashlib.sha256(json.dumps(profile, sort_keys=True).encode()).hexdigest()


def default_ocr_workers() -> int:
    # Containers can report more CPUs than their quota allows, so stay conservative.
    return min(4, os.cpu_count() or 1)


def apply_ocr(
    document,
    pages,
    pending,
    expected_language,
    dpi,
    workers,
    progress,
    enable_two_pass: bool = False,
) -> None:
    """OCR pages[i] for i in pending, in parallel, replacing their native text in place."""
    # Each Tesseract process is single-threaded, so pages run in parallel across cores.
    # At most `workers` rendered images (each up to 25 MP) are held at once.
    pool = ThreadPoolExecutor(workers)
    running = deque()

    def finish_oldest():
        index, future = running.popleft()
        entry, recognized = pages[index], future.result()
        diagnostics = text_diagnostics(recognized["text"], expected_language)
        if recognized.get("mean_confidence", 100) < 65:
            diagnostics["warnings"].append("low_ocr_confidence_review")
        flagged = review_items(recognized.get("tokens") or [], entry["page"], dpi)
        if flagged:
            diagnostics["warnings"].append("ocr_value_review")
        doc_page = document[entry["page"] - 1]
        stamp_sig = analyze_page_stamps_and_signatures(doc_page)
        detected_script = detect_page_script(recognized["text"])
        raw_text = recognized.get("raw_text", recognized["text"])
        normalized_text = recognized.get("normalized_text", recognized["text"])
        pages[index] = {
            "page": entry["page"],
            "extraction_method": "ocr",
            "native_text": entry["text"],
            "native_warnings": entry["warnings"],
            "detected_script": detected_script,
            "table_count": recognized.get("table_count", entry.get("table_count", 0)),
            "tables": recognized.get("tables", entry.get("tables", [])),
            "has_stamp": stamp_sig["has_stamp"],
            "stamps": stamp_sig["stamps"],
            "has_signature": stamp_sig["has_signature"],
            "signatures": stamp_sig["signatures"],
            "ocr": {
                key: value
                for key, value in recognized.items()
                if key not in {"text", "tokens", "raw_text", "normalized_text"}
            },
            "ocr_settings": {
                "engine": "tesseract",
                "language": recognized.get("language"),
                "dpi": dpi,
                "psm": recognized.get("psm"),
                "oem": OCR_ENGINE_MODE,
                "two_pass": enable_two_pass,
                "table_cells": recognized.get("psm") is None,
            },
            "review_items": flagged,
            "text": recognized["text"],
            "raw_text": raw_text,
            "raw_ocr_text": raw_text,
            "normalized_text": normalized_text,
            **diagnostics,
        }

    try:
        for index in pending:
            if len(running) >= workers:
                finish_oldest()
            number = pages[index]["page"]
            if progress:
                progress(f"OCR page {number}/{len(document)}")
            page_doc = document[number - 1]
            lang = resolve_ocr_language(expected_language, pages[index].get("text", ""))
            check_languages(lang)
            tables = page_doc.find_tables().tables
            if tables:
                res = extract_page_with_table_awareness(
                    page_doc,
                    page_number=number,
                    dpi=dpi,
                    force_cell_ocr=True,
                    format_mode="markdown",
                    expected_language=expected_language,
                )
                f: Future = Future()
                f.set_result(
                    {
                        "text": res["text"],
                        "raw_text": res.get("raw_text", res["text"]),
                        "normalized_text": res.get("normalized_text", res["text"]),
                        "mean_confidence": 88.0,
                        "word_count": len(res["text"].split()),
                        "table_count": res["table_count"],
                        "tables": [
                            t.to_dict() if hasattr(t, "to_dict") else t
                            for t in res.get("tables", [])
                        ],
                        "language": lang,
                        "dpi": dpi,
                    }
                )
                running.append((index, f))
            else:
                image = render_page(page_doc, dpi)
                ocr_fn = two_pass_voting_ocr if enable_two_pass else recognize_image
                running.append(
                    (
                        index,
                        pool.submit(ocr_fn, image, language=lang, dpi=dpi, detailed=True),
                    )
                )
        while running:
            finish_oldest()
    except BaseException:
        pool.shutdown(wait=False, cancel_futures=True)
        raise
    pool.shutdown()


def inspect_pdf(
    path: Path,
    expected_language: str | None = None,
    *,
    ocr: str = "off",
    dpi: int = 300,
    selected_pages: set[int] | None = None,
    progress=None,
    workers: int | None = None,
    enable_two_pass: bool = False,
) -> dict:
    if ocr not in {"off", "auto", "always"}:
        raise ValueError("OCR mode must be off, auto or always.")
    workers = default_ocr_workers() if workers is None else workers
    if not 1 <= workers <= MAX_OCR_WORKERS:
        raise ValueError(f"OCR workers must be between 1 and {MAX_OCR_WORKERS}.")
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
        pending = []
        for number, page in enumerate(document, 1):
            if selected_pages is not None and number not in selected_pages:
                continue
            tables = page.find_tables().tables
            if tables:
                extracted = extract_page_with_table_awareness(
                    page,
                    page_number=number,
                    format_mode="markdown",
                    expected_language=expected_language,
                )
                text = extracted["text"].strip()
                page_tables = [
                    t.to_dict() if hasattr(t, "to_dict") else t
                    for t in extracted.get("tables", [])
                ]
            else:
                text = page.get_text("text", sort=True).strip()
                page_tables = []
            diagnostics = text_diagnostics(text, expected_language)
            stamp_sig = analyze_page_stamps_and_signatures(page)
            detected_script = detect_page_script(text)
            if ocr == "always" or (ocr == "auto" and diagnostics["warnings"]):
                pending.append(len(pages))
            pages.append(
                {
                    "page": number,
                    "extraction_method": "native",
                    "text": text,
                    "detected_script": detected_script,
                    "table_count": len(page_tables),
                    "tables": page_tables,
                    "has_stamp": stamp_sig["has_stamp"],
                    "stamps": stamp_sig["stamps"],
                    "has_signature": stamp_sig["has_signature"],
                    "signatures": stamp_sig["signatures"],
                    **diagnostics,
                }
            )
        if pending:
            apply_ocr(
                document,
                pages,
                pending,
                expected_language,
                dpi,
                workers,
                progress,
                enable_two_pass=enable_two_pass,
            )
    empty = [page["page"] for page in pages if not page["text"]]
    damaged = any(
        set(page["warnings"])
        & {"replacement_characters", "low_bengali_text_review", "broken_bengali_text_review"}
        for page in pages
    )
    status = (
        "needs_ocr"
        if len(empty) == len(pages)
        else ("needs_review" if empty or damaged else "extracted")
    )
    ocr_pages = [page["page"] for page in pages if page["extraction_method"] == "ocr"]
    flagged = [item for page in pages for item in page.get("review_items", [])]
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
        "review_items": flagged,
        "extraction_profile": extraction_profile(expected_language, ocr, dpi, enable_two_pass),
        "expected_language": expected_language,
        "quality_note": "Heuristics only; manually check Bengali glyphs and reading order.",
        "pages": pages,
    }


def write_extraction(
    path: Path, output_dir: Path, expected_language: str | None = None, **options
) -> dict:
    report = inspect_pdf(path, expected_language, **options)
    serialized = json.dumps(report, ensure_ascii=False, indent=2)
    if len(serialized.encode("utf-8")) > MAX_REPORT_BYTES:
        raise ValueError("PDF extraction report exceeds the output limit.")
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = path.stem
    (output_dir / f"{stem}.json").write_text(serialized, encoding="utf-8")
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
        "--workers",
        type=int,
        help=f"Parallel OCR processes, 1-{MAX_OCR_WORKERS} (default: min(4, CPU count)).",
    )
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
            workers=args.workers,
        )
    except (ValueError, OSError, RuntimeError) as error:
        parser.exit(1, f"Extraction failed: {error}\n")
    print(json.dumps({key: value for key, value in report.items() if key != "pages"}))
    if report["status"] != "extracted":
        parser.exit(2, "Extraction needs human review/OCR; not ready for indexing.\n")


if __name__ == "__main__":
    main()
