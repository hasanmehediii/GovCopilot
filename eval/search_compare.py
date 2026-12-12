"""Compare lexical, hybrid, always-rerank and selective-rerank search on the same questions.

WORK_ALLOCATION.md, Sojib item 2: start from PostgreSQL lexical search, then compare hybrid
search and selective reranking. Every mode runs the production `hybrid_search` in-process
against the configured database, with only its feature flags changed, so the numbers
describe what /api/search would return.

A mode that cannot run as asked is reported, never silently replaced: if embeddings or the
reranker are unavailable the case is `degraded`, and a mode with no clean case is `unrun`.

    .venv/bin/python -m eval.search_compare                       # all modes, golden set
    .venv/bin/python -m eval.search_compare --modes lexical       # no model needed

Hybrid and rerank modes need the embedding model and the pinned reranker
(ENABLE_EMBEDDINGS, EMBEDDING_*, RERANKER_REVISION); run them on the GPU host.

Run it only against a local or eval database, never staging or production: it searches
every document with no user scope, and its report lists document IDs and pages.
"""

import argparse
import asyncio
import hashlib
import json
import os
import statistics
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from eval.run import GoldenCase, load_cases
from services.common.config import ROOT, get_settings
from services.common.database import get_engine
from services.common.models import Document
from services.rag.provenance import RETRIEVAL_VERSION

MODES = {
    "lexical": {"ENABLE_EMBEDDINGS": "false", "ENABLE_RERANKER": "false"},
    "hybrid": {"ENABLE_EMBEDDINGS": "true", "ENABLE_RERANKER": "false"},
    "rerank": {
        "ENABLE_EMBEDDINGS": "true", "ENABLE_RERANKER": "true", "RERANKER_POLICY": "always",
    },
    "selective": {
        "ENABLE_EMBEDDINGS": "true", "ENABLE_RERANKER": "true", "RERANKER_POLICY": "selective",
    },
}
RERANKER_FAILURES = {"reranker_timeout", "reranker_unavailable"}


def percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, int(fraction * len(ordered)))], 1)


def degraded_reason(mode: str, result) -> str | None:
    if mode != "lexical" and result.mode != "hybrid":
        return "embeddings_unavailable"
    if mode in {"rerank", "selective"} and RERANKER_FAILURES & set(result.diagnostic_codes):
        return "reranker_unavailable"
    return None


def score_case(case: GoldenCase, result, top_k: int) -> dict:
    returned = [(item.document_id, item.page) for item in result.evidence[:top_k]]
    expected = {(item.document_id, item.page) for item in case.expected_pages}
    first = next((rank for rank, key in enumerate(returned, 1) if key in expected), None)
    return {
        "returned": [{"document_id": doc, "page": page} for doc, page in returned],
        "first_hit_rank": first,
        "hit_at_1": first == 1,
        "hit_at_k": first is not None,
        "reciprocal_rank": 1 / first if first else 0.0,
        "page_recall": len(expected & set(returned)) / len(expected) if expected else None,
    }


async def run_mode(mode: str, cases: list[GoldenCase], top_k: int) -> dict:
    from services.rag.retriever import hybrid_search

    saved = {key: os.environ.get(key) for key in MODES[mode]}
    os.environ.update(MODES[mode])
    get_settings.cache_clear()
    rows = []
    try:
        for case in cases:
            started = perf_counter()
            result = await hybrid_search(case.question, top_k, case.document_id)
            elapsed = (perf_counter() - started) * 1000
            row = {
                "id": case.id,
                "language": case.language,
                "answerable": case.answerable,
                "latency_ms": round(elapsed, 1),
                "retrieval_mode": result.mode,
                "reranked": "reranker" in result.versions,
                "diagnostic_codes": result.diagnostic_codes,
                "degraded": degraded_reason(mode, result),
            }
            if case.answerable:
                row.update(score_case(case, result, top_k))
            else:
                row["evidence_returned"] = len(result.evidence)
            rows.append(row)
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        get_settings.cache_clear()
    return {"mode": mode, **summarize(rows), "cases": rows}


def summarize(rows: list[dict]) -> dict:
    clean = [row for row in rows if not row["degraded"]]
    scored = [row for row in clean if row["answerable"]]
    latencies = [row["latency_ms"] for row in clean]

    def rate(key):
        hits = sum(bool(row[key]) for row in scored)
        return {"count": hits, "of": len(scored),
                "rate": round(hits / len(scored), 3) if scored else None}

    return {
        "status": "unrun" if not clean else ("degraded" if len(clean) < len(rows) else "ok"),
        "case_count": len(rows),
        "degraded_count": len(rows) - len(clean),
        "degraded_reasons": sorted({row["degraded"] for row in rows if row["degraded"]}),
        "hit_at_1": rate("hit_at_1"),
        "hit_at_k": rate("hit_at_k"),
        "mrr": round(statistics.mean(r["reciprocal_rank"] for r in scored), 3) if scored else None,
        "mean_page_recall": (
            round(statistics.mean(row["page_recall"] for row in scored), 3) if scored else None
        ),
        "reranked_count": sum(row["reranked"] for row in clean),
        # The first query of a mode loads models and warms caches.
        "cold_latency_ms": latencies[0] if latencies else None,
        "warm_latency_ms": {
            "p50": percentile(latencies[1:], 0.5), "p95": percentile(latencies[1:], 0.95),
        },
    }


def corpus_snapshot() -> dict:
    with Session(get_engine()) as session:
        documents = session.scalars(select(Document).order_by(Document.id))
        return {doc.id: {"pdf_sha256": doc.sha256, "text_sha256": doc.text_sha256}
                for doc in documents}


def provenance(cases_path: Path, top_k: int) -> dict:
    settings = get_settings()
    try:
        commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    corpus = corpus_snapshot()
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "git_commit": commit,
        "database": get_engine().dialect.name,
        "retrieval_version": RETRIEVAL_VERSION,
        "dataset": str(cases_path.relative_to(ROOT) if cases_path.is_relative_to(ROOT)
                       else cases_path),
        "dataset_sha256": hashlib.sha256(cases_path.read_bytes()).hexdigest(),
        "top_k": top_k,
        "embedding_model": f"{settings.embedding_model}@{settings.embedding_model_revision}",
        "reranker_model": f"{settings.reranker_model}@{settings.reranker_revision or 'unpinned'}",
        "corpus_sha256": hashlib.sha256(
            json.dumps(corpus, sort_keys=True).encode()
        ).hexdigest(),
        "document_count": len(corpus),
    }


def table(report: dict) -> str:
    lines = [
        "| Mode | Status | Hit@1 | Hit@k | MRR | Reranked | Cold ms | Warm p50 / p95 ms |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for item in report["modes"]:
        def fraction(key):
            value = item[key]
            return f"{value['count']}/{value['of']}" if value["of"] else "–"

        warm = item["warm_latency_ms"]
        lines.append(
            f"| {item['mode']} | {item['status']} | {fraction('hit_at_1')} | "
            f"{fraction('hit_at_k')} | {item['mrr'] if item['mrr'] is not None else '–'} | "
            f"{item['reranked_count']} | {item['cold_latency_ms'] or '–'} | "
            f"{warm['p50'] or '–'} / {warm['p95'] or '–'} |"
        )
    return "\n".join(lines)


async def compare(cases_path: Path, modes: list[str], top_k: int) -> dict:
    cases = load_cases(cases_path)
    report = {"provenance": provenance(cases_path, top_k), "modes": []}
    for mode in modes:
        report["modes"].append(await run_mode(mode, cases, top_k))
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cases", type=Path, default=ROOT / "eval/golden_qa.jsonl")
    parser.add_argument("--modes", default=",".join(MODES))
    parser.add_argument("--top-k", type=int, default=5, choices=range(1, 11))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    modes = [mode.strip() for mode in args.modes.split(",") if mode.strip()]
    if unknown := set(modes) - set(MODES):
        parser.error(f"Unknown modes: {', '.join(sorted(unknown))}")
    report = asyncio.run(compare(args.cases.resolve(), modes, args.top_k))
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    output = args.output or ROOT / f"eval/reports/search-compare-{stamp}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(table(report))
    print(f"\nReport: {output}")


if __name__ == "__main__":
    main()
