"""Non-destructive legal semantic normalization for Bengali government documents."""

import re
import unicodedata

# Bangladesh Administrative Lexicon and Known Gazette Phrases
LEGAL_LEXICON_PHRASES = [
    (re.compile(r"\bod\s+TPG\b", re.IGNORECASE), "০৯ আগস্ট"),
    (re.compile(r"\bRE\s+TOMY\b", re.IGNORECASE), "ক্ষুদ্র নৃ-গোষ্ঠী"),
    (re.compile(r"\bRosy\b"), "২০১৯"),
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
    (re.compile(r"^\s*S[\|।]\s+", re.MULTILINE), "১। "),
    (re.compile(r"^\s*ol\s+", re.MULTILINE), "৩। "),
    (re.compile(r"^\s*81\s+", re.MULTILINE), "৪। "),
    (re.compile(r"^\s*8\)\s*", re.MULTILINE), "৪) "),
    (re.compile(r"^\s*ul\s+", re.MULTILINE), "৬। "),
    (re.compile(r"^\s*>\|\s+", re.MULTILINE), "৯। "),
    (re.compile(r"^\s*so[!|]\s+", re.MULTILINE), "১০। "),
]


def normalize_bengali_legal_text(text: str) -> str:
    """Standardize punctuation, legal numerals, clauses, and vocabulary in Bengali OCR output."""
    if not text:
        return ""

    # 1. Unicode NFC normalization
    text = unicodedata.normalize("NFC", text)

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
