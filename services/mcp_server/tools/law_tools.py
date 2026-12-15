import asyncio

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from services.common.config import get_settings
from services.common.contracts import DocumentMetadata, DocumentPage, PagePassage
from services.common.database import get_engine, schema_status
from services.common.models import Chunk, Document
from services.mcp_server.audit import log_event
from services.mcp_server.scope_guard import CONTENT, READERS, allowed_documents, check
from services.rag.generator import generation_config_sha256, prompt_sha256
from services.rag.indexes import active_index, compatible_index
from services.rag.provenance import (
    PIPELINE_VERSION,
    RETRIEVAL_VERSION,
    dependency_lock_sha256,
    runtime_source_sha256,
)
from services.rag.retriever import hybrid_search
from services.rag.section_text import SectionError, section_payload


async def search_laws(
    query: str, top_k: int = 5, document_id: str | None = None, scope: str | None = None
) -> dict:
    """Retrieve source passages by keyword and optional local embeddings."""
    allowed = allowed_documents(check(scope, CONTENT))
    result = await hybrid_search(query, top_k, document_id, document_ids=allowed)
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


def get_passage(chunk_id: str, scope: str | None = None) -> dict:
    """Return an indexed passage by ID; arbitrary paths and URLs are not accepted."""
    allowed = allowed_documents(check(scope, CONTENT))
    with Session(get_engine()) as session:
        chunk = session.get(Chunk, chunk_id)
        if chunk is None or (allowed is not None and chunk.document_id not in allowed):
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


def document_metadata(
    session: Session,
    doc: Document,
    pages: list[int] | None = None,
) -> DocumentMetadata:
    if pages is None:
        pages = list(
            session.scalars(
                select(Chunk.page)
                .where(Chunk.document_id == doc.id)
                .distinct()
                .order_by(Chunk.page)
            )
        )
    return DocumentMetadata(
        id=doc.id,
        title=doc.title,
        agency=doc.agency,
        official_url=doc.official_url,
        pdf_sha256=doc.sha256,
        reviewed_text_sha256=doc.text_sha256,
        embedding_model=doc.embedding_model,
        indexed_pages=pages,
        local_filename=doc.local_filename,
    )


def get_document_metadata(document_id: str, scope: str | None = None) -> dict:
    """Read indexed source hashes and page coverage. Does not fetch or approve sources."""
    allowed = allowed_documents(check(scope, READERS))
    with Session(get_engine()) as session:
        doc = session.get(Document, document_id)
        if allowed is not None and document_id not in allowed:
            doc = None
        metadata = document_metadata(session, doc).model_dump() if doc else None
    log_event("get_document_metadata", {"found": metadata is not None})
    return {"document": metadata}


def get_document_page(document_id: str, page: int, scope: str | None = None) -> dict:
    """Read indexed excerpts on one PDF page; not a complete ordered page transcription."""
    allowed = allowed_documents(check(scope, READERS))
    if not 1 <= page <= 1000:
        raise ValueError("Page must be between 1 and 1000.")
    with Session(get_engine()) as session:
        doc = session.get(Document, document_id)
        if allowed is not None and document_id not in allowed:
            doc = None
        chunks = (
            list(
                session.scalars(
                    select(Chunk)
                    .where(Chunk.document_id == document_id, Chunk.page == page)
                    .order_by(Chunk.id)
                )
            )
            if doc
            else []
        )
        result = (
            DocumentPage(
                document=document_metadata(session, doc),
                page=page,
                passages=[PagePassage(chunk_id=chunk.id, text=chunk.text) for chunk in chunks],
            ).model_dump(exclude={"document": {"local_filename"}})
            if chunks
            else None
        )
    log_event("get_document_page", {"page": page, "passage_count": len(chunks)})
    return {"page": result}


def get_section(
    document_id: str, version: str, section: str, page: int, scope: str | None = None
) -> dict:
    """Read one numbered section of the indexed document version, with its amendments."""
    allowed = allowed_documents(check(scope, CONTENT))
    request = {"document_id": document_id, "version": version, "section": section, "page": page}
    if allowed is not None and document_id not in allowed:
        result = {"section": None, "code": "document_not_found"}
    else:
        with Session(get_engine()) as session:
            try:
                result = {
                    "section": section_payload(
                        session, request, allowed, get_settings().edition_map_file
                    ),
                    "code": None,
                }
            except SectionError as error:
                result = {"section": None, "code": error.code}
    log_event("get_section", {"found": result["section"] is not None, "code": result["code"]})
    return result


def list_documents(scope: str | None = None) -> list[dict]:
    """List manually verified, indexed source documents."""
    allowed = allowed_documents(check(scope, READERS))
    with Session(get_engine()) as session:
        pages: dict[str, list[int]] = {}
        for document_id, page in session.execute(
            select(Chunk.document_id, Chunk.page).distinct().order_by(Chunk.page)
        ):
            pages.setdefault(document_id, []).append(page)
        return [
            document_metadata(session, doc, pages.get(doc.id, [])).model_dump(
                exclude={"local_filename"}
            )
            for doc in session.scalars(select(Document).order_by(Document.title, Document.id))
            if allowed is None or doc.id in allowed
        ]


def system_status(scope: str | None = None) -> dict:
    """Report database/corpus readiness without requiring an LLM."""
    check(scope, READERS, service=True)
    settings = get_settings()
    schema = schema_status()
    selected_index = active_index() if schema["status"] == "ready" else None
    with Session(get_engine()) as session:
        documents = session.scalar(select(func.count()).select_from(Document))
        chunks = session.scalar(select(func.count()).select_from(Chunk))
    return {
        "database": schema["status"],
        "schema_revision": schema["revision"],
        "documents": documents,
        "chunks": chunks,
        "retrieval": "hybrid"
        if settings.enable_embeddings and compatible_index(selected_index)
        else "lexical",
        "configuration": {
            "evaluation_isolated": settings.evaluation_isolated,
            "pipeline_version": PIPELINE_VERSION,
            "runtime_source_sha256": runtime_source_sha256(),
            "dependency_lock_sha256": dependency_lock_sha256(),
            "retrieval_version": RETRIEVAL_VERSION,
            "prompt_sha256": prompt_sha256(),
            "generation_config_sha256": generation_config_sha256(),
            "embedding_index_id": selected_index["id"] if selected_index else None,
            "embedding_model_revision": settings.embedding_model_revision,
            "embedding_backend": settings.embedding_backend,
            "embedding_max_tokens": settings.embedding_max_tokens,
            "reranker_enabled": settings.enable_reranker,
            "reranker_model": settings.reranker_model,
            "reranker_revision": settings.reranker_revision,
            "reranker_max_tokens": settings.reranker_max_tokens,
            "retrieval_candidate_k": settings.retrieval_candidate_k,
            "answer_repair_enabled": settings.answer_repair_enabled,
            "answer_provider": settings.answer_provider,
            "answer_model_revision": settings.ollama_model_revision or "unverified"
            if settings.answer_provider == "ollama" else "provider_managed",
            "answer_model": settings.groq_model
            if settings.answer_provider == "groq"
            else settings.ollama_model,
            "embedding_model": get_settings().embedding_model,
            "embeddings_enabled": get_settings().enable_embeddings,
            "embedding_dimensions": get_settings().embedding_dimensions,
        },
    }
