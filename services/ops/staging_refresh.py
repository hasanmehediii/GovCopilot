"""Enqueue daily staging discovery and report queue health without loading job payloads."""

import argparse
import json
from datetime import UTC, datetime

from pydantic import ValidationError
from sqlalchemy import case, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from services.common.config import get_settings
from services.common.database import get_engine
from services.common.models import AcquisitionJob, RegisteredSource
from services.ingestion import jobs
from services.ingestion.job_contracts import AcquisitionRequest


def queue_status(now: datetime) -> dict:
    timestamp = now.timestamp()
    active = AcquisitionJob.status.in_(("queued", "running"))
    successful_discovery = (AcquisitionJob.kind == "discover") & (
        AcquisitionJob.status == "succeeded"
    )
    recent_failure = (AcquisitionJob.status == "failed") & (
        AcquisitionJob.finished_at >= timestamp - 86400
    )
    counts = (
        select(
            AcquisitionJob.site.label("source"),
            func.max(case((successful_discovery, AcquisitionJob.finished_at))).label("refreshed"),
            func.min(case((active, AcquisitionJob.created_at))).label("oldest"),
            func.count(case((active, 1))).label("active"),
            func.count(case((recent_failure, 1))).label("failures"),
        )
        .group_by(AcquisitionJob.site)
        .subquery()
    )
    sources = select(RegisteredSource.id).union(select(counts.c.source)).subquery()
    statement = (
        select(
            sources.c.id, counts.c.refreshed, counts.c.oldest, counts.c.active, counts.c.failures
        )
        .outerjoin(counts, counts.c.source == sources.c.id)
        .order_by(sources.c.id)
    )
    with Session(get_engine()) as session:
        rows = session.execute(statement).all()
    return {
        "checked_at": now.isoformat(),
        "sources": [
            {
                "source_id": source,
                "last_successful_refresh": (
                    datetime.fromtimestamp(refreshed, UTC).isoformat() if refreshed else None
                ),
                "active_jobs": active_count or 0,
                "oldest_active_job_seconds": (
                    max(0, int(timestamp - oldest)) if oldest is not None else None
                ),
                "failed_jobs_last_24h": failures or 0,
            }
            for source, refreshed, oldest, active_count, failures in rows
        ],
    }


def enqueue_discovery(source: str, max_pages: int, now: datetime) -> dict:
    request = AcquisitionRequest(
        kind="discover", site=source, max_pages=max_pages,
        idempotency_key=f"staging-refresh-{source}-{now:%Y-%m-%d}",
    )
    result = jobs.enqueue(request)
    return {
        "created": result["created"],
        "job_id": result["job"]["id"],
        "status": result["job"]["status"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    enqueue = commands.add_parser("enqueue")
    enqueue.add_argument("--source", default="mopa")
    enqueue.add_argument("--max-pages", type=int, default=3)
    commands.add_parser("status")
    args = parser.parse_args()

    settings = get_settings()
    if settings.environment != "staging" or settings.auth_mode != "required":
        parser.exit(2, "Use the authenticated staging environment.\n")
    now = datetime.now(UTC)
    try:
        jobs.require_enabled()
        result = (
            enqueue_discovery(args.source, args.max_pages, now) if args.command == "enqueue"
            else queue_status(now)
        )
    except jobs.QueueError as error:
        parser.exit(1, f"Refresh unavailable: {error.code}.\n")
    except ValidationError as error:
        message = error.errors(include_input=False)[0]["msg"]
        parser.exit(1, f"Invalid discovery request: {message}.\n")
    except SQLAlchemyError:
        parser.exit(1, "Refresh unavailable: check the staging database and migrations.\n")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
