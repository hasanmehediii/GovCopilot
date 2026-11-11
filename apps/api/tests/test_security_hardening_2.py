"""Second security review follow-ups: audit anchor (#50), Docker settings (#51), API (#52)."""

import json
import os
import subprocess
import sys

import pytest
import yaml
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from services.common.config import ROOT, get_settings
from services.common.database import get_engine
from services.common.models import AuditEvent
from services.mcp_server import audit
from services.mcp_server.audit import log_event, reset_anchor, verify_chain


def delete_events(database, ids):
    with Session(database) as session, session.begin():
        for event_id in ids:
            session.delete(session.get(AuditEvent, event_id))


def test_deleting_the_anchor_no_longer_resets_detection(database):
    ids = [log_event("test", {"count": count})["id"] for count in range(4)]
    get_settings().audit_anchor_file.unlink()
    delete_events(database, ids[-2:])
    # Before #50 this was valid and the next event silently re-created the anchor.
    assert verify_chain() == {"valid": False, "checked": 2, "reason": "anchor_missing"}
    log_event("test", {"count": 9})
    assert verify_chain()["reason"] == "anchor_missing"

    assert reset_anchor()["reset"] is True  # deliberate, reviewed reset
    result = verify_chain()
    assert result["valid"] and result["anchored"] and result["checked"] == 3
    last = log_event("test", {"count": 10})["id"]
    delete_events(database, [last])
    assert verify_chain()["reason"] == "anchored_event_missing"


def test_empty_database_without_anchor_is_valid(database):
    assert verify_chain() == {"valid": True, "checked": 0, "head": "0" * 64, "anchored": False}
    assert reset_anchor() == {"reset": True, "checked": 0, "head": "0" * 64}


def test_reset_refuses_a_broken_chain(database):
    ids = [log_event("test", {"count": count})["id"] for count in range(3)]
    delete_events(database, [ids[1]])
    result = reset_anchor()
    assert result["reset"] is False and result["reason"] == "chain_broken"


def test_other_url_spellings_of_the_same_database_are_checked(database, tmp_path, monkeypatch):
    log_event("test", {"writer": "first spelling"})
    other = tmp_path / "sub"
    other.mkdir()
    # Same file, different URL text, so a different anchor key (like db:5432 vs 127.0.0.1:5432).
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + (other / ".." / "test.db").as_posix())
    get_settings.cache_clear()
    get_engine.cache_clear()
    second_key = audit.database_key()
    ids = [log_event("test", {"writer": "second spelling"})["id"] for _ in range(2)]
    anchors = json.loads(get_settings().audit_anchor_file.read_text(encoding="utf-8"))
    assert second_key in anchors and len(anchors) == 2
    delete_events(get_engine(), ids)

    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + (tmp_path / "test.db").as_posix())
    get_settings.cache_clear()
    get_engine.cache_clear()
    # The first process's own anchor is intact, but the other spelling's entry reveals the gap.
    assert verify_chain()["reason"] == "anchored_event_missing"


def test_concurrent_processes_do_not_lose_anchor_updates(database, tmp_path):
    script = (
        "from services.mcp_server.audit import log_event\n"
        "for n in range(15):\n    log_event('race', {'n': n})\n"
    )
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    workers = [
        subprocess.Popen([sys.executable, "-c", script], cwd=ROOT, env=env) for _ in range(3)
    ]
    assert all(worker.wait(timeout=120) == 0 for worker in workers)
    with Session(database) as session:
        last = session.scalar(select(AuditEvent.id).order_by(AuditEvent.id.desc()).limit(1))
    anchors = json.loads(get_settings().audit_anchor_file.read_text(encoding="utf-8"))
    assert anchors[audit.database_key()]["id"] == last
    assert verify_chain()["valid"]


def test_only_same_origin_or_navigation_browser_requests_are_accepted(database):
    with TestClient(app) as client:
        for site, status in [
            ("same-origin", 200),
            ("none", 200),
            (None, 200),
            ("same-site", 403),
            ("cross-site", 403),
            ("Cross-Site", 403),
        ]:
            headers = {"Sec-Fetch-Site": site} if site else {}
            assert client.get("/health", headers=headers).status_code == status, site


def test_every_api_response_has_security_headers(database):
    with TestClient(app) as client:
        for response in [
            client.get("/health"),
            client.get("/api/audit/verify"),
            client.get("/health", headers={"Host": "evil.example"}),
            client.get("/health", headers={"Sec-Fetch-Site": "cross-site"}),
        ]:
            assert response.headers["X-Content-Type-Options"] == "nosniff"
            assert response.headers["X-Frame-Options"] == "DENY"
            assert response.headers["Content-Security-Policy"] == "frame-ancestors 'none'"
            assert response.headers["Referrer-Policy"] == "no-referrer"


def test_sql_parameters_are_hidden_from_errors(database):
    assert get_engine().hide_parameters is True
    with get_engine().connect() as connection:
        try:
            connection.exec_driver_sql(
                "SELECT * FROM missing_table WHERE x = ?", ("secret-query-text",)
            )
        except Exception as error:  # noqa: BLE001
            assert "secret-query-text" not in str(error)
        else:
            raise AssertionError("query should fail")


@pytest.mark.skipif(
    not (ROOT / "docker-compose.yml").exists(), reason="compose files are not in the test image"
)
def test_compose_passes_security_settings_and_hides_redis_password():
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    environment = compose["x-python"]["environment"]
    for name in [
        "API_ALLOWED_HOSTS",
        "API_MAX_BODY_BYTES",
        "ASK_MAX_CONCURRENT",
        "ACQUISITION_MAX_DAILY",
        "CORS_ORIGINS",
    ]:
        assert name in environment, name
    assert '"api"' in environment["API_ALLOWED_HOSTS"]
    healthcheck = " ".join(compose["services"]["redis"]["healthcheck"]["test"])
    assert "REDISCLI_AUTH" in healthcheck and "-a " not in healthcheck
    ignored = (ROOT / ".dockerignore").read_text(encoding="utf-8").split()
    assert "**/.env" in ignored and "**/.env.*" in ignored
