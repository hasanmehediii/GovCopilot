"""Pilot preflight must not report a stale or unavailable demo as ready."""

import csv
import hashlib
import json

import httpx
import pymupdf
import pytest

from eval.demo_check import approved_snapshot, check_demo, main
from services.ingestion import manifest


@pytest.fixture
def pilot(tmp_path, monkeypatch):
    monkeypatch.setattr(manifest, "ROOT", tmp_path)
    raw = tmp_path / "data/raw"
    reviewed = tmp_path / "data/reviewed"
    raw.mkdir(parents=True)
    reviewed.mkdir()
    rows = []
    documents = []
    for index in range(6):
        source_id = f"TEST-{index}"
        pdf = raw / f"{source_id}.pdf"
        with pymupdf.open() as document:
            document.new_page().insert_text((72, 72), f"Synthetic checklist {index}.")
            document.save(pdf)
        digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
        artifact = reviewed / f"{source_id}.json"
        artifact.write_text(
            json.dumps(
                {
                    "filename": pdf.name,
                    "sha256": digest,
                    "page_count": 1,
                    "pages": [{"page": 1, "text": f"Synthetic checklist {index}."}],
                }
            ),
            encoding="utf-8",
        )
        text_hash = hashlib.sha256(artifact.read_bytes()).hexdigest()
        rows.append(
            {
                "source_id": source_id,
                "agency": "Synthetic test agency",
                "title": source_id,
                "source_page_url": "https://mopa.gov.bd/pages/policies",
                "official_pdf_url": f"https://mopa.gov.bd/{source_id}.pdf",
                "local_filename": pdf.name,
                "sha256": digest,
                "verification_status": "approved",
                "reviewed_text_file": f"reviewed/{artifact.name}",
                "reviewed_text_sha256": text_hash,
            }
        )
        documents.append(
            {
                "id": source_id,
                "title": source_id,
                "agency": "Synthetic test agency",
                "official_url": rows[-1]["official_pdf_url"],
                "pdf_sha256": digest,
                "reviewed_text_sha256": text_hash,
                "embedding_model": None,
                "indexed_pages": [1],
            }
        )
    with (tmp_path / "data/source_register.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    golden = tmp_path / "eval/golden_qa.jsonl"
    golden.parent.mkdir()
    cases = [
        {
            "id": f"Q-{index}",
            "question": "Synthetic checklist?",
            "answerable": index < 20,
            "expected_pages": [{"document_id": f"TEST-{index % 6}", "page": 1}]
            if index < 20
            else [],
            "expected_points": ["Synthetic checklist"] if index < 20 else [],
        }
        for index in range(30)
    ]
    golden.write_text("\n".join(json.dumps(case) for case in cases), encoding="utf-8")
    requests = []

    def respond(request):
        requests.append(request)
        if request.url.path in {"/ask", "/sources"}:
            return httpx.Response(200, text="Synthetic web route")
        if request.url.path == "/api/health":
            return httpx.Response(
                200,
                json={
                    "dependencies": {
                        key: {"status": "ready"} for key in ("database", "mcp", "ollama")
                    }
                },
            )
        if request.url.path == "/api/mcp/tools":
            return httpx.Response(
                200,
                json={
                    "tools": [
                        "search_laws",
                        "get_document_page",
                        "get_document_metadata",
                    ]
                },
            )
        if request.url.path == "/api/documents":
            return httpx.Response(200, json={"documents": documents})
        raise AssertionError(f"Unexpected request: {request.method} {request.url.path}")

    return tmp_path, documents, golden, requests, respond


@pytest.mark.asyncio
async def test_ready_runtime_never_implies_human_acceptance_or_writes(pilot):
    root, _, _, requests, respond = pilot
    before = {
        path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()
    }
    report = await check_demo(root, "http://test", httpx.MockTransport(respond))
    assert report["technical_ready"] is True
    assert report["human_acceptance"] == "pending_separate_review"
    assert all(request.method == "GET" for request in requests)
    after = {
        path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()
    }
    assert before == after
    assert not list(root.rglob("*.db"))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change", ["pdf_sha256", "reviewed_text_sha256", "indexed_pages", "missing"]
)
async def test_stale_or_incomplete_live_corpus_cannot_pass(pilot, change):
    root, documents, _, _, respond = pilot
    if change == "missing":
        documents.pop()
    else:
        documents[0][change] = [2] if change == "indexed_pages" else "0" * 64
    report = await check_demo(root, "http://test", httpx.MockTransport(respond))
    assert report["technical_ready"] is False
    assert (
        next(check for check in report["checks"] if check["check"] == "indexed_corpus")["passed"]
        is False
    )


@pytest.mark.asyncio
async def test_failure_report_lists_owners_without_echoing_response_secrets(pilot):
    root, _, _, _, _ = pilot
    secret = "synthetic-sensitive-upstream-detail"
    report = await check_demo(
        root,
        "http://test",
        httpx.MockTransport(
            lambda request: httpx.Response(503, text=secret),
        ),
    )
    assert report["technical_ready"] is False
    assert secret not in json.dumps(report)
    assert {check["owner"] for check in report["checks"] if not check["passed"]} >= {
        "Farhan",
        "Akram",
        "Akram + Sojib",
        "Sojib",
    }


@pytest.mark.asyncio
async def test_absent_local_pdf_or_invalid_question_count_cannot_pass(pilot):
    root, _, golden, _, respond = pilot
    next((root / "data/raw").glob("*.pdf")).unlink()
    golden.write_text(golden.read_text(encoding="utf-8").splitlines()[0], encoding="utf-8")
    report = await check_demo(root, "http://test", httpx.MockTransport(respond))
    failures = {check["check"] for check in report["checks"] if not check["passed"]}
    assert {"approved_artifacts", "question_labels", "indexed_corpus"} <= failures


def test_tampered_local_artifact_is_rejected(pilot):
    root, _, _, _, _ = pilot
    artifact = next((root / "data/reviewed").glob("*.json"))
    artifact.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        approved_snapshot(root)


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["/api/health", "/api/mcp/tools", "/api/documents"])
async def test_malformed_success_payload_is_not_ready(pilot, path):
    root, _, _, _, respond = pilot

    def malformed(request):
        return httpx.Response(200, json=None) if request.url.path == path else respond(request)

    report = await check_demo(root, "http://test", httpx.MockTransport(malformed))
    assert report["technical_ready"] is False


@pytest.mark.parametrize("ready, expected", [(True, 0), (False, 2)])
def test_cli_exit_status_and_explicit_report_output(tmp_path, monkeypatch, ready, expected):
    async def result(*args):
        return {"technical_ready": ready, "human_acceptance": "pending_separate_review"}

    output = tmp_path / "reports/demo.json"
    monkeypatch.setattr("eval.demo_check.check_demo", result)
    monkeypatch.setattr("sys.argv", ["demo_check", "--output", str(output)])
    assert main() == expected
    assert json.loads(output.read_text(encoding="utf-8"))["technical_ready"] is ready
