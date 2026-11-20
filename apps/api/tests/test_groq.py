"""Hosted answers retain grounding checks and fail without exposing credentials."""

import json

import httpx
import pytest

from services.common.config import get_settings
from services.common.contracts import Evidence, SearchResult
from services.mcp_server.tools.law_tools import system_status
from services.rag import generator, groq


@pytest.fixture
def hosted(monkeypatch):
    monkeypatch.setenv("ANSWER_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "fake-test-secret")
    get_settings.cache_clear()


def mock_http(monkeypatch, handler):
    client = httpx.AsyncClient
    monkeypatch.setattr(
        groq.httpx,
        "AsyncClient",
        lambda **kwargs: client(transport=httpx.MockTransport(handler), **kwargs),
    )


def search():
    return SearchResult(
        evidence=[
            Evidence(
                chunk_id="real-chunk",
                document_id="TEST",
                title="Test policy",
                agency="Test",
                page=1,
                text="Officers must complete training within 30 days.",
                official_url="https://example.gov.bd/policy.pdf",
                score=1,
                retrieval_methods=["lexical"],
            )
        ]
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("bad_quote", [False, True])
async def test_groq_answers_still_validate_citations(hosted, monkeypatch, bad_quote):
    def respond(request):
        assert str(request.url) == groq.BASE_URL + "/chat/completions"
        assert request.headers["authorization"] == "Bearer fake-test-secret"
        payload = json.loads(request.content)
        assert payload["response_format"]["type"] == "json_schema"
        assert payload["stream"] is False
        assert "format" not in payload and "options" not in payload
        content = json.dumps(
            {
                "answer": "Officers must complete training within 30 days.",
                "citations": [
                    {
                        "chunk_id": "E1",
                        "quote": (
                            "Training lasts 99 days."
                            if bad_quote
                            else "Officers must complete training within 30 days."
                        ),
                    }
                ],
            }
        )
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": content},
                    }
                ]
            },
        )

    mock_http(monkeypatch, respond)
    answer = await generator.generate_answer("Training deadline?", "en", search())
    assert answer.status == ("invalid_citations" if bad_quote else "grounded")
    if not bad_quote:
        assert answer.citations[0].chunk_id == "real-chunk"


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [401, 429, 503])
async def test_provider_errors_preserve_evidence_without_leaking_response(
    hosted,
    monkeypatch,
    status,
):
    mock_http(
        monkeypatch,
        lambda request: httpx.Response(
            status,
            json={"error": "fake-test-secret private-provider-error"},
        ),
    )
    answer = await generator.generate_answer("Training deadline?", "en", search())
    assert answer.status == "model_unavailable" and answer.evidence
    assert "private-provider-error" not in answer.model_dump_json()
    assert "fake-test-secret" not in answer.model_dump_json()


@pytest.mark.asyncio
async def test_groq_health_checks_configured_model(hosted, monkeypatch):
    mock_http(
        monkeypatch,
        lambda request: httpx.Response(
            200,
            json={"data": [{"id": get_settings().groq_model}]},
        ),
    )
    result = await groq.model_status()
    assert result["status"] == "ready" and result["provider"] == "groq"
    assert "fake-test-secret" not in str(result)
    assert "fake-test-secret" not in repr(get_settings())


@pytest.mark.asyncio
async def test_missing_key_and_empty_retrieval_never_call_groq(hosted, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    get_settings.cache_clear()

    def forbidden(request):
        pytest.fail("Unconfigured generation or empty retrieval must not call Groq")

    mock_http(monkeypatch, forbidden)
    assert (await groq.model_status())["status"] == "unavailable"
    assert (await generator.generate_answer("q", "en", search())).status == "model_unavailable"
    assert (await generator.generate_answer("q", "en", SearchResult())).status == "not_found"


def test_mcp_diagnostic_reports_hosted_answer_model(database, hosted):
    configuration = system_status()["configuration"]
    assert configuration["answer_provider"] == "groq"
    assert configuration["answer_model"] == get_settings().groq_model
