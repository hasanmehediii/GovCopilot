"""Start isolated API/MCP processes and verify public corpus + real hosted inference.

Requires a migrated, ingested SQLite benchmark database. Does not migrate, ingest,
edit .env, or replace any running developer processes. Uses the configured Groq key.
"""

import argparse
import asyncio
import hashlib
import json
import os
import socket
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

from eval.phase1 import DEFAULT_DATASET, load_dataset
from eval.run import citations_valid
from services.common.config import ROOT
from services.common.contracts import AskResponse


def unused_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


async def verify(api_url: str) -> dict:
    manifest, cases, corpus = load_dataset(DEFAULT_DATASET)
    case = next(item for item in cases if item.answerable and item.language == "bn")
    async with httpx.AsyncClient(base_url=api_url, timeout=90, trust_env=False) as client:
        health = None
        for _ in range(30):
            try:
                response = await client.get("/api/health")
                response.raise_for_status()
                health = response.json()
                if health["status"] == "ready":
                    break
            except httpx.HTTPError:
                pass
            await asyncio.sleep(1)
        assert health and health["status"] == "ready", "API dependencies did not become ready"
        tools = await client.get("/api/mcp/tools")
        tools.raise_for_status()
        assert "search_laws" in tools.json()["tools"]
        docs = await client.get("/api/documents")
        docs.raise_for_status()
        assert {row["id"] for row in docs.json()["documents"]} == set(corpus)
        pdf = await client.get(f"/api/documents/{case.document_id}/pdf")
        pdf.raise_for_status()
        assert hashlib.sha256(pdf.content).hexdigest() == corpus[case.document_id]["pdf_sha256"]
        search = await client.get(
            "/api/search", params={"q": case.question, "document_id": case.document_id}
        )
        search.raise_for_status()
        assert search.json()["evidence"]
        started = time.perf_counter()
        response = await client.post(
            "/api/ask",
            json=case.model_dump(include={"question", "language", "document_id", "top_k"}),
        )
        response.raise_for_status()
        answer = AskResponse.model_validate(response.json())
        assert answer.status == "grounded" and citations_valid(answer), (
            "Public sample did not produce a validated grounded answer: " + answer.status
        )
        duration = round((time.perf_counter() - started) * 1000)
        response = await client.post("/api/ask", json={"question": "zzzxxyyphase1nomatch"})
        response.raise_for_status()
        empty = AskResponse.model_validate(response.json())
        assert empty.status == "not_found" and empty.generation_attempts == 0
        assert "no_evidence" in empty.diagnostic_codes
        return {
            "created_at": datetime.now(UTC).isoformat(),
            "dataset_sha256": manifest["cases_sha256"],
            "health": health["status"],
            "database_revision": health["dependencies"]["database"]["revision"],
            "mcp_search_tool": "passed",
            "documents": len(corpus),
            "pdf_hash_match": True,
            "model_sample": {
                "case_id": case.id,
                "status": answer.status,
                "citations": len(answer.citations),
                "citation_integrity": True,
                "generation_attempts": answer.generation_attempts,
                "diagnostic_codes": answer.diagnostic_codes,
                "versions": answer.versions,
                "duration_ms": duration,
            },
            "empty_evidence": {
                "status": empty.status,
                "generation_attempts": empty.generation_attempts,
                "diagnostic_codes": empty.diagnostic_codes,
            },
            "scope": "Public sample smoke test; not answer-quality or release approval.",
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-url", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.database_url.startswith("sqlite:///") or args.database_url.endswith(":memory:"):
        parser.error("Use an isolated on-disk SQLite benchmark database")
    api_port, mcp_port = unused_port(), unused_port()
    env = {
        **os.environ,
        "DATABASE_URL": args.database_url,
        "ANSWER_PROVIDER": "groq",
        "ENABLE_EMBEDDINGS": "false",
        "ENABLE_RERANKER": "false",
        "ANSWER_REPAIR_ENABLED": "false",
        "ENABLE_ACQUISITION_JOBS": "false",
        "MCP_PORT": str(mcp_port),
        "MCP_URL": f"http://127.0.0.1:{mcp_port}/mcp",
        "AUDIT_ANCHOR_FILE": str(ROOT / "data/local/phase1-smoke-audit.json"),
    }
    processes = []
    logs = ROOT / "data/local"
    logs.mkdir(parents=True, exist_ok=True)
    try:
        for name, arguments in [
            ("mcp", ["-m", "services.mcp_server.server"]),
            (
                "api",
                [
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(api_port),
                    "--no-access-log",
                ],
            ),
        ]:
            with (logs / f"phase1-smoke-{name}.log").open("w", encoding="utf-8") as log:
                processes.append(
                    subprocess.Popen(
                        [sys.executable, *arguments],
                        cwd=ROOT,
                        env=env,
                        stdout=log,
                        stderr=log,
                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                    )
                )
        report = asyncio.run(verify(f"http://127.0.0.1:{api_port}"))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps(report))
        return 0
    except Exception as error:
        print(json.dumps({"smoke_passed": False, "error_type": type(error).__name__}))
        return 1
    finally:
        for process in reversed(processes):
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
