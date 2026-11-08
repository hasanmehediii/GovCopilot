"""Stamp and signature detection and isolation for Bangladesh government documents."""

import re
from dataclasses import asdict, dataclass
from typing import Any

import pymupdf

SIGNOFF_TITLES_BN = [
    r"\(?স্বাক্ষরিত\)?",
    r"(?:সিনিয়র\s+)?সচিব",
    r"অতিরিক্ত\s+সচিব",
    r"যুগ্মসচিব",
    r"উপসচিব",
    r"(?:সিনিয়র\s+)?সহকারী\s+সচিব",
    r"মহাপরিচালক",
    r"(?:উপ|সহকারী\s+)?পরিচালক",
    r"(?:অতিরিক্ত\s+)?বিভাগীয়\s+কমিশনার",
    r"(?:অতিরিক্ত\s+)?জেলা\s+প্রশাসক",
    r"উপজেলা\s+নির্বাহী\s+কর্মকর্তা",
    r"সহকারী\s+কমিশনার\s*\(\s*ভূমি\s*\)",
    r"পুলিশ\s+সুপার",
    r"পুলিশ\s+কমিশনার",
]

SIGNOFF_TITLES_EN = [
    r"\(?signed\)?",
    r"(?:senior\s+)?secretary",
    r"additional\s+secretary",
    r"joint\s+secretary",
    r"deputy\s+secretary",
    r"(?:senior\s+)?assistant\s+secretary",
    r"director\s+general",
    r"(?:deputy\s+|assistant\s+)?director",
    r"(?:additional\s+)?divisional\s+commissioner",
    r"(?:additional\s+)?deputy\s+commissioner",
    r"upazila\s+nirbahi\s+officer",
    r"superintendent\s+of\s+police",
    r"police\s+commissioner",
]

SIGNOFF_RE = re.compile(
    "|".join(SIGNOFF_TITLES_BN + SIGNOFF_TITLES_EN),
    re.IGNORECASE,
)

# Common OCR noise artifacts produced when Tesseract tries to read cursive signatures
SIGNATURE_NOISE_RE = re.compile(
    r"^([~`!@#\$%\^&\*\(\)_\+\-=\[\]\{\};:'\"\\\|,\.<>\/\?]+|[a-zA-Z]{1,3}|[০-৯]{1,2})$"
)


@dataclass
class StampDetection:
    bbox: list[float]  # [x0, y0, x1, y1]
    color: str  # "blue_violet", "red", "green", "monochrome"
    confidence: float
    description: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SignatureDetection:
    bbox: list[float]  # [x0, y0, x1, y1]
    signoff_title: str
    has_scribble: bool
    confidence: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def detect_colored_stamps(page: pymupdf.Page, dpi: int = 150) -> list[StampDetection]:
    """Detect official ink stamps (blue, violet, red, green) via RGB saturation clustering."""
    if page.rect.width * page.rect.height * (dpi / 72) ** 2 > 25_000_000:
        raise ValueError("Page exceeds the 25-megapixel rendering limit.")
    try:
        pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
    except Exception:
        return []

    samples = pix.samples
    width, height = pix.width, pix.height
    scale = 72.0 / dpi

    # Ultra-fast downsampled scan (step by 4 pixels)
    step = 4
    colored_points = []
    color_types: dict[str, int] = {"blue_violet": 0, "red": 0, "green": 0}

    for y in range(0, height, step):
        row_offset = y * width * 3
        for x in range(0, width, step):
            idx = row_offset + x * 3
            r = samples[idx]
            g = samples[idx + 1]
            b = samples[idx + 2]
            mx = max(r, g, b)
            mn = min(r, g, b)
            diff = mx - mn

            # Colored ink has significant saturation and is neither paper-white nor dark black
            if mx > 45 and diff > 35:
                colored_points.append((x, y))
                if b > r + 15 and b > g + 10:
                    color_types["blue_violet"] += 1
                elif r > g + 25 and r > b + 25:
                    color_types["red"] += 1
                elif g > r + 15 and g > b + 15:
                    color_types["green"] += 1

    if len(colored_points) < 15:
        return []

    # Find dominant ink color
    dominant_color = max(color_types, key=color_types.get)
    if color_types[dominant_color] < 10:
        return []

    # Cluster colored points into bounding boxes
    xs = [p[0] for p in colored_points]
    ys = [p[1] for p in colored_points]

    # Convert back to PDF coordinates
    x0 = min(xs) * scale
    y0 = min(ys) * scale
    x1 = max(xs) * scale
    y1 = max(ys) * scale

    box_w = x1 - x0
    box_h = y1 - y0

    # Government stamps typically range between 25pt and 200pt in dimensions
    if 20 <= box_w <= 300 and 20 <= box_h <= 300:
        return [
            StampDetection(
                bbox=[round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)],
                color=dominant_color,
                confidence=min(0.95, round(len(colored_points) / 50.0, 2)),
                description=f"Official {dominant_color.replace('_', '/')} ink seal/stamp",
            )
        ]

    return []


def detect_signatures_from_text_or_tsv(
    page: pymupdf.Page,
    tsv_tokens: list[dict] | None = None,
) -> list[SignatureDetection]:
    """Identify signature blocks near authorization sign-offs (সচিব, উপসচিব, Director, etc.)."""
    detections: list[SignatureDetection] = []
    page_rect = page.rect
    page_w, page_h = page_rect.width, page_rect.height

    # 1. Search native text blocks first
    blocks = page.get_text("blocks")
    for block in blocks:
        # block: (x0, y0, x1, y1, text, block_no, block_type)
        bx0, by0, bx1, by1, btext = block[:5]
        # Sign-off signatures almost always reside in the lower half or right half of the page
        if by0 < 0.3 * page_h:
            continue

        match = SIGNOFF_RE.search(btext)
        if match:
            signoff_title = match.group(0).strip()
            # Signature zone is typically directly above the title line
            sig_y0 = max(0.0, by0 - 80)
            sig_y1 = by0
            sig_x0 = max(0.0, bx0 - 30)
            sig_x1 = min(page_w, bx1 + 30)

            # Check if there is a scribble or low-confidence artifact in this zone
            has_scribble = False
            if tsv_tokens:
                for tok in tsv_tokens:
                    # Token bbox is in pixels or pt depending on caller
                    tx = tok.get("left", 0)
                    ty = tok.get("top", 0)
                    conf = tok.get("conf", 100)
                    if sig_x0 <= tx <= sig_x1 and sig_y0 <= ty <= sig_y1:
                        if conf < 60:
                            has_scribble = True
                            break

            detections.append(
                SignatureDetection(
                    bbox=[round(sig_x0, 1), round(sig_y0, 1), round(sig_x1, 1), round(sig_y1, 1)],
                    signoff_title=signoff_title,
                    has_scribble=has_scribble,
                    confidence=0.90 if has_scribble else 0.75,
                )
            )

    return detections


def filter_signature_noise_tokens(
    tokens: list[dict],
    signatures: list[SignatureDetection],
    pixel_to_pt_scale: float = 72.0 / 300.0,
) -> list[dict]:
    """Filter out OCR gibberish produced by cursive strokes inside signature bounding boxes."""
    if not signatures or not tokens:
        return tokens

    cleaned = []
    for tok in tokens:
        tx = tok.get("left", 0) * pixel_to_pt_scale
        ty = tok.get("top", 0) * pixel_to_pt_scale
        text = (tok.get("text") or "").strip()
        conf = float(tok.get("conf", 100))

        is_noise = False
        for sig in signatures:
            sx0, sy0, sx1, sy1 = sig.bbox
            # If the token falls inside a detected signature zone
            if sx0 <= tx <= sx1 and sy0 <= ty <= sy1:
                # If low confidence or matches signature noise pattern
                if conf < 55 or SIGNATURE_NOISE_RE.match(text):
                    is_noise = True
                    break

        if not is_noise:
            cleaned.append(tok)

    return cleaned


def analyze_page_stamps_and_signatures(
    page: pymupdf.Page,
    tsv_tokens: list[dict] | None = None,
    dpi: int = 150,
) -> dict[str, Any]:
    """Produce comprehensive stamp and signature metadata for a page."""
    stamps = detect_colored_stamps(page, dpi=dpi)
    signatures = detect_signatures_from_text_or_tsv(page, tsv_tokens=tsv_tokens)

    return {
        "has_stamp": len(stamps) > 0,
        "stamp_count": len(stamps),
        "stamps": [s.to_dict() for s in stamps],
        "has_signature": len(signatures) > 0,
        "signature_count": len(signatures),
        "signatures": [s.to_dict() for s in signatures],
    }
