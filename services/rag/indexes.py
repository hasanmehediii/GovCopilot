"""Build -> validate -> explicitly activate a versioned embedding index.

No build or activation is performed at request time. Legacy chunk vectors are
retained for rollback and are never mixed with the selected versioned space.
"""

import argparse
import asyncio
import json
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from services.common.config import get_settings
from services.common.database import get_engine
from services.common.models import (
    Chunk,
    ChunkVector,
    Document,
    RetrievalIndex,
    RetrievalSelection,
)
from services.rag.embeddings import embed, embedding_parameters, validate_vectors
from services.rag.provenance import digest_text


def corpus_fingerprint(session: Session) -> str:
    rows = session.execute(
        select(
            Chunk.id,
            Chunk.document_id,
            Chunk.page,
            Chunk.text,
            Document.sha256,
            Document.text_sha256,
            Document.title,
            Document.agency,
            Document.official_url,
        )
        .join(Document, Chunk.document_id == Document.id)
        .order_by(Chunk.id)
    ).all()
    return digest_text(json.dumps([list(row) for row in rows], ensure_ascii=False))


def invalidate_indexes(session: Session) -> None:
    for index in session.scalars(select(RetrievalIndex).where(RetrievalIndex.status == "ready")):
        index.status = "stale"


def active_index() -> dict | None:
    with Session(get_engine()) as session:
        selected = session.get(RetrievalSelection, "active")
        index = session.get(RetrievalIndex, selected.index_id) if selected else None
        if not index or index.status != "ready":
            return None
        return {
            key: getattr(index, key)
            for key in (
                "id",
                "model",
                "revision",
                "backend",
                "parameters_sha256",
                "dimensions",
                "corpus_sha256",
                "status",
            )
        }


def compatible_index(index: dict | None) -> bool:
    if not index:
        return False
    settings = get_settings()
    return all(
        index.get(key) == value
        for key, value in {
            "model": settings.embedding_model,
            "revision": settings.embedding_model_revision,
            "backend": settings.embedding_backend,
            "parameters_sha256": embedding_parameters(),
            "dimensions": settings.embedding_dimensions,
        }.items()
    )


async def build_index() -> str:
    settings = get_settings()
    if settings.embedding_model_revision == "legacy":
        raise ValueError("Set EMBEDDING_MODEL_REVISION to the pinned provider model revision.")
    with Session(get_engine()) as session:
        corpus = corpus_fingerprint(session)
        chunks = list(session.execute(select(Chunk.id, Chunk.text).order_by(Chunk.id)))
    if not chunks:
        raise ValueError("Index an approved corpus before building embeddings.")
    spec = {
        "model": settings.embedding_model,
        "revision": settings.embedding_model_revision,
        "backend": settings.embedding_backend,
        "parameters_sha256": embedding_parameters(),
        "dimensions": settings.embedding_dimensions,
        "corpus_sha256": corpus,
    }
    identity = digest_text(json.dumps(spec, sort_keys=True))
    with Session(get_engine()) as session, session.begin():
        existing = session.get(RetrievalIndex, identity)
        if existing and existing.status == "ready":
            return identity
        if existing and existing.status == "building":
            raise ValueError("This index is already building; inspect it before retrying.")
        if existing:
            session.execute(delete(ChunkVector).where(ChunkVector.index_id == identity))
            existing.status = "building"
        else:
            session.add(
                RetrievalIndex(
                    id=identity, **spec, status="building", created_at=datetime.now(UTC).isoformat()
                )
            )
    try:
        for offset in range(0, len(chunks), 8):
            batch = chunks[offset : offset + 8]
            vectors = await embed([text for _, text in batch])
            validate_vectors(vectors, len(batch), settings.embedding_dimensions)
            with Session(get_engine()) as session, session.begin():
                session.add_all(
                    [
                        ChunkVector(index_id=identity, chunk_id=chunk_id, embedding=vector)
                        for (chunk_id, _), vector in zip(batch, vectors, strict=True)
                    ]
                )
        with Session(get_engine()) as session, session.begin():
            if corpus_fingerprint(session) != corpus:
                raise ValueError("Corpus changed during the build; active index was not changed.")
            session.get(RetrievalIndex, identity).status = "ready"
    except BaseException:
        with Session(get_engine()) as session, session.begin():
            session.get(RetrievalIndex, identity).status = "failed"
        raise
    return identity


def activate_index(identity: str) -> None:
    with Session(get_engine()) as session, session.begin():
        index = session.get(RetrievalIndex, identity)
        if not index or index.status != "ready":
            raise ValueError("Only a ready index may be activated.")
        if index.corpus_sha256 != corpus_fingerprint(session):
            raise ValueError("Index corpus differs from the current corpus; rebuild it.")
        count = session.scalar(
            select(func.count()).select_from(ChunkVector).where(ChunkVector.index_id == identity)
        )
        if count != session.scalar(select(func.count()).select_from(Chunk)):
            raise ValueError("Index does not cover every current chunk.")
        selection = session.scalar(
            select(RetrievalSelection).where(RetrievalSelection.name == "active").with_for_update()
        )
        if selection:
            selection.index_id = identity
        else:
            session.add(RetrievalSelection(name="active", index_id=identity))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["build", "activate", "status"])
    parser.add_argument("--index-id")
    args = parser.parse_args()
    try:
        if args.command == "build":
            print(json.dumps({"index_id": asyncio.run(build_index()), "activated": False}))
        elif args.command == "activate":
            if not args.index_id:
                parser.error("activate requires --index-id")
            activate_index(args.index_id)
            print(json.dumps({"activated": args.index_id}))
        else:
            print(json.dumps({"active_index": active_index()}))
    except Exception as error:
        # Driver/provider messages may contain credentials or document text.
        print(json.dumps({"error": "index_operation_failed", "error_type": type(error).__name__}))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
