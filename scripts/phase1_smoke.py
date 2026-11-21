"""Start isolated API/MCP processes and verify public corpus + actual inference.

Requires a migrated, ingested SQLite benchmark database. Does not migrate, ingest,
edit .env, or replace running developer processes. Hosted runs require a separate
EVAL_GROQ_API_KEY and refuse the key configured for the deployed application.
"""

import argparse
import asyncio
import hashlib
import hmac
import json
import os
import socket
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

import httpx

from eval.phase1 import DEFAULT_DATASET, load_dataset, validate_database
from eval.run import citations_valid
from eval.run import run as evaluate
from services.common.config import ROOT, get_settings
from services.common.contracts import AskResponse
from services.common.database import get_engine


def unused_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def stop_process(process, *, windows: bool = os.name == "nt") -> None:
    """Stop our own process tree, including Windows virtualenv redirector children."""
    if process.poll() is not None:
        return
    if windows:
        subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=subprocess.CREATE_NO_WINDOW, timeout=20, check=False)
    else:
        process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def provider_environment(provider: str) -> dict[str, str]:
    if provider == "ollama":
        return {"ANSWER_PROVIDER": "ollama", "GROQ_API_KEY": ""}
    key = os.environ.get("EVAL_GROQ_API_KEY", "").strip()
    configured = get_settings().groq_api_key.get_secret_value().strip()
    if not key or (configured and hmac.compare_digest(key, configured)):
        raise ValueError("Set a separate EVAL_GROQ_API_KEY; the application key is not allowed")
    return {"ANSWER_PROVIDER": "groq", "GROQ_API_KEY": key}


def validate_isolated_database(value: str) -> None:
    if not value.startswith("sqlite:///") or value.endswith(":memory:") or "?" in value:
        raise ValueError("Use an isolated on-disk SQLite benchmark database")
    path = Path(value.removeprefix("sqlite:///"))
    path = (ROOT / path).resolve() if not path.is_absolute() else path.resolve()
    configured = get_settings().database_url
    if configured.startswith("sqlite:///"):
        application = Path(configured.removeprefix("sqlite:///")).resolve()
        if path == application:
            raise ValueError("The application database is not an isolated benchmark target")
    if not path.is_relative_to(ROOT / "data/local") or not path.is_file():
        raise ValueError("Use a prepared benchmark database under data/local")


async def verify(api_url: str, *, include_model_sample: bool = True) -> dict:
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
        sample = None
        if include_model_sample:
            response = await client.post(
                "/api/ask",
                json=case.model_dump(include={"question", "language", "document_id", "top_k"}),
            )
            response.raise_for_status()
            answer = AskResponse.model_validate(response.json())
            assert answer.status == "grounded" and citations_valid(answer), (
                "Public sample did not produce a validated grounded answer: " + answer.status
            )
            sample = {
                "case_id": case.id,
                "status": answer.status,
                "citations": len(answer.citations),
                "citation_integrity": True,
                "generation_attempts": answer.generation_attempts,
                "diagnostic_codes": answer.diagnostic_codes,
                "versions": answer.versions,
                "duration_ms": round((time.perf_counter() - started) * 1000),
            }
        response = await client.post("/api/ask", json={
            "question": "zzzxxyyphase1nomatch", "document_id": "PHASE1-NO-SUCH-DOCUMENT",
        })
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
            "model_sample": sample,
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
    parser.add_argument("--answer-provider", choices=["ollama", "groq"], default="ollama")
    parser.add_argument("--answers-output", type=Path)
    parser.add_argument("--resume", type=Path, help="Resume an exact matching answer checkpoint")
    parser.add_argument("--min-interval-seconds", type=float, default=3)
    parser.add_argument("--max-answer-requests", type=int, default=10)
    parser.add_argument("--enable-embeddings", action="store_true")
    parser.add_argument("--enable-reranker", action="store_true")
    parser.add_argument("--ollama-base-url", default="http://127.0.0.1:11434")
    args = parser.parse_args()
    if not 0 <= args.min_interval_seconds <= 300 or not 1 <= args.max_answer_requests <= 10000:
        parser.error("Use a bounded nonnegative interval and request budget from 1 to 10000")
    if any(path and path.exists() for path in (args.output, args.answers_output)):
        parser.error("Choose new output files; existing evaluation evidence is never overwritten")
    checkpoint_path = (
        args.answers_output.with_suffix(".partial.json") if args.answers_output else None
    )
    if args.resume and not args.answers_output:
        parser.error("--resume requires --answers-output")
    if checkpoint_path and checkpoint_path.exists() and (
        not args.resume or args.resume.resolve() != checkpoint_path.resolve()
    ):
        parser.error("Existing checkpoint requires explicit --resume or a new answer output")
    try:
        validate_isolated_database(args.database_url)
        provider = provider_environment(args.answer_provider)
    except ValueError as error:
        parser.error(str(error))
    local_url = urlsplit(args.ollama_base_url)
    if args.answer_provider == "ollama" and (
        local_url.scheme != "http" or local_url.hostname not in {"127.0.0.1", "localhost", "::1"}
        or local_url.username or local_url.password or local_url.path not in {"", "/"}
        or local_url.query or local_url.fragment
    ):
        parser.error("Local evaluation requires a loopback Ollama URL")
    if args.answers_output and args.answer_provider == "ollama" and not (
        get_settings().ollama_model_revision
    ):
        parser.error("Pin OLLAMA_MODEL_REVISION before local answer evaluation")
    api_port, mcp_port = unused_port(), unused_port()
    env = {
        **os.environ,
        "DATABASE_URL": args.database_url,
        "EVALUATION_ISOLATED": "true",
        **provider,
        "OLLAMA_BASE_URL": args.ollama_base_url.rstrip("/"),
        "ENABLE_EMBEDDINGS": str(args.enable_embeddings).lower(),
        "ENABLE_RERANKER": str(args.enable_reranker).lower(),
        "ANSWER_REPAIR_ENABLED": "false",
        "ENABLE_ACQUISITION_JOBS": "false",
        "MCP_PORT": str(mcp_port),
        "MCP_HOST": "127.0.0.1",
        "MCP_URL": f"http://127.0.0.1:{mcp_port}/mcp",
        "API_ALLOWED_HOSTS": '["127.0.0.1", "localhost"]',
        "MCP_ALLOWED_HOSTS": '["127.0.0.1:*", "localhost:*"]',
        "NO_PROXY": ",".join(filter(None, [os.environ.get("NO_PROXY"), "127.0.0.1,localhost,::1"])),
        "AUDIT_ANCHOR_FILE": str(ROOT / "data/local/phase1-smoke-audit.json"),
    }
    if args.answers_output:
        os.environ["DATABASE_URL"] = args.database_url
        get_settings.cache_clear()
        get_engine.cache_clear()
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
        api_url = f"http://127.0.0.1:{api_port}"
        report = asyncio.run(verify(api_url, include_model_sample=not args.answers_output))
        answer_failures = 0
        if args.answers_output:
            _, _, corpus = load_dataset(DEFAULT_DATASET)
            fingerprint = validate_database(corpus)
            runtime = {}
            if args.answer_provider == "ollama":
                with httpx.Client(timeout=10, trust_env=False) as local:
                    response = local.get(args.ollama_base_url.rstrip("/") + "/api/version")
                    response.raise_for_status()
                    loaded = local.get(args.ollama_base_url.rstrip("/") + "/api/ps")
                    loaded.raise_for_status()
                execution = next(({
                    key: item.get(key)
                    for key in ("digest", "size_vram", "context_length", "runner")
                } for item in loaded.json()["models"]
                    if item["digest"] == get_settings().ollama_model_revision), {})
                runtime = {
                    "provider": "ollama", "version": response.json()["version"],
                    "model_digest": get_settings().ollama_model_revision,
                    "loaded_model": execution,
                }
            answers = asyncio.run(evaluate(SimpleNamespace(
                command="evaluate", api_url=api_url, mode="answers",
                questions=DEFAULT_DATASET.parent / "cases.jsonl",
                corpus_lock=DEFAULT_DATASET.parent / "corpus.json",
                min_interval_seconds=args.min_interval_seconds,
                max_answer_requests=args.max_answer_requests,
                checkpoint=checkpoint_path, resume=args.resume,
                evaluation_context={
                    "corpus_content_sha256": fingerprint, "local_runtime": runtime,
                    "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                },
            )))
            if validate_database(corpus) != fingerprint:
                raise ValueError("Corpus text changed during answer evaluation")
            answers["corpus_content_sha256"] = fingerprint
            if args.answer_provider == "ollama":
                answers["local_runtime"] = runtime
            args.answers_output.parent.mkdir(parents=True, exist_ok=True)
            args.answers_output.write_text(
                json.dumps(answers, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8", newline="\n",
            )
            answer_failures = answers["metrics"]["failures"]
            report["answer_metrics"] = answers["metrics"]
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps(report))
        return 1 if answer_failures else 0
    except Exception as error:
        print(json.dumps({"smoke_passed": False, "error_type": type(error).__name__}))
        return 1
    finally:
        for process in reversed(processes):
            stop_process(process)


if __name__ == "__main__":
    raise SystemExit(main())
