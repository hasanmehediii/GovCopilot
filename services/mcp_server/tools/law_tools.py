import asyncio

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from services.common.config import get_settings
from services.common.database import get_engine
from services.common.models import Chunk, Document
from services.mcp_server.audit import log_event
from services.rag.retriever import hybrid_search


async def search_laws(query: str, top_k: int = 5, document_id: str | None = None) -> dict:
    """Retrieve source passages by keyword and optional local embeddings."""
    result = await hybrid_search(query, top_k, document_id)
    await asyncio.to_thread(
        log_event,
        "search_laws",
        {
            "query_length": len(query),
            "result_count": len(result.evidence),
            "mode": result.mode,
        },
    )
    return result.model_dump()


def get_passage(chunk_id: str) -> dict:
    """Return an indexed passage by ID; arbitrary paths and URLs are not accepted."""
    with Session(get_engine()) as session:
        chunk = session.get(Chunk, chunk_id)
        if chunk is None:
            raise ValueError("Passage not found.")
        doc = session.get(Document, chunk.document_id)
        return {
            "chunk_id": chunk.id,
            "document_id": doc.id,
            "title": doc.title,
            "page": chunk.page,
            "text": chunk.text,
            "official_url": doc.official_url,
        }


def list_documents() -> list[dict]:
    """List manually verified, indexed source documents."""
    with Session(get_engine()) as session:
        return [
            {
                "id": doc.id,
                "title": doc.title,
                "agency": doc.agency,
                "official_url": doc.official_url,
            }
            for doc in session.scalars(select(Document))
        ]


def system_status() -> dict:
    """Report database/corpus readiness without requiring an LLM."""
    with Session(get_engine()) as session:
        documents = session.scalar(select(func.count()).select_from(Document))
        chunks = session.scalar(select(func.count()).select_from(Chunk))
    return {
        "database": "ready",
        "documents": documents,
        "chunks": chunks,
        "retrieval": "hybrid" if get_settings().enable_embeddings else "lexical",
    }
