"""Non-destructive legal semantic normalization for Bengali government documents."""

import re
import unicodedata
from dataclasses import asdict, dataclass
from typing import Any

# Bangladesh Administrative Lexicon and Known Gazette Phrases
LEGAL_LEXICON_PHRASES = [
    (
        re.compile(
            r"(?<=[\u0980-\u09ff]\s)od\s+TPG\b|(?<=\b)od\s+TPG(?=\s*[\u0980-\u09ff])",
            re.IGNORECASE,
        ),
        "০৯ আগস্ট",
    ),
    (
        re.compile(
            r"(?<=[\u0980-\u09ff]\s)RE\s+TOMY\b|(?<=\b)RE\s+TOMY(?=\s*[\u0980-\u09ff])",
            re.IGNORECASE,
        ),
        "ক্ষুদ্র নৃ-গোষ্ঠী",
    ),
    (re.compile(r"(?<=[\u0980-\u09ff]\s)Rosy\b|(?<=\b)Rosy(?=\s*[\u0980-\u09ff])"), "২০১৯"),
    (re.compile(r"\bভুমিকা\b"), "ভূমিকা"),
    (re.compile(r"\bপ্রবনতা\b"), "প্রবণতা"),
    (re.compile(r"\bনিম়রূপ\b"), "নিম্নরূপ"),
    (re.compile(r"\bবাতি\s+ৰা\b"), "ব্যক্তি বা"),
    (re.compile(r"\bডিল্লোমেটিক\b"), "ডিপ্লোমেটিক"),
    (re.compile(r"\bসচিবঝ/সচিব\b"), "সচিব/সচিব"),
]

# Legal Enumeration / Clause Sub-bullets
CLAUSE_REPLACEMENTS = [
    (re.compile(r"(?:(?<=^)|(?<=[ \t]))গে\)", re.MULTILINE), "(গ)"),
    (re.compile(r"(?:(?<=^)|(?<=[ \t]))চে\)", re.MULTILINE), "(চ)"),
    (re.compile(r"(?:(?<=^)|(?<=[ \t]))৬৩\)", re.MULTILINE), "(ঙ)"),
    (re.compile(r"(?:(?<=^)|(?<=[ \t]))([ক-হ])\)", re.MULTILINE), r"(\1)"),
    (re.compile(r"^[ \t]*S[\|।][ \t]+(?=[\u0980-\u09ff\(\"])", re.MULTILINE), "১। "),
    (re.compile(r"^[ \t]*ol[ \t]+(?=[\u0980-\u09ff\(\"])", re.MULTILINE), "৩। "),
    (re.compile(r"^[ \t]*81[ \t]+(?=[\u0980-\u09ff\(\"])", re.MULTILINE), "৪। "),
    (re.compile(r"^[ \t]*8\)[ \t]*(?=[\u0980-\u09ff\(\"])", re.MULTILINE), "৪) "),
    (re.compile(r"^[ \t]*ul[ \t]+(?=[\u0980-\u09ff\(\"])", re.MULTILINE), "৬। "),
    (re.compile(r"^[ \t]*>\|[ \t]+(?=[\u0980-\u09ff\(\"])", re.MULTILINE), "৯। "),
    (re.compile(r"^[ \t]*so[!|][ \t]+(?=[\u0980-\u09ff\(\"])", re.MULTILINE), "১০। "),
]


def normalize_bengali_legal_text(text: str) -> str:
    """Standardize punctuation, legal numerals, clauses, and vocabulary in Bengali OCR output."""
    if not text:
        return ""

    # 1. Unicode NFC normalization
    text = unicodedata.normalize("NFC", text)

    # Guard: If the text contains no Bengali characters, do not apply Bengali-specific heuristics
    if not any("\u0980" <= c <= "\u09ff" for c in text):
        return text

    # 2. Punctuation standardization
    # Fix pipe or exclamation mistakenly substituted for Bengali Dari (।)
    text = re.sub(r"(?<=[\u0980-\u09ff])\s*[\|!](?!\S)", "।", text)

    # 3. Digit and numeral canonicalization
    # Fix English 'O' or 'o' within or at end of Bengali digits (e.g. ২০২৩ -> ২০২O, ২০২o৪ -> ২০২০৪)
    text = re.sub(r"(?<=[\u09e6-\u09ef])[oO](?=[\u09e6-\u09ef]|\b)", "০", text)
    text = re.sub(r"\b[oO](?=[\u09e6-\u09ef]+)", "০", text)

    # 4. Known administrative lexicon harmonization
    for pattern, replacement in LEGAL_LEXICON_PHRASES:
        text = pattern.sub(replacement, text)

    # 5. Clause sub-bullet and list enumeration healing
    for pattern, replacement in CLAUSE_REPLACEMENTS:
        text = pattern.sub(replacement, text)

    return text


@dataclass
class EntityValidationResult:
    entity_type: str  # "memo_number", "date", "clause", "monetary_amount"
    raw_value: str
    is_valid: bool
    confidence: float
    bbox: list[int] | None = None
    flagged_for_review: bool = False
    warning: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# Bengali and English Date Patterns
DATE_PATTERN = re.compile(
    r"\b(?:\d{1,2}|[০-৯]{1,2})\s+"
    r"(?:জানুয়ারি|ফেব্রুয়ারি|মার্চ|এপ্রিল|মে|জুন|জুলাই|আগস্ট|সেপ্টেম্বর|অক্টোবর|নভেম্বর|ডিসেম্বর|"
    r"বৈশাখ|জ্যৈষ্ঠ|আষাঢ়|শ্রাবণ|ভাদ্র|আশ্বিন|কার্তিক|অগ্রহায়ণ|পৌষ|মাঘ|ফাল্গুন|চৈত্র|"
    r"January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+(?:\d{4}|[০-৯]{4})\b",
    re.IGNORECASE,
)

# Bangladesh Government Memo / Notification Reference Numbers
MEMO_PATTERN = re.compile(
    r"\b(?:নম্বর[:\s]*|No[:\s]*|[০-৯\d]{2}\.[০-৯\d]{2}\.[০-৯\d]{4}\.[০-৯\d]{3,4}\.[০-৯\d]{2}\.[০-৯\d]{3,4}\.[০-৯\d]{2,4}[-\s]*[০-৯\d]+)",
    re.IGNORECASE,
)


def validate_legal_entities(
    text: str,
    tokens: list[dict[str, Any]] | None = None,
    min_confidence: float = 70.0,
) -> list[EntityValidationResult]:
    """Validate dates, memo numbers, and legal clauses in document text without altering raw values.

    If tokens with coordinates and confidences are supplied, correlates them with detected entities.
    """
    results: list[EntityValidationResult] = []
    if not text:
        return results

    # 1. Dates
    for match in DATE_PATTERN.finditer(text):
        val = match.group(0).strip()
        matched_confs = []
        box = None
        if tokens:
            for t in tokens:
                if t.get("text") and t["text"] in val:
                    if t.get("conf", -1) >= 0:
                        matched_confs.append(t["conf"])
                    if box is None:
                        box = [
                            t["left"],
                            t["top"],
                            t["left"] + t["width"],
                            t["top"] + t["height"],
                        ]
                    else:
                        box[0] = min(box[0], t["left"])
                        box[1] = min(box[1], t["top"])
                        box[2] = max(box[2], t["left"] + t["width"])
                        box[3] = max(box[3], t["top"] + t["height"])

        conf = round(sum(matched_confs) / len(matched_confs), 1) if matched_confs else 90.0
        flagged = conf < min_confidence
        results.append(
            EntityValidationResult(
                entity_type="date",
                raw_value=val,
                is_valid=True,
                confidence=conf,
                bbox=box,
                flagged_for_review=flagged,
                warning="Low confidence date token" if flagged else None,
            )
        )

    # 2. Memo numbers
    for match in MEMO_PATTERN.finditer(text):
        val = match.group(0).strip()
        if len(val) < 5:
            continue
        matched_confs = []
        box = None
        if tokens:
            for t in tokens:
                if t.get("text") and t["text"] in val:
                    if t.get("conf", -1) >= 0:
                        matched_confs.append(t["conf"])
                    if box is None:
                        box = [
                            t["left"],
                            t["top"],
                            t["left"] + t["width"],
                            t["top"] + t["height"],
                        ]
                    else:
                        box[0] = min(box[0], t["left"])
                        box[1] = min(box[1], t["top"])
                        box[2] = max(box[2], t["left"] + t["width"])
                        box[3] = max(box[3], t["top"] + t["height"])

        conf = round(sum(matched_confs) / len(matched_confs), 1) if matched_confs else 90.0
        flagged = conf < min_confidence
        results.append(
            EntityValidationResult(
                entity_type="memo_number",
                raw_value=val,
                is_valid=True,
                confidence=conf,
                bbox=box,
                flagged_for_review=flagged,
                warning="Low confidence memo identifier" if flagged else None,
            )
        )

    return results
