"""Regression boundaries for issue #35, using synthetic downloads and PDFs only."""

import asyncio
import csv
import hashlib
import json
import socket
import subprocess
import sys
from pathlib import Path

import httpx
import pytest
from test_acquisition import PAGE, PDF, SITE, acquisition_handler, pdf_bytes, transport

from services.ingestion import acquire, manifest, pdf_sandbox, source_policy


def test_new_source_id_cannot_duplicate_bytes_or_exports(monkeypatch, tmp_path):
    client, http = transport(acquisition_handler(pdf_bytes()), monkeypatch)
    with client:
        first = acquire.download(http, SITE, PAGE, PDF, "FIRST", tmp_path)
        files = {p: p.stat().st_mtime_ns for p in tmp_path.rglob("*") if p.is_file()}
        with pytest.raises(ValueError, match="Duplicate PDF.*FIRST"):
            acquire.download(http, SITE, PAGE, PDF, "SECOND", tmp_path)
        # Same ID reuses both the original PDF and extraction/provenance exports.
        monkeypatch.setattr(
            acquire, "write_extraction", lambda *a, **kw: pytest.fail("re-extracted")
        )
        assert acquire.download(http, SITE, PAGE, PDF, "FIRST", tmp_path) == first
    assert len(list((tmp_path / "data/raw").glob("*.pdf"))) == 1
    for path, modified in files.items():
        if path.suffix in {".pdf", ".json", ".jsonl", ".csv"}:
            assert path.stat().st_mtime_ns == modified
    assert not list(tmp_path.rglob("SECOND*"))


def test_spreadsheet_safe_source_ids_round_trip_through_retry_and_approval(monkeypatch, tmp_path):
    client, http = transport(acquisition_handler(pdf_bytes()), monkeypatch)
    with client:
        first = acquire.download(http, SITE, PAGE, PDF, "-SYNTHETIC", tmp_path)
        assert acquire.download(http, SITE, PAGE, PDF, "-SYNTHETIC", tmp_path) == first
    candidates = tmp_path / "data/processed/source_candidates.csv"
    with candidates.open(newline="", encoding="utf-8") as stream:
        (row,) = csv.DictReader(stream)
    assert row["source_id"] == "'-SYNTHETIC"
    assert row["local_filename"].startswith("'-SYNTHETIC")
    row["verification_status"] = "verified"
    approved = tmp_path / "data/source_register.csv"
    with approved.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)
    monkeypatch.setattr(manifest, "ROOT", tmp_path)
    (item,) = manifest.read_manifest(approved)
    assert item["source_id"] == "-SYNTHETIC"
    assert item["local_filename"] == first["local_filename"]


@pytest.mark.parametrize("registered", [False, True])
def test_duplicate_detection_includes_approved_register_and_orphans(
    monkeypatch, tmp_path, registered
):
    data = pdf_bytes()
    raw = tmp_path / "data/raw"
    raw.mkdir(parents=True)
    (raw / "existing.pdf").write_bytes(data)
    if registered:
        (tmp_path / "data/source_register.csv").write_text(
            "source_id,sha256,local_filename\n"
            f"APPROVED,{hashlib.sha256(data).hexdigest()},existing.pdf\n"
        )
    client, http = transport(acquisition_handler(data), monkeypatch)
    with client, pytest.raises(ValueError, match="Duplicate PDF"):
        acquire.download(http, SITE, PAGE, PDF, "NEW", tmp_path)
    assert not (tmp_path / "data/processed/source_candidates.csv").exists()
    assert len(list(raw.glob("*.pdf"))) == 1


@pytest.mark.parametrize(
    "title", ['=HYPERLINK("https://example.test")', "+SUM(1)", "-1", "@SUM(1)"]
)
def test_scraped_formulas_are_escaped_in_csv_only(monkeypatch, tmp_path, title):
    original = acquisition_handler(pdf_bytes())

    def handler(request):
        if str(request.url) == PAGE:
            return httpx.Response(
                200,
                text=f'<h1>{title}</h1><a href="{PDF}">PDF</a>',
                headers={"content-type": "text/html"},
            )
        return original(request)

    client, http = transport(handler, monkeypatch)
    with client:
        result = acquire.download(http, SITE, PAGE, PDF, "FORMULA", tmp_path)
    with (tmp_path / "data/processed/source_candidates.csv").open(
        newline="", encoding="utf-8"
    ) as f:
        (row,) = csv.DictReader(f)
    assert row["title"] == "'" + title
    assert result["title"] == title
    assert (
        json.loads(
            next((tmp_path / "data/processed").glob("*.provenance.json")).read_text(
                encoding="utf-8"
            )
        )["title"]
        == title
    )


@pytest.mark.parametrize(
    "value", ["\tfoo", "\rfoo", "\nfoo", "  =1", "\t=1", "=1", "+1", "-1", "@x"]
)
def test_csv_control_and_formula_prefixes(value):
    assert acquire.csv_cell(value) == "'" + value
    assert acquire.csv_cell("'" + value) == "'" + value
    assert acquire.csv_cell("সাধারণ শিরোনাম") == "সাধারণ শিরোনাম"


def test_slow_stream_has_overall_deadline_and_is_closed(monkeypatch):
    clock, closed = [0.0], []

    class SlowStream(httpx.AsyncByteStream):
        async def __aiter__(self):
            for _ in range(20):
                clock[0] += 1
                yield b"a"

        async def aclose(self):
            closed.append(True)

    def handler(request):
        return httpx.Response(200, stream=SlowStream())

    client, http = transport(handler, monkeypatch)
    http.deadline_seconds = 3
    monkeypatch.setattr(acquire.time, "monotonic", lambda: clock[0])
    with client, pytest.raises(ValueError, match="overall deadline"):
        http._request(PAGE, lambda _: True, 100)
    assert clock[0] == 3 and closed == [True]


def test_retry_wait_does_not_reset_or_exceed_deadline(monkeypatch):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(503, headers={"retry-after": "60"})

    client, http = transport(handler, monkeypatch)
    http.deadline_seconds = 5
    with client, pytest.raises(ValueError, match="overall deadline"):
        http._request(PAGE, lambda _: True, 100)
    assert len(calls) == 1


def test_deadline_cancels_transport_while_waiting_for_headers(monkeypatch):
    cancelled = []

    async def awaiting_headers(request):
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.append(True)

    client, http = transport(awaiting_headers, monkeypatch)
    http.deadline_seconds = 0.1
    with client, pytest.raises(ValueError, match="overall deadline"):
        http._request(PAGE, lambda _: True, 100)
    assert cancelled == [True]


def test_parser_output_size_is_checked_before_read(tmp_path):
    error = tmp_path / "error.json"
    error.write_bytes(b"x" * (pdf_sandbox.MAX_ERROR_BYTES + 1))
    with pytest.raises(ValueError, match="oversized"):
        pdf_sandbox._check_file(error, pdf_sandbox.MAX_ERROR_BYTES)


@pytest.mark.skipif(
    sys.platform != "linux", reason="The desktop parser uses the Linux tools image."
)
def test_linux_parser_can_only_write_its_job_and_has_no_network(tmp_path):
    scratch = tmp_path / "job"
    scratch.mkdir()
    pdf = tmp_path / "fixture.pdf"
    pdf.write_bytes(b"fixture")
    other = tmp_path / "sibling.txt"
    other.write_bytes(b"private fixture")
    check = """
from pathlib import Path
import socket, sys
from services.ingestion.linux_sandbox import restrict_parser
pdf, job, sibling = map(Path, sys.argv[1:])
restrict_parser(pdf, job)
assert pdf.read_bytes() == b'fixture'
(job / 'result').write_bytes(b'ok')
for operation in (sibling.read_bytes, lambda: pdf.write_bytes(b'changed'), socket.socket):
    try:
        operation()
    except PermissionError:
        continue
    raise AssertionError('Unexpected parser permission')
"""
    subprocess.run(
        [sys.executable, "-c", check, str(pdf), str(scratch), str(other)], check=True, timeout=10
    )


@pytest.mark.parametrize(
    "addresses",
    [
        ["127.0.0.1"],
        ["10.0.0.1"],
        ["169.254.169.254"],
        ["::1"],
        ["::127.0.0.1"],
        ["64:ff9b::a9fe:a9fe"],
        ["fc00::1"],
        ["8.8.8.8", "192.168.1.1"],
        [],
    ],
)
def test_dns_rejects_nonpublic_or_mixed_answers(monkeypatch, addresses):
    monkeypatch.setattr(
        source_policy.socket,
        "getaddrinfo",
        lambda *a, **kw: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443)) for ip in addresses
        ],
    )
    with pytest.raises(ValueError, match="non-public"):
        source_policy.require_public_address(PDF)


def test_dns_is_checked_on_each_redirect_before_sending(monkeypatch):
    sent, resolved = [], []
    destination = "https://other.gov.bd/redirect.pdf"

    def handler(request):
        sent.append(str(request.url))
        return httpx.Response(302, headers={"location": destination})

    client, http = transport(handler, monkeypatch)

    def check(url):
        resolved.append(url)
        if url == destination:
            raise ValueError("non-public IP")

    monkeypatch.setattr(acquire, "require_public_address", check)
    with client, pytest.raises(ValueError, match="non-public"):
        http._request(PAGE, lambda _: True, 100)
    assert resolved == [PAGE, destination] and sent == [PAGE]


def test_isolated_pdf_extraction_and_failure_preserve_exports(tmp_path, monkeypatch):
    pdf = tmp_path / "synthetic.pdf"
    pdf.write_bytes(pdf_bytes())
    output = tmp_path / "output"
    run_linux = pdf_sandbox._extract_linux

    def assert_local_scratch(request):
        details = json.loads(request.read_text(encoding="utf-8"))
        staged_pdf = Path(details["path"])
        scratch = Path(details["output"])
        assert staged_pdf.read_bytes() == pdf.read_bytes()
        assert staged_pdf.parent == scratch.parent and not staged_pdf.is_relative_to(scratch)
        assert not scratch.is_relative_to(output)
        return run_linux(request)

    monkeypatch.setattr(pdf_sandbox, "_extract_linux", assert_local_scratch)
    assert pdf_sandbox.write_extraction(pdf, output)["status"] == "extracted"
    before = {p.name: p.read_bytes() for p in output.iterdir()}
    pdf.write_bytes(b"%PDF-invalid")
    with pytest.raises(ValueError, match="PDF extraction"):
        pdf_sandbox.write_extraction(pdf, output)
    assert {p.name: p.read_bytes() for p in output.iterdir()} == before


def test_extraction_deadline_kills_child_and_leaves_no_exports(monkeypatch, tmp_path):
    pdf = tmp_path / "synthetic.pdf"
    pdf.write_bytes(pdf_bytes())
    monkeypatch.setattr(pdf_sandbox, "EXTRACTION_TIMEOUT_SECONDS", 0.001)
    processes = []
    popen = subprocess.Popen

    def start(*args, **kwargs):
        child = popen(*args, **kwargs)
        processes.append(child)
        return child

    monkeypatch.setattr(pdf_sandbox.subprocess, "Popen", start)
    with pytest.raises(ValueError, match="wall-clock"):
        pdf_sandbox.write_extraction(pdf, tmp_path / "output")
    assert processes and all(p.poll() is not None for p in processes)
    assert not list((tmp_path / "output").iterdir())


@pytest.mark.parametrize("work", ["data = bytearray(256 * 1024 * 1024)", "while True: pass"])
@pytest.mark.skipif(
    sys.platform != "linux", reason="The parser runs on Linux, including on Docker Desktop."
)
def test_real_subprocess_memory_and_cpu_limits(work, tmp_path):
    ready = tmp_path / "limits-applied"
    code = (
        "from services.ingestion.pdf_sandbox import apply_limits\n"
        "from pathlib import Path\n"
        "import sys\n"
        "apply_limits(memory_bytes=128 * 1024 * 1024, cpu_seconds=1)\n"
        "Path(sys.argv[1]).write_text('ready')\n" + work
    )
    result = subprocess.run(
        [sys.executable, "-c", code, str(ready)],
        cwd=Path(__file__).resolve().parents[3],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=15,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
    )
    assert ready.exists(), "The child must establish the OS limits before attempting hostile work."
    assert result.returncode != 0
