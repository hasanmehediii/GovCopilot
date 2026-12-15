"""Durable acquisition state; no network, OCR, approvals or indexing in API requests."""

import hashlib
import json
import time
from contextlib import contextmanager
from uuid import uuid4

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from services.common.config import get_settings
from services.common.database import get_engine
from services.common.models import AcquisitionJob, AcquisitionRequestKey
from services.ingestion.job_contracts import AcquisitionRequest


class QueueError(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def require_enabled() -> None:
    if not get_settings().enable_acquisition_jobs:
        raise QueueError("acquisition_disabled")


@contextmanager
def transaction():
    # Admission and transitions serialize briefly; never hold a DB lock during HTTP/OCR.
    with Session(get_engine()) as session:
        if session.bind.dialect.name == "sqlite":
            session.execute(text("BEGIN IMMEDIATE"))
        else:
            session.execute(text("SELECT pg_advisory_xact_lock(714024)"))
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise


def public_job(job: AcquisitionJob) -> dict:
    return {
        "id": job.id,
        "kind": job.kind,
        "site": job.site,
        "request": job.payload,
        "status": job.status,
        "stage": job.stage,
        "attempts": job.attempts,
        "max_attempts": job.max_attempts,
        "created_at": job.created_at,
        "updated_at": job.updated_at,
        "run_after": job.run_after,
        "started_at": job.started_at,
        "finished_at": job.finished_at,
        "error_code": job.error_code,
        "result": job.result,
    }


# Retries of one job need few distinct keys; beyond this the job is returned without storing
# the key, so new keys cannot grow the table without limit.
MAX_KEYS_PER_JOB = 20


def key_count(session: Session, job_id: str) -> int:
    return session.scalar(
        select(func.count())
        .select_from(AcquisitionRequestKey)
        .where(AcquisitionRequestKey.job_id == job_id)
    )


def enqueue(request: AcquisitionRequest) -> dict:
    require_enabled()
    payload = request.model_dump(exclude={"idempotency_key"})
    fingerprint = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    # Only client-supplied keys are stored; a keyless request could never replay an alias.
    key = request.idempotency_key
    with transaction() as session:
        alias = session.get(AcquisitionRequestKey, key) if key else None
        if alias:
            if alias.fingerprint != fingerprint:
                raise QueueError("idempotency_conflict")
            return {"created": False, "job": public_job(session.get(AcquisitionJob, alias.job_id))}
        existing = session.scalar(
            select(AcquisitionJob).where(AcquisitionJob.active_key == fingerprint)
        )
        if existing is not None:
            if key and key_count(session, existing.id) < MAX_KEYS_PER_JOB:
                session.add(
                    AcquisitionRequestKey(key=key, fingerprint=fingerprint, job_id=existing.id)
                )
            return {"created": False, "job": public_job(existing)}
        settings = get_settings()
        count = session.scalar(
            select(func.count())
            .select_from(AcquisitionJob)
            .where(AcquisitionJob.status.in_(["queued", "running"]))
        )
        if count >= settings.acquisition_max_pending:
            raise QueueError("queue_full")
        now = time.time()
        created_today = session.scalar(
            select(func.count())
            .select_from(AcquisitionJob)
            .where(AcquisitionJob.created_at >= now - 24 * 60 * 60)
        )
        if created_today >= settings.acquisition_max_daily:
            raise QueueError("daily_limit")
        job = AcquisitionJob(
            id=str(uuid4()),
            active_key=fingerprint,
            kind=request.kind,
            site=request.site,
            payload=payload,
            status="queued",
            stage="queued",
            attempts=0,
            max_attempts=3,
            created_at=now,
            updated_at=now,
            run_after=now,
            result=None,
            error_code=None,
        )
        session.add(job)
        session.flush()
        if key:
            session.add(AcquisitionRequestKey(key=key, fingerprint=fingerprint, job_id=job.id))
        return {"created": True, "job": public_job(job)}


def get_job(job_id: str) -> dict:
    require_enabled()
    with Session(get_engine()) as session:
        job = session.get(AcquisitionJob, job_id)
        if job is None:
            raise QueueError("job_not_found")
        return public_job(job)


def last_download_requests(site: str, urls: set[str]) -> dict[str, float]:
    """Use prior admissions to rotate through a listing when a refresh hits the cap."""
    url = AcquisitionJob.payload["pdf_url"].as_string()
    with Session(get_engine()) as session:
        return dict(session.execute(
            select(url, func.max(AcquisitionJob.created_at))
            .where(AcquisitionJob.kind == "download", AcquisitionJob.site == site, url.in_(urls))
            .group_by(url)
        ).all())


def discovery_downloads(discovery_id: str) -> dict[str, str]:
    with Session(get_engine()) as session:
        return dict(session.execute(
            select(AcquisitionRequestKey.key, AcquisitionRequestKey.job_id)
            .where(AcquisitionRequestKey.key.startswith(f"auto-{discovery_id}-"))
            .order_by(AcquisitionRequestKey.key)
        ).all())


def list_jobs(limit: int = 20) -> dict:
    if not 1 <= limit <= 100:
        raise QueueError("invalid_limit")
    enabled = get_settings().enable_acquisition_jobs
    jobs = []
    active_count = 0
    if enabled:
        with Session(get_engine()) as session:
            active_count = session.scalar(
                select(func.count())
                .select_from(AcquisitionJob)
                .where(AcquisitionJob.status.in_(["queued", "running"]))
            )
            jobs = [
                public_job(job)
                for job in session.scalars(
                    select(AcquisitionJob)
                    .order_by(AcquisitionJob.created_at.desc(), AcquisitionJob.id.desc())
                    .limit(limit)
                )
            ]
    return {
        "enabled": enabled,
        "jobs": jobs,
        "active_count": active_count,
        "max_pending": get_settings().acquisition_max_pending,
    }


def cancel_job(job_id: str) -> dict:
    require_enabled()
    with transaction() as session:
        job = session.get(AcquisitionJob, job_id)
        if job is None:
            raise QueueError("job_not_found")
        if job.status == "cancelled":
            return public_job(job)
        if job.status != "queued":
            raise QueueError("job_not_queued")
        job.status = job.stage = "cancelled"
        job.active_key = None
        job.updated_at = job.finished_at = time.time()
        return public_job(job)


def recover_and_claim() -> dict | None:
    """Only call while holding the shared collector OS lock, including during recovery."""
    now = time.time()
    with transaction() as session:
        for interrupted in session.scalars(
            select(AcquisitionJob).where(AcquisitionJob.status == "running")
        ):
            interrupted.error_code = "worker_interrupted"
            interrupted.updated_at = now
            if interrupted.attempts >= interrupted.max_attempts:
                interrupted.status = interrupted.stage = "failed"
                interrupted.active_key = None
                interrupted.finished_at = now
            else:
                interrupted.status = interrupted.stage = "queued"
                interrupted.run_after = now
        session.flush()
        job = session.scalar(
            select(AcquisitionJob)
            .where(
                AcquisitionJob.status == "queued",
                AcquisitionJob.run_after <= now,
            )
            .order_by(AcquisitionJob.created_at, AcquisitionJob.id)
            .limit(1)
        )
        if job is None:
            return None
        job.status = "running"
        job.stage = "discovering" if job.kind == "discover" else "fetching_publisher"
        job.attempts += 1
        job.updated_at = job.started_at = now
        job.error_code = None
        return public_job(job)


def update_stage(job_id: str, stage: str) -> None:
    with transaction() as session:
        job = session.get(AcquisitionJob, job_id)
        if job and job.status == "running":
            job.stage, job.updated_at = stage, time.time()


def finish(
    job_id: str, result: dict | None, error_code: str | None = None, retryable: bool = False
) -> None:
    with transaction() as session:
        job = session.get(AcquisitionJob, job_id)
        if not job or job.status != "running":
            raise QueueError("job_not_running")
        now = time.time()
        job.updated_at, job.error_code = now, error_code
        if error_code and retryable and job.attempts < job.max_attempts:
            job.status = "queued"
            job.stage = "retry_wait"
            job.run_after = now + min(60, 2**job.attempts)
            return
        needs_review = job.kind == "download" and (result or {}).get("requires_human_review", True)
        job.status = "failed" if error_code else ("needs_review" if needs_review else "succeeded")
        job.stage = job.status
        job.result = result
        job.active_key = None
        job.finished_at = now
