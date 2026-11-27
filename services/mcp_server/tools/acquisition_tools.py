"""Explicit operator acquisition tools; never offered to the Q&A generator."""

from services.ingestion import jobs
from services.ingestion.job_contracts import AcquisitionRequest
from services.mcp_server.audit import log_event
from services.mcp_server.scope_guard import SOURCE_ADMIN, check


def request_source_acquisition(
    request: AcquisitionRequest, scope: str | None = None
) -> dict:
    """Queue bounded official discovery/download. Does not approve, index or publish sources."""
    check(scope, SOURCE_ADMIN)
    try:
        result = jobs.enqueue(request)
    except jobs.QueueError as error:
        return {"ok": False, "code": error.code}
    log_event("request_source_acquisition", {"kind": request.kind, "created": result["created"]})
    return {"ok": True, **result}


def list_source_acquisitions(limit: int = 20, scope: str | None = None) -> dict:
    """Read recent jobs and whether the operator acquisition feature is enabled."""
    check(scope, SOURCE_ADMIN)
    try:
        return {"ok": True, **jobs.list_jobs(limit)}
    except jobs.QueueError as error:
        return {"ok": False, "code": error.code}


def get_source_acquisition(job_id: str, scope: str | None = None) -> dict:
    """Read one durable job's current stage, attempts and review-required result."""
    check(scope, SOURCE_ADMIN)
    try:
        return {"ok": True, "job": jobs.get_job(job_id)}
    except jobs.QueueError as error:
        return {"ok": False, "code": error.code}


def cancel_source_acquisition(job_id: str, scope: str | None = None) -> dict:
    """Cancel a queued job. Running downloads are not interrupted or deleted."""
    check(scope, SOURCE_ADMIN)
    try:
        job = jobs.cancel_job(job_id)
    except jobs.QueueError as error:
        return {"ok": False, "code": error.code}
    log_event("cancel_source_acquisition", {"status": job["status"]})
    return {"ok": True, "job": job}
