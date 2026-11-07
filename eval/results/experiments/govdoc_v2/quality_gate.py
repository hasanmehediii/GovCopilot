"""Stage 6: Evidence-Gated Quality Assurance & Verification."""

from eval.results.experiments.govdoc_v2.models import (
    CorrectionRecord,
    QualityState,
    ZoneRegion,
)
from services.ingestion.ocr_pipeline import broken_bengali_sequences


def evaluate_quality_gate(
    raw_text: str,
    normalized_text: str,
    zones: list[ZoneRegion],
    corrections: list[CorrectionRecord],
    mean_confidence: float,
) -> tuple[QualityState, list[str]]:
    """Determine document quality state based on multiple empirical criteria."""
    reasons = []

    if not raw_text.strip():
        return QualityState.RED, ["Empty extracted text"]

    broken_count = broken_bengali_sequences(normalized_text)

    # Critical failures -> RED
    if len(raw_text.strip()) < 30:
        reasons.append(f"Severely short extracted text ({len(raw_text)} chars)")
        return QualityState.RED, reasons

    if broken_count > 6:
        reasons.append(f"Excessive broken Bengali sequences ({broken_count})")
        return QualityState.RED, reasons

    if mean_confidence < 60.0:
        reasons.append(f"Extremely low OCR confidence ({mean_confidence:.1f}%)")
        return QualityState.RED, reasons

    # Warnings requiring human verification -> YELLOW
    is_yellow = False

    if corrections:
        reasons.append(
            f"{len(corrections)} semantic legal corrections proposed (awaiting sign-off)"
        )
        is_yellow = True

    if broken_count > 0:
        reasons.append(f"Minor broken sequences present ({broken_count})")
        is_yellow = True

    if mean_confidence < 88.0:
        reasons.append(f"Sub-optimal OCR confidence ({mean_confidence:.1f}% < 88%)")
        is_yellow = True

    if any(z.confidence < 70.0 for z in zones):
        reasons.append("One or more individual zones have confidence < 70%")
        is_yellow = True

    if is_yellow:
        return QualityState.YELLOW, reasons

    # All criteria passed -> GREEN
    reasons.append(
        "All quality metrics satisfied: 0 broken sequences, high confidence, no ambiguities"
    )
    return QualityState.GREEN, reasons
