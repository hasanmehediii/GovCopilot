"""Optional cross-encoder reranking; install the ml extra before enabling."""

import math
import re
import threading
from functools import lru_cache

from services.common.config import get_settings
from services.common.contracts import Evidence
from services.rag.diagnostics import LocalInferenceBusy

_rerank_slot = threading.BoundedSemaphore(1)


@lru_cache(maxsize=1)
def _model(name: str, revision: str, cache: str, max_tokens: int, files_only: bool = True):
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("RERANKER_REVISION must pin a model commit SHA.")
    from sentence_transformers import CrossEncoder

    return CrossEncoder(
        name,
        revision=revision,
        trust_remote_code=False,
        cache_folder=cache,
        max_length=max_tokens,
        local_files_only=files_only,
        token=False,
    )


def rerank(query: str, evidence: list[Evidence]) -> list[Evidence]:
    if not evidence:
        return []
    if not _rerank_slot.acquire(blocking=False):
        raise LocalInferenceBusy("Local reranker worker is busy")
    try:
        return _rerank(query, evidence)
    finally:
        _rerank_slot.release()


def _rerank(query: str, evidence: list[Evidence]) -> list[Evidence]:
    settings = get_settings()
    scores = _model(
        settings.reranker_model,
        settings.reranker_revision,
        str(settings.local_model_cache),
        settings.reranker_max_tokens,
    ).predict([(query, item.text) for item in evidence])
    if len(scores) != len(evidence) or not all(math.isfinite(float(score)) for score in scores):
        raise ValueError("Invalid reranker scores")
    return [
        item for _, item in sorted(zip(scores, evidence), key=lambda pair: pair[0], reverse=True)
    ]
