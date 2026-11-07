"""Decide per page: use the PDF text layer (with Bijoy conversion) or OCR the page image.

A text layer is trusted only when the resulting Bengali text passes an orthography check.
Invisible text over an image (an earlier OCR layer of unknown quality) is not trusted.

Usage: python detect.py <pdf> [<pdf> ...]  -> one line per page with the decision and reasons.
"""

import re
import sys

import pymupdf
from textlayer import BENGALI, bijoy2unicode, is_bijoy

DEPENDENT = "ািীুূৃৄেৈোৌৗ়্"
BAD_WORD = re.compile(
    rf"^[{DEPENDENT}]"  # word starts with a vowel sign, virama or nukta
    rf"|[{DEPENDENT[:-2]}]{{2}}"  # two vowel signs in a row
    r"|[ɐ-˿Ͱ-ϿЀ-ӿÀ-ÿ]"  # IPA/Greek/Cyrillic/Latin-1 glyph codes
)
MIN_CHARS = 40
MAX_BAD = 0.03  # share of Bengali words allowed to fail the check


def page_text(page) -> tuple[str, int, int]:
    """Converted text, number of Bijoy spans, number of invisible characters."""
    invisible = sum(len(t["chars"]) for t in page.get_texttrace() if t.get("type") == 3)
    parts, bijoy_spans = [], 0
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                text = span["text"]
                if is_bijoy(span):
                    bijoy_spans += 1
                    text = bijoy2unicode(text.replace("ÿ", "¶"))
                parts.append(text)
            parts.append("\n")
    return "".join(parts), bijoy_spans, invisible


def decide(page) -> tuple[str, str]:
    text, bijoy_spans, invisible = page_text(page)
    chars = len(text.strip())
    if chars < MIN_CHARS:
        return "ocr", "no text layer"
    if invisible > 0.5 * chars:
        return "ocr", f"invisible text layer ({invisible} chars): earlier OCR, unverified"
    words = [w for w in text.split() if BENGALI.search(w)]
    if not words:
        return "ocr", "no Bengali text in layer"
    bad = sum(1 for w in words if BAD_WORD.search(w)) / len(words)
    # Leftover Bijoy bytes inside Bengali words mean the conversion missed something.
    leftover = sum(1 for w in words if re.search(r"[¡-ÿ†-‰]", w)) / len(words)
    reason = f"bijoy spans {bijoy_spans}, bad words {bad:.1%}, leftover bijoy {leftover:.1%}"
    if bad <= MAX_BAD and leftover == 0:
        return "text", reason
    return "ocr", reason


if __name__ == "__main__":
    for path in sys.argv[1:]:
        doc = pymupdf.open(path)
        decisions = [decide(page) for page in doc]
        counts = {d: sum(1 for x, _ in decisions if x == d) for d in ("text", "ocr")}
        print(f"{path.split('/')[-1][:8]}: {doc.page_count} pages -> {counts}")
        for i, (d, why) in enumerate(decisions, 1):
            if i <= 2 or d != decisions[0][0]:
                print(f"   p{i}: {d:4}  {why}")
