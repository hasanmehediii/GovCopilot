"""Render pixels and OCR them; deliberately ignore existing PDF text layers."""

import csv
import io
import os
import shutil
import subprocess
from functools import lru_cache

import pymupdf

TSV_FIELDS = {"block_num", "par_num", "line_num", "conf", "text"}


def parse_tsv(value: str) -> dict:
    reader = csv.DictReader(io.StringIO(value), delimiter="\t", quoting=csv.QUOTE_NONE)
    # Without its tsv config Tesseract prints plain text, which would parse as empty.
    if not TSV_FIELDS.issubset(reader.fieldnames or []):
        raise RuntimeError("Tesseract did not return TSV output; check its tessdata configs.")
    lines = {}
    confidence = []
    for row in reader:
        text = (row.get("text") or "").strip()
        if not text:
            continue
        key = tuple(row.get(field) for field in ("block_num", "par_num", "line_num"))
        lines.setdefault(key, []).append(text)
        score = float(row["conf"])
        if score >= 0:
            confidence.append(score)
    return {
        "text": "\n".join(" ".join(words) for words in lines.values()),
        "mean_confidence": round(sum(confidence) / len(confidence), 2) if confidence else 0,
        "word_count": len(confidence),
    }


def tesseract_binary() -> str:
    binary = shutil.which("tesseract")
    if not binary:
        raise RuntimeError("Tesseract is missing. Build and run the Docker tools image.")
    return binary


@lru_cache
def installed_languages(binary: str, tessdata_prefix: str | None) -> frozenset[str]:
    result = subprocess.run([binary, "--list-langs"], capture_output=True, timeout=30, check=False)
    if result.returncode:
        raise RuntimeError("Cannot list Tesseract languages; check the tessdata directory.")
    lines = result.stdout.decode("utf-8", errors="replace").splitlines()
    return frozenset(
        line.strip()
        for line in lines
        if line.strip() and not line.startswith("List of available languages")
    )


def check_languages(language: str) -> None:
    """Fail instead of letting Tesseract silently drop a missing language from ben+eng."""
    available = installed_languages(tesseract_binary(), os.environ.get("TESSDATA_PREFIX"))
    missing = sorted(set(language.split("+")) - available)
    if missing:
        raise RuntimeError(
            f"Tesseract language data is missing: {', '.join(missing)}. "
            "Use the Docker tools image or install the language data."
        )


def render_page(page: pymupdf.Page, dpi: int = 300) -> bytes:
    """Render in the calling thread; PyMuPDF documents are not thread-safe."""
    if dpi not in {150, 200, 300}:
        raise ValueError("OCR DPI must be 150, 200 or 300.")
    if page.rect.width * page.rect.height * (dpi / 72) ** 2 > 25_000_000:
        raise ValueError("Page exceeds the 25-megapixel OCR rendering limit.")
    image = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
    # Uncompressed PNM gives Tesseract identical pixels without the cost of PNG encoding.
    return image.tobytes("pnm")


def recognize_image(image: bytes, language: str = "ben+eng", dpi: int = 300) -> dict:
    binary = tesseract_binary()
    check_languages(language)
    try:
        result = subprocess.run(
            [binary, "stdin", "stdout", "-l", language, "--dpi", str(dpi), "tsv"],
            input=image,
            capture_output=True,
            timeout=90,
            env={**os.environ, "OMP_THREAD_LIMIT": "1"},
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise RuntimeError("OCR exceeded its 90-second per-page timeout.") from error
    stderr = result.stderr.decode("utf-8", errors="replace")
    if result.returncode or "Failed loading language" in stderr:
        raise RuntimeError("Tesseract failed: " + stderr[:400])
    return {**parse_tsv(result.stdout.decode("utf-8")), "language": language, "dpi": dpi}


def recognize_page(page: pymupdf.Page, language: str = "ben+eng", dpi: int = 300) -> dict:
    return recognize_image(render_page(page, dpi), language, dpi)
