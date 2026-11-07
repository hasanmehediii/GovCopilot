"""Read-only pilot preflight through the same API proxy used by the web interface."""

import argparse
import asyncio
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx

from eval.run import corpus_snapshot, load_cases, validate_lock
from services.common.config import ROOT
from services.ingestion.manifest import read_manifest
from services.ingestion.reviewed_text import load_reviewed_pages


def approved_snapshot(root: Path) -> dict:
    """Check pinned public artifacts without connecting to or creating a database."""
    rows = read_manifest(root / "data/source_register.csv")
    if len(rows) < 6:
        raise ValueError("The pilot requires at least six approved sources.")
    snapshot = {}
    for row in rows:
        pdf = root / "data/raw" / row["local_filename"]
        digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
        if digest != row["sha256"].lower():
            raise ValueError("Source PDF checksum mismatch.")
        if not row.get("reviewed_text_file") or not row.get("reviewed_text_sha256"):
            raise ValueError("Every pilot source needs pinned reviewed text.")
        pages = load_reviewed_pages(
            root / "data" / row["reviewed_text_file"],
            pdf,
            digest,
            row["reviewed_text_sha256"],
        )
        indexed_pages = [number for number, text in pages if text]
        if not indexed_pages:
            raise ValueError("Reviewed source has no indexable text.")
        snapshot[row["source_id"]] = {
            "pdf_sha256": digest,
            "reviewed_text_sha256": row["reviewed_text_sha256"].lower(),
            "indexed_pages": indexed_pages,
        }
    return snapshot


async def check_demo(root: Path, web_url: str, transport=None) -> dict:
    checks = []

    def record(name, owner, passed, detail):
        checks.append({"check": name, "owner": owner, "passed": passed, "detail": detail})

    approved = None
    cases = None
    try:
        approved = approved_snapshot(root)
        record("approved_artifacts", "Nafisha", True, f"{len(approved)} pinned sources")
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        record(
            "approved_artifacts",
            "Nafisha",
            False,
            "Restore original PDFs and reviewed text; verify register, hashes and page coverage.",
        )
    try:
        cases = load_cases(root / "eval/golden_qa.jsonl")
        positives = sum(case.answerable for case in cases)
        if positives < 20 or len(cases) - positives < 10:
            raise ValueError("Need 20 answerable and 10 unanswerable questions.")
        if any(case.answerable and not case.expected_points for case in cases):
            raise ValueError("Answerable questions need reviewable answer points.")
        record(
            "question_labels", "Sojib + Nafisha", True, f"{len(cases)} valid cases; review pending"
        )
    except (OSError, ValueError):
        cases = None
        record("question_labels", "Sojib + Nafisha", False, "Repair golden questions and labels.")

    async with httpx.AsyncClient(
        base_url=web_url,
        timeout=40,
        trust_env=False,
        transport=transport,
    ) as client:
        for route in ("/ask", "/sources"):
            try:
                response = await client.get(route)
                response.raise_for_status()
                record(
                    route, "Farhan", True, "Web route reachable; browser acceptance is separate."
                )
            except httpx.HTTPError:
                record(route, "Farhan", False, "Start web; inspect route/proxy availability.")
        try:
            response = await client.get("/api/health")
            response.raise_for_status()
            dependencies = response.json()["dependencies"]
            for name in ("database", "mcp", "ollama"):
                ready = dependencies[name]["status"] == "ready"
                record(
                    name,
                    "Akram + Sojib",
                    ready,
                    "Dependency ready."
                    if ready
                    else "Check backend setup, migration, MCP and configured models.",
                )
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            record("dependencies", "Akram + Sojib", False, "API health unavailable or malformed.")
        try:
            response = await client.get("/api/mcp/tools")
            response.raise_for_status()
            tools = set(response.json()["tools"])
            required = {"search_laws", "get_document_page", "get_document_metadata"}
            record("mcp_tools", "Akram", required <= tools, "Required Q&A/source tools checked.")
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            record("mcp_tools", "Akram", False, "MCP tool listing unavailable or malformed.")
        try:
            actual = await corpus_snapshot(client)
            pinned = {
                key: {
                    field: value[field]
                    for field in (
                        "pdf_sha256",
                        "reviewed_text_sha256",
                        "indexed_pages",
                    )
                }
                for key, value in actual.items()
            }
            if approved is None or cases is None or pinned != approved:
                raise ValueError("Index must match local approved artifacts.")
            validate_lock(actual, actual, cases)
            record("indexed_corpus", "Sojib", True, "Live corpus matches pins and labelled pages.")
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            record(
                "indexed_corpus",
                "Sojib",
                False,
                "Align runtime corpus with approved artifacts and labels; "
                "rerun ingestion if needed.",
            )
    return {
        "checked_at": datetime.now(UTC).isoformat(),
        "technical_ready": all(check["passed"] for check in checks),
        "human_acceptance": "pending_separate_review",
        "checks": checks,
        "next_step": "Follow docs/demo-script.md and docs/product/user-validation-bn.md; "
        "a passing preflight is not answer correctness or user acceptance.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--web-url", default="http://127.0.0.1:3000")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = asyncio.run(check_demo(ROOT, args.web_url))
    rendered = json.dumps(report, ensure_ascii=True, indent=2)
    print(rendered)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    return 0 if report["technical_ready"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
