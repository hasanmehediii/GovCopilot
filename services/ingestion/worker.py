"""Process durable official-source acquisition jobs; all output awaits human review."""

import argparse
import json
import re
import time

import httpx
import structlog
from sqlalchemy.exc import InterfaceError, OperationalError

from services.common.config import ROOT, get_settings
from services.ingestion import acquire, jobs, versions
from services.ingestion.collector_lock import CollectorRuntimeError, collector_lock
from services.ingestion.job_contracts import AcquisitionRequest
from services.ingestion.pdf_sandbox import write_extraction
from services.ingestion.source_registry import resolve

logger = structlog.get_logger()
# Connection-level database failures are outages, not bugs; integrity/programming errors
# still stop the worker. An attempt interrupted by an outage is recovered on the next claim.
DATABASE_UNAVAILABLE = (OperationalError, InterfaceError)
MAX_OUTAGE_WAIT = 30


def process(job: dict) -> dict:
    # Validate persisted inputs again before doing any network or filesystem work.
    request = AcquisitionRequest.model_validate(job["request"])
    site = resolve(request.site)
    output = ROOT / "data/processed"
    http = acquire.SourceHTTP()
    if request.kind == "discover":
        result = acquire.discover(http, site, output, request.max_pages)
        # Known URLs carry their document/version; the rest are previously unknown documents.
        candidates = versions.annotate_candidates(result["candidates"])
        return {
            "candidates": candidates[:200],
            "unknown_candidate_count": sum(1 for item in candidates if not item["known_version"]),
            "candidate_count": len(result["candidates"]),
            "truncated": len(result["candidates"]) > 200,
            "visited_page_count": len(result["visited_pages"]),
            "remaining_pages": result["remaining_pages"],
            "requires_human_review": True,
        }
    result = acquire.download(
        http,
        site,
        request.source_page_url,
        request.pdf_url,
        request.source_id,
        root=ROOT,
        progress=lambda stage: jobs.update_stage(job["id"], stage),
    )
    if request.run_ocr:
        jobs.update_stage(job["id"], "ocr")
        report = write_extraction(
            ROOT / "data/raw" / result["local_filename"],
            output,
            expected_language="bn",
            ocr="auto",
            workers=2,
        )
        result["extraction_status"] = report["status"]
    version = versions.record_download(
        result, site, request.pdf_url, actor=f"worker:{get_settings().worker_id}", root=ROOT
    )
    return {
        "source_id": result["source_id"],
        "version": version["version"]["version"],
        "version_outcome": version["outcome"],
        "version_status": version["version"]["status"],
        "filename": result["local_filename"],
        "sha256": result["sha256"],
        "extraction_status": result["extraction_status"],
        "page_count": result["page_count"],
        "verification_status": "pending_review",
        "requires_human_review": True,
    }


def run_once() -> dict:
    jobs.require_enabled()
    with collector_lock(ROOT) as acquired:
        if not acquired:
            return {"state": "busy"}
        job = jobs.recover_and_claim()
        if job is None:
            return {"state": "idle"}
        try:
            result = process(job)
        except DATABASE_UNAVAILABLE:
            # A database outage is not a job failure: the job stays running and the next
            # claim recovers it (#61). main() waits for the database to come back.
            raise
        except Exception as error:
            retryable = isinstance(error, (httpx.TimeoutException, httpx.NetworkError)) or (
                isinstance(error, ValueError)
                and bool(
                    re.search(r"Source request failed \(HTTP (429|500|502|503|504)\)", str(error))
                )
            )
            code = (
                "source_unavailable"
                if retryable
                else (
                    "source_validation_failed"
                    if isinstance(error, ValueError)
                    else "processing_failed"
                )
            )
            logger.warning("acquisition_failed", job_id=job["id"], error_type=type(error).__name__)
            jobs.finish(job["id"], None, code, retryable)
        else:
            jobs.finish(job["id"], result)
        return {"state": "processed", "job": jobs.get_job(job["id"])}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--interval", type=float, default=2)
    args = parser.parse_args()
    if not 0.1 <= args.interval <= 30:
        parser.error("Interval must be between 0.1 and 30 seconds.")
    outages = 0
    try:
        while True:
            try:
                result = run_once()
            except DATABASE_UNAVAILABLE as error:
                if args.once:
                    parser.exit(1, "Worker unavailable: database_unavailable.\n")
                outages += 1
                wait = min(MAX_OUTAGE_WAIT, args.interval * 2 ** min(outages, 5))
                logger.warning(
                    "acquisition_database_unavailable",
                    error_type=type(error).__name__,
                    consecutive_failures=outages,
                    retry_in_seconds=wait,
                )
                time.sleep(wait)
                continue
            if outages:
                logger.info("acquisition_database_recovered", consecutive_failures=outages)
                outages = 0
            if result["state"] == "processed":
                print(
                    json.dumps({"job_id": result["job"]["id"], "status": result["job"]["status"]}),
                    flush=True,
                )
            if args.once:
                return 1 if result.get("job", {}).get("status") == "failed" else 0
            time.sleep(args.interval)
    except CollectorRuntimeError as error:
        # A runtime conflict needs an operator decision, not a Docker restart loop.
        parser.exit(2 if args.once else 0, f"Worker unavailable: {error}\n")
    except jobs.QueueError as error:
        message = f"Worker unavailable: {error.code}. Enable acquisition jobs explicitly.\n"
        # A disabled feature leaves the service nothing to do: stop cleanly so the Compose
        # restart policy does not loop. --once and any other queue error still fail.
        disabled = error.code == "acquisition_disabled"
        parser.exit(0 if disabled and not args.once else 2, message)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
