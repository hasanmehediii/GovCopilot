"""Security hardening: host/cross-site checks, body and question limits, MCP host checks,
audit anchor and acquisition admission limits (issues #25-#29)."""

import asyncio
import json
import sys

import httpx
import pytest
from app.main import app, host_name
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from services.common.config import get_settings
from services.common.models import AcquisitionJob, AcquisitionRequestKey, AuditEvent
from services.ingestion import jobs
from services.ingestion.job_contracts import AcquisitionRequest
from services.mcp_server import audit
from services.mcp_server.audit import event_digest, log_event, verify_chain


def test_host_name_strips_port():
    assert host_name("127.0.0.1:8000") == "127.0.0.1"
    assert host_name("LocalHost") == "localhost"
    assert host_name("[::1]:8000") == "[::1]"
    assert host_name("api:8000") == "api"


def test_api_refuses_unknown_hosts_and_cross_site_requests(database):
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        rebound = client.get("/api/audit/verify", headers={"Host": "attacker.example:8000"})
        assert rebound.status_code == 400
        assert rebound.json()["error"]["trace_id"] == rebound.headers["X-Trace-Id"]
        cross_site = client.get("/api/search?q=x", headers={"Sec-Fetch-Site": "cross-site"})
        assert cross_site.status_code == 403
        assert "Cross-site" in cross_site.json()["error"]["message"]
        same_origin = client.get("/health", headers={"Sec-Fetch-Site": "same-origin"})
        assert same_origin.status_code == 200


def test_default_hosts_allow_local_and_docker_names(monkeypatch):
    monkeypatch.delenv("API_ALLOWED_HOSTS")
    get_settings.cache_clear()
    hosts = get_settings().api_allowed_hosts
    assert {"127.0.0.1", "localhost", "api"} <= set(hosts)
    assert "testserver" not in hosts


def test_api_rejects_oversized_bodies_with_and_without_length(database, monkeypatch):
    monkeypatch.setenv("API_MAX_BODY_BYTES", "2048")
    get_settings.cache_clear()
    big = json.dumps({"text": "x" * 5000})
    with TestClient(app) as client:
        declared = client.post(
            "/api/pii/redact", content=big, headers={"content-type": "application/json"}
        )
        assert declared.status_code == 413
        assert declared.json()["error"]["message"] == "Request body is too large."

        def chunks():
            yield big[:1500].encode()
            yield big[1500:].encode()

        streamed = client.post(
            "/api/pii/redact", content=chunks(), headers={"content-type": "application/json"}
        )
        assert "content-length" not in streamed.request.headers
        assert streamed.status_code == 413
        assert streamed.json()["error"]["trace_id"] == streamed.headers["X-Trace-Id"]


@pytest.mark.asyncio
async def test_ask_refuses_questions_beyond_the_concurrency_cap(database, monkeypatch):
    import app.routers.api as routes

    from services.common.contracts import AskResponse

    monkeypatch.setenv("ASK_MAX_CONCURRENT", "1")
    get_settings.cache_clear()
    started, release = asyncio.Event(), asyncio.Event()

    async def slow_graph(state):
        started.set()
        await release.wait()
        return {"response": AskResponse(answer="ok", status="not_found", language="en")}

    monkeypatch.setattr(routes.question_graph, "ainvoke", slow_graph)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        first = asyncio.create_task(client.post("/api/ask", json={"question": "one"}))
        await started.wait()
        busy = await client.post("/api/ask", json={"question": "two"})
        release.set()
        assert (await first).status_code == 200
    assert busy.status_code == 429
    assert routes.questions_in_progress == 0


@pytest.mark.asyncio
async def test_ask_disconnect_cancels_workflow_and_releases_slot(monkeypatch):
    import app.routers.api as routes

    from services.common.contracts import AskResponse

    monkeypatch.setenv("ASK_MAX_CONCURRENT", "1")
    get_settings.cache_clear()
    started = asyncio.Event()
    disconnected = asyncio.Event()
    cleaning_up = asyncio.Event()
    finish_cleanup = asyncio.Event()

    async def graph(state):
        if state["question"] == "disconnect me":
            started.set()
            try:
                await asyncio.Future()
            finally:
                cleaning_up.set()
                await finish_cleanup.wait()
        return {"response": AskResponse(answer="ok", status="not_found", language="en")}

    async def disconnectable_app(scope, receive, send):
        body_complete = False

        async def client_receive():
            nonlocal body_complete
            if body_complete:
                await disconnected.wait()
                return {"type": "http.disconnect"}
            message = await receive()
            body_complete = not message.get("more_body", False)
            return message

        await app(scope, client_receive, send)

    monkeypatch.setattr(routes.question_graph, "ainvoke", graph)
    async with (
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=disconnectable_app), base_url="http://testserver"
        ) as dropping_client,
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client,
    ):
        first = asyncio.create_task(
            dropping_client.post("/api/ask", json={"question": "disconnect me"})
        )
        try:
            await asyncio.wait_for(started.wait(), timeout=2)
            disconnected.set()
            await asyncio.wait_for(cleaning_up.wait(), timeout=2)
            busy = await client.post("/api/ask", json={"question": "during cleanup"})
            assert busy.status_code == 429
            finish_cleanup.set()
            await asyncio.wait_for(first, timeout=2)
            assert routes.questions_in_progress == 0
            next_answer = await client.post("/api/ask", json={"question": "after disconnect"})
            assert next_answer.status_code == 200
        finally:
            finish_cleanup.set()
            if not first.done():
                first.cancel()
                await asyncio.gather(first, return_exceptions=True)
    assert routes.questions_in_progress == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("workflow_fails", [False, True])
async def test_ask_stops_disconnect_watcher_when_workflow_finishes(monkeypatch, workflow_fails):
    import app.routers.api as routes

    from services.common.contracts import AskResponse

    watching = asyncio.Event()
    stopped = asyncio.Event()

    async def watch(request):
        watching.set()
        try:
            await asyncio.Future()
        finally:
            stopped.set()

    async def graph(state):
        await watching.wait()
        if workflow_fails:
            raise RuntimeError("workflow failed")
        return {"response": AskResponse(answer="ok", status="not_found", language="en")}

    monkeypatch.setattr(routes, "wait_for_disconnect", watch)
    monkeypatch.setattr(routes.question_graph, "ainvoke", graph)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await asyncio.wait_for(
            client.post("/api/ask", json={"question": "test"}), timeout=2
        )
    assert response.status_code == (503 if workflow_fails else 200)
    assert stopped.is_set()
    assert routes.questions_in_progress == 0


def test_mcp_server_always_passes_explicit_host_checks(monkeypatch):
    from services.mcp_server import server

    calls = {}
    monkeypatch.setattr(server.mcp, "run", lambda **kwargs: calls.update(kwargs))
    monkeypatch.setattr(sys, "argv", ["server"])
    monkeypatch.setenv("MCP_HOST", "0.0.0.0")
    get_settings.cache_clear()
    server.main()
    security = calls["transport_security"]
    assert calls["host"] == "0.0.0.0"
    assert security.enable_dns_rebinding_protection
    assert "mcp:*" in security.allowed_hosts and "127.0.0.1:*" in security.allowed_hosts
    assert security.allowed_origins == []


def test_running_mcp_server_rejects_rebound_host_and_browser_origin(mcp_http):
    url = get_settings().mcp_url
    port = url.split(":")[2].split("/")[0]
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    headers = {"accept": "application/json, text/event-stream"}
    rebound = httpx.post(url, json=body, headers={**headers, "Host": f"evil.example:{port}"})
    assert rebound.status_code == 421
    browser = httpx.post(url, json=body, headers={**headers, "Origin": "http://localhost:3000"})
    assert browser.status_code == 403


def test_audit_anchor_detects_deleted_tail(database):
    ids = [log_event("test", {"count": count})["id"] for count in range(3)]
    assert verify_chain() == {
        "valid": True,
        "checked": 3,
        "head": verify_chain()["head"],
        "anchored": True,
    }
    with Session(database) as session, session.begin():
        session.delete(session.get(AuditEvent, ids[-1]))
    # Without the anchor the shorter chain would still be internally consistent.
    assert verify_chain() == {
        "valid": False,
        "checked": 2,
        "failed_event": ids[-1],
        "reason": "anchored_event_missing",
    }


def test_audit_anchor_detects_rewritten_and_recomputed_tail(database):
    ids = [log_event("test", {"count": count})["id"] for count in range(3)]
    with Session(database) as session, session.begin():
        previous = session.get(AuditEvent, ids[0]).event_hash
        for event_id in ids[1:]:
            event = session.get(AuditEvent, event_id)
            event.payload = {"count": 999}
            event.previous_hash = previous
            event.event_hash = event_digest(previous, event.created_at, event.action, event.payload)
            previous = event.event_hash
    result = verify_chain()
    assert result["valid"] is False and result["reason"] == "anchor_mismatch"
    assert result["failed_event"] == ids[-1]


def test_audit_anchor_unreadable_or_missing(database):
    assert verify_chain() == {"valid": True, "checked": 0, "head": "0" * 64, "anchored": False}
    log_event("test", {"count": 1})
    get_settings().audit_anchor_file.write_text("not json", encoding="utf-8")
    assert verify_chain() == {"valid": False, "checked": 0, "reason": "anchor_unreadable"}
    # A broken anchor is not silently replaced by the next event.
    log_event("test", {"count": 2})
    assert verify_chain()["reason"] == "anchor_unreadable"


def test_audit_anchor_is_kept_per_database(database, tmp_path, monkeypatch):
    log_event("test", {"count": 1})
    anchors = json.loads(get_settings().audit_anchor_file.read_text(encoding="utf-8"))
    assert list(anchors) == [audit.database_key()]
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + (tmp_path / "other.db").as_posix())
    get_settings.cache_clear()
    assert audit.database_key() not in anchors


def download(source_id: str, key: str | None = None) -> AcquisitionRequest:
    return AcquisitionRequest(
        kind="download",
        site="cabinet",
        source_page_url="https://cabinet.gov.bd/pages/policies/synthetic",
        pdf_url="https://cabinet.gov.bd/files/synthetic.pdf",
        source_id=source_id,
        idempotency_key=key,
    )


@pytest.fixture
def queue(database, monkeypatch):
    monkeypatch.setenv("ENABLE_ACQUISITION_JOBS", "true")
    monkeypatch.setenv("ACQUISITION_MAX_DAILY", "2")
    get_settings.cache_clear()


def test_queue_enforces_daily_admission_limit(queue, database):
    first = jobs.enqueue(download("SYN-A"))["job"]["id"]
    jobs.enqueue(download("SYN-B"))
    jobs.cancel_job(first)
    # Cancelling frees a pending slot but not the daily budget.
    with pytest.raises(jobs.QueueError) as error:
        jobs.enqueue(download("SYN-C"))
    assert error.value.code == "daily_limit"
    with Session(database) as session:
        assert session.scalar(select(func.count()).select_from(AcquisitionJob)) == 2


def test_queue_caps_stored_keys_per_job(queue, database, monkeypatch):
    monkeypatch.setattr(jobs, "MAX_KEYS_PER_JOB", 3)
    job_id = jobs.enqueue(download("SYN-A", "key-0"))["job"]["id"]
    for number in range(1, 6):
        result = jobs.enqueue(download("SYN-A", f"key-{number}"))
        assert result["created"] is False and result["job"]["id"] == job_id
    with Session(database) as session:
        stored = session.scalar(select(func.count()).select_from(AcquisitionRequestKey))
    assert stored == 3
    # A stored key still replays; an unstored one still finds the active job.
    assert jobs.enqueue(download("SYN-A", "key-1"))["job"]["id"] == job_id
    assert jobs.enqueue(download("SYN-A", "key-5"))["job"]["id"] == job_id


def test_api_maps_daily_limit_to_429(queue, monkeypatch):
    import app.routers.api as routes

    async def limited(name, arguments=None):
        return {"ok": False, "code": "daily_limit"}

    monkeypatch.setattr(routes, "call_tool", limited)
    with TestClient(app) as client:
        response = client.post("/api/acquisition/jobs", json=download("SYN-Z").model_dump())
    assert response.status_code == 429
    assert response.json()["error"]["message"] == "daily_limit"
