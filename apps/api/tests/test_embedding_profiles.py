import httpx
import pytest

from services.common.config import get_settings
from services.rag import embeddings


def test_partial_model_snapshot_is_not_ready(tmp_path):
    revision = "a" * 40
    folder = tmp_path / "models--test--model" / "snapshots" / revision
    folder.mkdir(parents=True)
    (folder / "config.json").write_text("{}")
    (folder / "tokenizer.json").write_text("{}")
    (folder / "pytorch_model.bin.incomplete").write_bytes(b"partial")
    assert not embeddings.local_assets_available("test/model", revision, tmp_path)
    (folder / "pytorch_model.bin").touch()
    assert not embeddings.local_assets_available("test/model", revision, tmp_path)
    (folder / "pytorch_model.bin").write_bytes(b"synthetic weights")
    assert embeddings.local_assets_available("test/model", revision, tmp_path)


@pytest.mark.asyncio
@pytest.mark.parametrize("changed", [False, True])
async def test_ollama_digest_is_checked_before_and_after_embedding(monkeypatch, changed):
    settings = get_settings()
    settings.embedding_model_revision = "sha256:" + "a" * 64
    settings.embedding_dimensions = 2
    tag_calls = 0

    def respond(request):
        nonlocal tag_calls
        if request.url.path == "/api/tags":
            tag_calls += 1
            digest = ("b" if changed and tag_calls == 2 else "a") * 64
            return httpx.Response(
                200, json={"models": [{"name": settings.embedding_model, "digest": digest}]}
            )
        return httpx.Response(200, json={"embeddings": [[1.0, 0.0]]})

    original = httpx.AsyncClient
    monkeypatch.setattr(
        embeddings.httpx,
        "AsyncClient",
        lambda **kw: original(transport=httpx.MockTransport(respond), **kw),
    )
    if changed:
        with pytest.raises(ValueError, match="digest"):
            await embeddings.embed(["test"])
    else:
        assert await embeddings.embed(["test"]) == [[1.0, 0.0]]
    assert tag_calls == 2
