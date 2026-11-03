"""Read-only corpus readiness report. Never approves sources or updates the index."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from services.common.config import ROOT
from services.common.database import get_engine
from services.common.models import Chunk, Document
from services.ingestion.manifest import read_manifest
from services.ingestion.reviewed_text import load_reviewed_pages


def readiness(register: Path, candidates: Path) -> dict:
    errors = []
    pending = Counter()
    if candidates.is_file():
        with candidates.open(encoding="utf-8-sig", newline="") as stream:
            pending.update(
                row.get("verification_status", "unknown") for row in csv.DictReader(stream)
            )
    try:
        rows = read_manifest(register)
    except (OSError, ValueError) as error:
        errors.append(str(error))
        rows = []
    indexed = {}
    chunk_counts = {}
    database_ready = False
    try:
        with Session(get_engine()) as session:
            indexed = {
                doc.id: (doc.sha256, doc.text_sha256) for doc in session.scalars(select(Document))
            }
            chunk_counts = dict(
                session.execute(
                    select(Chunk.document_id, func.count()).group_by(Chunk.document_id)
                ).all()
            )
        database_ready = True
    except Exception:
        errors.append("Database unavailable or migrations missing; start dependencies and migrate.")
    documents = []
    for row in rows:
        state = {"source_id": row["source_id"], "status": "needs_indexing"}
        try:
            pdf = ROOT / "data/raw" / row["local_filename"]
            digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
            if digest != row["sha256"].lower():
                raise ValueError("PDF checksum differs from the approved register.")
            text_hash = row.get("reviewed_text_sha256", "").lower() or None
            if text_hash:
                load_reviewed_pages(
                    ROOT / "data" / row["reviewed_text_file"], pdf, digest, text_hash
                )
            if (
                indexed.get(row["source_id"]) == (digest, text_hash)
                and chunk_counts.get(row["source_id"], 0) > 0
            ):
                state["status"] = "indexed"
        except (OSError, ValueError) as error:
            state.update(status="invalid_artifact", detail=str(error))
            errors.append(f"{row['source_id']}: {error}")
        documents.append(state)
    ready = (
        bool(rows)
        and database_ready
        and not errors
        and all(doc["status"] == "indexed" for doc in documents)
    )
    return {
        "ready": ready,
        "approved_sources": len(rows),
        "indexed_documents": len(indexed),
        "database_ready": database_ready,
        "candidate_statuses": dict(pending),
        "documents": documents,
        "errors": errors,
        "next_steps": []
        if ready
        else [
            "Review original PDFs and extracted/OCR text; pin reviewed bytes and source metadata.",
            "Approve reviewed rows explicitly; start dependencies, then run npm run ingest.",
            "Create reviewed golden questions and snapshot the indexed corpus before evaluation.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=ROOT / "data/source_register.csv")
    parser.add_argument(
        "--candidates", type=Path, default=ROOT / "data/processed/source_candidates.csv"
    )
    args = parser.parse_args()
    report = readiness(args.manifest, args.candidates)
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 0 if report["ready"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
