"""Non-destructive legal semantic normalization for Bengali government documents."""

import re
import unicodedata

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
    (re.compile(r"\bগে\)"), "(গ)"),
    (re.compile(r"\bচে\)"), "(চ)"),
    (re.compile(r"\b৬৩\)"), "(ঙ)"),
    (re.compile(r"(?<!\()([ক-হ])\)"), r"(\1)"),
    (re.compile(r"^\s*S[\|।]\s+(?=[\u0980-\u09ff\(\"])", re.MULTILINE), "১। "),
    (re.compile(r"^\s*ol\s+(?=[\u0980-\u09ff\(\"])", re.MULTILINE), "৩। "),
    (re.compile(r"^\s*81\s+(?=[\u0980-\u09ff\(\"])", re.MULTILINE), "৪। "),
    (re.compile(r"^\s*8\)\s*(?=[\u0980-\u09ff\(\"])", re.MULTILINE), "৪) "),
    (re.compile(r"^\s*ul\s+(?=[\u0980-\u09ff\(\"])", re.MULTILINE), "৬। "),
    (re.compile(r"^\s*>\|\s+(?=[\u0980-\u09ff\(\"])", re.MULTILINE), "৯। "),
    (re.compile(r"^\s*so[!|]\s+(?=[\u0980-\u09ff\(\"])", re.MULTILINE), "১০। "),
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
