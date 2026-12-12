"""Choose the inference path from measured results (WORK_ALLOCATION.md, Sojib item 4).

Compares three paths on eligible public questions from the golden set:
- `passage`: evidence only, no model.
- `ollama`: the local model with short context (OLLAMA_* settings).
- `groq`: the existing hosted adapter (GROQ_API_KEY, GROQ_MODEL).

Each path runs twice: first with the correct page supplied directly (`oracle`), then with
the pages retrieval returns (`retrieved`). Both use the production `generate_answer`, so an
answer counts only after the same citation checks /api/ask applies.

Per path and context it records time to first evidence, time to a validated explanation,
accepted answers, missed exceptions, timeouts, and cost per accepted answer. The first call
of a path is reported as cold, the rest as warm; the retrieved run follows the oracle run on
an already loaded model, so it has warm figures only. Run on the hardware Mehedi will use.

A hosted path gets the same egress check as /api/ask: only public evidence and a question
without detected personal data. Rows it blocks (`egress_not_allowed`) are reported apart and
left out of the acceptance rate and cost, since they say nothing about the model.

"Missed exception" is an upper bound: an expected page counts as stating an exception when
any of its passages has a qualifier, even if that passage is not the one the question needs.

    .venv/bin/python -m eval.inference_compare --paths passage          # no model needed
    .venv/bin/python -m eval.inference_compare --paths passage,ollama \
        --gpu-hour-usd 0.80 --groq-input-usd-per-mtok 0.29 --groq-output-usd-per-mtok 0.59

"Accepted" is automatic: grounded, and at least one citation on an expected page. It is
a screening number, not a reviewer's judgement; Nafisha's review decides release.
"""

import argparse
import asyncio
import hashlib
import json
import os
import re
import statistics
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from eval.run import GoldenCase, load_cases
from services.common.config import ROOT, get_settings
from services.common.contracts import Evidence, SearchResult
from services.common.database import get_engine
from services.common.models import Chunk, Document
from services.pii.analyzer import has_personal_data

PATHS = ("passage", "ollama", "groq")
CONTEXTS = ("oracle", "retrieved")
# Same qualifiers services/rag/passages.py keeps with their condition.
EXCEPTION = re.compile(r"(?:তবে|শর্ত\s*থাকে|ব্যতীত|ব্যতিরেকে|provided|however|except|unless)",
                       re.IGNORECASE)
CHARS_PER_TOKEN = 3.0  # Bengali-heavy text; a conservative estimate when usage is unknown.


def oracle_evidence(case: GoldenCase) -> SearchResult:
    """The passages on the expected pages, as retrieval would return them."""
    wanted = {(item.document_id, item.page) for item in case.expected_pages}
    with Session(get_engine()) as session:
        rows = session.execute(
            select(Chunk, Document)
            .join(Document, Chunk.document_id == Document.id)
            .where(Chunk.document_id.in_({doc for doc, _ in wanted}))
            .order_by(Chunk.document_id, Chunk.page, Chunk.id)
        ).all()
    evidence = [
        Evidence(
            chunk_id=chunk.id, document_id=doc.id, title=doc.title, agency=doc.agency,
            page=chunk.page, text=chunk.text, official_url=doc.official_url, score=1.0,
            retrieval_methods=["oracle"], pdf_sha256=doc.sha256,
            reviewed_text_sha256=doc.text_sha256,
        )
        for chunk, doc in rows
        if (doc.id, chunk.page) in wanted
    ]
    return SearchResult(evidence=evidence[:10], mode="lexical")


def missed_exception(case: GoldenCase, evidence: list[Evidence], answer) -> bool | None:
    """None when the expected page states no exception; else whether the answer dropped it."""
    wanted = {(item.document_id, item.page) for item in case.expected_pages}
    stated = any(EXCEPTION.search(item.text) for item in evidence
                 if (item.document_id, item.page) in wanted)
    if not stated:
        return None
    if answer is None or answer.status != "grounded":
        return None
    quoted = " ".join([answer.answer] + [citation.quote for citation in answer.citations])
    return not EXCEPTION.search(quoted)


def environment(path: str) -> dict:
    if path == "passage":
        return {"ENABLE_ANSWER_GENERATION": "false"}
    return {"ENABLE_ANSWER_GENERATION": "true", "ANSWER_PROVIDER": path}


async def run_case(
    case: GoldenCase, context: str, path: str, top_k: int, public: frozenset
) -> dict:
    from services.rag.generator import generate_answer
    from services.rag.retriever import hybrid_search

    started = perf_counter()
    search = (oracle_evidence(case) if context == "oracle"
              else await hybrid_search(case.question, top_k, case.document_id))
    first_evidence = (perf_counter() - started) * 1000
    expected = {(item.document_id, item.page) for item in case.expected_pages}
    row = {
        "id": case.id, "language": case.language, "context": context, "path": path,
        "evidence_count": len(search.evidence),
        "expected_page_in_evidence": any(
            (item.document_id, item.page) in expected for item in search.evidence),
        "time_to_first_evidence_ms": round(first_evidence, 1),
    }
    if path == "passage":
        row.update(status="passages_only", accepted=None, missed_exception=None, timeout=False,
                   egress_blocked=False, generation_ms=0.0, time_to_validated_ms=None)
        return row
    generation_started = perf_counter()
    # Access contract §6, the check /api/ask applies: a hosted model receives only public
    # excerpts and a question without detected personal data.
    external_allowed = all(
        item.document_id in public for item in search.evidence
    ) and not has_personal_data(case.question)
    answer = await generate_answer(
        case.question, case.language, search, external_allowed=external_allowed
    )
    generation = (perf_counter() - generation_started) * 1000
    grounded = answer.status == "grounded"
    cited = {(item.document_id, item.page) for item in search.evidence
             if item.chunk_id in {citation.chunk_id for citation in answer.citations}}
    prompt_chars = len(case.question) + sum(len(item.text) for item in search.evidence)
    row.update(
        status=answer.status,
        diagnostic_codes=answer.diagnostic_codes,
        accepted=grounded and bool(cited & expected),
        missed_exception=missed_exception(case, search.evidence, answer),
        timeout="model_timeout" in answer.diagnostic_codes,
        egress_blocked="egress_not_allowed" in answer.diagnostic_codes,
        generation_ms=round(generation, 1),
        time_to_validated_ms=round(first_evidence + generation, 1) if grounded else None,
        estimated_input_tokens=round(prompt_chars / CHARS_PER_TOKEN),
        estimated_output_tokens=round(len(answer.answer) / CHARS_PER_TOKEN),
        answer_model=answer.versions.get("answer_model"),
    )
    return row


def cost(rows: list[dict], path: str, prices: dict) -> float | None:
    if path == "passage":
        return 0.0
    if path == "ollama" and prices.get("gpu_hour_usd") is not None:
        return sum(row["generation_ms"] for row in rows) / 3_600_000 * prices["gpu_hour_usd"]
    if path == "groq" and prices.get("groq_input") is not None:
        return sum(
            row["estimated_input_tokens"] * prices["groq_input"]
            + row["estimated_output_tokens"] * prices.get("groq_output", prices["groq_input"])
            for row in rows
        ) / 1_000_000
    return None


def summarize(rows: list[dict], path: str, prices: dict, cold: bool = True) -> dict:
    """cold=False when the model was already loaded by an earlier run: every row is warm."""
    blocked = [row for row in rows if row.get("egress_blocked")]
    scored = [row for row in rows if not row.get("egress_blocked")]
    generated = scored if path != "passage" else []
    accepted = sum(bool(row["accepted"]) for row in generated)
    checked = [row for row in generated if row["missed_exception"] is not None]
    total = cost(scored, path, prices)
    first, warm = (rows[:1], rows[1:]) if cold else ([], rows)

    def timing(key):
        def median(sample):
            values = [row[key] for row in sample if row[key] is not None]
            return round(statistics.median(values), 1) if values else None
        return {"cold": median(first), "warm_median": median(warm)}

    return {
        "case_count": len(rows),
        "scored_count": len(scored),
        "egress_blocked": len(blocked),
        "expected_page_in_evidence": sum(row["expected_page_in_evidence"] for row in rows),
        "accepted": accepted if path != "passage" else None,
        "statuses": {status: sum(row["status"] == status for row in rows)
                     for status in sorted({row["status"] for row in rows})},
        "missed_exceptions": {"count": sum(row["missed_exception"] for row in checked),
                              "of": len(checked)},
        "timeouts": sum(row["timeout"] for row in rows),
        "time_to_first_evidence_ms": timing("time_to_first_evidence_ms"),
        "time_to_validated_ms": timing("time_to_validated_ms"),
        "cost_usd": round(total, 6) if total is not None else None,
        "cost_per_accepted_usd": (
            round(total / accepted, 6) if total is not None and accepted else None
        ),
    }


def eligible(cases: list[GoldenCase], public: frozenset) -> list[GoldenCase]:
    """Answerable questions whose expected pages are all in public documents."""
    return [
        case for case in cases
        if case.answerable and all(item.document_id in public for item in case.expected_pages)
    ]


async def compare(
    cases: list[GoldenCase], paths: list[str], top_k: int, prices: dict, public: frozenset
) -> dict:
    results = []
    for path in paths:
        saved = {key: os.environ.get(key) for key in environment(path)}
        os.environ.update(environment(path))
        get_settings.cache_clear()
        try:
            for context in CONTEXTS:
                rows = [await run_case(case, context, path, top_k, public) for case in cases]
                cold = context == CONTEXTS[0]
                results.append({"path": path, "context": context,
                                **summarize(rows, path, prices, cold), "cases": rows})
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
            get_settings.cache_clear()
    return {"results": results}


def table(report: dict) -> str:
    lines = [
        "| Path | Context | Accepted | Egress blocked | Missed exc. (upper bound) | Timeouts "
        "| First evidence ms (cold / warm) | Validated ms (cold / warm) | Cost per accepted |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for item in report["results"]:
        evidence, validated = item["time_to_first_evidence_ms"], item["time_to_validated_ms"]
        accepted = "–" if item["accepted"] is None else f"{item['accepted']}/{item['scored_count']}"
        missed = item["missed_exceptions"]
        cost_each = item["cost_per_accepted_usd"]
        lines.append(
            f"| {item['path']} | {item['context']} | {accepted} | {item['egress_blocked']} | "
            f"{missed['count']}/{missed['of']} | {item['timeouts']} | "
            f"{evidence['cold'] or '–'} / {evidence['warm_median'] or '–'} | "
            f"{validated['cold'] or '–'} / {validated['warm_median'] or '–'} | "
            f"{'–' if cost_each is None else f'${cost_each}'} |"
        )
    return "\n".join(lines)


def main() -> None:
    from services.auth.access import public_document_ids

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cases", type=Path, default=ROOT / "eval/golden_qa.jsonl")
    parser.add_argument("--paths", default=",".join(PATHS))
    parser.add_argument("--top-k", type=int, default=5, choices=range(1, 11))
    parser.add_argument("--gpu-hour-usd", type=float, help="Local GPU cost per hour.")
    parser.add_argument("--groq-input-usd-per-mtok", type=float)
    parser.add_argument("--groq-output-usd-per-mtok", type=float)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    paths = [path.strip() for path in args.paths.split(",") if path.strip()]
    if unknown := set(paths) - set(PATHS):
        parser.error(f"Unknown paths: {', '.join(sorted(unknown))}")
    cases_path = args.cases.resolve()
    public = public_document_ids()
    cases = eligible(load_cases(cases_path), public)
    if not cases:
        parser.exit(1, "No answerable question uses only public documents; classify sources.\n")
    prices = {"gpu_hour_usd": args.gpu_hour_usd, "groq_input": args.groq_input_usd_per_mtok,
              "groq_output": args.groq_output_usd_per_mtok}
    report = asyncio.run(compare(cases, paths, args.top_k, prices, public))
    settings = get_settings()
    report["provenance"] = {
        "generated_at": datetime.now(UTC).isoformat(),
        "dataset_sha256": hashlib.sha256(cases_path.read_bytes()).hexdigest(),
        "eligible_case_count": len(cases),
        "ollama_model": f"{settings.ollama_model}@{settings.ollama_model_revision or 'unpinned'}",
        "ollama_num_ctx": settings.ollama_num_ctx,
        "groq_model": settings.groq_model,
        "prices": prices,
        "accepted_definition": "grounded and at least one citation on an expected page; "
                               "egress-blocked rows are left out",
        "missed_exception_definition": "upper bound: any passage on an expected page with a "
                                       "qualifier counts as stating an exception",
        "token_estimate": f"characters / {CHARS_PER_TOKEN}",
    }
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    output = args.output or ROOT / f"eval/reports/inference-compare-{stamp}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(table(report))
    print(f"\nReport: {output}")


if __name__ == "__main__":
    main()
