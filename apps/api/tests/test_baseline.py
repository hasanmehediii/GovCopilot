import hashlib
from types import SimpleNamespace

import pytest
from app.main import app
from app.services.mcp_client import decode_tool_result
from fastapi.testclient import TestClient
from mcp import Client
from sqlalchemy import select
from sqlalchemy.orm import Session
from structlog.testing import capture_logs

from services.common.contracts import Evidence, SearchResult
from services.common.models import AuditEvent, Chunk, Document
from services.ingestion.legal_chunker import chunk_pages
from services.mcp_server.audit import log_event, verify_chain
from services.pii.anonymizer import redact
from services.rag.generator import generate_answer
from services.rag.guardrails import GroundedOutput, validate_citations
from services.rag.retriever import hybrid_search, tokens


def seed(engine):
    with Session(engine) as session, session.begin():
        session.add(
            Document(
                id="SYNTHETIC-TEST",
                title="Synthetic test document",
                agency="Test fixture",
                official_url="https://example.test/synthetic.pdf",
                sha256="a" * 64,
                local_filename="synthetic.pdf",
                embedding_model=None,
            )
        )
        session.flush()
        session.add(
            Chunk(
                id="test-chunk",
                document_id="SYNTHETIC-TEST",
                page=2,
                text="Synthetic service checklist. সেবা সহজীকরণ পরীক্ষা।",
                embedding=None,
            )
        )


@pytest.mark.asyncio
async def test_retrieval_bangla_english_and_absent(database):
    seed(database)
    for question in ["checklist", "সেবা সহজীকরণ"]:
        result = await hybrid_search(question)
        assert result.evidence[0].page == 2
        assert result.evidence[0].chunk_id == "test-chunk"
    assert (await hybrid_search("astronauts")).evidence == []
    assert (await hybrid_search("checklist", document_id="missing")).evidence == []
    assert "সহজীকরণ" in tokens("সেবা সহজীকরণ পরীক্ষা।")


@pytest.mark.asyncio
async def test_empty_corpus_abstains_without_model():
    answer = await generate_answer("Unknown", "en", SearchResult())
    assert answer.status == "not_found"
    assert answer.citations == []


def test_citation_integrity():
    evidence = [
        Evidence(
            chunk_id="C1",
            document_id="D1",
            title="Synthetic",
            agency="Test",
            page=1,
            text="Exact synthetic excerpt.",
            official_url="https://example.test/file.pdf",
            score=1,
            retrieval_methods=["lexical"],
        )
    ]
    good = GroundedOutput(answer="Summary", citations=[{"chunk_id": "C1", "quote": "synthetic"}])
    assert validate_citations(good, evidence)[0].page == 1
    for citations in [
        [],
        [{"chunk_id": "fake", "quote": "synthetic"}],
        [{"chunk_id": "C1", "quote": "Invented text"}],
        [{"chunk_id": "C1", "quote": " "}],
    ]:
        with pytest.raises(ValueError):
            validate_citations(GroundedOutput(answer="Summary", citations=citations), evidence)


def test_citation_rejects_trivially_short_quotes():
    evidence = [
        Evidence(
            chunk_id="C1",
            document_id="D1",
            title="Policy",
            agency="Cabinet Division",
            page=1,
            text="The policy is a clear excerpt with ক and সেবা সহজীকরণ।",
            official_url="https://example.test/file.pdf",
            score=1,
            retrieval_methods=["lexical"],
        )
    ]
    for short_quote in ["a", "The", "is", "ক", "   a   ", "  is  "]:
        with pytest.raises(ValueError):
            validate_citations(
                GroundedOutput(
                    answer="Summary",
                    citations=[{"chunk_id": "C1", "quote": short_quote}],
                ),
                evidence,
            )

    valid = GroundedOutput(answer="Summary", citations=[{"chunk_id": "C1", "quote": "policy"}])
    assert validate_citations(valid, evidence)[0].chunk_id == "C1"


def test_audit_tampering_detected(database):
    log_event("test", {"count": 1})
    log_event("test", {"count": 2})
    assert verify_chain()["valid"]
    with Session(database) as session, session.begin():
        event = session.scalar(select(AuditEvent).order_by(AuditEvent.id))
        event.payload = {"count": 999}
    assert not verify_chain()["valid"]


def test_audit_failure_counts_verified_events_despite_id_gaps(database):
    ids = [log_event("test", {"count": count})["id"] for count in range(4)]
    with Session(database) as session, session.begin():
        session.delete(session.get(AuditEvent, ids[1]))
    # Only the first event verifies; the next one no longer links to its predecessor.
    assert verify_chain() == {"valid": False, "checked": 1, "failed_event": ids[2]}


def test_pii_english_bangla_and_no_leakage():
    output = redact("Synthetic: 01712345678, ০১৭১২৩৪৫৬৭৮, test@example.test")
    assert "01712345678" not in output["text"]
    assert "০১৭১২৩৪৫৬৭৮" not in output["text"]
    assert "test@example.test" not in output["text"]
    assert len(output["spans"]) == 3
    assert not any("value" in span for span in output["spans"])


def test_chunk_pages_preserves_page_and_makes_progress():
    chunks = list(chunk_pages([(3, "one two three four five six seven eight")], size=10, overlap=9))
    assert chunks and all(page == 3 for page, _ in chunks)
    assert len(chunks) < 40


@pytest.mark.asyncio
async def test_real_http_mcp_roundtrip(mcp_http):
    from services.common.config import get_settings

    async with Client(get_settings().mcp_url, raise_exceptions=False) as client:
        names = {tool.name for tool in (await client.list_tools()).tools}
        assert {"search_laws", "get_passage", "redact_text"}.issubset(names)
        result = await client.call_tool("search_laws", {"query": "unknown"})
        assert not result.is_error
        assert decode_tool_result(result)["evidence"] == []
        missing = await client.call_tool("get_passage", {"chunk_id": "../../outside"})
        assert missing.is_error


def test_api_uses_mcp_and_no_source_abstention(mcp_http):
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert "search_laws" in client.get("/api/mcp/tools").json()["tools"]
        response = client.post("/api/ask", json={"question": "unknown", "language": "en"})
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "not_found"
        assert response.json()["trace_id"] == response.headers["X-Trace-Id"]
        assert client.post("/api/ask", json={"question": ""}).status_code == 422


def test_api_mcp_unavailable_is_explicit(database, monkeypatch):
    from services.common.config import get_settings

    monkeypatch.setenv("MCP_URL", "http://127.0.0.1:1/mcp")
    get_settings.cache_clear()
    with TestClient(app) as client:
        result = client.post("/api/ask", json={"question": "hello"})
        assert result.status_code == 503
        assert result.json()["error"]["trace_id"]


@pytest.mark.parametrize("wrapped", [False, True])
def test_ask_failure_logs_cause_without_request_text(database, monkeypatch, wrapped):
    import app.routers.api as routes

    secret = "সংবেদনশীল প্রশ্ন secret-question-text"

    async def failing(state):
        try:
            raise KeyError(state["question"])
        except KeyError as cause:
            # Like anyio: the cause was raised (has a traceback) before being grouped.
            if wrapped:
                raise ExceptionGroup("task group", [cause]) from None
            raise

    monkeypatch.setattr(routes, "question_graph", SimpleNamespace(ainvoke=failing))
    with capture_logs() as logs, TestClient(app) as client:
        result = client.post("/api/ask", json={"question": secret})
    assert result.status_code == 503
    entry = next(log for log in logs if log["event"] == "question_failed")
    assert entry["error_type"] == "KeyError"
    assert entry["error_at"].startswith("test_baseline.py:") and "failing" in entry["error_at"]
    assert entry["trace_id"] == result.json()["error"]["trace_id"]
    assert "secret-question-text" not in str(logs)


def test_health_tells_unreachable_mcp_from_failed_database_query(mcp_http, database):
    with TestClient(app) as client:
        assert client.get("/api/health").json()["dependencies"]["mcp"]["status"] == "ready"
        with database.begin() as connection:
            connection.exec_driver_sql("ALTER TABLE documents RENAME TO documents_offline")
        mcp = client.get("/api/health").json()["dependencies"]["mcp"]
        assert mcp["status"] == "unavailable" and mcp["reachable"] is True
        assert "database" in mcp["detail"] and "Start the MCP server" not in mcp["detail"]


def test_readiness_error_keeps_string_message(database, monkeypatch):
    import app.routers.api as routes

    async def dependencies():
        ready = {"status": "ready"}
        return {
            "database": ready,
            "mcp": {"status": "unavailable", "reachable": False, "detail": "Start MCP."},
            "ollama": {"status": "missing_models", "missing": ["qwen2.5:3b"]},
            "redis": {"status": "unavailable", "required": False},
        }

    monkeypatch.setattr(routes, "dependency_status", dependencies)
    with TestClient(app) as client:
        result = client.get("/api/ready")
    error = result.json()["error"]
    assert result.status_code == 503
    assert error["message"] == "Not ready: mcp, ollama."
    assert error["trace_id"] == result.headers["X-Trace-Id"]
    assert error["health"]["dependencies"]["mcp"]["reachable"] is False

    async def all_ready():
        return {name: {"status": "ready"} for name in ["database", "mcp", "ollama", "redis"]}

    monkeypatch.setattr(routes, "dependency_status", all_ready)
    with TestClient(app) as client:
        assert client.get("/api/ready").json()["status"] == "ready"


def test_health_reports_unreachable_mcp(database, monkeypatch):
    from services.common.config import get_settings

    monkeypatch.setenv("MCP_URL", "http://127.0.0.1:1/mcp")
    get_settings.cache_clear()
    with TestClient(app) as client:
        mcp = client.get("/api/health").json()["dependencies"]["mcp"]
    assert mcp == {
        "status": "unavailable",
        "reachable": False,
        "detail": "Start the MCP server on port 3001.",
    }


def test_manifest_rejects_escape_and_unauthorized_sources(tmp_path, monkeypatch):
    import csv

    import services.ingestion.manifest as manifest

    monkeypatch.setattr(manifest, "ROOT", tmp_path)
    row = {
        "source_id": "TEST",
        "agency": "Synthetic",
        "title": "Test fixture",
        "source_page_url": "https://example.gov.bd/policies",
        "official_pdf_url": "https://example.gov.bd/file.pdf",
        "local_filename": "../../outside.pdf",
        "sha256": "a" * 64,
        "verification_status": "verified",
    }
    file = tmp_path / "manifest.csv"
    with file.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)
    with pytest.raises(ValueError, match="inside data/raw"):
        manifest.read_manifest(file)
    assert not manifest.official_url("https://gov.bd.attacker.test/file.pdf")


@pytest.mark.asyncio
async def test_pdf_ingestion_idempotent_and_checksum_checked(database, tmp_path, monkeypatch):
    import pymupdf

    import services.ingestion.embed_and_index as ingest

    monkeypatch.setattr(ingest, "ROOT", tmp_path)
    raw = tmp_path / "data/raw"
    raw.mkdir(parents=True)
    file = raw / "fixture.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "Synthetic ingestion fixture. No government facts.")
        pdf.save(file)
    row = {
        "source_id": "PDF-TEST",
        "title": "Synthetic",
        "agency": "Test",
        "official_pdf_url": "https://example.test/file.pdf",
        "local_filename": "fixture.pdf",
        "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
    }
    assert (await ingest.ingest_row(row))["status"] == "indexed"
    assert (await ingest.ingest_row(row))["status"] == "unchanged"
    assert (await hybrid_search("ingestion")).evidence[0].page == 1
    row["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="Checksum mismatch"):
        await ingest.ingest_row(row)
