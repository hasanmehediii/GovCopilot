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
