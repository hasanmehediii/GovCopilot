import httpx

from services.common.config import get_settings


async def embed(texts: list[str]) -> list[list[float]]:
    settings = get_settings()
    timeout = getattr(settings, "embedding_timeout_seconds", 10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            settings.ollama_base_url + "/api/embed",
            json={"model": settings.embedding_model, "input": texts, "truncate": False},
        )
        response.raise_for_status()
        vectors = response.json()["embeddings"]
    if len(vectors) != len(texts) or any(
        len(vector) != settings.embedding_dimensions for vector in vectors
    ):
        raise ValueError("Embedding dimensions/count mismatch. Reconfigure and rebuild the index.")
    return vectors
