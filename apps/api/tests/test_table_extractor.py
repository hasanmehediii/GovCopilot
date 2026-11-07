"""Unit tests for Table Intelligence module."""

import pymupdf

from services.ingestion.table_extractor import (
    ExtractedTable,
    TableCell,
    detect_cell_script,
    extract_page_with_table_awareness,
    extract_tables_from_page,
)


def test_detect_cell_script():
    assert detect_cell_script("গণপ্রজাতন্ত্রী বাংলাদেশ সরকার") == "ben"
    assert detect_cell_script("Ministry of Public Administration") == "eng"
    assert detect_cell_script("জাতীয় পরিচয় (National ID) নং") == "ben+eng"
    assert detect_cell_script("1234567890") == "ben+eng"
    assert detect_cell_script("") == "ben+eng"

    # Issue #48: In Bengali documents or Bijoy cells, never downgrade to English only
    assert detect_cell_script("fefSefras pore Hf age", expected_language="bn") == "ben+eng"
    assert detect_cell_script("Avgv‡ cÖavb wb‡qvM", expected_language="bn") == "ben+eng"
    assert detect_cell_script("Thematic Area", expected_language="bn") == "ben+eng"
    assert detect_cell_script("গণপ্রজাতন্ত্রী বাংলাদেশ সরকার", expected_language="bn") == "ben"

    # English documents stay English
    assert detect_cell_script("Thematic Area", expected_language="en") == "eng"
    assert detect_cell_script("fefSefras pore Hf age", expected_language="en") == "eng"

    # Auto-detection with Bijoy markers when language is unspecified
    assert detect_cell_script("Avgv‡ cÖavb wb‡qvM", expected_language=None) == "ben+eng"
    assert detect_cell_script("© HLT, AHIZFA © Jud SHAFT", expected_language=None) == "ben+eng"


def test_extracted_table_markdown():
    cells = [
        TableCell(0, 0, (0, 0, 10, 10), "ক্রম", "ক্রম", "ben", 95.0),
        TableCell(0, 1, (10, 0, 20, 10), "বিবরণ", "বিবরণ", "ben", 95.0),
        TableCell(1, 0, (0, 10, 10, 20), "১", "১", "ben", 95.0),
        TableCell(1, 1, (10, 10, 20, 20), "প্রথম দফা", "প্রথম দফা", "ben", 95.0),
    ]
    table = ExtractedTable(
        table_id="tab_1",
        page_number=1,
        bbox=(0, 0, 20, 20),
        row_count=2,
        col_count=2,
        rows=[["ক্রম", "বিবরণ"], ["১", "প্রথম দফা"]],
        cells=cells,
    )
    md = table.to_markdown()
    assert "| ক্রম | বিবরণ |" in md
    assert "| --- | --- |" in md
    assert "| ১ | প্রথম দফা |" in md

    reading_text = table.to_reading_order_text()
    assert "ক্রম বিবরণ" in reading_text
    assert "১ প্রথম দফা" in reading_text


def test_page_without_tables_falls_back_cleanly(tmp_path):
    path = tmp_path / "plain.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((72, 100), "Plain document without tables.")
        doc.save(path)

    with pymupdf.open(path) as doc:
        tables = extract_tables_from_page(doc[0], page_number=1)
        assert tables == []

        res = extract_page_with_table_awareness(doc[0], page_number=1)
        assert not res["has_tables"]
        assert res["table_count"] == 0
        assert "Plain document without tables" in res["text"]


def test_extract_page_when_tesseract_missing_falls_back_to_native(tmp_path, monkeypatch):
    """Ensure CI runners without Tesseract never crash on page extraction."""
    monkeypatch.setattr("services.ingestion.tesseract_ocr.shutil.which", lambda _: None)
    path = tmp_path / "plain.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_text((72, 100), "Plain document fallback text.")
        doc.save(path)

    with pymupdf.open(path) as doc:
        res = extract_page_with_table_awareness(doc[0], page_number=1, force_cell_ocr=True)
        assert not res["has_tables"]
        assert "Plain document fallback text" in res["text"]


def test_inspect_pdf_with_table_does_not_crash(tmp_path):
    from services.ingestion.ocr_pipeline import inspect_pdf

    path = tmp_path / "table.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.draw_line((50, 50), (250, 50))
        page.draw_line((50, 100), (250, 100))
        page.draw_line((50, 150), (250, 150))
        page.draw_line((50, 50), (50, 150))
        page.draw_line((150, 50), (150, 150))
        page.draw_line((250, 50), (250, 150))
        page.insert_text((60, 80), "Header 1")
        page.insert_text((160, 80), "Header 2")
        page.insert_text((60, 130), "Cell A")
        page.insert_text((160, 130), "Cell B")
        doc.save(path)

    report = inspect_pdf(path, "en", ocr="off")
    assert report["page_count"] == 1
    page_report = report["pages"][0]
    assert page_report["table_count"] == 1
    assert len(page_report["tables"]) == 1
    assert isinstance(page_report["tables"][0], dict)
    assert "Header 1" in page_report["text"]


def test_table_extractor_preserves_bengali_language_on_bijoy_tables(tmp_path):
    """Ensure Bijoy tables in Bengali documents never use eng language."""
    path = tmp_path / "bijoy_table.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.draw_line((50, 50), (250, 50))
        page.draw_line((50, 100), (250, 100))
        page.draw_line((50, 150), (250, 150))
        page.draw_line((50, 50), (50, 150))
        page.draw_line((150, 50), (150, 150))
        page.draw_line((250, 50), (250, 150))
        # Bijoy encoded strings
        page.insert_text((60, 80), "µg")
        page.insert_text((160, 80), "weeiY")
        page.insert_text((60, 130), "fefSefras pore Hf age")
        page.insert_text((160, 130), "© HLT, AHIZFA © Jud SHAFT")
        doc.save(path)

    with pymupdf.open(path) as doc:
        tables = extract_tables_from_page(
            doc[0], page_number=1, force_cell_ocr=False, expected_language="bn"
        )
        assert len(tables) == 1
        for cell in tables[0].cells:
            assert cell.language in {"ben", "ben+eng"}
            assert cell.language != "eng"
