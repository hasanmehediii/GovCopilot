import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from services.common.config import get_settings
from services.common.models import Chunk, ChunkVector, Document, RetrievalIndex
from services.rag import indexes, retriever


@pytest.fixture
def corpus(database):
    with Session(database) as session, session.begin():
        session.add(
            Document(
                id="D",
                title="Synthetic",
                agency="Test",
                official_url="https://example.gov.bd",
                sha256="a" * 64,
                local_filename="a.pdf",
            )
        )
        session.flush()
        session.add(Chunk(id="C", document_id="D", page=1, text="training rules"))
    get_settings().embedding_model_revision = "sha256:" + "a" * 64
    get_settings().embedding_dimensions = 2
    return database


@pytest.mark.asyncio
async def test_stage_activate_and_revision_change_keep_spaces_separate(corpus, monkeypatch):
    async def embed(texts):
        return [[1.0, 0.0] for _ in texts]

    monkeypatch.setattr(indexes, "embed", embed)
    first = await indexes.build_index()
    assert indexes.active_index() is None
    indexes.activate_index(first)
    get_settings().embedding_model_revision = "sha256:" + "b" * 64
    second = await indexes.build_index()
    assert first != second and indexes.active_index()["id"] == first
    indexes.activate_index(second)
    with Session(corpus) as session:
        assert len(list(session.scalars(select(ChunkVector)))) == 2
    result = retriever.retrieve("???", 5, None, [1.0, 0.0], index_id=second, dimensions=2)
    assert result[0].chunk_id == "C" and result[0].retrieval_methods == ["dense"]


@pytest.mark.asyncio
@pytest.mark.parametrize("vector", [[0.0, 0.0], [float("nan"), 1.0], [1.0]])
async def test_failed_build_never_activates_invalid_vectors(corpus, monkeypatch, vector):
    async def embed(texts):
        return [vector]

    monkeypatch.setattr(indexes, "embed", embed)
    with pytest.raises(ValueError):
        await indexes.build_index()
    assert indexes.active_index() is None
    with Session(corpus) as session:
        assert session.scalar(select(RetrievalIndex)).status == "failed"


@pytest.mark.asyncio
async def test_activation_rejects_changed_corpus_and_stale_selection(corpus, monkeypatch):
    async def embed(texts):
        return [[1.0, 0.0]]

    monkeypatch.setattr(indexes, "embed", embed)
    identity = await indexes.build_index()
    indexes.activate_index(identity)
    with Session(corpus) as session, session.begin():
        session.get(Chunk, "C").text = "different text"
    with pytest.raises(ValueError, match="corpus"):
        indexes.activate_index(identity)
    with Session(corpus) as session, session.begin():
        indexes.invalidate_indexes(session)
    assert indexes.active_index() is None
