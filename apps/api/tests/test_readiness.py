"""Readiness is diagnostic and never promotes pending sources into the approved register."""

import csv
import hashlib

import pymupdf
from sqlalchemy.orm import Session

import services.ingestion.manifest as manifest
import services.ingestion.readiness as check
from services.common.models import Chunk, Document


def test_readiness_requires_approval_and_matching_index(database, tmp_path, monkeypatch):
    monkeypatch.setattr(check, "ROOT", tmp_path)
    monkeypatch.setattr(manifest, "ROOT", tmp_path)
    raw = tmp_path / "data/raw"
    raw.mkdir(parents=True)
    pdf = raw / "synthetic.pdf"
    with pymupdf.open() as document:
        document.new_page().insert_text((72, 72), "Synthetic diagnostic fixture.")
        document.save(pdf)
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    register = tmp_path / "register.csv"
    candidates = tmp_path / "candidates.csv"
    row = {
        "source_id": "TEST",
        "agency": "Synthetic",
        "title": "Synthetic",
        "source_page_url": "https://example.gov.bd/policies",
        "official_pdf_url": "https://example.gov.bd/file.pdf",
        "local_filename": "synthetic.pdf",
        "sha256": digest,
        "verification_status": "pending_review",
    }

    def write(path):
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(row))
            writer.writeheader()
            writer.writerow(row)

    write(register)
    write(candidates)
    before = register.read_bytes()
    report = check.readiness(register, candidates)
    assert not report["ready"] and report["approved_sources"] == 0
    assert report["candidate_statuses"]["pending_review"] == 1
    assert register.read_bytes() == before
    row["verification_status"] = "verified"
    write(register)
    assert check.readiness(register, candidates)["documents"][0]["status"] == "needs_indexing"
    with Session(database) as session, session.begin():
        session.add(
            Document(
                id="TEST",
                title="Synthetic",
                agency="Synthetic",
                official_url=row["official_pdf_url"],
                local_filename="synthetic.pdf",
                sha256=digest,
                embedding_model=None,
            )
        )
    assert not check.readiness(register, candidates)["ready"]
    with Session(database) as session, session.begin():
        session.add(Chunk(id="C", document_id="TEST", page=1, text="Synthetic", embedding=None))
    assert check.readiness(register, candidates)["ready"]
    row["title"] = "Updated title"
    write(register)
    assert check.readiness(register, candidates)["documents"][0]["status"] == "needs_indexing"
    row["title"] = "Synthetic"
    write(register)
    monkeypatch.setenv("ENABLE_EMBEDDINGS", "true")
    check.get_settings.cache_clear()
    report = check.readiness(register, candidates)
    assert not report["ready"] and any("embedding index" in e for e in report["errors"])
    monkeypatch.setenv("ENABLE_EMBEDDINGS", "false")
    check.get_settings.cache_clear()
    row["verification_status"] = "pending_review"
    write(register)
    report = check.readiness(register, candidates)
    assert not report["ready"] and report["documents"] == [
        {"source_id": "TEST", "status": "needs_removal"}
    ]
    row["verification_status"] = "verified"
    write(register)
    pdf.write_bytes(b"changed")
    report = check.readiness(register, candidates)
    assert not report["ready"] and report["documents"][0]["status"] == "invalid_artifact"
