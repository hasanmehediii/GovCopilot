"""Unit tests for Document Quality Assessment (DQA) and adaptive preprocessing."""

import pymupdf

from services.ingestion.quality_assessment import (
    assess_image_quality,
    preprocess_image_adaptive,
    stretch_contrast_grayscale,
)


def create_test_pixmap(width: int, height: int, fill: int = 255) -> pymupdf.Pixmap:
    samples = bytes([fill] * (width * height))
    return pymupdf.Pixmap(pymupdf.csGRAY, width, height, samples, False)


def create_synthetic_text_pixmap(width: int = 400, height: int = 200) -> pymupdf.Pixmap:
    """Create a high-contrast black-on-white synthetic text block."""
    samples = bytearray([255] * (width * height))
    # Draw horizontal text lines
    for line_y in range(30, height - 30, 25):
        for y in range(line_y, line_y + 8):
            for x in range(30, width - 30):
                # Simulate text character pulses
                if (x // 6) % 3 != 0:
                    samples[y * width + x] = 10
    return pymupdf.Pixmap(pymupdf.csGRAY, width, height, bytes(samples), False)


def create_faint_degraded_pixmap(width: int = 400, height: int = 200) -> pymupdf.Pixmap:
    """Create a low-contrast faint text image where darkest ink is washed out gray (P1 >= 70)."""
    samples = bytearray([245] * (width * height))
    for line_y in range(30, height - 30, 25):
        for y in range(line_y, line_y + 8):
            for x in range(30, width - 30):
                if (x // 6) % 3 != 0:
                    samples[y * width + x] = 170  # washed out light gray
    return pymupdf.Pixmap(pymupdf.csGRAY, width, height, bytes(samples), False)


def test_assess_image_quality_high_contrast():
    pix = create_synthetic_text_pixmap()
    qa = assess_image_quality(pix)
    assert qa.width == 400
    assert qa.height == 200
    assert qa.contrast_score > 0.5
    assert not qa.is_low_contrast
    assert qa.p1 < 50
    assert qa.recommended_strategy == "standard"


def test_assess_image_quality_faint_degraded():
    pix = create_faint_degraded_pixmap()
    qa = assess_image_quality(pix)
    assert qa.is_low_contrast
    assert qa.p1 >= 70
    assert qa.recommended_strategy == "contrast_boost"


def test_preprocess_adaptive_contrast_boost():
    pix = create_faint_degraded_pixmap()
    img_bytes = pix.tobytes("pnm")
    preprocessed_bytes, metadata = preprocess_image_adaptive(img_bytes)

    assert metadata["applied_strategy"] == "contrast_boost"
    assert metadata["modified"] is True
    assert "contrast_stretch_range" in metadata
    assert len(preprocessed_bytes) > 0

    # Ensure preprocessed image has improved contrast
    reassessed = assess_image_quality(preprocessed_bytes)
    assert reassessed.contrast_score > 0.6


def test_preprocess_adaptive_standard_preservation():
    pix = create_synthetic_text_pixmap()
    img_bytes = pix.tobytes("pnm")
    preprocessed_bytes, metadata = preprocess_image_adaptive(img_bytes)

    assert metadata["applied_strategy"] == "standard"
    assert metadata["modified"] is False
    assert len(preprocessed_bytes) > 0


def test_stretch_contrast_bounds():
    samples = bytes([50, 100, 150, 200, 250])
    stretched = stretch_contrast_grayscale(samples, p1=100, p99=200)
    assert stretched[0] == 0  # 50 clipped to min
    assert stretched[1] == 0  # 100 mapped to 0
    assert stretched[3] == 255  # 200 mapped to 255
    assert stretched[4] == 255  # 250 clipped to max


def test_invalid_input_type():
    assert assess_image_quality(12345) is None  # type: ignore
    assert assess_image_quality(b"corrupted_garbage_bytes") is None
