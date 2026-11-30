"""Repair the answer index for published editions created before atomic publication.

    npm run index:published
"""

import argparse
import asyncio
import json
import tempfile
import time
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from services.common.config import ROOT, get_settings
from services.common.database import get_engine
from services.common.models import Chunk, Document, DocumentVersion
from services.ingestion.legal_chunker import chunk_pages
from services.ingestion.manifest import read_manifest
from services.ingestion.reviewed_text import load_reviewed_pages
from services.ingestion.versions import (
    get_published_version,
    read_object,
    replace_indexed_version,
    reviewed_version_pages,
)
from services.mcp_server.audit import audited_session
from services.rag.embeddings import embed

REGISTER = ROOT / "data/source_register.csv"


def indexed_version(session: Session, document_id: str) -> tuple[Document | None, int]:
    doc = session.get(Document, document_id)
    count = session.scalar(select(func.count()).select_from(Chunk).where(
        Chunk.document_id == document_id,
    ))
    return doc, count


def register_pages(row: dict, pdf: bytes) -> list[tuple[int, str]]:
    """The text `npm run ingest` would index for this register row."""
    from services.ingestion.embed_and_index import extract_pages_sandboxed

    with tempfile.TemporaryDirectory(prefix="published-index-") as tmp:
        # The reviewed report names the register's file, so keep that name.
        path = Path(tmp) / Path(row["local_filename"]).name
        path.write_bytes(pdf)
        text_sha256 = (row.get("reviewed_text_sha256") or "").lower()
        if text_sha256:
            artifact = (ROOT / "data" / row["reviewed_text_file"]).resolve()
            return load_reviewed_pages(artifact, path, row["sha256"].lower(), text_sha256)
        language = "bn" if any("ঀ" <= char <= "৿" for char in row["title"]) else None
        return extract_pages_sandboxed(path, expected_language=language)


async def index_version(version: DocumentVersion, row: dict | None) -> dict:
    """Repair an existing publication while preserving its classification and grants."""
    document_id, sha256 = version.document_id, version.sha256
    if row is not None and row["sha256"].lower() != sha256:
        row = None
    text_sha256 = ((row.get("reviewed_text_sha256") or "").lower() or None) if row else None
    result = {"document_id": document_id, "version": sha256}
    with Session(get_engine()) as session:
        doc, count = indexed_version(session, document_id)
        if row and doc and doc.sha256 == sha256 and count and doc.text_sha256 == text_sha256:
            return {**result, "status": "current"}

    try:
        if row:
            pdf = read_object(version.object_path, sha256)
            pages = register_pages(row, pdf)
        else:
            pages, text_sha256 = reviewed_version_pages(version)
        passages = list(chunk_pages(pages))
    except (ValueError, OSError):
        passages = []

    vectors = []
    settings = get_settings()
    if row and passages and settings.legacy_embedding_ingest:
        if settings.embedding_dimensions != 1024:
            raise ValueError("This schema uses 1024-dimensional BGE-M3 embeddings.")
        for offset in range(0, len(passages), 8):
            vectors.extend(await embed([text for _, text in passages[offset : offset + 8]]))

    status = "indexed" if passages else "needs_text_review"
    with audited_session() as session:
        current = get_published_version(session, document_id)
        if current is None or current.sha256 != sha256:
            return {**result, "status": "publication_changed"}
        doc, count = indexed_version(session, document_id)
        if doc and doc.sha256 == sha256 and count == len(passages):
            if not passages:
                return {**result, "status": status, "chunks": 0}
            if doc.text_sha256 == text_sha256:
                return {**result, "status": "current"}
        replace_indexed_version(
            session, current, passages, text_sha256, "indexer", time.time(),
            register_row=row, vectors=vectors,
        )
    return {**result, "status": status, "chunks": len(passages)}


async def run(register: Path = REGISTER) -> list[dict]:
    rows = {row["source_id"]: row for row in read_manifest(register)} if register.exists() else {}
    with Session(get_engine()) as session:
        versions = list(
            session.scalars(
                select(DocumentVersion)
                .where(DocumentVersion.status.in_(("published", "pending")))
                .order_by(DocumentVersion.document_id)
            )
        )
        session.expunge_all()
    published = {v.document_id: v for v in versions if v.status == "published"}
    results = []
    for document_id in sorted({v.document_id for v in versions}):
        version = published.get(document_id)
        if version is None:
            # Never indexed before review; an existing edition stays as it is.
            results.append({"document_id": document_id, "status": "awaiting_review"})
            continue
        results.append(await index_version(version, rows.get(document_id)))
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Index each document's published version.")
    parser.add_argument("--register", type=Path, default=REGISTER)
    args = parser.parse_args()
    for result in asyncio.run(run(args.register)):
        print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
