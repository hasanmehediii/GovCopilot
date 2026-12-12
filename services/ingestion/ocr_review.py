"""Flag OCR words an officer must not trust unread: low-confidence numbers, dates, exceptions.

Tesseract returns a confidence per word. A misread "৩০" or a dropped "তবে" changes what a
rule says, so such words on a low-confidence line become review items beside the page text.
Each item points at the page and the word's box in the rendered image.
"""

import re

LOW_CONFIDENCE = 75.0
MAX_ITEMS_PER_PAGE = 50
DIGIT = re.compile(r"[0-9০-৯]")
DATE = re.compile(r"^[0-9০-৯]{1,4}[./\-][0-9০-৯]{1,2}(?:[./\-][0-9০-৯]{2,4})?[।,;:)]*$")
MONTHS = (
    "জানুয়ারি", "জানুয়ারী", "ফেব্রুয়ারি", "ফেব্রুয়ারী", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই",
    "আগস্ট", "আগষ্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর",
    "বৈশাখ", "জ্যৈষ্ঠ", "আষাঢ়", "শ্রাবণ", "ভাদ্র", "আশ্বিন", "কার্তিক", "অগ্রহায়ণ", "পৌষ",
    "মাঘ", "ফাল্গুন", "চৈত্র",
    "january", "february", "march", "april", "may", "june", "july", "august", "september",
    "october", "november", "december",
)
# Words that turn a condition into its exception (same set as services/rag/passages.py).
EXCEPTION_WORDS = ("তবে", "শর্ত", "ব্যতীত", "ব্যতিরেকে", "provided", "however", "except", "unless")
PUNCTUATION = "\"'“”‘’()[]{}।,;:.!?-"


def _word(text: str) -> str:
    return text.strip(PUNCTUATION).lower()


def _is_month(word: str) -> bool:
    return any(word.startswith(month) for month in MONTHS)


def review_items(tokens: list[dict], page: int, dpi: int) -> list[dict]:
    """Review items for one OCR page, in reading order.

    A number or date is flagged when its own confidence is low. A month name next to a
    flagged number turns it into a date. An exception word is flagged when any word on its
    line is low-confidence, since a misread neighbour can invert the exception.
    """
    lines: dict[tuple, list[dict]] = {}
    for token in tokens:
        lines.setdefault(tuple(token.get("line_key") or ()), []).append(token)
    items = []
    for words in lines.values():
        line_text = " ".join(word["text"] for word in words)
        scores = [word["conf"] for word in words if word["conf"] >= 0]
        line_low = bool(scores) and min(scores) < LOW_CONFIDENCE
        for index, word in enumerate(words):
            text, score = word["text"], word["conf"]
            kind = None
            if DIGIT.search(text) and 0 <= score < LOW_CONFIDENCE:
                near = [_word(other["text"]) for other in words[max(index - 2, 0) : index + 3]]
                dated = DATE.match(text) or any(_is_month(other) for other in near)
                kind = "date" if dated else "number"
            elif line_low and _word(text) in EXCEPTION_WORDS:
                kind = "exception"
            if kind is None:
                continue
            items.append(
                {
                    "page": page,
                    "kind": kind,
                    "text": text,
                    "line": line_text,
                    "confidence": score,
                    "line_min_confidence": min(scores) if scores else None,
                    "box": [word.get(key, 0) for key in ("left", "top", "width", "height")],
                    "dpi": dpi,
                }
            )
            if len(items) >= MAX_ITEMS_PER_PAGE:
                return items
    return items
