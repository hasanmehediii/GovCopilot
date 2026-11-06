"""Render pixels and OCR them; deliberately ignore existing PDF text layers."""

import csv
import io
import os
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

import pymupdf

from services.common.config import ROOT
from services.ingestion.legal_normalizer import normalize_bengali_legal_text

TSV_FIELDS = {"block_num", "par_num", "line_num", "conf", "text"}


def normalize_bengali_ocr(text: str) -> str:
    """Standardize punctuation, legal numerals, clauses, and Unicode NFC marks from OCR output."""
    return normalize_bengali_legal_text(text)


def parse_tsv_detailed(value: str, language: str = "ben+eng") -> dict:
    """Parse Tesseract TSV output into lines, word confidences, and bounding boxes."""
    reader = csv.DictReader(io.StringIO(value), delimiter="\t", quoting=csv.QUOTE_NONE)
    if not TSV_FIELDS.issubset(reader.fieldnames or []):
        raise RuntimeError("Tesseract did not return TSV output; check its tessdata configs.")
    lines = {}
    tokens = []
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
        tokens.append(
            {
                "text": text,
                "conf": score,
                "left": int(row.get("left", 0)),
                "top": int(row.get("top", 0)),
                "width": int(row.get("width", 0)),
                "height": int(row.get("height", 0)),
                "line_key": key,
            }
        )
    raw_text = "\n".join(" ".join(words) for words in lines.values())
    is_bengali = "ben" in language or any("\u0980" <= c <= "\u09ff" for c in raw_text)
    normalized_text = normalize_bengali_ocr(raw_text) if is_bengali else raw_text
    return {
        "text": normalized_text,
        "raw_text": raw_text,
        "normalized_text": normalized_text,
        "mean_confidence": round(sum(confidence) / len(confidence), 2) if confidence else 0,
        "word_count": len(confidence),
        "tokens": tokens,
    }


def parse_tsv(value: str, language: str = "ben+eng") -> dict:
    detailed = parse_tsv_detailed(value, language=language)
    return {
        "text": detailed["text"],
        "raw_text": detailed["raw_text"],
        "normalized_text": detailed["normalized_text"],
        "mean_confidence": detailed["mean_confidence"],
        "word_count": detailed["word_count"],
    }


def resolve_tessdata_dir() -> str | None:
    """Return the best available tessdata directory that includes required TSV configs."""
    candidates = []
    prefix = os.environ.get("TESSDATA_PREFIX")
    if prefix:
        candidates.append(Path(prefix))
    candidates.extend(
        [
            ROOT / "data" / "tessdata",
            ROOT / "eval" / "results" / "experiments" / "ocr" / "tessdata",
        ]
    )

    for candidate in candidates:
        if not (candidate / "ben.traineddata").is_file():
            continue

        has_tsv = (candidate / "configs" / "tsv").is_file() or (
            candidate / "tessconfigs" / "tsv"
        ).is_file()
        if not has_tsv:
            for repo_configs in [
                ROOT / "data" / "tessdata" / "configs",
                ROOT / "eval" / "results" / "experiments" / "ocr" / "tessdata" / "configs",
            ]:
                if repo_configs.is_dir():
                    try:
                        target = candidate / "configs"
                        target.mkdir(parents=True, exist_ok=True)
                        for item in repo_configs.iterdir():
                            if item.is_file() and not (target / item.name).exists():
                                shutil.copy2(item, target / item.name)
                        has_tsv = (candidate / "configs" / "tsv").is_file()
                        if has_tsv:
                            break
                    except (OSError, PermissionError):
                        pass

        if has_tsv:
            return str(candidate)

    return None


def tesseract_binary() -> str:
    binary = shutil.which("tesseract")
    if not binary:
        raise RuntimeError("Tesseract is missing. Build and run the Docker tools image.")
    return binary


@lru_cache
def installed_languages(binary: str, tessdata_prefix: str | None) -> frozenset[str]:
    env = {**os.environ}
    if tessdata_prefix:
        env["TESSDATA_PREFIX"] = tessdata_prefix
    result = subprocess.run(
        [binary, "--list-langs"], env=env, capture_output=True, timeout=30, check=False
    )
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
    tessdata = resolve_tessdata_dir()
    available = installed_languages(tesseract_binary(), tessdata)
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


def recognize_image(
    image: bytes,
    language: str = "ben+eng",
    dpi: int = 300,
    psm: int = 3,
    oem: int = 1,
    detailed: bool = False,
) -> dict:
    binary = tesseract_binary()
    check_languages(language)
    tessdata = resolve_tessdata_dir()
    env = {**os.environ, "OMP_THREAD_LIMIT": "1"}
    if tessdata:
        env["TESSDATA_PREFIX"] = tessdata
    try:
        result = subprocess.run(
            [
                binary,
                "stdin",
                "stdout",
                "-l",
                language,
                "--dpi",
                str(dpi),
                "--oem",
                str(oem),
                "--psm",
                str(psm),
                "tsv",
            ],
            input=image,
            capture_output=True,
            timeout=90,
            env=env,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise RuntimeError("OCR exceeded its 90-second per-page timeout.") from error
    stderr = result.stderr.decode("utf-8", errors="replace")
    if result.returncode or "Failed loading language" in stderr:
        raise RuntimeError("Tesseract failed: " + stderr[:400])
    raw_tsv = result.stdout.decode("utf-8")
    parsed = (
        parse_tsv_detailed(raw_tsv, language=language)
        if detailed
        else parse_tsv(raw_tsv, language=language)
    )
    return {**parsed, "language": language, "dpi": dpi, "psm": psm}


def two_pass_voting_ocr(
    image: bytes,
    language: str = "ben+eng",
    dpi: int = 300,
    confidence_threshold: float = 80.0,
    detailed: bool = False,
) -> dict:
    """Perform selective two-pass OCR voting using PSM 3 and PSM 6 for low-confidence blocks."""
    pass1 = recognize_image(image, language=language, dpi=dpi, psm=3, detailed=True)
    p1_conf = pass1.get("mean_confidence", 0)

    # Fast path: if Pass 1 exceeds confidence threshold, return immediately without extra latency
    if p1_conf >= confidence_threshold:
        if not detailed:
            pass1.pop("tokens", None)
        return {**pass1, "voting_applied": False, "selected_pass": 1}

    # Pass 2: Assume a single uniform block of text (PSM 6)
    try:
        pass2 = recognize_image(image, language=language, dpi=dpi, psm=6, detailed=True)
        p2_conf = pass2.get("mean_confidence", 0)
    except Exception:
        if not detailed:
            pass1.pop("tokens", None)
        return {**pass1, "voting_applied": False, "selected_pass": 1}

    # If Pass 2 has noticeably higher confidence, adopt it
    if p2_conf > p1_conf + 3.0:
        if not detailed:
            pass2.pop("tokens", None)
        return {
            **pass2,
            "voting_applied": True,
            "selected_pass": 2,
            "pass1_confidence": p1_conf,
            "pass2_confidence": p2_conf,
        }

    if not detailed:
        pass1.pop("tokens", None)
    return {
        **pass1,
        "voting_applied": True,
        "selected_pass": 1,
        "pass1_confidence": p1_conf,
        "pass2_confidence": p2_conf,
    }


def recognize_page(
    page: pymupdf.Page,
    language: str = "ben+eng",
    dpi: int = 300,
    psm: int = 3,
    two_pass: bool = False,
) -> dict:
    image = render_page(page, dpi)
    if two_pass:
        return two_pass_voting_ocr(image, language=language, dpi=dpi)
    return recognize_image(image, language=language, dpi=dpi, psm=psm)
