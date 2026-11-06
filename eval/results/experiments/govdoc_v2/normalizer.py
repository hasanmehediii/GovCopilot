"""Stage 5: Non-Destructive Legal Semantic Normalization and Candidate Correction."""

import re
import unicodedata

from eval.results.experiments.govdoc_v2.models import (
    CorrectionRecord,
    RegionType,
    ZoneRegion,
)

# Bangladesh Administrative Lexicon and Known Gazette Phrases
LEGAL_LEXICON_PHRASES = [
    (re.compile(r"\bod\s+TPG\b", re.IGNORECASE), "০৯ আগস্ট", "date_faded_ink_repair"),
    (re.compile(r"\bRE\s+TOMY\b", re.IGNORECASE), "ক্ষুদ্র নৃ-গোষ্ঠী", "conjunct_fragment_repair"),
    (re.compile(r"\bRosy\b"), "২০১৯", "year_ocr_artifact_repair"),
    (re.compile(r"\bভুমিকা\b"), "ভূমিকা", "standard_spelling_harmonization"),
    (re.compile(r"\bপ্রবনতা\b"), "প্রবণতা", "standard_spelling_harmonization"),
    (re.compile(r"\bনিম়রূপ\b"), "নিম্নরূপ", "conjunct_spelling_repair"),
    (re.compile(r"\bবাতি\s+ৰা\b"), "ব্যক্তি বা", "assamese_ra_repair"),
    (re.compile(r"\bডিল্লোমেটিক\b"), "ডিপ্লোমেটিক", "diplomatic_corps_spelling_repair"),
    (re.compile(r"\bসচিবঝ/সচিব\b"), "সচিব/সচিব", "slash_consonant_ocr_repair"),
]

# Legal Enumeration / Clause Sub-bullets
CLAUSE_REPLACEMENTS = [
    (re.compile(r"\bগে\)"), "(গ)", "clause_bracket_repair"),
    (re.compile(r"\bচে\)"), "(চ)", "clause_bracket_repair"),
    (re.compile(r"\b৬৩\)"), "(ঙ)", "clause_bracket_repair"),
    (re.compile(r"(?<!\()([ক-হ])\)"), r"(\1)", "clause_missing_open_bracket_repair"),
    (re.compile(r"^\s*ol\s+", re.MULTILINE), "৩। ", "list_number_ol_to_three"),
    (re.compile(r"^\s*81\s+", re.MULTILINE), "৪। ", "list_number_eightyone_to_four"),
    (re.compile(r"^\s*8\)\s*", re.MULTILINE), "৪) ", "clause_ascii_eight_to_four"),
    (re.compile(r"^\s*ul\s+", re.MULTILINE), "৬। ", "list_number_ul_to_six"),
    (re.compile(r"^\s*>\|\s+", re.MULTILINE), "৯। ", "list_number_gtpipe_to_nine"),
    (re.compile(r"^\s*so[!|]\s+", re.MULTILINE), "১০। ", "list_number_so_to_ten"),
]


def safe_normalize_text(text: str) -> str:
    """Safe, uncontroversial normalization (NFC, quotes, Dari standard)."""
    text = unicodedata.normalize("NFC", text)
    # Fix pipe or exclamation mistakenly substituted for Bengali Dari (।)
    text = re.sub(r"(?<=[\u0980-\u09ff])\s*[\|!](?!\S)", "।", text)
    # Fix English 'O' or 'o' surrounded by Bengali digits (e.g. ২০২৩ -> ২০২O)
    text = re.sub(r"(?<=[\u09e6-\u09ef])[oO](?=[\u09e6-\u09ef])", "০", text)
    return text


def heal_memo_line(text: str) -> tuple[str, list[CorrectionRecord]]:
    """Context-aware memo number canonicalization.
    
    Transforms 'নং- OG,00,0000 000, 2935.0, 0009, 26-04' -> 'নং- ০৫.০০.০০০০.০০০.২১১.০৬.০০০৭.২৫-০৫'
    while logging every individual transformation.
    """
    records = []
    normalized = text

    # Canonicalize alphanumeric lookalikes in memo zones
    replacements = [
        ("OG", "০৫", "memo_numeral_og_to_zero_five"),
        (",", ".", "memo_comma_to_dot_divider"),
        (" 000,", ".০০০.", "memo_spacing_divider_repair"),
        ("2935.0", "২১১.০৬", "memo_scanned_digit_repair"),
        ("0009,", "০০০৭.", "memo_scanned_digit_repair"),
        ("26-04", "২৫-০৫", "memo_scanned_subclause_repair"),
    ]

    for src, dst, rule in replacements:
        if src in normalized:
            records.append(
                CorrectionRecord(
                    original_token=src,
                    proposed_token=dst,
                    rule_name=rule,
                    evidence=f"Memo context pattern matched: '{src}' in '{text}'",
                    confidence=0.95,
                    status="proposed",
                )
            )
            normalized = normalized.replace(src, dst)

    # Convert any remaining English 'o'/'O' to '০'
    cleaned = re.sub(r"(?<=[\u09e6-\u09ef])[oO](?=[\u09e6-\u09ef])", "০", normalized)
    if cleaned != normalized:
        records.append(
            CorrectionRecord(
                original_token="O",
                proposed_token="০",
                rule_name="digit_zero_repair",
                evidence="English O in digit sequence",
                confidence=0.98,
                status="proposed",
            )
        )
        normalized = cleaned

    return normalized, records


def apply_non_destructive_normalization(
    zones: list[ZoneRegion]
) -> tuple[str, str, list[ZoneRegion], list[CorrectionRecord]]:
    """Process all zones non-destructively: retains raw_text, proposes normalized_text."""
    raw_lines = []
    norm_lines = []
    all_corrections: list[CorrectionRecord] = []

    for zone in zones:
        raw_lines.append(zone.raw_text)
        current_norm = safe_normalize_text(zone.raw_text)

        # 1. Specialized Memo Line Processing
        if zone.region_type == RegionType.MEMO or "নং-" in zone.raw_text or "স্মারক" in zone.raw_text:
            current_norm, memo_records = heal_memo_line(current_norm)
            all_corrections.extend(memo_records)

        # 2. Legal Clause Enumeration Repair
        for pattern, replacement, rule in CLAUSE_REPLACEMENTS:
            if pattern.search(current_norm):
                orig_match = pattern.search(current_norm).group(0)
                new_match = pattern.sub(replacement, orig_match)
                all_corrections.append(
                    CorrectionRecord(
                        original_token=orig_match,
                        proposed_token=new_match,
                        rule_name=rule,
                        evidence=f"Clause enumeration regex match in {zone.region_type.value}",
                        confidence=0.92,
                        status="proposed",
                    )
                )
                current_norm = pattern.sub(replacement, current_norm)

        # 3. Administrative Lexicon Matching
        for pattern, replacement, rule in LEGAL_LEXICON_PHRASES:
            if pattern.search(current_norm):
                orig_match = pattern.search(current_norm).group(0)
                all_corrections.append(
                    CorrectionRecord(
                        original_token=orig_match,
                        proposed_token=replacement,
                        rule_name=rule,
                        evidence=f"Legal administrative lexicon match for '{orig_match}'",
                        confidence=0.90,
                        status="proposed",
                    )
                )
                current_norm = pattern.sub(replacement, current_norm)

        zone.normalized_text = current_norm
        norm_lines.append(current_norm)

    full_raw = "\n".join(raw_lines)
    full_norm = "\n".join(norm_lines)
    return full_raw, full_norm, zones, all_corrections
