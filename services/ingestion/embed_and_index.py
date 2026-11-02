import argparse
import asyncio
import hashlib
import json
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from services.common.config import ROOT, get_settings
from services.common.database import get_engine
from services.common.models import Chunk, Document
from services.ingestion.legal_chunker import chunk_pages
from services.ingestion.manifest import read_manifest
from services.ingestion.ocr_pipeline import extract_pages
from services.rag.embeddings import embed


async def ingest_row(row: dict) -> dict:
    settings = get_settings()
    path = (ROOT / "data/raw" / row["local_filename"]).resolve()
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    if checksum.lower() != row["sha256"].lower():
        raise ValueError(f"Checksum mismatch for {row['source_id']}.")
    embedding_model = settings.embedding_model if settings.enable_embeddings else None
    if settings.enable_embeddings and settings.embedding_dimensions != 1024:
        raise ValueError("This schema uses 1024-dimensional BGE-M3 embeddings.")
    with Session(get_engine()) as session:
        existing = session.get(Document, row["source_id"])
        if existing and existing.sha256 != checksum:
            raise ValueError("Source ID already has different content. Give each edition a new ID.")
        if existing and existing.embedding_model == embedding_model:
            return {"source_id": row["source_id"], "status": "unchanged"}
    language = "bn" if any("\u0980" <= char <= "\u09ff" for char in row["title"]) else None
    passages = list(chunk_pages(extract_pages(path, expected_language=language)))
    vectors = []
    if settings.enable_embeddings:
        for offset in range(0, len(passages), 8):
            vectors.extend(await embed([text for _, text in passages[offset : offset + 8]]))
    with Session(get_engine()) as session, session.begin():
        existing = session.get(Document, row["source_id"])
        if existing:
            session.execute(delete(Chunk).where(Chunk.document_id == existing.id))
            existing.embedding_model = embedding_model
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
                )
            )
        session.flush()
        for index, (page, text) in enumerate(passages):
            key = f"{row['source_id']}:{checksum}:{page}:{index}"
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


async def run(manifest: Path) -> None:
    rows = read_manifest(manifest)
    if not rows:
        print(
            "No approved documents. Add verified PDFs and provenance to data/source_register.csv."
        )
    for row in rows:
        print(json.dumps(await ingest_row(row), ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(description="Index manually approved, checksum-verified PDFs.")
    parser.add_argument("--manifest", type=Path, default=ROOT / "data/source_register.csv")
    args = parser.parse_args()
    asyncio.run(run(args.manifest))


if __name__ == "__main__":
    main()
