"""Unit tests for stamp and signature detection in government documents."""

import pymupdf

from services.ingestion.stamp_signature_detector import (
    SignatureDetection,
    analyze_page_stamps_and_signatures,
    detect_signatures_from_text_or_tsv,
    filter_signature_noise_tokens,
)


def test_signature_detection_finds_official_signoffs():
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    # Add body text
    page.insert_text((50, 100), "Bangladesh Secretariat, Dhaka. Administrative Order.", fontsize=14)
    # Add authorization signoff in bottom right
    page.insert_text((350, 600), "(Signed)\nDeputy Secretary\nPhone: 9551123", fontsize=12)

    detections = detect_signatures_from_text_or_tsv(page)
    assert len(detections) >= 1
    titles = [d.signoff_title.lower() for d in detections]
    assert any("deputy secretary" in t or "signed" in t for t in titles)
    # Signature box should be directly above the title
    first = detections[0]
    assert first.bbox[1] < 600  # y0 is above the signoff y position
    doc.close()


def test_signature_detection_ignores_top_header_titles():
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    # Title at the very top (e.g., "সচিবের কার্যালয়") should not be classified
    # as an authorization signature zone.
    page.insert_text((200, 50), "সচিবের কার্যালয়", fontsize=14)

    detections = detect_signatures_from_text_or_tsv(page)
    assert len(detections) == 0
    doc.close()


def test_filter_signature_noise_tokens():
    sig = SignatureDetection(
        bbox=[300, 500, 450, 580],
        signoff_title="উপসচিব",
        has_scribble=True,
        confidence=0.9,
    )
    tokens = [
        # Normal body token outside signature box
        {"text": "আদেশ", "conf": "95", "left": 100 * (300 / 72), "top": 200 * (300 / 72)},
        # Low confidence scribble noise inside signature box
        {"text": "Om", "conf": "35", "left": 350 * (300 / 72), "top": 540 * (300 / 72)},
        # Symbol noise inside signature box
        {"text": "~~~", "conf": "50", "left": 380 * (300 / 72), "top": 550 * (300 / 72)},
        # Sign-off title text inside/near box with high confidence
        {"text": "উপসচিব", "conf": "92", "left": 350 * (300 / 72), "top": 600 * (300 / 72)},
    ]

    filtered = filter_signature_noise_tokens(tokens, [sig])
    texts = [t["text"] for t in filtered]
    assert "আদেশ" in texts
    assert "উপসচিব" in texts
    assert "Om" not in texts
    assert "~~~" not in texts


def test_analyze_page_stamps_and_signatures_structure():
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((350, 700), "Deputy Secretary\nMinistry of Public Administration", fontsize=12)

    meta = analyze_page_stamps_and_signatures(page)
    assert "has_stamp" in meta
    assert "has_signature" in meta
    assert "stamps" in meta
    assert "signatures" in meta
    assert meta["has_signature"] is True
    assert len(meta["signatures"]) >= 1
    assert "Deputy Secretary" in meta["signatures"][0]["signoff_title"]
    doc.close()


def test_detect_colored_stamps_rejects_oversized_page():
    # Issue #55: Oversized page (>25 megapixels) raises ValueError to prevent DoS
    import pytest

    from services.ingestion.stamp_signature_detector import detect_colored_stamps

    doc = pymupdf.open()
    # 5000 x 5000 pt at 150 dpi is (5000 * 150/72)^2 = ~108 megapixels > 25 megapixels
    page = doc.new_page(width=5000, height=5000)
    with pytest.raises(ValueError, match="25-megapixel"):
        detect_colored_stamps(page, dpi=150)
    doc.close()
