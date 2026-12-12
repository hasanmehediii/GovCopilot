"""Extract each PDF version once per extraction profile.

The PDF's SHA-256 plus a digest of the extraction profile (pipeline version, language, OCR
mode, DPI, Tesseract and PyMuPDF versions, the ben/eng model hashes) name a saved report in
the object store. A repeat
download, a backfill or a resubmission of the same bytes reuses that report instead of
rendering and OCR-ing every page again. A changed profile (new Tesseract, new pipeline
version) misses the cache, so improved extraction is never hidden behind an old result.

Only complete extractions are saved: page previews (selected_pages) always run. When OCR
may run but the Tesseract version or models cannot be read, the cache is not used at all.

Known limit: with the Docker sandbox on macOS or Windows the container's Tesseract and
PyMuPDF can differ from the host's. The report is then never saved (logged as
`extraction_cache_profile_mismatch`), which costs speed only, never correctness.
"""

import hashlib
import json
import os
from pathlib import Path

import structlog

from services.common.config import get_settings
from services.ingestion import pdf_sandbox
from services.ingestion.ocr_pipeline import (
    MAX_PDF_BYTES,
    MAX_REPORT_BYTES,
    extraction_profile,
    profile_sha256,
)

logger = structlog.get_logger()


def _cache_path(pdf_sha256: str, profile_digest: str) -> Path:
    return (
        get_settings().object_store_dir
        / "extraction"
        / pdf_sha256[:2]
        / pdf_sha256[2:4]
        / f"{pdf_sha256}.{profile_digest[:24]}.json"
    )


def _load(path: Path, pdf_sha256: str, profile: dict) -> dict | None:
    try:
        if path.stat().st_size > MAX_REPORT_BYTES:
            return None
        report = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return None
    if (
        not isinstance(report, dict)
        or report.get("sha256") != pdf_sha256
        or report.get("extraction_profile") != profile
        or report.get("partial")
        or not isinstance(report.get("pages"), list)
    ):
        return None
    return report


def _save(path: Path, report: dict) -> None:
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{os.getpid()}.part")
    try:
        temporary.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _export(path: Path, output_dir: Path, report: dict) -> None:
    """Write the same three files pdf_sandbox.write_extraction leaves in output_dir."""
    output_dir.mkdir(parents=True, exist_ok=True)
    files = {
        ".json": json.dumps(report, ensure_ascii=False, indent=2),
        ".pages.jsonl": "".join(
            json.dumps(page, ensure_ascii=False) + "\n" for page in report["pages"]
        ),
        ".txt": "\n\n".join(
            f"--- Page {page['page']} ---\n{page['text']}" for page in report["pages"]
        ),
    }
    for suffix, text in files.items():
        target = output_dir / f"{path.stem}{suffix}"
        temporary = target.with_name(f"{target.name}.{os.getpid()}.part")
        try:
            temporary.write_text(text, encoding="utf-8")
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)


def write_extraction(
    path: Path, output_dir: Path, expected_language: str | None = None, **options
) -> dict:
    """pdf_sandbox.write_extraction, reusing the saved report of an unchanged PDF and profile.

    The returned report carries `reused: true` when no page was extracted again.
    """
    if options.get("selected_pages") is not None:
        return {**pdf_sandbox.write_extraction(path, output_dir, expected_language, **options),
                "reused": False}
    with path.open("rb") as stream:
        data = stream.read(MAX_PDF_BYTES + 1)
    pdf_sha256 = hashlib.sha256(data).hexdigest()
    profile = extraction_profile(
        expected_language,
        options.get("ocr", "off"),
        options.get("dpi", 300),
        options.get("enable_two_pass", False),
    )
    if profile["ocr_mode"] != "off" and (profile["tesseract"] is None
                                         or profile["tessdata"] is None):
        # An unknown OCR setup must neither reuse nor name a saved report.
        return {**pdf_sandbox.write_extraction(path, output_dir, expected_language, **options),
                "reused": False}
    cache = _cache_path(pdf_sha256, profile_sha256(profile))
    if (saved := _load(cache, pdf_sha256, profile)) is not None:
        if progress := options.get("progress"):
            progress("Reusing the saved extraction of this PDF version")
        report = {**saved, "filename": path.name}
        _export(path, output_dir, report)
        return {**report, "reused": True}
    report = pdf_sandbox.write_extraction(path, output_dir, expected_language, **options)
    # The child computed the profile too; a mismatch (e.g. Tesseract upgraded mid-run)
    # means this report does not belong under this key.
    if report.get("sha256") == pdf_sha256 and report.get("extraction_profile") == profile:
        _save(cache, report)
    elif not report.get("partial"):
        child = report.get("extraction_profile") or {}
        logger.info(
            "extraction_cache_profile_mismatch",
            keys=sorted(key for key in profile.keys() | child.keys()
                        if profile.get(key) != child.get(key)),
        )
    return {**report, "reused": False}
