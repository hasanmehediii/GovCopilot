"""Durable source jobs use isolated synthetic HTTP/PDF data and never approve sources."""

import csv
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import httpx
import pymupdf
import pytest
from app.main import app
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from services.common.config import get_settings
from services.common.models import AcquisitionJob, AcquisitionRequestKey, Document
from services.ingestion import acquire, jobs, worker
from services.ingestion.collector_lock import CollectorRuntimeError, collector_lock
from services.ingestion.job_contracts import AcquisitionRequest
from services.ops import staging_refresh

PAGE = "https://cabinet.gov.bd/pages/policies/synthetic"
PDF = "https://cabinet.gov.bd/files/synthetic.pdf"


@pytest.fixture
def enabled_queue(database, tmp_path, monkeypatch):
    monkeypatch.setenv("ENABLE_ACQUISITION_JOBS", "true")
    monkeypatch.setenv("GOVCOPILOT_ROOT", str(tmp_path))
    get_settings.cache_clear()
    monkeypatch.setattr(worker, "ROOT", tmp_path)
    (tmp_path / "data").mkdir(exist_ok=True)
    (tmp_path / "data/source_register.csv").write_text("source_id,verification_status\n")
    return tmp_path


@pytest.fixture
def fake_source(enabled_queue, monkeypatch):
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text(
            (72, 72), "Synthetic engineering fixture. Not government guidance."
        )
        content = pdf.tobytes()
    html = f'<h1>Synthetic fixture</h1><a href="{PDF}">PDF</a>'.encode()

    class FixtureHTTP:
        def fetch(self, url, allowed, limit=acquire.HTML_LIMIT):
            assert allowed(url)
            if url == PDF:
                return url, {"content-type": "application/pdf"}, content
            assert url in {PAGE, "https://cabinet.gov.bd/pages/policies/"}
            return url, {"content-type": "text/html; charset=utf-8"}, html

    monkeypatch.setattr(acquire, "SourceHTTP", FixtureHTTP)
    return enabled_queue


def download_request(**overrides):
    return AcquisitionRequest.model_validate(
        {
            "kind": "download",
            "site": "cabinet",
            "source_page_url": PAGE,
            "pdf_url": PDF,
            "source_id": "SYNTHETIC-JOB",
            **overrides,
        }
    )


def discovery(**overrides):
    return AcquisitionRequest.model_validate({"kind": "discover", "site": "cabinet", **overrides})


@pytest.mark.parametrize(
    "change",
    [
        {"source_page_url": "https://mopa.gov.bd/pages/policies/test"},
        {"pdf_url": "http://cabinet.gov.bd/test.pdf"},
        {"pdf_url": "https://127.0.0.1/secret.pdf"},
        {"pdf_url": "https://evil.test/file.pdf"},
        {"source_id": "../outside"},
    ],
)
def test_job_request_rejects_sources_outside_policy(change):
    with pytest.raises(ValidationError):
        download_request(**change)
    with pytest.raises(ValidationError):
        discovery(run_ocr=True)


def test_queue_is_default_off(database, monkeypatch):
    monkeypatch.setenv("ENABLE_ACQUISITION_JOBS", "false")
    get_settings.cache_clear()
    assert jobs.list_jobs()["enabled"] is False
    with pytest.raises(jobs.QueueError, match="acquisition_disabled"):
        jobs.enqueue(discovery())


def test_staging_refresh_completes_once_and_reports_health(fake_source, monkeypatch, capsys):
    monkeypatch.setenv("ENVIRONMENT", "staging")
    monkeypatch.setenv("AUTH_MODE", "required")
    get_settings.cache_clear()
    now = datetime.now(UTC)
    first = staging_refresh.enqueue_discovery("cabinet", 3, now)
    pending = next(
        row for row in staging_refresh.queue_status(now)["sources"]
        if row["source_id"] == "cabinet"
    )
    assert first["created"] and pending["active_jobs"] == 1
    assert pending["oldest_active_job_seconds"] == 0
    assert pending["last_successful_refresh"] is None

    monkeypatch.setattr(sys, "argv", ["worker", "--once"])
    assert worker.main() == 0
    assert '"status": "succeeded"' in capsys.readouterr().out
    repeated = staging_refresh.enqueue_discovery("cabinet", 3, now)
    assert repeated == {"created": False, "job_id": first["job_id"], "status": "succeeded"}

    following = staging_refresh.enqueue_discovery("cabinet", 3, now + timedelta(days=1))
    assert following["created"] and following["job_id"] != first["job_id"]
    with collector_lock(fake_source) as acquired:
        assert acquired
        failed = jobs.recover_and_claim()
        jobs.finish(failed["id"], None, "source_validation_failed")
    current = next(
        row for row in staging_refresh.queue_status(datetime.now(UTC))["sources"]
        if row["source_id"] == "cabinet"
    )
    assert current["active_jobs"] == 0 and current["oldest_active_job_seconds"] is None
    assert current["last_successful_refresh"] and current["failed_jobs_last_24h"] == 1


def test_discovery_schedules_bounded_downloads_without_duplicate_jobs(fake_source, monkeypatch):
    monkeypatch.setenv("ACQUISITION_AUTO_DOWNLOAD_LIMIT", "1")
    get_settings.cache_clear()
    parent = jobs.enqueue(discovery())["job"]
    done = worker.run_once()["job"]
    [child] = done["result"]["automatic_downloads"]["job_ids"]
    request = jobs.get_job(child)["request"]
    assert request["pdf_url"] == PDF and request["source_id"].startswith("cabinet-")
    assert request["run_ocr"] is True
    replay = worker.process(parent)
    assert replay["automatic_downloads"]["job_ids"] == [child]
    assert jobs.list_jobs()["active_count"] == 1


def test_idempotency_aliases_survive_completion_and_conflicts(enabled_queue, database):
    first = jobs.enqueue(discovery(idempotency_key="client-one"))
    duplicate = jobs.enqueue(discovery(idempotency_key="client-two"))
    assert first["created"] and not duplicate["created"]
    assert first["job"]["id"] == duplicate["job"]["id"]
    with pytest.raises(jobs.QueueError, match="idempotency_conflict"):
        jobs.enqueue(discovery(site="mopa", idempotency_key="client-one"))
    with collector_lock(enabled_queue) as acquired:
        assert acquired
        claimed = jobs.recover_and_claim()
        jobs.finish(claimed["id"], {"candidates": []})
    assert jobs.enqueue(discovery(idempotency_key="client-two"))["job"]["status"] == "succeeded"
    assert jobs.enqueue(discovery(idempotency_key="new-check"))["created"]
    with Session(database) as session:
        assert session.scalar(select(func.count()).select_from(AcquisitionJob)) == 2
        assert session.scalar(select(func.count()).select_from(AcquisitionRequestKey)) == 3


def test_keyless_requests_deduplicate_without_storing_aliases(enabled_queue, database):
    first = jobs.enqueue(discovery())
    duplicate = jobs.enqueue(discovery())
    assert first["created"] and not duplicate["created"]
    assert first["job"]["id"] == duplicate["job"]["id"]
    with Session(database) as session:
        assert session.scalar(select(func.count()).select_from(AcquisitionRequestKey)) == 0
    # A client key joining the same active job is still stored and replayable.
    assert jobs.enqueue(discovery(idempotency_key="client-key"))["job"]["id"] == first["job"]["id"]
    with Session(database) as session:
        assert session.scalar(select(func.count()).select_from(AcquisitionRequestKey)) == 1


def test_concurrent_duplicates_and_queue_limit(enabled_queue, database, monkeypatch):
    def submit(number):
        return jobs.enqueue(discovery(idempotency_key=f"parallel-{number}"))

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(submit, range(4)))
    assert len({result["job"]["id"] for result in results}) == 1
    assert sum(result["created"] for result in results) == 1
    monkeypatch.setenv("ACQUISITION_MAX_PENDING", "1")
    get_settings.cache_clear()
    with pytest.raises(jobs.QueueError, match="queue_full"):
        jobs.enqueue(discovery(site="mopa"))


def test_download_completes_as_pending_review_without_indexing(fake_source, database):
    approved = fake_source / "data/source_register.csv"
    before = approved.read_bytes()
    job = jobs.enqueue(download_request())["job"]
    result = worker.run_once()["job"]
    assert result["id"] == job["id"]
    assert result["status"] == "needs_review" and result["attempts"] == 1
    assert result["result"]["verification_status"] == "pending_review"
    assert approved.read_bytes() == before
    with (fake_source / "data/processed/source_candidates.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 1 and rows[0]["verification_status"] == "pending_review"
    with Session(database) as session:
        assert session.execute(select(func.count()).select_from(Document)).scalar() == 0


def test_discovery_result_and_optional_ocr(fake_source, monkeypatch):
    job = jobs.enqueue(discovery(max_pages=1))["job"]
    result = worker.run_once()["job"]
    assert result["id"] == job["id"] and result["status"] == "succeeded"
    assert result["result"]["candidate_count"] == 1
    assert result["result"]["candidates"][0]["official_pdf_url"] == PDF
    called = []

    def fake_ocr(path, output, **options):
        called.append(options)
        return {"status": "needs_review"}

    monkeypatch.setattr(worker, "write_extraction", fake_ocr)
    jobs.enqueue(download_request(run_ocr=True))
    result = worker.run_once()["job"]
    assert result["status"] == "needs_review" and called[0]["ocr"] == "auto"


def test_interrupted_job_recovers_and_exhausted_job_releases_key(fake_source, database):
    job = jobs.enqueue(download_request())["job"]
    with collector_lock(fake_source) as acquired:
        assert acquired
        assert jobs.recover_and_claim()["id"] == job["id"]
    # Simulate a worker dying after its durable claim; its OS lock is now released.
    recovered = worker.run_once()["job"]
    assert recovered["status"] == "needs_review" and recovered["attempts"] == 2
    other = jobs.enqueue(discovery())["job"]
    with Session(database) as session, session.begin():
        record = session.get(AcquisitionJob, other["id"])
        record.status, record.attempts = "running", record.max_attempts
    assert worker.run_once()["state"] == "idle"
    assert jobs.get_job(other["id"])["error_code"] == "worker_interrupted"
    assert jobs.enqueue(discovery())["created"]


def test_transient_retries_are_bounded_and_failures_are_sanitized(enabled_queue, monkeypatch):
    def unavailable(job):
        raise httpx.ConnectError("sensitive upstream diagnostic must not be stored")

    monkeypatch.setattr(worker, "process", unavailable)
    identifier = jobs.enqueue(discovery())["job"]["id"]
    for attempt in range(1, 4):
        if attempt > 1:
            with jobs.transaction() as session:
                session.get(AcquisitionJob, identifier).run_after = 0
        result = worker.run_once()["job"]
        assert result["attempts"] == attempt
        assert result["status"] == ("failed" if attempt == 3 else "queued")
        assert "sensitive" not in str(result)
    assert worker.run_once()["state"] == "idle"


def test_cancel_and_shared_collector_lock(enabled_queue):
    job = jobs.enqueue(discovery())["job"]
    assert jobs.cancel_job(job["id"])["status"] == "cancelled"
    assert jobs.cancel_job(job["id"])["status"] == "cancelled"
    jobs.enqueue(discovery())
    with collector_lock(enabled_queue) as acquired:
        assert acquired
        assert worker.run_once()["state"] == "busy"
        script = (
            "import sys; from pathlib import Path; "
            "from services.ingestion.collector_lock import collector_lock; "
            "\nwith collector_lock(Path(sys.argv[1])) as acquired: print(acquired)"
        )
        result = subprocess.run(
            [sys.executable, "-c", script, str(enabled_queue)],
            capture_output=True,
            text=True,
            check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        assert result.stdout.strip() == "False"
        claimed = jobs.recover_and_claim()
        with pytest.raises(jobs.QueueError, match="job_not_queued"):
            jobs.cancel_job(claimed["id"])


def test_api_and_real_mcp_only_queue_work(enabled_queue, mcp_http):
    with TestClient(app) as api:
        assert api.get("/api/acquisition/jobs").json()["enabled"] is True
        body = {"kind": "discover", "site": "cabinet", "idempotency_key": "api-request"}
        created = api.post("/api/acquisition/jobs", json=body)
        assert created.status_code == 201, created.text
        identifier = created.json()["job"]["id"]
        duplicate = api.post("/api/acquisition/jobs", json=body)
        assert duplicate.status_code == 200 and duplicate.json()["job"]["id"] == identifier
        assert api.get(f"/api/acquisition/jobs/{identifier}").json()["job"]["stage"] == "queued"
        missing = api.get("/api/acquisition/jobs/missing")
        assert missing.status_code == 404 and missing.json()["error"]["trace_id"]
        assert api.post(f"/api/acquisition/jobs/{identifier}/cancel").status_code == 200
        assert api.post("/api/acquisition/jobs", json={**body, "max_pages": 0}).status_code == 422


@pytest.fixture
def disabled_queue(database, monkeypatch):
    monkeypatch.setenv("ENABLE_ACQUISITION_JOBS", "false")
    get_settings.cache_clear()


def test_api_mutation_remains_disabled_by_default(disabled_queue, mcp_http):
    with TestClient(app) as api:
        assert api.get("/api/acquisition/jobs").json()["enabled"] is False
        result = api.post("/api/acquisition/jobs", json={"kind": "discover", "site": "cabinet"})
        assert result.status_code == 503
        assert result.json()["error"]["message"] == "acquisition_disabled"
        assert result.json()["error"]["trace_id"]


def test_non_retryable_source_failure_is_terminal(enabled_queue, monkeypatch):
    def rejected(job):
        raise ValueError("PDF must be linked by the selected official source page.")

    monkeypatch.setattr(worker, "process", rejected)
    jobs.enqueue(download_request())
    result = worker.run_once()["job"]
    assert result["status"] == "failed" and result["attempts"] == 1
    assert result["error_code"] == "source_validation_failed"
    assert jobs.list_jobs()["active_count"] == 0


def test_extraction_timeout_is_terminal_and_worker_can_process_next_job(fake_source, monkeypatch):
    from services.ingestion import pdf_sandbox

    monkeypatch.setattr(pdf_sandbox, "EXTRACTION_TIMEOUT_SECONDS", 0.001)
    jobs.enqueue(download_request())
    result = worker.run_once()["job"]
    assert result["status"] == "failed" and result["attempts"] == 1
    assert result["error_code"] == "source_validation_failed"
    assert jobs.list_jobs()["active_count"] == 0
    jobs.enqueue(discovery())
    assert worker.run_once()["job"]["status"] == "succeeded"


def test_worker_loop_survives_database_outage(monkeypatch):
    outage = OperationalError("SELECT 1", {}, Exception("connection refused"))
    calls, waits = [], []

    def run_once():
        calls.append(None)
        if len(calls) <= 3:
            raise outage
        if len(calls) == 4:
            return {"state": "idle"}
        raise KeyboardInterrupt

    monkeypatch.setattr(worker, "run_once", run_once)
    monkeypatch.setattr(worker.time, "sleep", waits.append)
    monkeypatch.setattr(sys, "argv", ["worker", "--interval", "2"])
    assert worker.main() == 0
    # Capped exponential backoff while down, then the normal interval once it recovers.
    assert waits == [4, 8, 16, 2]

    monkeypatch.setattr(worker, "run_once", lambda: (_ for _ in ()).throw(outage))
    monkeypatch.setattr(sys, "argv", ["worker", "--once"])
    with pytest.raises(SystemExit) as stopped:
        worker.main()
    assert stopped.value.code == 1


def test_worker_does_not_hide_non_outage_database_errors(monkeypatch):
    def broken():
        raise IntegrityError("INSERT", {}, Exception("duplicate key"))

    monkeypatch.setattr(worker, "run_once", broken)
    monkeypatch.setattr(sys, "argv", ["worker"])
    with pytest.raises(IntegrityError):
        worker.main()


@pytest.mark.parametrize(
    ("argv", "code", "expected"),
    [
        (["worker"], "acquisition_disabled", 0),
        (["worker", "--once"], "acquisition_disabled", 2),
        (["worker"], "job_not_running", 2),
    ],
)
def test_worker_exit_codes_suit_restart_policy(monkeypatch, argv, code, expected):
    def stopped():
        raise jobs.QueueError(code)

    monkeypatch.setattr(worker, "run_once", stopped)
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit) as exit_info:
        worker.main()
    assert exit_info.value.code == expected


@pytest.mark.parametrize("once,expected", [(False, 0), (True, 2)])
def test_worker_runtime_conflict_does_not_claim_or_process_jobs(
    enabled_queue, monkeypatch, capsys, once, expected
):
    from services.ingestion import collector_lock as locks

    job = jobs.enqueue(discovery())["job"]
    fence = enabled_queue / "data/local/acquisition.runtime"
    fence.mkdir(parents=True)
    (fence / ("posix" if locks.RUNTIME == "windows" else "windows")).mkdir()
    with pytest.raises(CollectorRuntimeError):
        worker.run_once()
    monkeypatch.setattr(sys, "argv", ["worker"] + (["--once"] if once else []))
    with pytest.raises(SystemExit) as stopped:
        worker.main()
    assert stopped.value.code == expected
    assert "Collector runtime conflict" in capsys.readouterr().err
    unchanged = jobs.get_job(job["id"])
    assert unchanged["status"] == "queued" and unchanged["attempts"] == 0


def test_worker_restart_completes_the_same_download_once(fake_source, database, monkeypatch):
    """Crash after the version is recorded but before the job is finished: the recovered
    attempt reuses the version (duplicate) and the job completes exactly once."""
    from services.common.models import DocumentVersion

    monkeypatch.setenv("WORKER_ID", "staging-1")
    get_settings.cache_clear()
    real_finish = jobs.finish
    crashed = []

    class WorkerKilled(BaseException):
        pass

    def finish_once(*args, **kwargs):
        if not crashed:
            crashed.append(True)
            raise WorkerKilled  # the process dies before marking the job finished
        return real_finish(*args, **kwargs)

    monkeypatch.setattr(jobs, "finish", finish_once)
    job = jobs.enqueue(download_request())["job"]
    with pytest.raises(WorkerKilled):
        worker.run_once()
    recovered = worker.run_once()["job"]
    assert recovered["id"] == job["id"] and recovered["attempts"] == 2
    assert recovered["status"] == "needs_review"
    assert recovered["result"]["version_outcome"] == "duplicate"
    with Session(database) as session:
        versions = session.scalars(select(DocumentVersion)).all()
    assert len(versions) == 1 and versions[0].created_by == "worker:staging-1"
    assert versions[0].status == "pending"
