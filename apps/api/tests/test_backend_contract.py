"""Backend contract used by evaluation (eval/run.py), the web UI and the Q&A workflow.

DRAFT: see docs/guideline/backend-contract.md. Renaming or removing a field below breaks
eval/golden_qa.jsonl or eval reports; change the doc and tell the consumers first.
Adding new optional fields is allowed and does not fail these tests.
"""

from typing import get_args

import pytest
from app.agents import tool_policy
from app.main import app
from fastapi.testclient import TestClient
from mcp import Client

from services.common.contracts import (
    AskRequest,
    AskResponse,
    Citation,
    DocumentSummary,
    Evidence,
    SearchResult,
    TraceStep,
)

CONTRACT_FIELDS = {
    AskRequest: {"question", "language", "top_k", "document_id"},
    AskResponse: {
        "answer",
        "status",
        "language",
        "citations",
        "evidence",
        "warnings",
        "trace_id",
        "trace",
    },
    SearchResult: {"evidence", "mode", "warnings"},
    Evidence: {
        "chunk_id",
        "document_id",
        "title",
        "agency",
        "page",
        "text",
        "official_url",
        "score",
        "retrieval_methods",
    },
    Citation: {"chunk_id", "title", "page", "quote", "official_url"},
    TraceStep: {"action", "duration_ms", "result_count", "status"},
    # Source version used by the evaluation corpus lock.
    DocumentSummary: {
        "id",
        "title",
        "agency",
        "official_url",
        "pdf_sha256",
        "reviewed_text_sha256",
        "embedding_model",
        "indexed_pages",
    },
}


@pytest.mark.parametrize("model", list(CONTRACT_FIELDS), ids=lambda model: model.__name__)
def test_contract_fields_are_kept(model):
    missing = CONTRACT_FIELDS[model] - set(model.model_fields)
    assert not missing, f"{model.__name__} lost contract fields: {sorted(missing)}"


def test_contract_values_and_limits_are_kept():
    # eval/run.py branches on every answer status; a new status needs an eval change.
    statuses = set(get_args(AskResponse.model_fields["status"].annotation))
    assert statuses == {"grounded", "not_found", "model_unavailable", "invalid_citations"}
    assert set(get_args(AskRequest.model_fields["language"].annotation)) == {"bn", "en"}

    AskRequest(question="q", top_k=1, document_id="MOPA-003")
    AskRequest(question="q", top_k=10)
    for invalid in [{"top_k": 0}, {"top_k": 11}, {"document_id": "../outside"}]:
        with pytest.raises(ValueError):
            AskRequest(question="q", **invalid)


def test_search_and_ask_routes_keep_their_inputs():
    paths = app.openapi()["paths"]
    search = {param["name"] for param in paths["/api/search"]["get"]["parameters"]}
    assert {"q", "top_k", "document_id"} <= search
    body = paths["/api/ask"]["post"]["requestBody"]["content"]["application/json"]["schema"]
    assert body["$ref"].endswith("/AskRequest")


@pytest.mark.asyncio
async def test_every_mcp_tool_has_one_access_group(mcp_http):
    from services.common.config import get_settings

    groups = [tool_policy.QA_TOOLS, tool_policy.GATEWAY_TOOLS, tool_policy.OPERATOR_TOOLS]
    async with Client(get_settings().mcp_url) as client:
        registered = {tool.name for tool in (await client.list_tools()).tools}
    classified = set().union(*groups)
    assert sum(len(group) for group in groups) == len(classified), "groups overlap"
    assert registered == classified, (
        f"unclassified: {sorted(registered - classified)}, stale: {sorted(classified - registered)}"
    )


@pytest.mark.asyncio
async def test_qa_workflow_refuses_tools_outside_allowlist(monkeypatch):
    calls = []

    async def fake_call_tool(name, arguments=None):
        calls.append(name)
        return {"evidence": []}

    monkeypatch.setattr(tool_policy, "call_tool", fake_call_tool)
    for name in ["redact_text", "verify_audit_chain", "request_source_acquisition", "unknown"]:
        with pytest.raises(tool_policy.ToolNotAllowed):
            await tool_policy.call_qa_tool(name, {})
    assert calls == []
    assert await tool_policy.call_qa_tool("search_laws", {"query": "q"}) == {"evidence": []}
    assert calls == ["search_laws"]


def test_ask_calls_only_allowlisted_tools(database, monkeypatch):
    calls = []

    async def fake_call_tool(name, arguments=None):
        calls.append(name)
        return SearchResult().model_dump()

    monkeypatch.setattr(tool_policy, "call_tool", fake_call_tool)
    with TestClient(app) as client:
        response = client.post("/api/ask", json={"question": "unknown", "language": "en"})
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "not_found"
    assert calls and set(calls) <= tool_policy.QA_TOOLS


def test_documents_route_keeps_its_envelope(mcp_http):
    with TestClient(app) as client:
        response = client.get("/api/documents")
    assert response.status_code == 200, response.text
    assert response.json() == {"documents": []}
