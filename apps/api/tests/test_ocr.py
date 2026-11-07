"""OCR fallback boundaries plus real local Tesseract smoke tests."""

import shutil
import threading
import time
from pathlib import Path

import pymupdf
import pytest

import services.ingestion.ocr_pipeline as pipeline
import services.ingestion.tesseract_ocr as tesseract_ocr
from services.ingestion.tesseract_ocr import check_languages, parse_tsv, recognize_page

CLEAN = "এটি একটি পরীক্ষামূলক নথি। নাগরিক সেবা সহজ করতে কর্মকর্তারা নির্দেশিকা অনুসরণ করবেন।"
# PyMuPDF's actual native extraction of CLEAN after typesetting it with a macOS Bengali font.
GARBLED = "এƉ একƉ পরী@ামূলক নথি। নাগরিক ǳসবা সহজ করতে  কjমকjতারা িনেjদিকাশ  অনুসরণ করবেন।"
BENGALI_FONT = Path("/System/Library/Fonts/KohinoorBangla.ttc")


def make_pdf(path, blank_second=False):
    with pymupdf.open() as doc:
        doc.new_page().insert_text(
            (72, 100), "Synthetic document text long enough for native extraction.", fontsize=18
        )
        if blank_second:
            doc.new_page()
        doc.save(path)


def make_bengali_pdf(path):
    if not BENGALI_FONT.exists():
        pytest.skip("Typesetting this fixture needs the macOS Kohinoor Bangla font.")
    css = "@font-face {font-family: bn; src: url(KohinoorBangla.ttc);} body {font-family: bn;}"
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_htmlbox(
            page.rect + (40, 40, -40, -40),
            "".join(f"<p>{CLEAN}</p>" for _ in range(5)),
            css=css,
            archive=pymupdf.Archive(str(BENGALI_FONT.parent)),
        )
        doc.save(path)


def recognized(text="বাংলা পরীক্ষার নথি। সরকারি নির্দেশিকা পড়ার পরীক্ষা।"):
    return {"text": text, "mean_confidence": 90, "word_count": 8, "language": "ben+eng", "dpi": 300}


def use_fake_ocr(monkeypatch, result=lambda page: recognized()):
    """Replace only the Tesseract boundary; each fake image carries its 0-based page index."""
    calls = []

    def fake(image, **kwargs):
        calls.append(int(image))
        return result(int(image))

    monkeypatch.setattr(pipeline, "check_languages", lambda language: None)
    monkeypatch.setattr(pipeline, "render_page", lambda page, dpi: str(page.number).encode())
    monkeypatch.setattr(pipeline, "recognize_image", fake)
    return calls


def require_real_bengali_ocr():
    try:
        check_languages("ben+eng")
    except RuntimeError as error:
        pytest.skip(f"{error} The Docker test profile installs ben+eng.")


def test_auto_ocr_replaces_bad_layer_and_retains_original(tmp_path, monkeypatch):
    path = tmp_path / "fixture.pdf"
    make_pdf(path)
    calls = use_fake_ocr(monkeypatch)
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
    calls = use_fake_ocr(monkeypatch)
    report = pipeline.inspect_pdf(path, ocr="auto")
    assert calls == [1]
    assert [page["extraction_method"] for page in report["pages"]] == ["native", "ocr"]
    assert report["ocr_pages"] == [2]


def test_page_preview_preserves_original_page_numbers(tmp_path, monkeypatch):
    path = tmp_path / "fixture.pdf"
    make_pdf(path, blank_second=True)
    calls = use_fake_ocr(monkeypatch)
    report = pipeline.inspect_pdf(path, ocr="always", selected_pages={2})
    assert calls == [1]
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

    def fail(page):
        raise RuntimeError("OCR unavailable")

    use_fake_ocr(monkeypatch, fail)
    with pytest.raises(RuntimeError, match="unavailable"):
        pipeline.write_extraction(path, output, ocr="always")
    assert (output / "fixture.txt").read_bytes() == before


def test_low_confidence_is_reported(tmp_path, monkeypatch):
    path = tmp_path / "fixture.pdf"
    make_pdf(path)
    use_fake_ocr(monkeypatch, lambda page: {**recognized(), "mean_confidence": 30})
    report = pipeline.inspect_pdf(path, ocr="always")
    assert "low_ocr_confidence_review" in report["pages"][0]["warnings"]


def test_parallel_ocr_keeps_page_order_and_bounds_concurrency(tmp_path, monkeypatch):
    path = tmp_path / "blank.pdf"
    with pymupdf.open() as doc:
        for _ in range(6):
            doc.new_page()
        doc.save(path)
    lock = threading.Lock()
    active = peak = 0

    def slow(page):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        time.sleep(0.02 * (6 - page))  # Later pages finish first.
        with lock:
            active -= 1
        return recognized(f"পৃষ্ঠা {page + 1} এর পরীক্ষামূলক পাঠ্য, যথেষ্ট দীর্ঘ একটি বাক্য।")

    calls = use_fake_ocr(monkeypatch, slow)
    report = pipeline.inspect_pdf(path, "bn", ocr="auto", workers=3)
    assert sorted(calls) == list(range(6))
    assert [page["text"].split()[1] for page in report["pages"]] == list("123456")
    assert 1 < peak <= 3
    for invalid_workers in (0, -1, 99):
        with pytest.raises(ValueError, match="workers"):
            pipeline.inspect_pdf(path, ocr="auto", workers=invalid_workers)


def test_visual_order_bengali_is_flagged_but_valid_spellings_are_not():
    garbled = pipeline.text_diagnostics(GARBLED, "bn")
    assert "broken_bengali_text_review" in garbled["warnings"]
    # The Bengali-letter ratio is high, so the earlier heuristic alone missed this text.
    assert "low_bengali_text_review" not in garbled["warnings"]
    valid = [
        CLEAN,
        # Decomposed ড + nukta, ZWJ before virama, ZWNJ after virama, অ্যা/এ্যা spellings.
        "বড়ো র‍্যাব ক্‌ষ অ্যাপ এ্যাসিড পরিচয়পত্র(NID) COVID-১৯ email@example.com",
        # Policy text often joins an acronym directly to a Bengali suffix.
        "ICTর SDGতে UNDPর a2iর e-GPতে বাস্তবায়ন করা হবে।",
        "Synthetic document text long enough for native extraction.",
    ]
    for text in valid:
        result = pipeline.text_diagnostics(text, "bn")
        assert result["broken_bengali_sequences"] == 0, text
        assert "broken_bengali_text_review" not in result["warnings"]


def test_typeset_bengali_with_broken_text_layer_is_not_indexed(tmp_path):
    path = tmp_path / "bengali.pdf"
    make_bengali_pdf(path)
    report = pipeline.inspect_pdf(path, "bn")
    assert "broken_bengali_text_review" in report["pages"][0]["warnings"]
    assert report["status"] == "needs_review"
    with pytest.raises(ValueError, match="require review"):
        pipeline.extract_pages(path, "bn")


def test_real_bengali_ocr_repairs_broken_text_layer(tmp_path):
    require_real_bengali_ocr()
    path = tmp_path / "bengali.pdf"
    make_bengali_pdf(path)
    report = pipeline.inspect_pdf(path, "bn", ocr="auto", workers=2)
    page = report["pages"][0]
    assert page["extraction_method"] == "ocr"
    assert "broken_bengali_text_review" in page["native_warnings"]
    assert "নির্দেশিকা" in page["text"] and page["broken_bengali_sequences"] == 0


def test_tsv_parser_preserves_lines_and_bengali():
    header = "block_num\tpar_num\tline_num\tconf\ttext\n"
    result = parse_tsv(header + "1\t1\t1\t90\tবাংলা\n1\t1\t1\t80\tপরীক্ষা\n1\t1\t2\t70\tনথি\n")
    assert result["text"] == "বাংলা পরীক্ষা\nনথি"
    assert result["raw_text"] == "বাংলা পরীক্ষা\nনথি"
    assert result["normalized_text"] == "বাংলা পরীক্ষা\nনথি"
    assert result["mean_confidence"] == 80
    assert result["word_count"] == 3


def test_tsv_parser_preserves_raw_text_and_skips_bengali_norm_for_english():
    header = "block_num\tpar_num\tline_num\tconf\ttext\n"
    tsv_content = header + "1\t1\t1\t95\tRosy\n1\t1\t1\t90\tat\n1\t1\t2\t85\t81\n"
    result = parse_tsv(tsv_content, language="eng")
    assert result["raw_text"] == "Rosy at\n81"
    assert result["text"] == "Rosy at\n81"
    assert "২০১৯" not in result["text"]
    assert "৪।" not in result["text"]


def test_tsv_parser_rejects_plain_text_output():
    with pytest.raises(RuntimeError, match="TSV"):
        parse_tsv(CLEAN + "\n")


def test_missing_tesseract_has_actionable_error(tmp_path, monkeypatch):
    path = tmp_path / "fixture.pdf"
    make_pdf(path)
    monkeypatch.setattr("services.ingestion.tesseract_ocr.shutil.which", lambda _: None)
    with pymupdf.open(path) as doc, pytest.raises(RuntimeError, match="Docker tools"):
        recognize_page(doc[0])


def test_missing_language_data_fails_instead_of_degrading(tmp_path):
    if not shutil.which("tesseract"):
        pytest.skip("Tesseract is not installed.")
    path = tmp_path / "fixture.pdf"
    make_pdf(path)
    with pymupdf.open(path) as doc, pytest.raises(RuntimeError, match="missing: zzz"):
        recognize_page(doc[0], language="eng+zzz", dpi=150)


def test_language_load_failure_is_detected_from_tesseract_output(tmp_path, monkeypatch):
    if not shutil.which("tesseract"):
        pytest.skip("Tesseract is not installed.")
    path = tmp_path / "fixture.pdf"
    make_pdf(path)
    # Bypass the upfront check: real Tesseract drops zzz, still exits 0 and only warns.
    monkeypatch.setattr(tesseract_ocr, "check_languages", lambda language: None)
    with pymupdf.open(path) as doc, pytest.raises(RuntimeError, match="Failed loading"):
        recognize_page(doc[0], language="eng+zzz", dpi=150)


def test_real_tesseract_recognizes_rendered_pixels(tmp_path):
    require_real_bengali_ocr()
    path = tmp_path / "fixture.pdf"
    make_pdf(path)
    with pymupdf.open(path) as doc:
        # This exercises a real subprocess and installed ben+eng data, not a mock.
        result = recognize_page(doc[0], language="ben+eng", dpi=200)
    assert "Synthetic" in result["text"]
    assert "document" in result["text"]
    assert result["word_count"] >= 5


def test_resolve_ocr_language_never_downgrades_bengali_or_bijoy():
    from services.ingestion.ocr_pipeline import is_bijoy_like, resolve_ocr_language

    # Bengali documents must never be degraded to English-only OCR
    assert resolve_ocr_language("bn", "Random ASCII garbage text without Bengali") == "ben+eng"
    assert resolve_ocr_language("bn", "Avgv‡ cÖavb wb‡qvM") == "ben+eng"
    assert resolve_ocr_language("ben", "English-like words") == "ben+eng"

    # Bijoy text layers must be detected and preserved as ben+eng even without expected_language
    bijoy_sample = "Avgv‡ cÖavb wb‡qvM"
    assert is_bijoy_like(bijoy_sample)
    assert resolve_ocr_language(None, bijoy_sample) == "ben+eng"

    # English documents stay English
    assert resolve_ocr_language("en", "Normal English text") == "eng"
    assert (
        resolve_ocr_language(None, "Standard English publication paragraph without Bijoy glyphs.")
        == "eng"
    )


def test_resolve_tessdata_dir_auto_populates_missing_tsv_configs(tmp_path, monkeypatch):
    from services.common.config import ROOT
    from services.ingestion.tesseract_ocr import resolve_tessdata_dir

    custom_tessdata = tmp_path / "tessdata_best"
    custom_tessdata.mkdir()
    # Simulate a tessdata_best directory with only .traineddata files and NO configs
    src = ROOT / "data/tessdata/ben.traineddata"
    if not src.is_file():
        src = ROOT / "eval/results/experiments/ocr/tessdata/ben.traineddata"
    if src.is_file():
        shutil.copy2(src, custom_tessdata / "ben.traineddata")
    else:
        (custom_tessdata / "ben.traineddata").write_bytes(b"dummy")

    assert not (custom_tessdata / "configs/tsv").exists()

    monkeypatch.setenv("TESSDATA_PREFIX", str(custom_tessdata))
    resolved = resolve_tessdata_dir()
    assert resolved == str(custom_tessdata)
    assert (custom_tessdata / "configs/tsv").is_file()
    assert "tessedit_create_tsv 1" in (custom_tessdata / "configs/tsv").read_text(encoding="utf-8")


def test_tessdata_prefix_cleared_from_subprocess_env_when_invalid(tmp_path, monkeypatch):
    """When TESSDATA_PREFIX points to an invalid directory, ensure it is removed from env."""
    import subprocess

    import services.ingestion.tesseract_ocr as tocr

    bad_dir = tmp_path / "empty_dir"
    bad_dir.mkdir()
    monkeypatch.setenv("TESSDATA_PREFIX", str(bad_dir))
    monkeypatch.setattr(tocr, "resolve_tessdata_dir", lambda: None)
    monkeypatch.setattr(tocr, "tesseract_binary", lambda: "/usr/bin/tesseract")
    monkeypatch.setattr(tocr, "check_languages", lambda lang: None)

    # Verify subprocess does not retain bad TESSDATA_PREFIX in env
    captured_envs = []

    def mock_run(cmd, *args, **kwargs):
        captured_envs.append(kwargs.get("env", {}))
        return subprocess.CompletedProcess(
            cmd,
            0,
            stdout=b"level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n",
            stderr=b"",
        )

    monkeypatch.setattr(subprocess, "run", mock_run)
    tocr.installed_languages.cache_clear()
    try:
        tocr.installed_languages("/usr/bin/tesseract", None)
        assert len(captured_envs) > 0
        assert "TESSDATA_PREFIX" not in captured_envs[-1]

        tocr.recognize_image(b"dummy_image")
        assert "TESSDATA_PREFIX" not in captured_envs[-1]
    finally:
        tocr.installed_languages.cache_clear()
