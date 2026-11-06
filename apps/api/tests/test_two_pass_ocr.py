"""Unit tests for detailed TSV parsing and two-pass OCR voting."""

from services.ingestion.tesseract_ocr import parse_tsv_detailed, two_pass_voting_ocr


def test_parse_tsv_detailed_returns_tokens_and_boxes():
    sample_tsv = (
        "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
        "5\t1\t1\t1\t1\t1\t100\t150\t80\t30\t92\tগণপ্রজাতন্ত্রী\n"
        "5\t1\t1\t1\t1\t2\t190\t150\t70\t30\t95\tবাংলাদেশ\n"
        "5\t1\t1\t1\t2\t1\t100\t190\t50\t25\t88\tসরকার\n"
    )
    result = parse_tsv_detailed(sample_tsv)
    assert result["text"] == "গণপ্রজাতন্ত্রী বাংলাদেশ\nসরকার"
    assert result["word_count"] == 3
    assert result["mean_confidence"] == round((92 + 95 + 88) / 3, 2)
    assert len(result["tokens"]) == 3
    first = result["tokens"][0]
    assert first["text"] == "গণপ্রজাতন্ত্রী"
    assert first["conf"] == 92.0
    assert first["left"] == 100
    assert first["top"] == 150
    assert first["width"] == 80
    assert first["height"] == 30


def test_two_pass_voting_fast_path(monkeypatch):
    calls = []

    def mock_recognize(image, *args, **kwargs):
        psm = kwargs.get("psm", 3)
        calls.append(psm)
        return {
            "text": "উচ্চ মানের নথি",
            "mean_confidence": 92.5,
            "word_count": 3,
            "tokens": [],
        }

    monkeypatch.setattr("services.ingestion.tesseract_ocr.recognize_image", mock_recognize)

    result = two_pass_voting_ocr(b"dummy_image", language="ben", confidence_threshold=80.0)
    assert calls == [3]  # Only Pass 1 (PSM 3) should be invoked
    assert result["voting_applied"] is False
    assert result["selected_pass"] == 1
    assert result["mean_confidence"] == 92.5


def test_two_pass_voting_selects_pass2_when_better(monkeypatch):
    calls = []

    def mock_recognize(image, *args, **kwargs):
        psm = kwargs.get("psm", 3)
        calls.append(psm)
        if psm == 3:
            return {
                "text": "ত্রুটিপূর্ণ লেখা",
                "mean_confidence": 55.0,
                "word_count": 2,
                "tokens": [],
            }
        else:
            return {
                "text": "সঠিক রূপান্তরিত লেখা",
                "mean_confidence": 88.0,
                "word_count": 3,
                "tokens": [],
            }

    monkeypatch.setattr("services.ingestion.tesseract_ocr.recognize_image", mock_recognize)

    result = two_pass_voting_ocr(b"dummy_image", language="ben", confidence_threshold=80.0)
    assert calls == [3, 6]  # Both Pass 1 and Pass 2 invoked
    assert result["voting_applied"] is True
    assert result["selected_pass"] == 2
    assert result["text"] == "সঠিক রূপান্তরিত লেখা"
    assert result["pass1_confidence"] == 55.0
    assert result["pass2_confidence"] == 88.0
