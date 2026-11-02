"""OCR fallback boundaries plus a real local Tesseract smoke test."""

import shutil

import pymupdf
import pytest

import services.ingestion.ocr_pipeline as pipeline
from services.ingestion.tesseract_ocr import parse_tsv, recognize_page


def make_pdf(path, blank_second=False):
    with pymupdf.open() as doc:
        doc.new_page().insert_text(
            (72, 100), "Synthetic document text long enough for native extraction.", fontsize=18
        )
        if blank_second:
            doc.new_page()
        doc.save(path)


def recognized(text="বাংলা পরীক্ষার নথি। সরকারি নির্দেশিকা পড়ার পরীক্ষা।"):
    return {"text": text, "mean_confidence": 90, "word_count": 8, "language": "ben+eng", "dpi": 300}


def test_auto_ocr_replaces_bad_layer_and_retains_original(tmp_path, monkeypatch):
    path = tmp_path / "fixture.pdf"
    make_pdf(path)
    calls = []

    def fake(page, **kwargs):
        calls.append(page.number)
        return recognized()

    monkeypatch.setattr(pipeline, "recognize_page", fake)
    report = pipeline.write_extraction(path, tmp_path / "output", "bn", ocr="auto")
    assert calls == [0]
    assert report["pages"][0]["text"].startswith("বাংলা")
    assert "Synthetic" in report["pages"][0]["native_text"]
    assert report["pages"][0]["native_warnings"] == ["low_bengali_text_review"]
    assert report["pages"][0]["extraction_method"] == "ocr"
    assert report["status"] == "needs_review"
    assert report["requires_human_review"]
    assert report["ocr_pages"] == [1]
    assert "বাংলা" in (tmp_path / "output/fixture.txt").read_text(encoding="utf-8")


def test_auto_ocr_keeps_good_native_pages(tmp_path, monkeypatch):
    path = tmp_path / "fixture.pdf"
    make_pdf(path, blank_second=True)
    calls = []

    def fake(page, **kwargs):
        calls.append(page.number)
        return recognized()

    monkeypatch.setattr(pipeline, "recognize_page", fake)
    report = pipeline.inspect_pdf(path, ocr="auto")
    assert calls == [1]
    assert [page["extraction_method"] for page in report["pages"]] == ["native", "ocr"]
    assert report["ocr_pages"] == [2]


def test_page_preview_preserves_original_page_numbers(tmp_path, monkeypatch):
    path = tmp_path / "fixture.pdf"
    make_pdf(path, blank_second=True)
    monkeypatch.setattr(pipeline, "recognize_page", lambda *args, **kwargs: recognized())
    report = pipeline.inspect_pdf(path, ocr="always", selected_pages={2})
    assert report["status"] == "partial"
    assert report["page_count"] == 2 and report["processed_page_count"] == 1
    assert report["pages"][0]["page"] == 2
    with pytest.raises(ValueError, match="exist"):
        pipeline.inspect_pdf(path, selected_pages={3})


def test_ocr_failures_never_silently_replace_existing_exports(tmp_path, monkeypatch):
    path = tmp_path / "fixture.pdf"
    make_pdf(path)
    output = tmp_path / "output"
    pipeline.write_extraction(path, output)
    before = (output / "fixture.txt").read_bytes()

    def fail(*args, **kwargs):
        raise RuntimeError("OCR unavailable")

    monkeypatch.setattr(pipeline, "recognize_page", fail)
    with pytest.raises(RuntimeError, match="unavailable"):
        pipeline.write_extraction(path, output, ocr="always")
    assert (output / "fixture.txt").read_bytes() == before


def test_low_confidence_is_reported(tmp_path, monkeypatch):
    path = tmp_path / "fixture.pdf"
    make_pdf(path)
    monkeypatch.setattr(
        pipeline, "recognize_page", lambda *args, **kwargs: {**recognized(), "mean_confidence": 30}
    )
    report = pipeline.inspect_pdf(path, ocr="always")
    assert "low_ocr_confidence_review" in report["pages"][0]["warnings"]


def test_tsv_parser_preserves_lines_and_bengali():
    header = "block_num\tpar_num\tline_num\tconf\ttext\n"
    result = parse_tsv(header + "1\t1\t1\t90\tবাংলা\n1\t1\t1\t80\tপরীক্ষা\n1\t1\t2\t70\tনথি\n")
    assert result["text"] == "বাংলা পরীক্ষা\nনথি"
    assert result["mean_confidence"] == 80
    assert result["word_count"] == 3


def test_missing_tesseract_has_actionable_error(tmp_path, monkeypatch):
    path = tmp_path / "fixture.pdf"
    make_pdf(path)
    monkeypatch.setattr("services.ingestion.tesseract_ocr.shutil.which", lambda _: None)
    with pymupdf.open(path) as doc, pytest.raises(RuntimeError, match="Docker tools"):
        recognize_page(doc[0])


def test_real_tesseract_recognizes_rendered_pixels(tmp_path):
    if not shutil.which("tesseract"):
        pytest.skip("Run the Docker test profile for installed Tesseract and ben/eng data.")
    path = tmp_path / "fixture.pdf"
    make_pdf(path)
    with pymupdf.open(path) as doc:
        # This exercises a real subprocess and installed ben+eng data, not a mock.
        result = recognize_page(doc[0], language="ben+eng", dpi=200)
    assert "Synthetic" in result["text"]
    assert "document" in result["text"]
    assert result["word_count"] >= 5
