"""Offline boundary tests; all government-looking responses here are synthetic fixtures."""

import csv
import hashlib
import json
from types import SimpleNamespace

import httpx
import pymupdf
import pytest

import services.ingestion.acquire as acquire
from services.ingestion.acquire import (
    MAX_RETRIES,
    SourceHTML,
    SourceHTTP,
    discover,
    download,
    pdf_links,
)
from services.ingestion.manifest import read_manifest
from services.ingestion.ocr_pipeline import extract_pages, inspect_pdf, write_extraction
from services.ingestion.source_policy import SITES, STORAGE_HOST, STORAGE_ROOT, attachment_url

SITE = SITES["cabinet"]
PAGE = "https://cabinet.gov.bd/pages/policies/synthetic-fixture"
PDF = f"https://{STORAGE_HOST}{STORAGE_ROOT}office-cabinet/2026/fixture.pdf"


def pdf_bytes(blank=False, mixed=False):
    with pymupdf.open() as doc:
        page = doc.new_page()
        if not blank:
            page.insert_text((72, 72), "Synthetic test evidence, not a real government document.")
        if mixed:
            doc.new_page()
        return doc.tobytes()


def transport(handler, monkeypatch):
    monkeypatch.setattr("services.ingestion.acquire.time.sleep", lambda _: None)
    # These HTTP fixtures never use DNS; address policy is tested separately.
    monkeypatch.setattr(acquire, "require_public_address", lambda _: None)
    client = httpx.MockTransport(handler)
    return client, SourceHTTP(client)


def test_link_extraction_keeps_official_provenance_and_bengali():
    parsed = SourceHTML(
        f'<h2>পরীক্ষার নথি</h2><a href="{PDF}#page=1">ডাউনলোড</a>'
        f'<iframe src="{PDF}"></iframe>'
        '<script><a href="https://evil.test/file.pdf">bad</a></script>'
        '<a href="https://cabinet.gov.bd.attacker.test/file.pdf">bad</a>'
    )
    assert parsed.headings == ["পরীক্ষার নথি"]
    assert list(pdf_links(parsed, PAGE)) == [PDF]


@pytest.mark.parametrize(
    "url",
    [
        "http://cabinet.gov.bd/file.pdf",
        "https://cabinet.gov.bd@evil.test/file.pdf",
        "https://user:password@cabinet.gov.bd/file.pdf",
        "https://cabinet.gov.bd:8443/file.pdf",
        "https://127.0.0.1/file.pdf",
        f"https://{STORAGE_HOST}{STORAGE_ROOT}office-mopa/fixture.pdf",
        f"https://{STORAGE_HOST}{STORAGE_ROOT}office-cabinet/../private.pdf",
        f"https://{STORAGE_HOST}{STORAGE_ROOT}office-cabinet/%2e%2e/private.pdf",
    ],
)
def test_unapproved_attachments_are_rejected(url):
    assert not attachment_url(url, PAGE)


def test_discovery_is_bounded_and_does_not_download(monkeypatch, tmp_path):
    requested = []

    def handler(request):
        requested.append(str(request.url))
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /\n")
        html = (
            f'<a href="{PAGE}">দেখুন</a><a href="/pages/policies/other">next</a>'
            if request.url.path.rstrip("/") == "/pages/policies"
            else f'<h2>পরীক্ষা</h2><a href="{PDF}">ডাউনলোড</a>'
        )
        return httpx.Response(200, text=html, headers={"content-type": "text/html"})

    client, http = transport(handler, monkeypatch)
    with client:
        result = discover(http, SITE, tmp_path, max_pages=2)
    assert len(result["visited_pages"]) == 2
    assert result["remaining_pages"] == 1
    assert result["candidates"][0]["official_pdf_url"] == PDF
    assert result["candidates"][0]["verification_status"] == "pending_review"
    assert PDF not in requested
    assert list((tmp_path / "source_snapshots").glob("*.txt"))


def test_robots_denial_prevents_fetch(monkeypatch):
    requested = []

    def handler(request):
        requested.append(request.url.path)
        return httpx.Response(200, text="User-agent: *\nDisallow: /pages/\n")

    client, http = transport(handler, monkeypatch)
    with client, pytest.raises(ValueError, match="disallows"):
        http.fetch(PAGE, lambda url: url.startswith("https://cabinet.gov.bd/"))
    assert requested == ["/robots.txt"]


def test_redirect_cannot_escape_policy(monkeypatch):
    requested = []

    def handler(request):
        requested.append(str(request.url))
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(302, headers={"location": "https://127.0.0.1/private.pdf"})

    client, http = transport(handler, monkeypatch)
    with client, pytest.raises(ValueError, match="outside"):
        http.fetch(PAGE, lambda url: attachment_url(url, PAGE))
    assert all("127.0.0.1" not in url for url in requested)


@pytest.mark.parametrize("declared", [True, False])
def test_oversize_response_is_rejected(monkeypatch, declared):
    def handler(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        headers = {"content-length": "100"} if declared else {}
        return httpx.Response(200, stream=httpx.ByteStream(b"1234567890"), headers=headers)

    client, http = transport(handler, monkeypatch)
    with client, pytest.raises(ValueError, match="size limit"):
        http.fetch(PAGE, lambda url: attachment_url(url, PAGE), limit=5)


def acquisition_handler(content, *, linked=True):
    def handler(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if request.url.host == SITE.host:
            html = "<h2>পরীক্ষার নথি</h2>"
            if linked:
                html += f'<a href="{PDF}">ডাউনলোড</a>'
            return httpx.Response(200, text=html, headers={"content-type": "text/html"})
        return httpx.Response(200, content=content, headers={"content-type": "application/pdf"})

    return handler


def test_download_exports_text_hash_provenance_and_pending_manifest(monkeypatch, tmp_path):
    import services.ingestion.manifest as manifest

    content = pdf_bytes()
    client, http = transport(acquisition_handler(content), monkeypatch)
    with client:
        first = download(http, SITE, PAGE, PDF, "SYNTHETIC", tmp_path)
        second = download(http, SITE, PAGE, PDF, "SYNTHETIC", tmp_path)
    assert first["sha256"] == second["sha256"] == hashlib.sha256(content).hexdigest()
    assert first["title"] == "পরীক্ষার নথি"
    # A Bengali-titled synthetic document with English-only contents needs review.
    assert first["extraction_status"] == "needs_review"
    processed = tmp_path / "data/processed"
    with (processed / "source_candidates.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 1
    assert rows[0]["verification_status"] == "pending_review"
    monkeypatch.setattr(manifest, "ROOT", tmp_path)
    assert read_manifest(processed / "source_candidates.csv") == []
    # Simulate a human's explicit approval; approved storage URL then works with ingestion.
    rows[0]["verification_status"] = "verified"
    with (processed / "reviewed.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    assert read_manifest(processed / "reviewed.csv")[0]["official_pdf_url"] == PDF
    page_file = next(processed.glob("*.pages.jsonl"))
    page = json.loads(page_file.read_text(encoding="utf-8"))
    assert page["page"] == 1 and "Synthetic test evidence" in page["text"]
    assert not (tmp_path / "data/source_register.csv").exists()


@pytest.mark.parametrize(
    "content,linked,error",
    [
        (b"<html>Error</html>", True, "not a PDF"),
        (b"%PDF-fake", False, "must be linked"),
    ],
)
def test_failed_download_is_not_registered(monkeypatch, tmp_path, content, linked, error):
    client, http = transport(acquisition_handler(content, linked=linked), monkeypatch)
    with client, pytest.raises(ValueError, match=error):
        download(http, SITE, PAGE, PDF, "SYNTHETIC", tmp_path)
    assert not (tmp_path / "data/processed/source_candidates.csv").exists()


def test_changed_edition_is_stored_beside_and_never_overwrites_the_old_one(monkeypatch, tmp_path):
    """A changed file for a known source ID is a new edition (a pending document version,
    services/ingestion/versions.py); the earlier file stays byte-identical."""
    client, http = transport(acquisition_handler(pdf_bytes()), monkeypatch)
    with client:
        first = download(http, SITE, PAGE, PDF, "SYNTHETIC", tmp_path)
    old_file = tmp_path / "data/raw" / first["local_filename"]
    old_bytes = old_file.read_bytes()
    client, http = transport(acquisition_handler(pdf_bytes(mixed=True)), monkeypatch)
    with client:
        second = download(http, SITE, PAGE, PDF, "SYNTHETIC", tmp_path)
    assert second["sha256"] != first["sha256"]
    assert second["local_filename"] != first["local_filename"]
    assert old_file.read_bytes() == old_bytes
    assert len(list((tmp_path / "data/raw").glob("*.pdf"))) == 2


@pytest.mark.parametrize(
    "blank,mixed,status",
    [
        (False, False, "extracted"),
        (True, False, "needs_ocr"),
        (False, True, "needs_review"),
    ],
)
def test_extraction_reports_missing_pages_without_silent_partial_ingestion(
    tmp_path, blank, mixed, status
):
    path = tmp_path / "synthetic.pdf"
    path.write_bytes(pdf_bytes(blank=blank, mixed=mixed))
    report = write_extraction(path, tmp_path / "output")
    assert report["status"] == status
    assert report["page_count"] == (2 if mixed else 1)
    assert [page["page"] for page in report["pages"]] == list(range(1, report["page_count"] + 1))
    if status != "extracted":
        with pytest.raises(ValueError, match="require review"):
            extract_pages(path)


def test_non_pdf_and_encrypted_pdf_rejected(tmp_path):
    path = tmp_path / "fake.pdf"
    path.write_text("<html>Not a PDF</html>")
    with pytest.raises(ValueError, match="signature"):
        inspect_pdf(path)
    with pymupdf.open(stream=pdf_bytes(), filetype="pdf") as doc:
        doc.save(path, encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="user")
    with pytest.raises(ValueError, match="Encrypted"):
        inspect_pdf(path)


def test_expected_bengali_flags_ascii_garbage_but_not_english_document(tmp_path):
    path = tmp_path / "synthetic.pdf"
    path.write_bytes(pdf_bytes())
    assert inspect_pdf(path)["status"] == "extracted"
    report = inspect_pdf(path, expected_language="bn")
    assert report["status"] == "needs_review"
    assert "low_bengali_text_review" in report["pages"][0]["warnings"]
    with pytest.raises(ValueError, match="require review"):
        extract_pages(path, expected_language="bn")


def test_discovery_deduplicates_archive_link_and_prefers_detail_metadata(monkeypatch, tmp_path):
    def handler(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        html = (
            f'<h2>নীতিমালা</h2><a href="{PDF}">PDF</a><a href="{PAGE}">দেখুন</a>'
            if request.url.path.rstrip("/") == "/pages/policies"
            else f'<h2>পরীক্ষার নথি</h2><a href="{PDF}">PDF</a>'
        )
        return httpx.Response(200, text=html, headers={"content-type": "text/html"})

    client, http = transport(handler, monkeypatch)
    with client:
        result = discover(http, SITE, tmp_path, max_pages=2)
    assert len(result["candidates"]) == 1
    assert result["candidates"][0]["source_page_url"] == PAGE
    assert result["candidates"][0]["title"] == "পরীক্ষার নথি"


@pytest.mark.parametrize("status", [403, 500])
def test_unreadable_robots_policy_stops_collection(monkeypatch, status):
    calls = []

    def handler(request):
        calls.append(request.url.path)
        return httpx.Response(status)

    client, http = transport(handler, monkeypatch)
    with client, pytest.raises(ValueError, match="Cannot establish"):
        http.fetch(PAGE, lambda url: attachment_url(url, PAGE))
    # A server error may be transient and is retried; a refusal is final.
    assert calls == ["/robots.txt"] * (1 + MAX_RETRIES if status >= 500 else 1)


HTML = {"content-type": "text/html"}


def archive_html(rows, total):
    header = (
        "<tr><th>নং</th><th>শিরোনাম</th><th>স্মারক নম্বর</th><th>ফাইল সমূহ</th>"
        "<th>প্রকাশের তারিখ</th><th></th></tr>"
    )
    # Like the real archives, each row links both a file and its detail page.
    body = "".join(
        f"<tr><td>{number}</td><td>{title}</td><td>{memo}</td>"
        f'<td><a href="/files/{slug}.docx">ফাইল</a></td><td>{listed}</td>'
        f'<td><a href="/pages/policies/{slug}">দেখুন</a></td></tr>'
        for number, slug, title, memo, listed in rows
    )
    return f"<table>{header}{body}</table><p>দেখছেন ১ থেকে ২ পর্যন্ত, মোট {total} এন্ট্রি</p>"


def test_discovery_follows_archive_pages_and_keeps_listing_metadata(monkeypatch, tmp_path):
    requested = []
    pages = {
        "1": [
            ("১", "detail-a", "প্রথম নথি", "০৪.০০.০০০০.১", "০১-০১-২০২৬"),
            ("২", "detail-b", "দ্বিতীয় নথি", "", "০২-০১-২০২৬"),
        ],
        "2": [("৩", "detail-c", "তৃতীয় নথি", "", "০৩-০১-২০২৬")],
    }

    def handler(request):
        requested.append(str(request.url))
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if request.url.path.rstrip("/") == "/pages/policies":
            rows = pages.get(request.url.params.get("page", "1"), [])
            return httpx.Response(200, text=archive_html(rows, "৩"), headers=HTML)
        slug = request.url.path.rsplit("/", 1)[-1]
        html = f'<h2>বিস্তারিত {slug}</h2><a href="{PDF[:-4]}-{slug}.pdf">PDF</a>'
        return httpx.Response(200, text=html, headers=HTML)

    client, http = transport(handler, monkeypatch)
    with client:
        result = discover(http, SITE, tmp_path, max_pages=10)
    assert not any("page=3" in url for url in requested)
    found = {item["source_page_url"].rsplit("/", 1)[-1]: item for item in result["candidates"]}
    assert set(found) == {"detail-a", "detail-b", "detail-c"}
    assert found["detail-a"]["title"] == "বিস্তারিত detail-a"
    assert found["detail-a"]["listed_memo_number"] == "০৪.০০.০০০০.১"
    assert found["detail-c"]["listed_on_site"] == "০৩-০১-২০২৬"
    assert "listed_memo_number" not in found["detail-b"]
    # A listing date is not an issue date, so it never becomes published_on.
    assert "published_on" not in found["detail-a"]
    assert result["archive_total"] == 3 and result["listed_entries"] == 3


def test_transient_server_errors_are_retried(monkeypatch):
    statuses = [503, 429, 200]
    waits = []

    def handler(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        status = statuses.pop(0)
        headers = {**HTML, "retry-after": "7"} if status == 429 else HTML
        return httpx.Response(status, text="<p>ok</p>", headers=headers)

    client, http = transport(handler, monkeypatch)
    monkeypatch.setattr("services.ingestion.acquire.time.sleep", waits.append)
    with client:
        _, _, data = http.fetch(PAGE, lambda url: url.startswith("https://cabinet.gov.bd/"))
    assert data == b"<p>ok</p>"
    # Backoff of 2 s for the 503, then the server's Retry-After for the 429.
    assert [wait for wait in waits if wait >= 2] == [2, 7]


@pytest.mark.parametrize("retry_after,attempts", [(None, 1 + MAX_RETRIES), ("3600", 1)])
def test_server_errors_stop_after_bounded_retries(monkeypatch, retry_after, attempts):
    calls = []

    def handler(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        calls.append(request.url.path)
        return httpx.Response(503, headers={"retry-after": retry_after} if retry_after else {})

    client, http = transport(handler, monkeypatch)
    with client, pytest.raises(ValueError, match="HTTP 503"):
        http.fetch(PAGE, lambda url: url.startswith("https://cabinet.gov.bd/"))
    assert len(calls) == attempts


def test_interrupted_pdf_write_leaves_no_partial_file(monkeypatch, tmp_path):
    client, http = transport(acquisition_handler(pdf_bytes()), monkeypatch)

    def fail(*args):
        raise OSError("disk full")

    monkeypatch.setattr(acquire, "os", SimpleNamespace(replace=fail))
    with client, pytest.raises(OSError, match="disk full"):
        download(http, SITE, PAGE, PDF, "SYNTHETIC", tmp_path)
    assert list((tmp_path / "data/raw").iterdir()) == []
    assert not (tmp_path / "data/processed/source_candidates.csv").exists()
