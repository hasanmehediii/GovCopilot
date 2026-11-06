"""Stage 3: Document Layout Analysis and Zone Segmentation."""

import re

from eval.results.experiments.govdoc_v2.models import RegionType, WordToken, ZoneRegion

MEMO_PATTERNS = [
    re.compile(r"^\s*(নং|স্মারক|নম্বর)\s*[-:]", re.IGNORECASE),
    re.compile(r"\b(স্মারক\s*নং|নথি\s*নং)\b"),
]
DATE_PATTERNS = [
    re.compile(r"^\s*তারিখ\s*[:]", re.IGNORECASE),
    re.compile(r"\b(মাঘ|ফাল্গুন|চৈত্র|বৈশাখ|জ্যৈষ্ঠ|আষাঢ়|শ্রাবণ|ভাদ্র|আশ্বিন|কার্তিক|অগ্রহায়ণ|পৌষ|জানুয়ারি|ফেব্রুয়ারি|মার্চ|এপ্রিল|মে|জুন|জুলাই|আগস্ট|সেপ্টেম্বর|অক্টোবর|নভেম্বর|ডিসেম্বর)\b"),
]
CLAUSE_PATTERNS = [
    re.compile(r"^\s*(\([ক-হ0-9]\)|[১-৯][০-৯]*[.)]|\d+[.)])"),
    re.compile(r"^\s*[১-৯][.][০-৯]+\s+[^\s]+"),
]
MINISTRY_PATTERNS = [
    re.compile(r"(বাংলাদেশ সরকার|মন্ত্রণালয়|বিভাগ|অধিদপ্তর|পরিদপ্তর|কমিশন|ইউনিট|সচিবালয়)"),
]


def classify_line_zone(line_text: str, line_y: float, page_height: float) -> RegionType:
    """Classify a single line into a functional administrative region."""
    rel_y = line_y / max(page_height, 1)

    # 1. Header & Ministry zone (Typically top 20% of page)
    if rel_y < 0.22:
        if any(p.search(line_text) for p in MINISTRY_PATTERNS):
            return RegionType.MINISTRY
        return RegionType.HEADER

    # 2. Memo line zone
    if any(p.search(line_text) for p in MEMO_PATTERNS):
        return RegionType.MEMO

    # 3. Date line zone
    if any(p.search(line_text) for p in DATE_PATTERNS) and rel_y < 0.40:
        return RegionType.DATE

    # 4. Subject line
    if "বিষয়:" in line_text or "বিষয়:" in line_text:
        return RegionType.SUBJECT

    # 5. Clause enumeration
    if any(p.search(line_text) for p in CLAUSE_PATTERNS):
        return RegionType.CLAUSE

    # 6. Signature / Footer (Bottom 25% of page)
    sig_keywords = ("স্বাক্ষরিত", "সচিব", "যুগ্মসচিব", "উপসচিব")
    if rel_y > 0.78 and any(kw in line_text for kw in sig_keywords):
        return RegionType.SIGNATURE
    if rel_y > 0.92:
        return RegionType.FOOTER

    return RegionType.BODY


def segment_tsv_into_zones(
    words: list[dict], page_width: int, page_height: int
) -> list[ZoneRegion]:
    """Group Tesseract word tokens into functional administrative zones."""
    if not words:
        return []

    # Group words by block_num, par_num, and line_num
    lines_dict: dict[tuple[int, int, int], list[dict]] = {}
    for w in words:
        key = (w["block_num"], w["par_num"], w["line_num"])
        lines_dict.setdefault(key, []).append(w)

    zones: list[ZoneRegion] = []
    reading_order = 1

    for key in sorted(lines_dict.keys()):
        line_words = sorted(lines_dict[key], key=lambda item: item["left"])
        line_text = " ".join(item["text"] for item in line_words).strip()
        if not line_text:
            continue

        min_x = min(item["left"] for item in line_words)
        min_y = min(item["top"] for item in line_words)
        max_x = max(item["left"] + item["width"] for item in line_words)
        max_y = max(item["top"] + item["height"] for item in line_words)

        region_type = classify_line_zone(line_text, min_y, page_height)

        tokens = [
            WordToken(
                text=w["text"],
                raw_text=w["text"],
                bbox=[w["left"], w["top"], w["left"] + w["width"], w["top"] + w["height"]],
                confidence=float(w["conf"]),
                line_num=w["line_num"],
                block_num=w["block_num"],
                par_num=w["par_num"],
            )
            for w in line_words
        ]

        mean_conf = sum(t.confidence for t in tokens) / len(tokens) if tokens else 0.0

        zones.append(
            ZoneRegion(
                region_type=region_type,
                bbox=[min_x, min_y, max_x, max_y],
                reading_order=reading_order,
                raw_text=line_text,
                normalized_text=line_text,
                tokens=tokens,
                confidence=round(mean_conf, 2),
            )
        )
        reading_order += 1

    return zones
