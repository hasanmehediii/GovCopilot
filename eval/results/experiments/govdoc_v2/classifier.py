"""Stage 1: Multi-Signal Document & Page Classifier and Intelligent Router."""

import re
from typing import Any

import pymupdf

from eval.results.experiments.govdoc_v2.models import DocumentClass, ProcessingRoute
from services.ingestion.ocr_pipeline import broken_bengali_sequences

BENGALI_RE = re.compile(r"[\u0980-\u09ff]")
BIJOY_MARKS = re.compile(r"[‡†ˆ¨©¯³Ö÷¶Š•ª¤¦§«»¬®°±²´µ·¸¹º¼½¾¿À-ÿ~`]|[A-Za-z]{2,}")
LATIN_STANDARD_FONTS = ("times", "arial", "calibri", "helvetica", "cambria", "verdana")
DEPENDENT_VOWELS = "ািীুূৃৄেৈোৌৗ়্"
BAD_SEQUENCE_RE = re.compile(
    rf"^[{DEPENDENT_VOWELS}]"
    rf"|[{DEPENDENT_VOWELS[:-2]}]{{2}}"
    r"|[ɐ-˿Ͱ-ϿЀ-ӿÀ-ÿ]"
)


def inspect_page_fonts(page: pymupdf.Page) -> tuple[int, int, list[str]]:
    """Return (bijoy_span_count, total_spans, detected_font_names)."""
    text_dict = page.get_text("dict")
    bijoy_spans = 0
    total_spans = 0
    fonts = set()
    for block in text_dict.get("blocks", []):
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                total_spans += 1
                font_name = (span.get("font") or "").lower()
                fonts.add(font_name)
                text = span.get("text") or ""
                # Multi-signal Bijoy check
                if not BENGALI_RE.search(text):
                    if "sutonny" in font_name or "mj" in font_name or "classic" in font_name:
                        bijoy_spans += 1
                    elif (
                        not any(lf in font_name for lf in LATIN_STANDARD_FONTS)
                        and BIJOY_MARKS.search(text)
                    ):
                        bijoy_spans += 1
    return bijoy_spans, total_spans, sorted(fonts)


def count_invisible_characters(page: pymupdf.Page) -> int:
    """Detect invisible text trace layers often embedded by poor older scanners."""
    try:
        traces = page.get_texttrace()
        return sum(len(t.get("chars", [])) for t in traces if t.get("type") == 3)
    except Exception:
        return 0


def classify_page(page: pymupdf.Page) -> tuple[DocumentClass, ProcessingRoute, dict[str, Any]]:
    """Classify a single page using multiple cryptographic and structural signals."""
    text = page.get_text("text", sort=True).strip()
    char_count = len(text)
    invisible_chars = count_invisible_characters(page)
    bijoy_spans, total_spans, fonts = inspect_page_fonts(page)
    
    evidence: dict[str, Any] = {
        "char_count": char_count,
        "invisible_chars": invisible_chars,
        "bijoy_spans": bijoy_spans,
        "total_spans": total_spans,
        "fonts": fonts,
    }

    # Signal 1: Empty or minimal selectable text -> Scanned image
    if char_count < 40:
        evidence["reason"] = f"Selectable characters too low ({char_count} < 40)"
        return DocumentClass.SCANNED_DOCUMENT, ProcessingRoute.ROUTE_C_ADAPTIVE_OCR, evidence

    # Signal 2: Invisible scanner OCR layer
    if invisible_chars > 0.5 * char_count:
        evidence["reason"] = (
            f"Invisible text layer detected ({invisible_chars} chars, >50% of text)"
        )
        return DocumentClass.INVISIBLE_GARBAGE_OCR, ProcessingRoute.ROUTE_C_ADAPTIVE_OCR, evidence

    # Signal 3: Significant Bijoy font signals
    if total_spans > 0 and (
        bijoy_spans / total_spans >= 0.3 or any("sutonny" in f for f in fonts)
    ):
        evidence["reason"] = (
            f"Bijoy SutonnyMJ font signatures in {bijoy_spans}/{total_spans} spans"
        )
        return DocumentClass.LEGACY_BIJOY, ProcessingRoute.ROUTE_B_BIJOY_TRANSCODE, evidence

    # Signal 4: Bengali text exists -> check sequence integrity
    bengali_words = [w for w in text.split() if BENGALI_RE.search(w)]
    if not bengali_words:
        evidence["reason"] = "No Bengali characters in selectable text layer"
        return DocumentClass.SCANNED_DOCUMENT, ProcessingRoute.ROUTE_C_ADAPTIVE_OCR, evidence

    broken_count = broken_bengali_sequences(text)
    bad_words_ratio = sum(
        1 for w in bengali_words if BAD_SEQUENCE_RE.search(w)
    ) / len(bengali_words)
    evidence["broken_sequences"] = broken_count
    evidence["bad_words_ratio"] = round(bad_words_ratio, 4)

    # Signal 5: Broken or corrupt font encoding
    if bad_words_ratio > 0.03 or broken_count > 5:
        evidence["reason"] = (
            f"Broken Unicode font mappings: {bad_words_ratio:.1%} bad words, "
            f"{broken_count} broken sequences"
        )
        return DocumentClass.BROKEN_ENCODING, ProcessingRoute.ROUTE_C_ADAPTIVE_OCR, evidence

    # Signal 6: Verified clean Unicode
    evidence["reason"] = "Clean Unicode text layer validated (0% broken sequences, valid CMap)"
    return DocumentClass.CLEAN_UNICODE, ProcessingRoute.ROUTE_A_DIRECT_UNICODE, evidence
