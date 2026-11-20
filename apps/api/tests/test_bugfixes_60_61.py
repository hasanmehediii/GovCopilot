"""Bug fixes #60 (API) and #61 (acquisition queue)."""

import pytest
from alembic import command
from alembic.config import Config
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.exc import OperationalError

from services.common.config import ROOT, get_settings
from services.common.database import expected_revision, get_engine, schema_status
from services.ingestion import jobs, worker
from services.ingestion.job_contracts import AcquisitionRequest
from services.mcp_server.tools.law_tools import system_status

ALEMBIC = Config(str(ROOT / "apps/api/alembic.ini"))


def test_api_docs_open_from_the_web_app_but_other_routes_stay_protected(database):
    navigation = {"Sec-Fetch-Site": "same-site", "Sec-Fetch-Mode": "navigate"}
    with TestClient(app) as client:
        assert client.get("/docs", headers=navigation).status_code == 200
        assert (
            client.get("/openapi.json", headers={"Sec-Fetch-Site": "same-origin"}).status_code
            == 200
        )
        assert client.get("/api/documents", headers=navigation).status_code == 403
        assert client.get("/docs", headers={"Host": "evil.example"}).status_code == 400


def test_health_reports_a_partly_migrated_schema(database):
    assert schema_status() == {
        "status": "ready", "revision": expected_revision(),
        **({"compatible_revisions": ["0004", "0005"]} if expected_revision() == "0004" else {}),
    }
    command.downgrade(ALEMBIC, "0001")
    try:
        status = schema_status()
        assert status["status"] == "migration_required"
        assert status["revision"] == "0001" and status["expected"] == expected_revision()
        # The documents table still exists at 0001, so the old ping said "ready" here.
        assert system_status()["database"] == "migration_required"
        with TestClient(app) as client:
            health = client.get("/api/health").json()["dependencies"]["database"]
            assert health["status"] == "migration_required"
            ready = client.get("/api/ready")
        assert ready.status_code == 503 and "database" in ready.json()["error"]["message"]
    finally:
        command.upgrade(ALEMBIC, "head")
    assert schema_status()["status"] == "ready"


def test_never_migrated_database_is_reported(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + (tmp_path / "empty.db").as_posix())
    get_settings.cache_clear()
    get_engine.cache_clear()
    try:
        assert schema_status()["revision"] is None
        assert schema_status()["status"] == "migration_required"
    finally:
        get_engine().dispose()
        get_engine.cache_clear()


def test_blank_search_is_rejected_as_invalid_input(database):
    with TestClient(app) as client:
        response = client.get("/api/search", params={"q": "   "})
    assert response.status_code == 422
    assert response.json()["error"]["message"] == "Invalid request."


def test_error_responses_keep_their_headers(database):
    with TestClient(app) as client:
        response = client.put("/api/search")
    assert response.status_code == 405
    assert response.headers["Allow"] == "GET"
    assert response.json()["error"]["trace_id"] == response.headers["X-Trace-Id"]


def test_created_at_index_exists_after_migration(database):
    indexes = {index["name"] for index in inspect(database).get_indexes("acquisition_jobs")}
    assert "ix_acquisition_jobs_created_at" in indexes


@pytest.fixture
def queue(database, tmp_path, monkeypatch):
    monkeypatch.setenv("ENABLE_ACQUISITION_JOBS", "true")
    get_settings.cache_clear()
    monkeypatch.setattr(worker, "ROOT", tmp_path)
    (tmp_path / "data/local").mkdir(parents=True)
    return tmp_path


def download(source_id: str) -> AcquisitionRequest:
    return AcquisitionRequest(
        kind="download",
        site="cabinet",
        source_page_url="https://cabinet.gov.bd/pages/policies/synthetic",
        pdf_url="https://cabinet.gov.bd/files/synthetic.pdf",
        source_id=source_id,
    )


def test_database_error_during_processing_does_not_fail_the_job(queue, monkeypatch):
    job_id = jobs.enqueue(download("SYN-A"))["job"]["id"]

    def locked(job):
        raise OperationalError("UPDATE acquisition_jobs", {}, Exception("database is locked"))

    monkeypatch.setattr(worker, "process", locked)
    with pytest.raises(OperationalError):
        worker.run_once()
    # Before #61: status "failed", error "processing_failed". Now the job waits for recovery.
    job = jobs.get_job(job_id)
    assert job["status"] == "running" and job["error_code"] is None
    recovered = jobs.recover_and_claim()
    assert recovered["id"] == job_id and recovered["status"] == "running"


def test_job_list_order_is_stable_for_equal_timestamps(queue, monkeypatch):
    monkeypatch.setattr(jobs.time, "time", lambda: 1_800_000_000.0)
    ids = [jobs.enqueue(download(f"SYN-{n}"))["job"]["id"] for n in range(3)]
    listed = [job["id"] for job in jobs.list_jobs()["jobs"]]
    assert listed == sorted(ids, reverse=True)
