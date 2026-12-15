"""Operator event history and same-transaction audit (WORK_ALLOCATION.md, Akram item 4)."""

import pytest
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from services.auth.seed_demo import seed
from services.common.config import get_settings
from services.common.database import get_engine
from services.common.models import AuditEvent, Office
from services.mcp_server import audit


def office_count() -> int:
    with Session(get_engine()) as session:
        return session.scalar(select(func.count()).select_from(Office))


def event_count() -> int:
    with Session(get_engine()) as session:
        return session.scalar(select(func.count()).select_from(AuditEvent))


def test_state_change_and_event_commit_together(database):
    with audit.audited_session() as session:
        session.add(Office(id="o-1", name="Test office"))
        audit.append_event(session, "office_created", {"office_id": "o-1"})
    assert office_count() == 1 and event_count() == 1
    assert audit.verify_chain()["valid"]


def test_failed_audit_write_rolls_back_the_state_change(database, monkeypatch):
    def broken(*args):
        raise OSError("audit storage unavailable")

    monkeypatch.setattr(audit, "event_digest", broken)
    with pytest.raises(OSError), audit.audited_session() as session:
        session.add(Office(id="o-2", name="Never committed"))
        audit.append_event(session, "office_created", {"office_id": "o-2"})
    assert office_count() == 0 and event_count() == 0


def test_append_needs_an_audited_session_and_metadata_payload(database):
    with Session(get_engine()) as session, pytest.raises(RuntimeError):
        audit.append_event(session, "x", {})
    with pytest.raises(ValueError, match="not metadata"), audit.audited_session() as session:
        audit.append_event(session, "question", {"text": "q" * 500})
    with pytest.raises(ValueError, match="not metadata"), audit.audited_session() as session:
        audit.append_event(session, "nested", {"payload": {"a": 1}})
    assert event_count() == 0


def test_event_history_is_paginated_and_shows_identifiers_only(database):
    for index in range(5):
        audit.log_event("search_laws", {"query_length": 40 + index, "result_count": index})
    audit.log_event("source_paused", {"user_id": "u-source-admin", "source": "mopa"})
    first = audit.list_events(limit=4)
    assert [event["action"] for event in first["events"]][0] == "source_paused"
    assert first["events"][0]["subjects"] == {"user_id": "u-source-admin", "source": "mopa"}
    assert first["events"][1]["subjects"] == {}  # counts are not subjects
    second = audit.list_events(before=first["next_before"], limit=4)
    ids = [event["id"] for event in first["events"] + second["events"]]
    assert ids == sorted(ids, reverse=True) and len(set(ids)) == 6
    assert second["next_before"] is None


def test_event_api_is_operator_only(database, monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "required")
    monkeypatch.setenv("MCP_SCOPE_KEY", "k" * 48)
    get_settings.cache_clear()
    passwords = seed()
    with TestClient(app) as client:
        for user, status in [("officer.a", 403), ("source.admin", 403), ("operator", 200)]:
            client.cookies.clear()
            client.post("/api/auth/login", json={"username": user, "password": passwords[user]})
            response = client.get("/api/audit/events", params={"limit": 10})
            assert response.status_code == status, user
        actions = [event["action"] for event in response.json()["events"]]
        assert "login_succeeded" in actions
        assert passwords["operator"] not in response.text
        assert client.get("/api/audit/events", params={"limit": 500}).status_code == 422
