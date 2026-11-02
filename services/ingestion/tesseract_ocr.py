"""Render pixels and OCR them; deliberately ignore existing PDF text layers."""

import csv
import io
import os
import shutil
import subprocess

import pymupdf


def parse_tsv(value: str) -> dict:
    lines = {}
    confidence = []
    for row in csv.DictReader(io.StringIO(value), delimiter="\t", quoting=csv.QUOTE_NONE):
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


def recognize_page(page: pymupdf.Page, language: str = "ben+eng", dpi: int = 300) -> dict:
    binary = shutil.which("tesseract")
    if not binary:
        raise RuntimeError("Tesseract is missing. Build and run the Docker tools image.")
    if dpi not in {150, 200, 300}:
        raise ValueError("OCR DPI must be 150, 200 or 300.")
    if page.rect.width * page.rect.height * (dpi / 72) ** 2 > 25_000_000:
        raise ValueError("Page exceeds the 25-megapixel OCR rendering limit.")
    image = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
    try:
        result = subprocess.run(
            [binary, "stdin", "stdout", "-l", language, "--dpi", str(dpi), "tsv"],
            input=image.tobytes("png"),
            capture_output=True,
            timeout=90,
            env={**os.environ, "OMP_THREAD_LIMIT": "1"},
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise RuntimeError("OCR exceeded its 90-second per-page timeout.") from error
    if result.returncode:
        raise RuntimeError(
            "Tesseract failed: " + result.stderr.decode("utf-8", errors="replace")[:400]
        )
    return {**parse_tsv(result.stdout.decode("utf-8")), "language": language, "dpi": dpi}
