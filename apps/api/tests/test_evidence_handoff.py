"""Evidence first, prose second (WORK_ALLOCATION.md, Sojib acceptance and handoff).

- An officer reaches the right page of a held-back document while generation is down,
  with auth off and, with AUTH_MODE=required, only through a grant.
- Rabbani gets real /search and /ask responses for a supported passage, missing evidence
  and an unavailable model (tests/fixtures/evidence/*.json). CI compares them with the API;
  regenerate with UPDATE_EVIDENCE_FIXTURES=1 when the contract changes on purpose.
"""

import hashlib
import inspect
import json
import os
import time

import pytest
from app.agents import tool_policy
from app.main import app
from app.routers import api as routes
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from services.auth.seed_demo import seed
from services.common.config import ROOT, get_settings
from services.common.database import get_engine
from services.common.models import Chunk, Document, DocumentAccess, DocumentGrant
from services.mcp_server.tools import law_tools

FIXTURES = ROOT / "apps/api/tests/fixtures/evidence"
# Never in any development or evaluation set: the retriever was not tuned on it.
HELD_BACK = "HELD-BACK-1"
PAGES = {
    1: "সরকারি কর্মচারী প্রশিক্ষণ বিধিমালা। প্রথম অধ্যায়: সংজ্ঞা ও প্রয়োগ।",
    2: (
        "৫। বৈদেশিক প্রশিক্ষণ ভাতা।\n(১) প্রশিক্ষণ শেষ হওয়ার ৩০ (ত্রিশ) দিনের মধ্যে কর্মচারী "
        "ভাতার দাবি দাখিল করিবেন। তবে, মন্ত্রণালয় অনুমোদন করিলে এই সময়সীমা ১৫ দিন বৃদ্ধি "
        "করা যাইবে।"
    ),
    3: "৬। প্রতিবেদন দাখিল। প্রশিক্ষণ শেষে কর্মচারী লিখিত প্রতিবেদন জমা দিবেন।",
}
TOOLS = {
    tool.__name__: tool
    for tool in [
        law_tools.search_laws, law_tools.get_passage, law_tools.get_document_metadata,
        law_tools.get_document_page, law_tools.list_documents, law_tools.system_status,
    ]
}


async def direct_call(name, arguments=None):
    """The real MCP tool functions in-process (the transport is tested separately)."""
    result = TOOLS[name](**(arguments or {}))
    return await result if inspect.isawaitable(result) else result


@pytest.fixture
def client(database, monkeypatch):
    # Nothing listens on port 9: every model call fails as an outage would.
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("OLLAMA_TIMEOUT_SECONDS", "5")
    monkeypatch.setenv("ENABLE_EMBEDDINGS", "false")
    get_settings.cache_clear()
    monkeypatch.setattr(routes, "call_tool", direct_call)
    monkeypatch.setattr(tool_policy, "call_tool", direct_call)
    with Session(get_engine()) as session, session.begin():
        session.add(Document(
            id=HELD_BACK, title="সরকারি কর্মচারী প্রশিক্ষণ বিধিমালা", agency="test",
            official_url="about:blank", sha256="1" * 64, local_filename="missing.pdf",
        ))
        session.flush()
        for page, text in PAGES.items():
            session.add(Chunk(
                id=hashlib.sha256(f"{HELD_BACK}:{page}".encode()).hexdigest(),
                document_id=HELD_BACK, page=page, text=text,
            ))
    with TestClient(app) as test_client:
        yield test_client


QUESTION = "বৈদেশিক প্রশিক্ষণ ভাতার দাবি কত দিনের মধ্যে দাখিল করতে হবে?"
UNRELATED = "নৌকা বাইচ প্রতিযোগিতার পুরস্কার কী?"


def test_officer_reaches_the_page_while_generation_is_down(client):
    answer = client.post("/api/ask", json={"question": QUESTION}).json()
    assert answer["status"] == "model_unavailable" and answer["citations"] == []
    first = answer["evidence"][0]
    assert (first["document_id"], first["page"]) == (HELD_BACK, 2)
    # The exception travels with its condition in the same passage.
    assert "৩০ (ত্রিশ) দিনের" in first["text"] and "তবে," in first["text"]
    page = client.get(f"/api/documents/{HELD_BACK}/pages/{first['page']}").json()
    assert [item["chunk_id"] for item in page["passages"]] == [first["chunk_id"]]


@pytest.fixture
def auth_required(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "required")
    monkeypatch.setenv("MCP_SCOPE_KEY", "k" * 48)


@pytest.fixture
def signed_in(auth_required, client):
    """officer.a holds a grant on the restricted held-back document; officer.b does not."""
    passwords = seed()
    with Session(get_engine()) as session, session.begin():
        session.add(DocumentAccess(document_id=HELD_BACK, classification="restricted",
                                   updated_by="test", updated_at=time.time()))
        session.add(DocumentGrant(document_id=HELD_BACK, user_id="u-officer-a",
                                  granted_by="test", granted_at=time.time()))

    def login(username):
        client.cookies.clear()
        response = client.post(
            "/api/auth/login", json={"username": username, "password": passwords[username]}
        )
        assert response.status_code == 200, response.text

    return login


def test_with_auth_only_a_granted_officer_reaches_the_page(client, signed_in):
    signed_in("officer.a")
    answer = client.post("/api/ask", json={"question": QUESTION}).json()
    first = answer["evidence"][0]
    assert answer["status"] == "model_unavailable"
    assert (first["document_id"], first["page"]) == (HELD_BACK, 2) and "তবে," in first["text"]
    assert client.get(f"/api/documents/{HELD_BACK}/pages/2").status_code == 200

    signed_in("officer.b")
    answer = client.post("/api/ask", json={"question": QUESTION}).json()
    assert all(item["document_id"] != HELD_BACK for item in answer["evidence"])
    assert "৩০ (ত্রিশ)" not in json.dumps(answer, ensure_ascii=False)
    hidden = client.get(f"/api/documents/{HELD_BACK}/pages/2")
    missing = client.get("/api/documents/NO-SUCH-DOCUMENT/pages/2")
    assert hidden.status_code == missing.status_code == 404


def normalized(response) -> dict:
    """Stable fixture form: no trace IDs, timings or machine-specific versions."""
    body = response.json()
    if "trace_id" in body:
        body["trace_id"] = "<trace-id>"
    for step in body.get("trace", []):
        for key in ("started_at", "duration_ms", "elapsed_ms"):
            if key in step:
                step[key] = f"<{key}>"
    if "versions" in body:
        body["versions"] = {key: f"<{key}>" for key in sorted(body["versions"])}
    return {"status": response.status_code, "body": body}


def fixture_cases(client) -> dict:
    cases = {
        "search-supported": (
            f"GET /api/search?q={QUESTION}", client.get("/api/search", params={"q": QUESTION})
        ),
        "search-missing-evidence": (
            f"GET /api/search?q={UNRELATED}", client.get("/api/search", params={"q": UNRELATED})
        ),
        "ask-missing-evidence": (
            f'POST /api/ask {{"question": "{UNRELATED}"}}',
            client.post("/api/ask", json={"question": UNRELATED}),
        ),
        "ask-model-unavailable": (
            f'POST /api/ask {{"question": "{QUESTION}"}}',
            client.post("/api/ask", json={"question": QUESTION}),
        ),
    }
    return {name: {"request": request, **normalized(response)}
            for name, (request, response) in cases.items()}


def test_web_fixtures_match_the_api(client):
    cases = fixture_cases(client)
    assert cases["search-missing-evidence"]["body"]["evidence"] == []
    assert cases["ask-missing-evidence"]["body"]["status"] == "not_found"
    assert cases["ask-model-unavailable"]["body"]["status"] == "model_unavailable"
    if os.environ.get("UPDATE_EVIDENCE_FIXTURES") == "1":
        # Writing and then comparing always passes, so CI must never regenerate.
        assert not os.environ.get("CI"), "UPDATE_EVIDENCE_FIXTURES must not be set in CI"
        FIXTURES.mkdir(parents=True, exist_ok=True)
        for name, case in cases.items():
            (FIXTURES / f"{name}.json").write_text(
                json.dumps(case, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
    for name, case in cases.items():
        stored = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
        assert stored == case, name
