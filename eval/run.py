"""Evaluate the running API against human-reviewed questions and an exact corpus lock."""

import argparse
import asyncio
import hashlib
import json
import statistics
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, model_validator

from services.common.config import ROOT
from services.common.contracts import AskRequest, AskResponse, DocumentSummary, SearchResult
from services.rag.guardrails import normalize_quote


class ExpectedPage(BaseModel):
    document_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,128}$")
    page: int = Field(ge=1, le=1000)


class GoldenCase(AskRequest):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=128)
    answerable: bool
    expected_pages: list[ExpectedPage] = Field(default_factory=list)
    expected_points: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def consistent_labels(self):
        if self.answerable != bool(self.expected_pages):
            raise ValueError("Answerable cases need pages; unanswerable cases must omit them.")
        if self.document_id and any(
            item.document_id != self.document_id for item in self.expected_pages
        ):
            raise ValueError("Expected evidence must belong to the selected document.")
        return self


def load_cases(path: Path) -> list[GoldenCase]:
    cases = []
    seen = set()
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        try:
            case = GoldenCase.model_validate_json(line)
        except ValueError as error:
            raise ValueError(f"Golden set line {number}: {error}") from error
        if case.id in seen:
            raise ValueError(f"Duplicate case ID at line {number}.")
        seen.add(case.id)
        cases.append(case)
    if not cases:
        raise ValueError("Golden set is empty. Write and review real source/page labels first.")
    return cases


async def corpus_snapshot(client: httpx.AsyncClient) -> dict:
    response = await client.get("/api/documents")
    response.raise_for_status()
    documents = [DocumentSummary.model_validate(item) for item in response.json()["documents"]]
    if not documents:
        raise ValueError("No indexed documents. Review, approve and ingest sources first.")
    return {
        doc.id: {
            "pdf_sha256": doc.pdf_sha256,
            "reviewed_text_sha256": doc.reviewed_text_sha256,
            "indexed_pages": doc.indexed_pages,
            "embedding_model": doc.embedding_model,
        }
        for doc in sorted(documents, key=lambda item: item.id)
    }


def validate_lock(lock: dict, actual: dict, cases: list[GoldenCase]) -> None:
    if lock != actual:
        raise ValueError("Corpus differs from lock. Review labels before creating a new snapshot.")
    for case in cases:
        if case.document_id and case.document_id not in actual:
            raise ValueError(f"Case {case.id}: selected document is not indexed.")
        for expected in case.expected_pages:
            doc = actual.get(expected.document_id)
            if not doc or expected.page not in doc["indexed_pages"]:
                raise ValueError(f"Case {case.id}: labelled source page is not indexed.")


def citations_valid(answer: AskResponse) -> bool:
    evidence = {item.chunk_id: item for item in answer.evidence}
    if not answer.citations:
        return False
    for citation in answer.citations:
        passage = evidence.get(citation.chunk_id)
        if (
            not passage
            or passage.page != citation.page
            or passage.official_url != citation.official_url
            or not normalize_quote(citation.quote)
            or normalize_quote(citation.quote) not in normalize_quote(passage.text)
        ):
            return False
    return True


async def evaluate_case(
    client: httpx.AsyncClient, case: GoldenCase, mode: Literal["retrieval", "answers"]
) -> dict:
    started = perf_counter()
    result = {
        "id": case.id,
        "question": case.question,
        "language": case.language,
        "document_id": case.document_id,
        "top_k": case.top_k,
        "expected_pages": [page.model_dump() for page in case.expected_pages],
        "answerable": case.answerable,
        "error": None,
        "executed": True,
    }
    try:
        if mode == "retrieval":
            params = {"q": case.question, "top_k": case.top_k}
            if case.document_id:
                params["document_id"] = case.document_id
            response = await client.get("/api/search", params=params)
            response.raise_for_status()
            search = SearchResult.model_validate(response.json())
            evidence = search.evidence
            result.update(
                status="retrieved",
                warnings=search.warnings,
                retrieval_mode=search.mode,
                diagnostic_codes=search.diagnostic_codes,
                versions=search.versions,
            )
        else:
            response = await client.post(
                "/api/ask",
                json=case.model_dump(
                    include={
                        "question",
                        "language",
                        "top_k",
                        "document_id",
                    }
                ),
            )
            response.raise_for_status()
            answer = AskResponse.model_validate(response.json())
            evidence = answer.evidence
            result.update(
                status=answer.status,
                answer=answer.answer,
                citations=[item.model_dump() for item in answer.citations],
                citations_valid=citations_valid(answer) if answer.status == "grounded" else None,
                trace=[step.model_dump() for step in answer.trace],
                expected_points=case.expected_points,
                warnings=answer.warnings,
                trace_id=answer.trace_id,
                requires_human_answer_review=answer.status == "grounded",
                diagnostic_codes=answer.diagnostic_codes,
                generation_attempts=answer.generation_attempts,
                versions=answer.versions,
            )
            if answer.status in {"model_unavailable", "invalid_citations"}:
                result["error"] = answer.status
            if answer.status == "grounded" and not result["citations_valid"]:
                result["error"] = "citation_integrity_failed"
        if case.document_id and any(item.document_id != case.document_id for item in evidence):
            raise ValueError("Evidence escaped the selected document.")
        found = {(item.document_id, item.page) for item in evidence}
        expected = {(item.document_id, item.page) for item in case.expected_pages}
        result["page_recall"] = len(found & expected) / len(expected) if expected else None
        result["evidence_pages"] = [list(item) for item in sorted(found)]
    except (httpx.HTTPError, ValueError, KeyError) as error:
        # Do not echo request URLs/queries or server bodies into operational diagnostics.
        result.update(error=type(error).__name__, status="request_failed", page_recall=0.0)
        if isinstance(error, httpx.HTTPStatusError):
            result["diagnostic_codes"] = [
                "api_rate_limited" if error.response.status_code == 429 else
                "api_authentication_failed" if error.response.status_code in (401, 403) else
                error.response.headers.get("X-Diagnostic-Code", "api_request_failed")
                if error.response.headers.get("X-Diagnostic-Code")
                in {"retrieval_unavailable", "workflow_unavailable"}
                else "api_request_failed"
            ]
    result["duration_ms"] = round((perf_counter() - started) * 1000)
    return result


def skipped_case(case: GoldenCase, reason: str) -> dict:
    """Keep every unexecuted case in the denominator without sending another request."""
    return {
        "id": case.id,
        "question": case.question,
        "language": case.language,
        "document_id": case.document_id,
        "top_k": case.top_k,
        "expected_pages": [page.model_dump() for page in case.expected_pages],
        "answerable": case.answerable,
        "status": "not_run",
        "error": "evaluation_stopped",
        "executed": False,
        "diagnostic_codes": [reason],
        "page_recall": 0.0,
        "duration_ms": 0,
    }


async def evaluate_cases(client, cases, mode, *, min_interval=0.0, max_answer_requests=10,
                         completed=(), checkpoint=None):
    results = list(completed)
    stopped = None
    requests = len(results)
    last_started = None
    for case in cases[len(results):]:
        if mode == "answers" and requests >= max_answer_requests:
            stopped = stopped or "evaluation_request_budget_exhausted"
        if stopped:
            results.append(skipped_case(case, stopped))
            continue
        if last_started is not None and min_interval:
            await asyncio.sleep(max(0, min_interval - (perf_counter() - last_started)))
        last_started = perf_counter()
        row = await evaluate_case(client, case, mode)
        results.append(row)
        requests += 1
        if checkpoint:
            checkpoint(results)
        if mode == "answers" and set(row.get("diagnostic_codes", [])) & {
            "model_rate_limited", "model_authentication_failed",
            "api_rate_limited", "api_authentication_failed",
        }:
            stopped = "evaluation_provider_unavailable"
    return results


def write_checkpoint(path: Path, report: dict) -> None:
    """Replace only the caller's explicit progress file, never a final report."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8", newline="\n")
    temporary.replace(path)


def resume_rows(previous: dict, binding: dict, cases: list[GoldenCase]) -> list[dict]:
    if any(previous.get(key) != value for key, value in binding.items()):
        raise ValueError("Checkpoint dataset, corpus, runtime or configuration changed.")
    rows = previous.get("results", [])
    if len(rows) != len(cases):
        raise ValueError("Checkpoint must retain every case.")
    completed = []
    unrun = False
    for row, case in zip(rows, cases, strict=True):
        expected = skipped_case(case, "evaluation_in_progress")
        if any(row.get(key) != expected[key] for key in (
            "id", "question", "language", "document_id", "top_k", "expected_pages", "answerable"
        )):
            raise ValueError("Checkpoint case metadata changed.")
        if row.get("executed") is False:
            unrun = True
        elif row.get("executed") is not True or unrun:
            raise ValueError("Checkpoint must contain an executed prefix and unrun suffix.")
        else:
            completed.append(row)
    # Keep previous failures: resume never retries cases until a preferred result appears.
    return completed


def summarize(results: list[dict], mode: str) -> dict:
    positives = [item for item in results if item["answerable"]]
    negatives = [item for item in results if not item["answerable"]]
    grounded = [item for item in results if item["status"] == "grounded"]
    latency = sorted(item["duration_ms"] for item in results)
    return {
        "cases": len(results),
        "executed_cases": sum(item.get("executed", True) for item in results),
        "not_run_cases": sum(not item.get("executed", True) for item in results),
        "failures": sum(item["error"] is not None for item in results),
        "status_counts": dict(Counter(item["status"] for item in results)),
        "diagnostic_counts": dict(
            Counter(code for item in results for code in item.get("diagnostic_codes", []))
        ),
        "false_confident_answer_rate": sum(item["status"] == "grounded" for item in negatives)
        / len(negatives)
        if negatives and mode == "answers"
        else None,
        "mean_expected_page_recall_at_k": statistics.mean(
            item.get("page_recall", 0.0) for item in positives
        )
        if positives
        else None,
        "correct_abstention_rate": sum(item["status"] == "not_found" for item in negatives)
        / len(negatives)
        if negatives and mode == "answers"
        else None,
        "grounded_citation_integrity_rate": sum(
            item.get("citations_valid") is True for item in grounded
        )
        / len(grounded)
        if grounded
        else None,
        "latency_p50_ms": statistics.median(latency),
        "latency_p95_ms": latency[max(0, (95 * len(latency) + 99) // 100 - 1)],
        "answer_correctness": "Requires human review; quote matching is not semantic correctness.",
    }


async def run(args, transport: httpx.AsyncBaseTransport | None = None) -> dict:
    async with httpx.AsyncClient(
        base_url=args.api_url,
        timeout=180,
        trust_env=False,
        transport=transport,
    ) as client:
        snapshot = await corpus_snapshot(client)
        if args.command == "snapshot":
            return snapshot
        cases = load_cases(args.questions)
        lock = json.loads(args.corpus_lock.read_text(encoding="utf-8"))
        validate_lock(lock, snapshot, cases)
        health = await client.get("/api/health")
        health.raise_for_status()
        configuration = health.json()["dependencies"]["mcp"].get("configuration", {})
        if args.mode == "answers" and configuration.get("evaluation_isolated") is not True:
            raise ValueError(
                "Answer benchmarks require an isolated evaluation API/MCP. "
                "Use scripts/phase1_smoke.py with a local model or separate evaluation key."
            )
        binding = {
            "mode": args.mode,
            "configuration": configuration,
            "golden_set_sha256": hashlib.sha256(args.questions.read_bytes()).hexdigest(),
            "corpus": snapshot,
            "evaluation_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "evaluation_context": getattr(args, "evaluation_context", {}),
        }
        completed = []
        if getattr(args, "resume", None):
            completed = resume_rows(json.loads(args.resume.read_text(encoding="utf-8")),
                                    binding, cases)

        def checkpoint(rows):
            if not getattr(args, "checkpoint", None):
                return
            all_rows = list(rows) + [skipped_case(case, "evaluation_in_progress")
                                     for case in cases[len(rows):]]
            write_checkpoint(args.checkpoint, {
                **binding, "created_at": datetime.now(UTC).isoformat(),
                "execution_state": "in_progress", "metrics": summarize(all_rows, args.mode),
                "results": all_rows,
            })
            print(json.dumps({"checkpoint_cases": len(rows), "total_cases": len(cases)}),
                  flush=True)

        checkpoint(completed)
        results = await evaluate_cases(
            client, cases, args.mode,
            min_interval=getattr(args, "min_interval_seconds", 0),
            max_answer_requests=getattr(args, "max_answer_requests", 10),
            completed=completed, checkpoint=checkpoint,
        )
        # Ingestion/reindexing during a run invalidates comparability of its metrics.
        after = await corpus_snapshot(client)
        if after != snapshot:
            raise ValueError("Corpus changed during evaluation; rerun against a stable snapshot.")
        after_health = await client.get("/api/health")
        after_health.raise_for_status()
        if after_health.json()["dependencies"]["mcp"].get("configuration", {}) != configuration:
            raise ValueError("Model/retrieval configuration changed during evaluation.")
    return {
        **binding,
        "created_at": datetime.now(UTC).isoformat(),
        "execution_state": "complete" if all(row.get("executed", True) for row in results)
        else "stopped",
        "metrics": summarize(results, args.mode),
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["snapshot", "evaluate"])
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    parser.add_argument("--questions", type=Path, default=ROOT / "eval/golden_qa.jsonl")
    parser.add_argument("--corpus-lock", type=Path, default=ROOT / "eval/results/corpus-lock.json")
    parser.add_argument("--mode", choices=["retrieval", "answers"], default="retrieval")
    parser.add_argument("--min-interval-seconds", type=float, default=3)
    parser.add_argument("--max-answer-requests", type=int, default=10)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not 0 <= args.min_interval_seconds <= 300 or not 1 <= args.max_answer_requests <= 10000:
        parser.error("Use an interval from 0 to 300 seconds and a positive request budget <=10000")
    try:
        report = asyncio.run(run(args))
    except (OSError, ValueError, httpx.HTTPError) as error:
        print(f"Evaluation could not start: {type(error).__name__}.")
        if isinstance(error, ValueError) and not isinstance(error, json.JSONDecodeError):
            print(str(error))
        return 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n"
    )
    print(f"Wrote {args.output}")
    if args.command == "evaluate":
        print(json.dumps(report["metrics"], ensure_ascii=True, indent=2))
        return 1 if report["metrics"]["failures"] else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
