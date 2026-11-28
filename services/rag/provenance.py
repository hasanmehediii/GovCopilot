"""Identifiers used by runtime diagnostics and reproducible evaluation."""

import hashlib
from functools import lru_cache

from services.common.config import ROOT

PIPELINE_VERSION = "phase1-v1"
RETRIEVAL_VERSION = "postgres-simple-rrf-v3"

RUNTIME_PATHS = (
    "apps/api/app/agents/compliance_graph.py",
    "apps/api/app/main.py",
    "apps/api/app/routers/api.py",
    "services/common/config.py",
    "services/common/contracts.py",
    "services/common/database.py",
    "services/common/models.py",
    "services/mcp_server/tools/law_tools.py",
    "services/ops/hosted_demo.py",
    "services/rag/diagnostics.py",
    "services/rag/editions.py",
    "services/rag/embeddings.py",
    "services/rag/generator.py",
    "services/rag/groq.py",
    "services/rag/guardrails.py",
    "services/rag/indexes.py",
    "services/rag/passages.py",
    "services/rag/provenance.py",
    "services/rag/reranker.py",
    "services/rag/retriever.py",
    "services/rag/sections.py",
)


@lru_cache(maxsize=1)
def runtime_source_sha256() -> str:
    """Identify served code consistently across Git's Windows/Linux checkouts."""
    digest = hashlib.sha256()
    for name in RUNTIME_PATHS:
        digest.update(name.encode("utf-8") + b"\0")
        digest.update((ROOT / name).read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return digest.hexdigest()


@lru_cache(maxsize=1)
def dependency_lock_sha256() -> str:
    return hashlib.sha256((ROOT / "uv.lock").read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def digest_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
