import httpx
import pytest
from sqlalchemy.orm import Session

from services.common.config import get_settings
from services.common.models import Chunk, Document
from services.rag.retriever import hybrid_search, retrieve, tokens


def test_tokens_preserves_decimals_dates_and_urls():
    # Issue #63: tokens preserves 5.2, dates, URLs as well as subcomponents
    t = tokens("অনুচ্ছেদ 5.2 ও তারিখ 01.02.2020 ওয়েবসাইট cabinet.gov.bd")
    assert "5.2" in t
    assert "5" in t
    assert "2" in t
    assert "01.02.2020" in t
    assert "cabinet.gov.bd" in t


def test_punctuation_query_does_not_short_circuit_dense(database):
    # Issue #63: Punctuation-only queries still allow dense vector retrieval
    vector = [1.0] + [0.0] * 1023
    with Session(database) as session, session.begin():
        session.add(
            Document(
                id="DOC-PUNC",
                title="Punctuation test",
                agency="Test",
                official_url="https://example.test/punc.pdf",
                sha256="b" * 64,
                local_filename="punc.pdf",
                embedding_model=get_settings().embedding_model,
            )
        )
        session.flush()
        session.add(
            Chunk(
                id="CHUNK-PUNC",
                document_id="DOC-PUNC",
                page=1,
                text="Some indexed content",
                embedding=vector,
            )
        )
    # Query with only punctuation
    res = retrieve("???", 5, "DOC-PUNC", vector)
    assert len(res) == 1
    assert res[0].chunk_id == "CHUNK-PUNC"
    assert "dense" in res[0].retrieval_methods


@pytest.mark.asyncio
async def test_embedding_timeout_falls_back_to_lexical(monkeypatch, database):
    # Issue #63: When embedding times out (or fails), fallback to lexical search
    with Session(database) as session, session.begin():
        session.add(
            Document(
                id="DOC-LEX",
                title="Lexical test",
                agency="Test",
                official_url="https://example.test/lex.pdf",
                sha256="c" * 64,
                local_filename="lex.pdf",
            )
        )
        session.flush()
        session.add(
            Chunk(
                id="CHUNK-LEX",
                document_id="DOC-LEX",
                page=1,
                text="Specific keyword search term",
            )
        )

    monkeypatch.setattr(get_settings(), "enable_embeddings", True)

    async def mock_embed_timeout(texts):
        raise httpx.ReadTimeout("Embedding model timed out")

    from services.rag import retriever

    monkeypatch.setattr(retriever, "embed", mock_embed_timeout)

    result = await hybrid_search("Specific keyword", top_k=5)
    assert result.mode == "lexical"
    assert any("Embeddings unavailable" in w for w in result.warnings)
    assert len(result.evidence) >= 1
    assert result.evidence[0].chunk_id == "CHUNK-LEX"
