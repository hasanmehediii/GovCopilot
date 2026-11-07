"""Region-Level Script Detection and Reading Block Routing for GovDoc-BN.

Detects individual text regions/blocks rather than classifying only entire pages.
Classifies regions into:
  - 'bn': Pure or predominant Bengali text
  - 'en': Pure or predominant English text
  - 'mixed': Bengali-English mixed blocks
  - 'legacy_bijoy': Legacy Bijoy/ANSI-encoded blocks masquerading as ASCII
  - 'table': Tabular data regions
  - 'non_text': Stamps, signatures, logos, or non-text graphical elements
"""

from dataclasses import asdict, dataclass, field
from typing import Any

from services.ingestion.ocr_pipeline import broken_bengali_sequences, is_bijoy_like


@dataclass
class RegionBlock:
    block_id: int | str
    bbox: list[int]  # [x0, y0, x1, y1]
    text: str
    script: str  # "bn", "en", "mixed", "legacy_bijoy", "table", "non_text"
    confidence: float = 100.0
    is_table: bool = False
    is_stamp_or_sig: bool = False
    tokens: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def classify_region_script(
    text: str,
    is_table: bool = False,
    is_stamp_or_sig: bool = False,
) -> str:
    """Classify the script of an individual text region without misclassifying English IDs."""
    if is_stamp_or_sig:
        return "non_text"
    if is_table:
        return "table"

    clean = text.strip()
    if not clean:
        return "non_text"

    if is_bijoy_like(clean) or broken_bengali_sequences(clean) >= 2:
        return "legacy_bijoy"

    bn_chars = sum(1 for c in clean if "\u0980" <= c <= "\u09ff" and c.isalpha())
    en_chars = sum(1 for c in clean if "a" <= c.lower() <= "z")
    total_alpha = bn_chars + en_chars

    # If region is mostly numbers or punctuation (e.g. memo number or date)
    if total_alpha == 0:
        # Check if digits are Bengali
        bn_digits = sum(1 for c in clean if "\u09e6" <= c <= "\u09ef")
        en_digits = sum(1 for c in clean if "0" <= c <= "9")
        if bn_digits > en_digits:
            return "bn"
        if en_digits > bn_digits:
            return "en"
        return "mixed"

    # Avoid misclassifying English identifiers (e.g. MoPA, GOB, circular ref) inside Bengali
    if bn_chars / total_alpha >= 0.65:
        return "bn"

    if en_chars / total_alpha >= 0.85 and bn_chars == 0:
        return "en"

    if en_chars / total_alpha >= 0.70 and bn_chars / total_alpha < 0.20:
        return "en"

    return "mixed"


def segment_page_into_regions(
    tokens: list[dict[str, Any]],
    tables: list[Any] | None = None,
    stamps: list[Any] | None = None,
    signatures: list[Any] | None = None,
) -> list[RegionBlock]:
    """Segment page OCR tokens into structured, script-classified reading regions."""
    # Group tokens by (block_num, par_num)
    block_map: dict[tuple, list[dict[str, Any]]] = {}
    for tok in tokens:
        key = tok.get("line_key", (1, 1, 1))
        # Group by block_num and par_num
        bp_key = (key[0], key[1])
        block_map.setdefault(bp_key, []).append(tok)

    region_blocks: list[RegionBlock] = []

    for b_idx, (bp_key, b_tokens) in enumerate(sorted(block_map.items()), 1):
        texts = [t["text"] for t in b_tokens if t.get("text")]
        raw_text = " ".join(texts)
        if not raw_text.strip():
            continue

        confs = [t["conf"] for t in b_tokens if t.get("conf", -1) >= 0]
        mean_conf = round(sum(confs) / len(confs), 2) if confs else 0.0

        # Compute bounding box
        x0 = min(t.get("left", 0) for t in b_tokens)
        y0 = min(t.get("top", 0) for t in b_tokens)
        x1 = max(t.get("left", 0) + t.get("width", 0) for t in b_tokens)
        y1 = max(t.get("top", 0) + t.get("height", 0) for t in b_tokens)
        bbox = [x0, y0, x1, y1]

        # Check table collision
        is_table = False
        if tables:
            for tab in tables:
                t_box = tab.bbox if hasattr(tab, "bbox") else tab.get("bbox")
                if t_box:
                    # Check box overlap
                    if not (x1 < t_box[0] or x0 > t_box[2] or y1 < t_box[1] or y0 > t_box[3]):
                        is_table = True
                        break

        # Check stamp/signature collision
        is_stamp_or_sig = False
        if stamps:
            for s in stamps:
                s_box = s.bbox if hasattr(s, "bbox") else s.get("bbox")
                if s_box and not (
                    x1 < s_box[0] or x0 > s_box[2] or y1 < s_box[1] or y0 > s_box[3]
                ):
                    is_stamp_or_sig = True
                    break
        if signatures:
            for sig in signatures:
                sig_box = sig.bbox if hasattr(sig, "bbox") else sig.get("bbox")
                if sig_box and not (
                    x1 < sig_box[0] or x0 > sig_box[2] or y1 < sig_box[1] or y0 > sig_box[3]
                ):
                    is_stamp_or_sig = True
                    break

        script = classify_region_script(
            raw_text,
            is_table=is_table,
            is_stamp_or_sig=is_stamp_or_sig,
        )

        region_blocks.append(
            RegionBlock(
                block_id=b_idx,
                bbox=bbox,
                text=raw_text,
                script=script,
                confidence=mean_conf,
                is_table=is_table,
                is_stamp_or_sig=is_stamp_or_sig,
                tokens=b_tokens,
            )
        )

    return region_blocks
