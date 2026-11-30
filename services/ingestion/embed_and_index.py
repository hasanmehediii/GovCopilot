import argparse
import asyncio
import hashlib
import json
import tempfile
import time
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from services.common.config import ROOT, get_settings
from services.common.database import get_engine
from services.common.models import Chunk, Document, DocumentAccess
from services.ingestion.legal_chunker import chunk_pages
from services.ingestion.manifest import read_manifest
from services.ingestion.pdf_sandbox import write_extraction
from services.ingestion.reviewed_text import load_reviewed_pages
from services.ingestion.versions import get_published_version
from services.mcp_server.audit import audited_session
from services.rag.embeddings import embed
from services.rag.indexes import invalidate_indexes


def extract_pages_sandboxed(
    path: Path, expected_language: str | None = None
) -> list[tuple[int, str]]:
    """Extract pages safely within the resource-limited PDF sandbox process."""
    with tempfile.TemporaryDirectory(prefix="embed-extract-") as tmp:
        report = write_extraction(path, Path(tmp), expected_language=expected_language)
        if report["status"] != "extracted":
            raise ValueError(
                f"Extraction {report['status']}: blank/damaged pages require review; "
                "run the separate OCR review command before deciding whether to index."
            )
        return [(page["page"], page["text"]) for page in report.get("pages", [])]


def purge_deapproved_sources(approved_ids: set[str]) -> list[str]:
    """Purge indexed documents and their chunks that are no longer in the approved manifest."""
    purged = []
    with audited_session() as session:
        indexed = session.scalars(select(Document)).all()
        for doc in indexed:
            if doc.id not in approved_ids and get_published_version(session, doc.id) is None:
                invalidate_indexes(session)
                session.execute(delete(Chunk).where(Chunk.document_id == doc.id))
                session.delete(doc)
                purged.append(doc.id)
    return purged


def publication_ingest_status(session: Session, row: dict) -> str | None:
    edition = get_published_version(session, row["source_id"])
    if edition is None:
        return None
    if edition.sha256 != row["sha256"].lower():
        return "superseded_by_published_version"
    doc = session.get(Document, row["source_id"])
    if doc and doc.sha256 == edition.sha256 and not doc.local_filename and edition.text_path:
        return "managed_version"
    return None


async def ingest_row(row: dict) -> dict:
    settings = get_settings()
    with Session(get_engine()) as session:
        if status := publication_ingest_status(session, row):
            return {"source_id": row["source_id"], "status": status}
    path = (ROOT / "data/raw" / row["local_filename"]).resolve()
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    if checksum.lower() != row["sha256"].lower():
        raise ValueError(f"Checksum mismatch for {row['source_id']}.")
    embedding_model = settings.embedding_model if settings.legacy_embedding_ingest else None
    if settings.legacy_embedding_ingest and settings.embedding_dimensions != 1024:
        raise ValueError("This schema uses 1024-dimensional BGE-M3 embeddings.")
    text_sha256 = (row.get("reviewed_text_sha256") or "").lower() or None
    reviewed_pages = None
    if text_sha256:
        # Recheck the attested bytes even when the database already has this hash.
        artifact = (ROOT / "data" / row["reviewed_text_file"]).resolve()
        reviewed_pages = load_reviewed_pages(artifact, path, checksum, text_sha256)
    metadata_changed = False
    with Session(get_engine()) as session:
        existing = session.get(Document, row["source_id"])
        if existing and existing.sha256 != checksum:
            raise ValueError("Source ID already has different content. Give each edition a new ID.")
        if (
            existing
            and (
                not settings.legacy_embedding_ingest or existing.embedding_model == embedding_model
            )
            and existing.text_sha256 == text_sha256
        ):
            metadata_changed = (
                existing.title != row["title"]
                or existing.agency != row["agency"]
                or existing.official_url != row["official_pdf_url"]
                or existing.local_filename != row["local_filename"]
            )
            if not metadata_changed:
                return {"source_id": row["source_id"], "status": "unchanged"}
    if metadata_changed:
        with audited_session() as session:
            if status := publication_ingest_status(session, row):
                return {"source_id": row["source_id"], "status": status}
            doc = session.get(Document, row["source_id"])
            if doc is None or doc.sha256 != checksum or doc.text_sha256 != text_sha256:
                raise ValueError(
                    "Source changed during ingestion. Retry with the current register."
                )
            invalidate_indexes(session)
            doc.title = row["title"]
            doc.agency = row["agency"]
            doc.official_url = row["official_pdf_url"]
            doc.local_filename = row["local_filename"]
        return {"source_id": row["source_id"], "status": "metadata_updated"}
    if reviewed_pages is not None:
        pages = reviewed_pages
    else:
        language = "bn" if any("\u0980" <= char <= "\u09ff" for char in row["title"]) else None
        pages = extract_pages_sandboxed(path, expected_language=language)
    passages = list(chunk_pages(pages))
    vectors = []
    if settings.legacy_embedding_ingest:
        for offset in range(0, len(passages), 8):
            vectors.extend(await embed([text for _, text in passages[offset : offset + 8]]))
    with audited_session() as session:
        if status := publication_ingest_status(session, row):
            return {"source_id": row["source_id"], "status": status}
        existing = session.get(Document, row["source_id"])
        if existing and existing.sha256 != checksum:
            raise ValueError("Source ID already has different content. Give each edition a new ID.")
        invalidate_indexes(session)
        if existing:
            session.execute(delete(Chunk).where(Chunk.document_id == existing.id))
            existing.title = row["title"]
            existing.agency = row["agency"]
            existing.official_url = row["official_pdf_url"]
            existing.local_filename = row["local_filename"]
            existing.embedding_model = embedding_model
            existing.text_sha256 = text_sha256
        else:
            session.add(
                Document(
                    id=row["source_id"],
                    title=row["title"],
                    agency=row["agency"],
                    official_url=row["official_pdf_url"],
                    sha256=checksum,
                    local_filename=row["local_filename"],
                    embedding_model=embedding_model,
                    text_sha256=text_sha256,
                )
            )
        session.flush()
        if session.get(DocumentAccess, row["source_id"]) is None:
            # Approved register rows are published government policy. Documents from any
            # other path (acquisition, fixtures) stay unclassified until a source_admin acts.
            session.add(
                DocumentAccess(
                    document_id=row["source_id"], classification="public",
                    updated_by="indexer", updated_at=time.time(),
                )
            )
        for index, (page, text) in enumerate(passages):
            key = f"{row['source_id']}:{checksum}:{page}:{index}"
            if text_sha256:
                # Corrected review text gets new chunk IDs; native-text IDs stay as before.
                key += f":{text_sha256}"
            session.add(
                Chunk(
                    id=hashlib.sha256(key.encode()).hexdigest(),
                    document_id=row["source_id"],
                    page=page,
                    text=text,
                    embedding=vectors[index] if vectors else None,
                )
            )
    return {"source_id": row["source_id"], "status": "indexed", "chunks": len(passages)}


async def run(manifest: Path) -> dict:
    rows = read_manifest(manifest)
    if not rows:
        print(
            "No approved documents. Add verified PDFs and provenance to data/source_register.csv."
        )
    approved_ids = {row["source_id"] for row in rows}
    purged = purge_deapproved_sources(approved_ids)
    for doc_id in purged:
        print(json.dumps({"source_id": doc_id, "status": "purged_deapproved"}, ensure_ascii=False))
    results = []
    for row in rows:
        result = await ingest_row(row)
        print(json.dumps(result, ensure_ascii=False))
        results.append(result)
    return {"purged": purged, "ingested": results}


def main() -> None:
    parser = argparse.ArgumentParser(description="Index manually approved, checksum-verified PDFs.")
    parser.add_argument("--manifest", type=Path, default=ROOT / "data/source_register.csv")
    args = parser.parse_args()
    asyncio.run(run(args.manifest))


if __name__ == "__main__":
    main()
