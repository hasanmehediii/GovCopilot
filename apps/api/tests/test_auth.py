"""Access contract v1 (docs/guideline/access-contract.md): denied examples D1–D10, D13, D14.

D11/D12 (case review) belong to the case API and are tested there.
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
from sqlalchemy import update
from sqlalchemy.orm import Session

from services.auth import scope as scope_module
from services.auth.access import Principal, document_scope
from services.auth.scope import ScopeError, service_scope, sign_scope, user_scope
from services.auth.seed_demo import FIXTURE_ID, seed
from services.common.config import ROOT, get_settings
from services.common.database import get_engine
from services.common.models import Chunk, Document, DocumentAccess, UserSession
from services.mcp_server import scope_guard
from services.mcp_server.tools import acquisition_tools, audit_tools, law_tools, pii_tools
from services.rag import generator

KEY = "k" * 48
REAL_ROUTE_CALL, REAL_QA_CALL = routes.call_tool, tool_policy.call_tool
PUBLIC_ID = "PUB-1"
UNCLASSIFIED_ID = "NEW-UNREVIEWED"
TOOLS = {
    tool.__name__: tool
    for tool in [
        law_tools.search_laws,
        law_tools.get_passage,
        law_tools.get_document_metadata,
        law_tools.get_document_page,
        law_tools.list_documents,
        law_tools.system_status,
        audit_tools.verify_audit_chain,
        pii_tools.redact_text,
        acquisition_tools.list_source_acquisitions,
        acquisition_tools.request_source_acquisition,
    ]
}


async def direct_call(name, arguments=None):
    """The real MCP tool functions in-process (the transport is tested separately)."""
    result = TOOLS[name](**(arguments or {}))
    return await result if inspect.isawaitable(result) else result


def add_document(document_id: str, text: str, classification: str | None) -> None:
    with Session(get_engine()) as session, session.begin():
        session.add(
            Document(
                id=document_id, title=document_id, agency="test", official_url="about:blank",
                sha256="0" * 64, local_filename="missing.pdf",
            )
        )
        session.flush()
        session.add(
            Chunk(
                id=hashlib.sha256(document_id.encode()).hexdigest(), document_id=document_id,
                page=1, text=text,
            )
        )
        if classification:
            session.add(
                DocumentAccess(
                    document_id=document_id, classification=classification,
                    updated_by="test", updated_at=time.time(),
                )
            )


@pytest.fixture
def secured(database, monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "required")
    monkeypatch.setenv("MCP_SCOPE_KEY", KEY)
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("OLLAMA_TIMEOUT_SECONDS", "5")
    get_settings.cache_clear()
    monkeypatch.setattr(routes, "call_tool", direct_call)
    monkeypatch.setattr(tool_policy, "call_tool", direct_call)
    add_document(PUBLIC_ID, "ছুটি নিয়ম public leave rule", "public")
    add_document(UNCLASSIFIED_ID, "ZX7341 unreviewed acquisition", None)
    passwords = seed()
    with TestClient(app) as client:
        yield client, passwords


def login(client, passwords, username):
    client.cookies.clear()
    response = client.post(
        "/api/auth/login", json={"username": username, "password": passwords[username]}
    )
    assert response.status_code == 200, response.text
    return response


def code(response):
    return response.json()["error"].get("code")


def evidence_ids(response):
    return {item["document_id"] for item in response.json()["evidence"]}


# --- login and session (§2) ---------------------------------------------------------


def test_login_sets_strict_httponly_cookie_and_me_returns_roles(secured):
    client, passwords = secured
    response = login(client, passwords, "officer.a")
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/" in cookie
    assert response.json()["user"] == {
        "id": "u-officer-a", "display_name": "Officer A", "office_id": "mopa-training",
        "roles": ["officer"],
    }
    me = client.get("/api/auth/me")
    assert me.status_code == 200 and me.json()["auth_mode"] == "required"
    assert passwords["officer.a"] not in response.text


def test_wrong_password_and_unknown_user_look_the_same(secured):
    client, _ = secured
    wrong = client.post("/api/auth/login", json={"username": "officer.a", "password": "x"})
    unknown = client.post("/api/auth/login", json={"username": "nobody", "password": "x"})
    assert wrong.status_code == unknown.status_code == 401
    assert code(wrong) == code(unknown) == "invalid_credentials"
    assert "set-cookie" not in wrong.headers


def test_login_is_throttled_even_with_the_right_password(secured):
    client, passwords = secured
    for _ in range(5):
        client.post("/api/auth/login", json={"username": "officer.a", "password": "bad"})
    response = client.post(
        "/api/auth/login", json={"username": "officer.a", "password": passwords["officer.a"]}
    )
    assert response.status_code == 429 and code(response) == "too_many_attempts"
    assert response.headers["retry-after"] == "900"


def test_d1_no_cookie_is_unauthenticated(secured):
    client, _ = secured
    for path in ["/api/documents", "/api/search?q=x", "/api/auth/me"]:
        response = client.get(path)
        assert response.status_code == 401 and code(response) == "unauthenticated"


def test_health_stays_public(secured):
    client, _ = secured
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["dependencies"]["mcp"]["database"] == "ready"


def test_d2_idle_session_expires(secured):
    client, passwords = secured
    login(client, passwords, "officer.a")
    with Session(get_engine()) as session, session.begin():
        session.execute(update(UserSession).values(last_seen_at=time.time() - 1900))
    response = client.get("/api/search", params={"q": "ছুটি"})
    assert response.status_code == 401 and code(response) == "session_expired"
    # The expired session is revoked, not just refused once.
    assert code(client.get("/api/auth/me")) == "unauthenticated"


def test_absolute_lifetime_expires(secured):
    client, passwords = secured
    login(client, passwords, "officer.a")
    with Session(get_engine()) as session, session.begin():
        session.execute(update(UserSession).values(expires_at=time.time() - 1))
    assert code(client.get("/api/documents")) == "session_expired"


def test_d14_logged_out_session_cannot_be_reused(secured):
    client, passwords = secured
    login(client, passwords, "officer.a")
    cookie = client.cookies.get("gc_session")
    assert client.post("/api/auth/logout").status_code == 204
    client.cookies.set("gc_session", cookie)
    response = client.get("/api/documents")
    assert response.status_code == 401 and code(response) == "unauthenticated"


# --- roles (§3) ----------------------------------------------------------------------


def test_d3_officer_cannot_use_acquisition(secured):
    client, passwords = secured
    login(client, passwords, "officer.a")
    assert code(client.get("/api/acquisition/jobs")) == "forbidden"
    response = client.post("/api/acquisition/jobs", json={})
    assert response.status_code == 403 and code(response) == "forbidden"


def test_d4_source_admin_cannot_verify_audit(secured):
    client, passwords = secured
    login(client, passwords, "source.admin")
    response = client.get("/api/audit/verify")
    assert response.status_code == 403 and code(response) == "forbidden"


def test_allowed_roles_reach_their_routes(secured):
    client, passwords = secured
    login(client, passwords, "source.admin")
    assert client.get("/api/acquisition/jobs").status_code == 200
    login(client, passwords, "operator")
    assert client.get("/api/audit/verify").status_code == 200
    assert code(client.get("/api/search", params={"q": "x"})) == "forbidden"
    login(client, passwords, "officer.a")
    assert client.post("/api/pii/redact", json={"text": "01711111111"}).status_code == 200


# --- document scope (§4) -------------------------------------------------------------


def test_document_list_is_scoped(secured):
    client, passwords = secured
    listed = {}
    for user in ["officer.a", "officer.b", "operator"]:
        login(client, passwords, user)
        listed[user] = {item["id"] for item in client.get("/api/documents").json()["documents"]}
    assert listed["officer.a"] == {PUBLIC_ID}
    assert listed["officer.b"] == {PUBLIC_ID, FIXTURE_ID}
    assert listed["operator"] == {PUBLIC_ID}  # Operators never read non-public content.
    assert all(UNCLASSIFIED_ID not in ids for ids in listed.values())


def test_d5_restricted_document_is_not_found_for_other_users(secured):
    client, passwords = secured
    login(client, passwords, "officer.a")
    for path in [
        f"/api/documents/{FIXTURE_ID}",
        f"/api/documents/{FIXTURE_ID}/pages/1",
        f"/api/documents/{FIXTURE_ID}/pdf",
        f"/api/documents/{UNCLASSIFIED_ID}",
        "/api/documents/DOES-NOT-EXIST",
    ]:
        response = client.get(path)
        assert response.status_code == 404 and code(response) == "document_not_found", path
    login(client, passwords, "officer.b")
    page = client.get(f"/api/documents/{FIXTURE_ID}/pages/1")
    assert page.status_code == 200 and "ZX7341" in page.text


def test_d6_explicit_document_filter_outside_scope(secured):
    client, passwords = secured
    login(client, passwords, "officer.a")
    response = client.get("/api/search", params={"q": "ZX7341", "document_id": FIXTURE_ID})
    assert response.status_code == 404 and code(response) == "document_not_found"
    ask = client.post("/api/ask", json={"question": "ZX7341?", "document_id": FIXTURE_ID})
    assert ask.status_code == 404 and code(ask) == "document_not_found"


def test_d7_search_never_returns_out_of_scope_passages(secured):
    client, passwords = secured
    login(client, passwords, "officer.a")
    response = client.get("/api/search", params={"q": "ZX7341"})
    assert response.status_code == 200 and evidence_ids(response) == set()
    login(client, passwords, "officer.b")
    assert evidence_ids(client.get("/api/search", params={"q": "ZX7341"})) == {FIXTURE_ID}


def test_d8_ask_evidence_is_scoped(secured):
    client, passwords = secured
    login(client, passwords, "officer.a")
    response = client.post("/api/ask", json={"question": "ZX7341 কী?"})
    assert response.status_code == 200
    assert response.json()["status"] == "not_found"
    assert FIXTURE_ID not in response.text


def test_d9_non_public_evidence_never_reaches_an_external_provider(secured, monkeypatch):
    client, passwords = secured
    monkeypatch.setenv("ANSWER_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    get_settings.cache_clear()
    calls = []

    async def external(messages):
        calls.append(messages)
        raise AssertionError("external provider called")

    monkeypatch.setattr(generator, "generate_content", external)
    login(client, passwords, "officer.b")
    response = client.post("/api/ask", json={"question": "ZX7341 কী?"})
    body = response.json()
    assert response.status_code == 200 and calls == []
    assert body["status"] == "model_unavailable"
    assert "egress_not_allowed" in body["diagnostic_codes"]
    assert {item["document_id"] for item in body["evidence"]} == {FIXTURE_ID}


def test_public_evidence_may_use_the_external_provider(secured, monkeypatch):
    client, passwords = secured
    monkeypatch.setenv("ANSWER_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    get_settings.cache_clear()
    calls = []

    async def external(messages):
        calls.append(messages)
        return '{"answer": "NOT_FOUND", "citations": []}'

    monkeypatch.setattr(generator, "generate_content", external)
    login(client, passwords, "officer.a")
    response = client.post("/api/ask", json={"question": "ছুটি নিয়ম"})
    assert response.status_code == 200 and len(calls) == 1
    assert "egress_not_allowed" not in response.json()["diagnostic_codes"]


def test_d13_revoked_grant_takes_effect_on_the_next_request(secured):
    client, passwords = secured
    login(client, passwords, "officer.b")
    assert client.get(f"/api/documents/{FIXTURE_ID}").status_code == 200
    officer_b = client.cookies.get("gc_session")
    login(client, passwords, "source.admin")
    response = client.put(
        f"/api/documents/{FIXTURE_ID}/access",
        json={"classification": "restricted", "user_ids": []},
    )
    assert response.status_code == 200, response.text
    client.cookies.clear()
    client.cookies.set("gc_session", officer_b)
    response = client.get(f"/api/documents/{FIXTURE_ID}")
    assert response.status_code == 404 and code(response) == "document_not_found"


def test_classifying_a_document_needs_source_admin_and_known_targets(secured):
    client, passwords = secured
    login(client, passwords, "officer.a")
    body = {"classification": "public"}
    assert code(client.put(f"/api/documents/{UNCLASSIFIED_ID}/access", json=body)) == "forbidden"
    login(client, passwords, "source.admin")
    bad = client.put(
        f"/api/documents/{UNCLASSIFIED_ID}/access",
        json={"classification": "internal", "office_ids": ["nowhere"]},
    )
    assert bad.status_code == 422 and code(bad) == "unknown_grant_target"
    granted = client.put(
        f"/api/documents/{UNCLASSIFIED_ID}/access",
        json={"classification": "internal", "office_ids": ["mopa-admin"]},
    )
    assert granted.status_code == 200
    login(client, passwords, "officer.b")  # office mopa-admin
    assert client.get(f"/api/documents/{UNCLASSIFIED_ID}").status_code == 200
    login(client, passwords, "officer.a")  # office mopa-training
    assert client.get(f"/api/documents/{UNCLASSIFIED_ID}").status_code == 404


def test_permissions_editor_loads_current_grants_and_rejects_stale_edits(secured):
    client, passwords = secured
    path = f"/api/documents/{FIXTURE_ID}/access"
    assert client.get(path).status_code == 401
    login(client, passwords, "officer.b")
    assert client.get(path).status_code == 403
    login(client, passwords, "source.admin")
    response = client.get(path)
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    current = response.json()
    assert current["classification"] == "restricted" and current["user_ids"] == ["u-officer-b"]
    assert client.get("/api/documents/not-a-document/access").status_code == 404

    new = {"classification": "internal", "office_ids": ["mopa-admin"],
           "expected_updated_at": current["updated_at"]}
    assert client.put(path, json=new).status_code == 200
    stale = client.put(path, json={**new, "classification": "public"})
    assert stale.status_code == 409 and code(stale) == "access_changed"
    latest = client.get(path).json()
    assert latest["classification"] == "internal" and latest["office_ids"] == ["mopa-admin"]
    assert latest["user_ids"] == []
    unclassified = client.get(f"/api/documents/{UNCLASSIFIED_ID}/access").json()
    assert unclassified["classification"] is None and unclassified["updated_at"] == 0


def test_permission_grants_are_private_when_auth_is_off(secured, monkeypatch):
    client, _ = secured
    with monkeypatch.context() as settings:
        settings.setenv("AUTH_MODE", "off")
        get_settings.cache_clear()
        try:
            assert client.get(f"/api/documents/{FIXTURE_ID}/access").status_code == 403
        finally:
            get_settings.cache_clear()


# --- MCP scope (E4, D10) -------------------------------------------------------------


def test_d10_mcp_refuses_missing_forged_expired_and_service_scopes(secured, monkeypatch):
    with pytest.raises(ScopeError):
        law_tools.get_passage(hashlib.sha256(FIXTURE_ID.encode()).hexdigest())
    principal = Principal("u-officer-a", "officer.a", "A", "mopa-training", frozenset({"officer"}))
    expired = sign_scope(
        {"user_id": "u", "roles": ["officer"], "document_ids": [FIXTURE_ID]},
        now=time.time() - 120,
    )
    good = user_scope(principal, [FIXTURE_ID])
    tampered = good.split(".")[0][:-2] + "AA." + good.split(".")[1]
    for token in [expired, tampered, "not-a-scope", service_scope()]:
        with pytest.raises(ScopeError):
            law_tools.get_passage(hashlib.sha256(FIXTURE_ID.encode()).hexdigest(), scope=token)
    monkeypatch.setenv("MCP_SCOPE_KEY", "x" * 48)
    get_settings.cache_clear()
    with pytest.raises(ScopeError):  # signed with another key
        scope_guard.check(good, scope_guard.CONTENT)


def test_mcp_tools_check_roles_and_filter_documents(secured):
    officer = Principal("u-officer-a", "officer.a", "A", "mopa-training", frozenset({"officer"}))
    token = user_scope(officer, document_scope(officer))
    with pytest.raises(ScopeError):
        audit_tools.verify_audit_chain(scope=token)
    with pytest.raises(ScopeError):
        acquisition_tools.list_source_acquisitions(scope=token)
    assert law_tools.get_document_page(FIXTURE_ID, 1, scope=token) == {"page": None}
    assert {item["id"] for item in law_tools.list_documents(scope=token)} == {PUBLIC_ID}
    with pytest.raises(ValueError):
        law_tools.get_passage(hashlib.sha256(FIXTURE_ID.encode()).hexdigest(), scope=token)


def test_scope_key_must_be_long_enough(monkeypatch):
    monkeypatch.setenv("MCP_SCOPE_KEY", "short")
    get_settings.cache_clear()
    with pytest.raises(ScopeError):
        scope_module.service_scope()


def test_auth_off_keeps_the_pre_login_behaviour(database, monkeypatch):
    monkeypatch.setattr(routes, "call_tool", direct_call)
    add_document(UNCLASSIFIED_ID, "unreviewed text", None)
    with TestClient(app) as client:
        me = client.get("/api/auth/me").json()
        assert me["auth_mode"] == "off" and "officer" in me["user"]["roles"]
        listed = client.get("/api/documents").json()["documents"]
        assert {item["id"] for item in listed} == {UNCLASSIFIED_ID}


def test_scope_travels_through_the_real_mcp_transport(secured, mcp_http, monkeypatch):
    client, passwords = secured
    # The real MCP client; the server subprocess got AUTH_MODE/MCP_SCOPE_KEY from the env.
    monkeypatch.setattr(routes, "call_tool", REAL_ROUTE_CALL)
    monkeypatch.setattr(tool_policy, "call_tool", REAL_QA_CALL)
    login(client, passwords, "officer.a")
    assert evidence_ids(client.get("/api/search", params={"q": "ZX7341"})) == set()
    login(client, passwords, "officer.b")
    assert evidence_ids(client.get("/api/search", params={"q": "ZX7341"})) == {FIXTURE_ID}


# --- outgoing request policy (§6) ----------------------------------------------------


def external_provider(monkeypatch, answer='{"answer": "NOT_FOUND", "citations": []}'):
    monkeypatch.setenv("ANSWER_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    get_settings.cache_clear()
    calls = []

    async def external(messages):
        calls.append(messages)
        return answer

    monkeypatch.setattr(generator, "generate_content", external)
    return calls


def test_question_with_personal_data_never_reaches_an_external_provider(secured, monkeypatch):
    client, passwords = secured
    calls = external_provider(monkeypatch)
    login(client, passwords, "officer.a")
    response = client.post("/api/ask", json={"question": "ছুটি নিয়ম, আমার নম্বর 01711111111"})
    body = response.json()
    assert response.status_code == 200 and calls == []
    assert body["status"] == "model_unavailable"
    assert {"egress_not_allowed", "egress_question_personal_data"} <= set(body["diagnostic_codes"])
    assert "egress_non_public_evidence" not in body["diagnostic_codes"]
    assert {item["document_id"] for item in body["evidence"]} == {PUBLIC_ID}


def test_egress_check_also_applies_without_login(database, monkeypatch):
    """The hosted demo runs with AUTH_MODE=off: classification still decides egress."""
    monkeypatch.setattr(routes, "call_tool", direct_call)
    monkeypatch.setattr(tool_policy, "call_tool", direct_call)
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:9")
    add_document(PUBLIC_ID, "ছুটি নিয়ম public leave rule", "public")
    add_document(UNCLASSIFIED_ID, "ZX7341 unreviewed acquisition", None)
    calls = external_provider(monkeypatch)
    with TestClient(app) as client:
        blocked = client.post("/api/ask", json={"question": "ZX7341 কী?"}).json()
        assert calls == [] and "egress_non_public_evidence" in blocked["diagnostic_codes"]
        allowed = client.post("/api/ask", json={"question": "ছুটি নিয়ম"}).json()
    assert len(calls) == 1 and "egress_not_allowed" not in allowed["diagnostic_codes"]


# --- request/response fixtures for the web app (access contract §8) -------------------

FIXTURES = ROOT / "apps/api/tests/fixtures/access"


def normalized(response) -> dict:
    """Stable fixture form: no trace IDs, tokens or clock values."""
    body = response.json() if response.content else None
    if isinstance(body, dict) and "error" in body:
        body["error"]["trace_id"] = "<trace-id>"
    if isinstance(body, dict) and "session" in body:
        body["session"]["expires_at"] = "<ISO-8601 UTC>"
    result = {"status": response.status_code, "body": body}
    cookie = response.headers.get("set-cookie")
    if cookie:
        result["set_cookie"] = "gc_session=<token>; " + cookie.split(";", 1)[1].strip()
    return result


def fixture_cases(client, passwords):
    cases = {}
    client.cookies.clear()
    cases["unauthenticated"] = ("GET /api/documents (no cookie)", client.get("/api/documents"))
    cases["login-invalid"] = (
        'POST /api/auth/login {"username": "officer.a", "password": "wrong"}',
        client.post("/api/auth/login", json={"username": "officer.a", "password": "wrong"}),
    )
    cases["login-success"] = (
        'POST /api/auth/login {"username": "officer.a", "password": "…"}',
        login(client, passwords, "officer.a"),
    )
    cases["me"] = ("GET /api/auth/me", client.get("/api/auth/me"))
    cases["documents"] = ("GET /api/documents", client.get("/api/documents"))
    cases["page-success"] = (
        f"GET /api/documents/{PUBLIC_ID}/pages/1", client.get(f"/api/documents/{PUBLIC_ID}/pages/1")
    )
    cases["out-of-scope"] = (
        f"GET /api/documents/{FIXTURE_ID}/pdf (officer.a)",
        client.get(f"/api/documents/{FIXTURE_ID}/pdf"),
    )
    cases["forbidden"] = (
        "GET /api/acquisition/jobs (officer.a)", client.get("/api/acquisition/jobs")
    )
    with Session(get_engine()) as session, session.begin():
        session.execute(update(UserSession).values(last_seen_at=time.time() - 1900))
    cases["session-expired"] = ("GET /api/documents (idle 31 min)", client.get("/api/documents"))
    return {
        name: {"request": request, **normalized(response)}
        for name, (request, response) in cases.items()
    }


def test_web_fixtures_match_the_api(secured):
    """apps/api/tests/fixtures/access/*.json are real responses; regenerate with
    UPDATE_ACCESS_FIXTURES=1 when the contract changes on purpose."""
    client, passwords = secured
    cases = fixture_cases(client, passwords)
    if os.environ.get("UPDATE_ACCESS_FIXTURES") == "1":
        FIXTURES.mkdir(parents=True, exist_ok=True)
        for name, case in cases.items():
            (FIXTURES / f"{name}.json").write_text(
                json.dumps(case, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
    for name, case in cases.items():
        stored = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
        assert stored == case, name


def test_pilot_relevance_and_grants_both_apply(secured, tmp_path, monkeypatch):
    client, passwords = secured
    pilot = tmp_path / "pilot.json"
    pilot.write_text(json.dumps({"document_ids": [PUBLIC_ID]}), encoding="utf-8")
    monkeypatch.setenv("PILOT_SCOPE_FILE", str(pilot))
    get_settings.cache_clear()
    login(client, passwords, "officer.b")  # granted DEMO-RESTRICTED-B, but it is not pilot
    listed = {item["id"] for item in client.get("/api/documents").json()["documents"]}
    assert listed == {PUBLIC_ID}
    assert code(client.get(f"/api/documents/{FIXTURE_ID}/pages/1")) == "document_not_found"
    assert evidence_ids(client.get("/api/search", params={"q": "ZX7341"})) == set()
    pilot.write_text("not json", encoding="utf-8")  # unreadable list: fail closed
    assert client.get("/api/documents").json()["documents"] == []
