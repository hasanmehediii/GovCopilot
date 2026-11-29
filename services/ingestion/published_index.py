"""Index each document's published version, so answers use reviewed editions only.

A document version (services/ingestion/versions.py) becomes `published` when a
source_admin approves it, and the previous one becomes `superseded`. This command brings
the answer index in line with those decisions:

- The published version replaces the indexed edition of the same document ID in place,
  so the document's access classification and grants are kept.
- Pending and rejected versions are never indexed.
- Text comes from the register's reviewed text when the register pins this version (or
  its native text, as `npm run ingest` does). Otherwise it comes from the version's
  stored page text, but only when no page carries an extraction warning.
- When no usable text exists, the document stays pointed at the published version with
  no passages (`needs_text_review`): a superseded edition is never served in its place.
- Documents without any recorded version are left to `npm run ingest`.

    npm run index:published
"""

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
from services.common.models import Chunk, Document, DocumentAccess, DocumentVersion
from services.ingestion.legal_chunker import chunk_pages
from services.ingestion.manifest import read_manifest
from services.ingestion.reviewed_text import load_reviewed_pages
from services.ingestion.versions import VersionError, read_object
from services.rag.embeddings import embed
from services.rag.indexes import invalidate_indexes

REGISTER = ROOT / "data/source_register.csv"


def published_versions() -> dict[str, str]:
    """Document ID -> SHA-256 of its published version."""
    with Session(get_engine()) as session:
        return dict(
            session.execute(
                select(DocumentVersion.document_id, DocumentVersion.sha256).where(
                    DocumentVersion.status == "published"
                )
            ).all()
        )


def stored_pages(version: DocumentVersion) -> list[tuple[int, str]] | None:
    """The version's stored extraction, or None unless every page is present and clean."""
    if not version.text_path:
        return None
    lines = read_object(version.text_path).decode("utf-8").splitlines()
    pages = [json.loads(line) for line in lines if line.strip()]
    expected = version.page_count or len(pages)
    if [page.get("page") for page in pages] != list(range(1, expected + 1)):
        return None
    # Garbled legacy fonts and blank scans are flagged per page; such text needs review.
    if any(page.get("warnings") for page in pages):
        return None
    return [(page["page"], str(page.get("text") or "").strip()) for page in pages]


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
    """Point the document at `version` and index its text when usable."""
    settings = get_settings()
    document_id, sha256 = version.document_id, version.sha256
    pinned = row is not None and row["sha256"].lower() == sha256
    text_sha256 = ((row.get("reviewed_text_sha256") or "").lower() or None) if pinned else None
    result = {"document_id": document_id, "version": sha256}
    with Session(get_engine()) as session:
        existing = session.get(Document, document_id)
        on_version = existing is not None and existing.sha256 == sha256
        has_chunks = bool(
            session.scalar(select(Chunk.id).where(Chunk.document_id == document_id).limit(1))
        )
        if on_version and has_chunks and existing.text_sha256 == text_sha256:
            return {**result, "status": "current"}
        title = (
            (row["title"] if pinned else None)
            or version.title
            or (existing.title if existing else document_id)
        )
    try:
        pdf = read_object(version.object_path, sha256)
        pages = register_pages(row, pdf) if pinned else stored_pages(version)
    except (VersionError, ValueError, OSError):
        pages = None
    if not pages and on_version and not has_chunks:
        # Already withdrawn from answers; rewriting would only invalidate the indexes.
        return {**result, "status": "needs_text_review", "chunks": 0}
    status = "indexed" if pages else "needs_text_review"
    passages = list(chunk_pages(pages)) if pages else []
    vectors = []
    if passages and settings.legacy_embedding_ingest:
        for offset in range(0, len(passages), 8):
            vectors.extend(await embed([text for _, text in passages[offset : offset + 8]]))
    with Session(get_engine()) as session, session.begin():
        invalidate_indexes(session)
        doc = session.get(Document, document_id)
        if doc is None:
            doc = Document(id=document_id)
            session.add(doc)
        doc.title = title
        doc.agency = row["agency"] if pinned else version.publisher
        doc.official_url = (
            row["official_pdf_url"] if pinned else version.final_url or version.original_url or ""
        )
        doc.sha256 = sha256
        # A file absent from data/raw is served from the version store (source_files.py).
        doc.local_filename = row["local_filename"] if pinned else f"{document_id}-{sha256[:16]}.pdf"
        doc.text_sha256 = text_sha256 if passages else None
        doc.embedding_model = (
            settings.embedding_model if passages and settings.legacy_embedding_ingest else None
        )
        session.flush()
        session.execute(delete(Chunk).where(Chunk.document_id == document_id))
        if pinned and session.get(DocumentAccess, document_id) is None:
            # Same rule as `npm run ingest`: approved register rows are public policy.
            # Other documents stay unclassified until a source_admin acts.
            session.add(
                DocumentAccess(
                    document_id=document_id,
                    classification="public",
                    updated_by="indexer",
                    updated_at=time.time(),
                )
            )
        for index, (page, text) in enumerate(passages):
            # Same chunk IDs as `npm run ingest` for the same version and text.
            key = f"{document_id}:{sha256}:{page}:{index}"
            if doc.text_sha256:
                key += f":{doc.text_sha256}"
            session.add(
                Chunk(
                    id=hashlib.sha256(key.encode()).hexdigest(),
                    document_id=document_id,
                    page=page,
                    text=text,
                    embedding=vectors[index] if vectors else None,
                )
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
