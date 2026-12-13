"""Each page processed once per source version (WORK_ALLOCATION.md, Sojib item 1).

Four page kinds from the pilot catalogue, rebuilt synthetically so they run in CI:
readable native text, a scanned page, a legacy (Bijoy) font layer and a ruled table.
The real pages they stand for are listed in tests/fixtures/ocr/README.md.
"""

import json
from types import SimpleNamespace

import pymupdf
import pytest

import services.ingestion.extraction_cache as cache
import services.ingestion.ocr_pipeline as pipeline
from services.ingestion import pdf_sandbox, versions, worker
from services.ingestion.ocr_review import LOW_CONFIDENCE, review_items

READABLE = "The officer may claim the training allowance within thirty days of completion."
SCANNED = "Payment is due within 30 days, unless the ministry approves an extension."
# How a Bijoy-era font layer extracts: ASCII glyph codes, not Unicode Bengali.
BIJOY = "Avgv‡`i miKvwi wb‡`©kbv cÖavb Kvh©vjq †_‡K Rvwi Kiv n‡q‡Q| " * 3


def readable_pdf(path):
    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 100), READABLE, fontsize=11)
        doc.save(path)


def scanned_pdf(path):
    """A page that holds only an image of text, as a scanner produces."""
    with pymupdf.open() as source:
        page = source.new_page()
        page.insert_text((72, 100), SCANNED, fontsize=14)
        pixels = page.get_pixmap(dpi=200)
    with pymupdf.open() as doc:
        target = doc.new_page()
        target.insert_image(target.rect, pixmap=pixels)
        doc.save(path)


def legacy_font_pdf(path):
    with pymupdf.open() as doc:
        doc.new_page().insert_text((40, 100), BIJOY, fontsize=9)
        doc.save(path)


def table_pdf(path):
    rows = [("Grade", "Allowance", "Deadline"), ("9", "5000", "30 days"), ("10", "4000", "45 days")]
    with pymupdf.open() as doc:
        page = doc.new_page()
        left, top, width, height = 72, 100, 140, 24
        for row, cells in enumerate(rows):
            for column, value in enumerate(cells):
                rect = pymupdf.Rect(
                    left + column * width, top + row * height,
                    left + (column + 1) * width, top + (row + 1) * height,
                )
                page.draw_rect(rect, color=(0, 0, 0), width=1)
                page.insert_text((rect.x0 + 6, rect.y1 - 8), value, fontsize=10)
        doc.save(path)


def token(text, conf, line=1, left=0):
    return {
        "text": text, "conf": conf, "left": left, "top": 10 * line, "width": 20, "height": 12,
        "line_key": ("1", "1", str(line)),
    }


def scanned_tokens():
    words = SCANNED.split()
    scores = {"30": 41.0, "unless": 88.0, "ministry": 52.0}
    return [token(word, scores.get(word, 93.0), left=30 * index) for index, word in
            enumerate(words)]


def fake_ocr(monkeypatch, tokens=scanned_tokens):
    calls = []

    def recognize(image, **options):
        calls.append(options)
        words = tokens()
        text = " ".join(word["text"] for word in words)
        result = {"text": text, "mean_confidence": 80.0, "word_count": len(words),
                  "language": options["language"], "dpi": options["dpi"], "psm": 3}
        return {**result, "tokens": words} if options.get("detailed") else result

    monkeypatch.setattr(pipeline, "check_languages", lambda language: None)
    monkeypatch.setattr(pipeline, "render_page", lambda page, dpi: b"image")
    monkeypatch.setattr(pipeline, "recognize_image", recognize)
    monkeypatch.setattr(pipeline, "tesseract_version", lambda: "tesseract 5.5.0")
    monkeypatch.setattr(pipeline, "tessdata_models", lambda: {"ben": "a" * 64, "eng": "b" * 64})
    return calls


@pytest.fixture
def unsandboxed(monkeypatch):
    """Run the parser in-process: the macOS test host cannot start the Linux sandbox."""
    runs = []

    def extract(path, output_dir, expected_language=None, **options):
        runs.append(path.name)
        return pipeline.write_extraction(path, output_dir, expected_language, **options)

    monkeypatch.setattr(pdf_sandbox, "write_extraction", extract)
    return runs


# --- the four page kinds ---------------------------------------------------------------


def test_readable_text_keeps_native_extraction(tmp_path, monkeypatch):
    path = tmp_path / "readable.pdf"
    readable_pdf(path)
    calls = fake_ocr(monkeypatch)
    report = pipeline.inspect_pdf(path, "en", ocr="auto")
    page = report["pages"][0]
    assert calls == [] and page["extraction_method"] == "native"
    assert "training allowance" in page["text"] and page["warnings"] == []
    assert report["status"] == "extracted" and report["review_items"] == []


def test_scanned_page_is_ocred_with_settings_and_review_items(tmp_path, monkeypatch):
    path = tmp_path / "scanned.pdf"
    scanned_pdf(path)
    calls = fake_ocr(monkeypatch)
    report = pipeline.inspect_pdf(path, "en", ocr="auto", dpi=200)
    page = report["pages"][0]
    assert len(calls) == 1 and calls[0]["detailed"] is True
    assert page["extraction_method"] == "ocr" and page["native_text"] == ""
    assert page["native_warnings"] == ["no_selectable_text"]
    assert page["ocr_settings"] == {
        "engine": "tesseract", "language": "eng", "dpi": 200, "psm": 3, "oem": 1,
        "two_pass": False, "table_cells": False,
    }
    # Word boxes are used for review items, then dropped from the stored page.
    assert "tokens" not in page["ocr"]
    kinds = {(item["kind"], item["text"]) for item in page["review_items"]}
    assert kinds == {("number", "30"), ("exception", "unless")}
    number = next(item for item in page["review_items"] if item["kind"] == "number")
    assert number["page"] == 1 and number["confidence"] == 41.0 and number["dpi"] == 200
    assert number["box"] == [30 * SCANNED.split().index("30"), 10, 20, 12]
    assert "ocr_value_review" in page["warnings"]
    assert report["review_items"] == page["review_items"]
    assert report["status"] == "needs_review" and report["requires_human_review"]


def test_legacy_font_layer_is_replaced_by_bengali_ocr(tmp_path, monkeypatch):
    path = tmp_path / "legacy.pdf"
    legacy_font_pdf(path)
    assert pipeline.is_bijoy_like(BIJOY)
    calls = fake_ocr(monkeypatch, lambda: [token("সরকারি", 91.0), token("নির্দেশনা", 90.0)])
    report = pipeline.inspect_pdf(path, "bn", ocr="auto")
    page = report["pages"][0]
    assert calls[0]["language"] == "ben+eng"
    assert page["extraction_method"] == "ocr" and "Avgv" in page["native_text"]
    assert "low_bengali_text_review" in page["native_warnings"]
    assert page["ocr_settings"]["language"] == "ben+eng"


def test_ruled_table_keeps_its_cells(tmp_path, monkeypatch):
    path = tmp_path / "table.pdf"
    table_pdf(path)
    calls = fake_ocr(monkeypatch)
    report = pipeline.inspect_pdf(path, "en", ocr="auto")
    page = report["pages"][0]
    assert calls == [] and page["extraction_method"] == "native"
    assert page["table_count"] == 1
    assert "5000" in page["text"] and "45 days" in page["text"]


# --- review items ------------------------------------------------------------------------


def test_review_items_cover_dates_numbers_and_exceptions_only_when_unsure():
    tokens = [
        token("১২/০৩/২০২৪", 60.0), token("তারিখে", 95.0),
        token("৫", 70.0, line=2), token("মার্চ", 96.0, line=2),
        token("৩০", 99.0, line=3), token("দিন", 98.0, line=3),
        token("তবে,", 97.0, line=4), token("অনুমোদন", 50.0, line=4),
        token("তবে", 97.0, line=5), token("প্রযোজ্য", 96.0, line=5),
        token("৪৫", LOW_CONFIDENCE, line=6),
    ]
    items = review_items(tokens, page=7, dpi=300)
    assert [(item["kind"], item["text"]) for item in items] == [
        ("date", "১২/০৩/২০২৪"), ("date", "৫"), ("exception", "তবে,"),
    ]
    assert items[2]["line"] == "তবে, অনুমোদন" and items[2]["line_min_confidence"] == 50.0
    assert all(item["page"] == 7 for item in items)


# --- once per version ------------------------------------------------------------------


def test_unchanged_pdf_and_profile_is_extracted_once(tmp_path, monkeypatch, unsandboxed):
    first, second = tmp_path / "MOPA-001-a.pdf", tmp_path / "copy-of-it.pdf"
    scanned_pdf(first)
    second.write_bytes(first.read_bytes())
    calls = fake_ocr(monkeypatch)
    output = tmp_path / "processed"
    report = cache.write_extraction(first, output, "en", ocr="auto")
    again = cache.write_extraction(second, output, "en", ocr="auto")
    assert unsandboxed == ["MOPA-001-a.pdf"] and len(calls) == 1
    assert report["reused"] is False and again["reused"] is True
    assert again["filename"] == "copy-of-it.pdf" and again["sha256"] == report["sha256"]
    assert again["pages"] == report["pages"]
    # The reused report leaves the same exports the worker and versions.submit read.
    pages = (output / "copy-of-it.pages.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(pages[0])["review_items"] == report["review_items"]
    assert "--- Page 1 ---" in (output / "copy-of-it.txt").read_text(encoding="utf-8")
    saved = json.loads((output / "copy-of-it.json").read_text(encoding="utf-8"))
    assert saved["filename"] == "copy-of-it.pdf"


def test_a_changed_pdf_or_profile_extracts_again(tmp_path, monkeypatch, unsandboxed):
    path = tmp_path / "doc.pdf"
    scanned_pdf(path)
    calls = fake_ocr(monkeypatch)
    output = tmp_path / "processed"
    cache.write_extraction(path, output, "en", ocr="auto")
    assert cache.write_extraction(path, output, "en", ocr="auto", dpi=200)["reused"] is False
    assert cache.write_extraction(path, output, "bn", ocr="auto")["reused"] is False
    monkeypatch.setattr(pipeline, "tesseract_version", lambda: "tesseract 5.6.0")
    assert cache.write_extraction(path, output, "en", ocr="auto")["reused"] is False
    monkeypatch.setattr(pipeline, "PIPELINE_VERSION", "test-next")
    assert cache.write_extraction(path, output, "en", ocr="auto")["reused"] is False
    # A swapped ben model (fast to best, retrained) with the same Tesseract binary.
    monkeypatch.setattr(pipeline, "tessdata_models", lambda: {"ben": "c" * 64, "eng": "b" * 64})
    assert cache.write_extraction(path, output, "en", ocr="auto")["reused"] is False
    changed = tmp_path / "changed.pdf"
    readable_pdf(changed)
    assert cache.write_extraction(changed, output, "en", ocr="auto")["reused"] is False
    assert len(unsandboxed) == 7 and len(calls) == 6


@pytest.mark.parametrize("unknown", ["tesseract_version", "tessdata_models"])
def test_an_unknown_ocr_setup_never_uses_the_cache(tmp_path, monkeypatch, unsandboxed, unknown):
    path = tmp_path / "doc.pdf"
    scanned_pdf(path)
    fake_ocr(monkeypatch)
    monkeypatch.setattr(pipeline, unknown, lambda: None)
    output = tmp_path / "processed"
    assert cache.write_extraction(path, output, "en", ocr="auto")["reused"] is False
    assert cache.write_extraction(path, output, "en", ocr="auto")["reused"] is False
    assert len(unsandboxed) == 2 and list((tmp_path / "objects").rglob("*.json")) == []


def test_worker_reports_reuse_and_review_item_count(tmp_path, monkeypatch, unsandboxed):
    """worker.process runs OCR through the cache: a second version of the same bytes reuses it."""
    raw = tmp_path / "data/raw"
    raw.mkdir(parents=True)
    scanned_pdf(raw / "first.pdf")
    (raw / "second.pdf").write_bytes((raw / "first.pdf").read_bytes())
    calls = fake_ocr(monkeypatch)
    monkeypatch.setattr(worker, "ROOT", tmp_path)
    monkeypatch.setattr(worker, "resolve", lambda site: SimpleNamespace(id=site))
    monkeypatch.setattr(worker.jobs, "update_stage", lambda job_id, stage: None)
    monkeypatch.setattr(worker.versions, "recorded_download", lambda source_id, sha: None)
    monkeypatch.setattr(worker.versions, "record_download", lambda *args, **kw: {
        "outcome": "created", "version": {"version": 1, "status": "pending"}})

    def download(http, site, page_url, pdf_url, source_id, root, progress):
        return {"source_id": source_id, "local_filename": f"{source_id}.pdf",
                "sha256": "0" * 64, "extraction_status": "extracted", "page_count": 1}

    monkeypatch.setattr(worker.acquire, "download", download)

    def job(source_id):
        return {"id": f"job-{source_id}", "request": {
            "kind": "download", "site": "mopa", "source_id": source_id, "run_ocr": True,
            "source_page_url": "https://mopa.gov.bd/site/page/x",
            "pdf_url": f"https://mopa.gov.bd/files/{source_id}.pdf"}}

    first, second = worker.process(job("first")), worker.process(job("second"))
    assert first["extraction_reused"] is False and second["extraction_reused"] is True
    assert first["ocr_review_item_count"] == second["ocr_review_item_count"] >= 1
    assert unsandboxed == ["first.pdf"] and len(calls) == 1


def test_previews_and_damaged_saved_reports_are_never_reused(tmp_path, monkeypatch, unsandboxed):
    path = tmp_path / "doc.pdf"
    scanned_pdf(path)
    fake_ocr(monkeypatch)
    output = tmp_path / "processed"
    preview = cache.write_extraction(path, output, "en", ocr="auto", selected_pages={1})
    assert preview["reused"] is False and preview["partial"] is False
    assert cache.write_extraction(path, output, "en", ocr="auto", selected_pages={1})[
        "reused"] is False
    assert list((tmp_path / "objects").rglob("*.json")) == []
    cache.write_extraction(path, output, "en", ocr="auto")
    [saved] = (tmp_path / "objects").rglob("*.json")
    saved.write_text("{not json", encoding="utf-8")
    assert cache.write_extraction(path, output, "en", ocr="auto")["reused"] is False
    assert len(unsandboxed) == 4


# --- review queue ------------------------------------------------------------------------


def test_review_queue_lists_low_confidence_values(database, tmp_path, monkeypatch):
    path = tmp_path / "scanned.pdf"
    scanned_pdf(path)
    fake_ocr(monkeypatch)
    report = pipeline.write_extraction(path, tmp_path / "out", "en", ocr="auto")
    pages = (tmp_path / "out/scanned.pages.jsonl").read_bytes()
    url = "https://mopa.gov.bd/files/scanned.pdf"
    versions.record_version(
        document_id="MOPA-001", data=path.read_bytes(), source="mopa",
        publisher="Ministry of Public Administration", actor="worker", original_url=url,
        final_url=url, page_text=pages, page_count=1,
    )
    [pending] = versions.review_queue()
    assert pending["ocr_review_items"] == report["review_items"]
    # Publication stays blocked until a reviewer resolves the flagged values.
    with pytest.raises(versions.VersionError, match="warnings"):
        versions.publish("MOPA-001", pending["version"], "u-source-admin")


def test_real_tesseract_reads_the_scanned_fixture(tmp_path):
    try:
        pipeline.check_languages("eng")
    except RuntimeError as error:
        pytest.skip(f"{error} The Docker test profile installs Tesseract.")
    path = tmp_path / "scanned.pdf"
    scanned_pdf(path)
    report = pipeline.inspect_pdf(path, "en", ocr="auto")
    page = report["pages"][0]
    assert page["extraction_method"] == "ocr" and "unless" in page["text"]
    assert page["ocr_settings"]["psm"] == 3 and page["ocr"]["mean_confidence"] > 0
    assert report["extraction_profile"]["tesseract"].startswith("tesseract")
    assert set(report["extraction_profile"]["tessdata"]) == {"ben", "eng"}
