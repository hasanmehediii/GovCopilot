import asyncio
import json
import math
import re
import threading
from functools import lru_cache
from pathlib import Path

import httpx

from services.common.config import get_settings
from services.rag.diagnostics import LocalInferenceBusy
from services.rag.provenance import digest_text

_local_slot = threading.BoundedSemaphore(1)


def validate_vectors(vectors, count: int, dimensions: int) -> None:
    try:
        valid = len(vectors) == count and all(
            len(vector) == dimensions
            and all(
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and math.isfinite(value)
                for value in vector
            )
            and any(value != 0 for value in vector)
            for vector in vectors
        )
    except TypeError:
        valid = False
    if not valid:
        raise ValueError("Embedding count, dimensions or finite nonzero values are invalid.")


def embedding_parameters() -> str:
    settings = get_settings()
    return digest_text(
        json.dumps(
            {
                "backend": settings.embedding_backend,
                "max_tokens": settings.embedding_max_tokens
                if settings.embedding_backend == "sentence_transformers"
                else None,
                "normalize": settings.embedding_backend == "sentence_transformers",
                "truncate": settings.embedding_backend == "sentence_transformers",
            },
            sort_keys=True,
        )
    )


def local_assets_available(name: str, revision: str, cache: Path) -> bool:
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        return False
    folder = cache / ("models--" + name.replace("/", "--")) / "snapshots" / revision
    try:
        if not (folder / "config.json").stat().st_size or not any(
            (folder / filename).is_file() and (folder / filename).stat().st_size
            for filename in ("tokenizer.json", "sentencepiece.bpe.model")
        ):
            return False
        return any(
            (folder / filename).is_file() and (folder / filename).stat().st_size
            for filename in ("model.safetensors", "pytorch_model.bin")
        )
    except OSError:
        return False


@lru_cache(maxsize=1)
def local_model(name: str, revision: str, max_tokens: int, cache: str, files_only: bool = True):
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Pin a Hugging Face commit SHA for local embeddings.")
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(
        name,
        revision=revision,
        cache_folder=cache,
        trust_remote_code=False,
        local_files_only=files_only,
        token=False,
    )
    model.max_seq_length = max_tokens
    return model


def local_embed(texts: list[str]) -> list[list[float]]:
    if not _local_slot.acquire(blocking=False):
        raise LocalInferenceBusy("Local embedding worker is busy")
    try:
        return _local_embed(texts)
    finally:
        _local_slot.release()


def _local_embed(texts: list[str]) -> list[list[float]]:
    settings = get_settings()
    model = local_model(
        settings.embedding_model,
        settings.embedding_model_revision,
        settings.embedding_max_tokens,
        str(settings.local_model_cache),
    )
    return model.encode(
        texts, batch_size=8, normalize_embeddings=True, show_progress_bar=False
    ).tolist()


async def embed(texts: list[str]) -> list[list[float]]:
    settings = get_settings()
    timeout = getattr(settings, "embedding_timeout_seconds", 10.0)
    if settings.embedding_backend == "sentence_transformers":
        vectors = await asyncio.wait_for(asyncio.to_thread(local_embed, texts), timeout=timeout)
        validate_vectors(vectors, len(texts), settings.embedding_dimensions)
        return vectors
    async with httpx.AsyncClient(timeout=timeout) as client:
        if settings.embedding_model_revision != "legacy":
            await _verify_revision(client)
        response = await client.post(
            settings.ollama_base_url + "/api/embed",
            json={"model": settings.embedding_model, "input": texts, "truncate": False},
        )
        response.raise_for_status()
        vectors = response.json()["embeddings"]
        if settings.embedding_model_revision != "legacy":
            await _verify_revision(client)
    validate_vectors(vectors, len(texts), settings.embedding_dimensions)
    return vectors


async def _verify_revision(client) -> None:
    settings = get_settings()
    expected = settings.embedding_model_revision.removeprefix("sha256:")
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("Pin the exact Ollama model digest.")
    response = await client.get(settings.ollama_base_url + "/api/tags")
    response.raise_for_status()
    name = settings.embedding_model
    matches = [
        item for item in response.json()["models"] if item.get("name") in {name, name + ":latest"}
    ]
    if not matches or str(matches[0].get("digest", "")).removeprefix("sha256:") != expected:
        raise ValueError("Embedding model digest does not match the pinned index revision.")
