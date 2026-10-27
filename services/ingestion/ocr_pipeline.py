from pathlib import Path

import pymupdf


def extract_pages(path: Path) -> list[tuple[int, str]]:
    with pymupdf.open(path) as document:
        if document.needs_pass:
            raise ValueError("Encrypted PDFs must be reviewed before ingestion.")
        pages = [
            (number + 1, page.get_text("text").strip()) for number, page in enumerate(document)
        ]
    if not any(text for _, text in pages):
        raise ValueError("No selectable text found. OCR is not enabled in this baseline.")
    return pages
