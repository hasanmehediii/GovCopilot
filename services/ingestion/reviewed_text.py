"""Load human-reviewed page text, pinned to one PDF by file hash, PDF hash and page count."""

import hashlib
import json
from pathlib import Path

import pymupdf


def load_reviewed_pages(
    artifact: Path, pdf: Path, pdf_sha256: str, artifact_sha256: str
) -> list[tuple[int, str]]:
    """Return (page, text) from a complete extraction report a human reviewed.

    The report is the JSON written by `ocr_pipeline` (corrections may be edited into
    pages[].text). Reviewers attest to the pinned bytes, so page warnings do not block.
    """
    data = artifact.read_bytes()
    if hashlib.sha256(data).hexdigest() != artifact_sha256.lower():
        raise ValueError("Reviewed text changed after review (SHA-256 mismatch); review again.")
    report = json.loads(data.decode("utf-8"))
    if not isinstance(report, dict) or not isinstance(report.get("pages"), list):
        raise ValueError("Reviewed text is not an extraction report.")
    if (
        str(report.get("sha256", "")).lower() != pdf_sha256.lower()
        or report.get("filename") != pdf.name
    ):
        raise ValueError("Reviewed text belongs to a different PDF.")
    if report.get("partial") or report.get("status") == "partial":
        raise ValueError("Reviewed text is a partial preview; review a complete extraction.")
    with pymupdf.open(pdf) as document:
        page_count = len(document)
    pages = report["pages"]
    numbers = [page.get("page") if isinstance(page, dict) else None for page in pages]
    if report.get("page_count") != page_count or numbers != list(range(1, page_count + 1)):
        raise ValueError("Reviewed text must contain every PDF page exactly once, in order.")
    # Index the reviewed text, never the retained native_text of an OCR page.
    return [(page["page"], str(page.get("text") or "").strip()) for page in pages]
