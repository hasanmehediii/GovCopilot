"""Source-scoped Q&A over real HTTP MCP, with synthetic PDFs and a fake answer model."""

import hashlib
import json
from types import SimpleNamespace

import httpx
import pymupdf
import pytest
from app.main import app
from fastapi.testclient import TestClient
from mcp import Client
from sqlalchemy.orm import Session

import services.common.source_files as files
import services.rag.generator as generator
from services.common.config import get_settings
from services.common.contracts import Evidence
from services.common.models import Chunk, Document
from services.rag.guardrails import GroundedOutput, validate_citations


@pytest.fixture
def sources(database, tmp_path, monkeypatch):
    monkeypatch.setattr(files, "ROOT", tmp_path)
    raw = tmp_path / "data/raw"
    raw.mkdir(parents=True)
    for key in ["A", "B"]:
        path = raw / f"{key}.pdf"
        with pymupdf.open() as pdf:
            pdf.new_page().insert_text((72, 72), f"Synthetic checklist {key}.")
            pdf.save(path)
        with Session(database) as session, session.begin():
            session.add(
                Document(
                    id=f"TEST-{key}",
                    title=f"Synthetic {key}",
                    agency="Test fixture",
                    official_url=f"https://example.test/{key}.pdf",
                    sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    local_filename=f"{key}.pdf",
                    embedding_model=None,
                )
            )
            session.flush()
            session.add(
                Chunk(
                    id=f"CHUNK-{key}",
                    document_id=f"TEST-{key}",
                    page=1,
                    text=f"Synthetic checklist {key}.",
                    embedding=None,
                )
            )
    return raw


def fake_model(monkeypatch, quote="Synthetic checklist B."):
    def respond(request):
        assert request.url.path == "/api/chat"
        return httpx.Response(
            200,
            json={
                "message": {
                    "content": GroundedOutput(
                        answer="Synthetic answer, not government guidance.",
                        citations=[{"chunk_id": "CHUNK-B", "quote": quote}],
                    ).model_dump_json()
                }
            },
        )

    client = httpx.AsyncClient
    monkeypatch.setattr(
        generator,
        "httpx",
        SimpleNamespace(
            AsyncClient=lambda **kwargs: client(transport=httpx.MockTransport(respond), **kwargs),
            HTTPError=httpx.HTTPError,
        ),
    )


@pytest.mark.asyncio
async def test_mcp_document_tools_and_api_source_snapshot(sources, mcp_http):
    async with Client(get_settings().mcp_url) as mcp:
        names = {tool.name for tool in (await mcp.list_tools()).tools}
        assert {"get_document_metadata", "get_document_page"} <= names
        result = await mcp.call_tool("get_document_page", {"document_id": "TEST-B", "page": 1})
        assert not result.is_error
    with TestClient(app) as api:
        docs = api.get("/api/documents").json()["documents"]
        assert len(docs) == 2 and all("local_filename" not in doc for doc in docs)
        meta = api.get("/api/documents/TEST-B").json()
        assert meta["indexed_pages"] == [1] and len(meta["pdf_sha256"]) == 64
        assert "local_filename" not in meta
        page = api.get("/api/documents/TEST-B/pages/1").json()
        assert page["passages"] == [{"chunk_id": "CHUNK-B", "text": "Synthetic checklist B."}]
        assert api.get("/api/documents/missing/pages/1").status_code == 404
        assert api.get("/api/documents/TEST-B/pages/2").status_code == 404
        assert api.get("/api/documents/TEST-B/pages/0").status_code == 422
        assert api.get("/api/documents/missing/pdf").status_code == 404
        pdf = api.get("/api/documents/TEST-B/pdf")
        assert pdf.status_code == 200 and pdf.content == (sources / "B.pdf").read_bytes()
        assert pdf.headers["content-type"] == "application/pdf"
        assert pdf.headers["cache-control"] == "private, no-store"


def test_scoped_answer_and_trace_cross_mcp_boundary(sources, mcp_http, monkeypatch):
    fake_model(monkeypatch)
    with TestClient(app) as api:
        search = api.get("/api/search", params={"q": "checklist", "document_id": "TEST-B"})
        assert {item["document_id"] for item in search.json()["evidence"]} == {"TEST-B"}
        response = api.post(
            "/api/ask",
            json={
                "question": " checklist ",
                "language": "en",
                "document_id": "TEST-B",
            },
        )
        assert response.status_code == 200
        answer = response.json()
        assert answer["status"] == "grounded" and answer["citations"][0]["page"] == 1
        assert {item["document_id"] for item in answer["evidence"]} == {"TEST-B"}
        assert [step["action"] for step in answer["trace"]] == [
            "retrieve_via_mcp",
            "answer_with_citations",
        ]
        assert all(step["duration_ms"] >= 0 for step in answer["trace"])
        assert answer["trace_id"] == response.headers["x-trace-id"]
        absent = api.post("/api/ask", json={"question": "astronaut", "document_id": "TEST-B"})
        assert absent.json()["status"] == "not_found"
        assert len(absent.json()["trace"]) == 2
        assert api.post("/api/ask", json={"question": "   "}).status_code == 422
        assert (
            api.post(
                "/api/ask",
                json={
                    "question": "checklist",
                    "document_id": "../A",
                },
            ).status_code
            == 422
        )


@pytest.mark.parametrize("failure", ["tampered", "missing", "escape", "oversize"])
def test_source_snapshot_failures_are_explicit(sources, mcp_http, database, monkeypatch, failure):
    if failure == "tampered":
        with (sources / "B.pdf").open("ab") as stream:
            stream.write(b"changed")
    elif failure == "missing":
        (sources / "B.pdf").unlink()
    elif failure == "escape":
        with Session(database) as session, session.begin():
            session.get(Document, "TEST-B").local_filename = "../../outside.pdf"
    else:
        monkeypatch.setattr(files, "MAX_PDF_BYTES", 8)
    with TestClient(app) as api:
        result = api.get("/api/documents/TEST-B/pdf")
        assert result.status_code == 409
        assert result.json()["error"]["trace_id"] == result.headers["x-trace-id"]
        assert "content-disposition" not in result.headers


def test_citations_accept_canonical_whitespace_but_not_changed_facts():
    evidence = [
        Evidence(
            chunk_id="C",
            document_id="D",
            title="Synthetic",
            agency="Test",
            page=1,
            text="সেবা\nসহজীকরণ cafe\u0301 ১০ দিন।",
            official_url="https://example.test/a.pdf",
            score=1,
            retrieval_methods=["lexical"],
        )
    ]
    output = GroundedOutput(
        answer="Synthetic",
        citations=[
            {
                "chunk_id": "C",
                "quote": "সেবা সহজীকরণ café ১০ দিন।",
            }
        ],
    )
    assert validate_citations(output, evidence)[0].page == 1
    output.citations[0].quote = "সেবা সহজীকরণ café ২০ দিন।"
    with pytest.raises(ValueError):
        validate_citations(output, evidence)


@pytest.mark.asyncio
async def test_evaluator_over_api_and_real_mcp(sources, mcp_http, monkeypatch, tmp_path):
    import app.routers.api as routes

    from eval.run import corpus_snapshot, run

    fake_model(monkeypatch)

    async def dependencies():
        return {
            name: {"status": "ready", "configuration": {
                "answer_model": "fake-test-model", "evaluation_isolated": True,
            }}
            for name in ["database", "mcp", "ollama"]
        }

    monkeypatch.setattr(routes, "dependency_status", dependencies)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(base_url="http://test", transport=transport) as api:
        snapshot = await corpus_snapshot(api)
    lock = tmp_path / "lock.json"
    lock.write_text(json.dumps(snapshot), encoding="utf-8")
    questions = tmp_path / "questions.jsonl"
    cases = [
        {
            "id": "supported",
            "question": "checklist",
            "language": "en",
            "document_id": "TEST-B",
            "answerable": True,
            "expected_pages": [{"document_id": "TEST-B", "page": 1}],
        },
        {
            "id": "absent",
            "question": "astronaut",
            "language": "en",
            "document_id": "TEST-B",
            "answerable": False,
        },
    ]
    questions.write_text("\n".join(json.dumps(case) for case in cases), encoding="utf-8")
    args = SimpleNamespace(
        command="evaluate",
        api_url="http://test",
        questions=questions,
        corpus_lock=lock,
        mode="answers",
    )
    report = await run(args, transport=transport)
    assert report["metrics"]["failures"] == 0
    assert report["metrics"]["mean_expected_page_recall_at_k"] == 1
    assert report["metrics"]["correct_abstention_rate"] == 1
    assert report["configuration"]["answer_model"] == "fake-test-model"
    assert report["results"][0]["requires_human_answer_review"] is True
    assert report["results"][0]["citations_valid"] is True
    args.mode = "retrieval"
    report = await run(args, transport=transport)
    assert report["metrics"]["mean_expected_page_recall_at_k"] == 1
    assert report["metrics"]["correct_abstention_rate"] is None
    snapshot["TEST-B"]["pdf_sha256"] = "0" * 64
    lock.write_text(json.dumps(snapshot), encoding="utf-8")
    with pytest.raises(ValueError, match="differs from lock"):
        await run(args, transport=transport)
