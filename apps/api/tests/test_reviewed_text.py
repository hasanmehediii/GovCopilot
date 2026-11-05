"""Reviewed-text ingestion: only a complete report pinned to its PDF is indexed."""

import csv
import hashlib
import json

import pymupdf
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session

import services.ingestion.embed_and_index as ingest
import services.ingestion.manifest as manifest
from services.common.config import ROOT
from services.common.models import Chunk, Document
from services.ingestion.ocr_pipeline import inspect_pdf, write_extraction
from services.rag.retriever import hybrid_search

# Synthetic corrected text, standing in for a human-reviewed OCR page.
REVIEWED = [
    "সংশোধিত প্রথম পৃষ্ঠা: নাগরিক সেবা সহজীকরণের পরীক্ষামূলক অনুচ্ছেদ।",
    "সংশোধিত দ্বিতীয় পৃষ্ঠা: অনলাইন আবেদনের পরীক্ষামূলক অনুচ্ছেদ।",
]


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def repin(row, artifact, report):
    artifact.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    row["reviewed_text_sha256"] = sha256(artifact)


@pytest.fixture
def reviewed(tmp_path, monkeypatch):
    """A two-page PDF, its real extraction report, and a reviewed copy with corrected text."""
    monkeypatch.setattr(ingest, "ROOT", tmp_path)
    monkeypatch.setattr(manifest, "ROOT", tmp_path)
    raw = tmp_path / "data/raw"
    raw.mkdir(parents=True)
    pdf = raw / "fixture.pdf"
    with pymupdf.open() as doc:
        for number in (1, 2):
            doc.new_page().insert_text((72, 72), f"Garbled native layer {number} xqzv.")
        doc.save(pdf)
    report = write_extraction(pdf, tmp_path / "data/processed")
    for page, text in zip(report["pages"], REVIEWED):
        # As on an OCR page: the reviewed text replaces the retained native layer.
        page["native_text"], page["text"] = page["text"], text
    artifact = tmp_path / "data/reviewed/fixture.json"
    artifact.parent.mkdir()
    row = {
        "source_id": "REVIEWED-TEST",
        # A Bengali title makes native extraction of the English layer fail review,
        # so indexing can only succeed through the reviewed text.
        "title": "পরীক্ষামূলক নথি",
        "agency": "Test",
        "official_pdf_url": "https://example.test/file.pdf",
        "local_filename": "fixture.pdf",
        "sha256": sha256(pdf),
        "reviewed_text_file": "reviewed/fixture.json",
    }
    repin(row, artifact, report)
    return row, pdf, artifact, report


def chunk_texts(engine):
    with Session(engine) as session:
        return {chunk.id: chunk.text for chunk in session.scalars(select(Chunk))}


@pytest.mark.asyncio
async def test_reviewed_text_is_indexed_and_reindexed_when_corrected(database, reviewed):
    row, _, artifact, report = reviewed
    assert (await ingest.ingest_row(row))["status"] == "indexed"
    assert (await ingest.ingest_row(row))["status"] == "unchanged"
    evidence = (await hybrid_search("অনলাইন আবেদনের")).evidence
    assert evidence[0].page == 2 and "সংশোধিত দ্বিতীয়" in evidence[0].text
    first = chunk_texts(database)
    assert not any("Garbled" in text for text in first.values())

    report["pages"][1]["text"] = "পুনরায় সংশোধিত দ্বিতীয় পৃষ্ঠা: সময়সীমা সংক্রান্ত অনুচ্ছেদ।"
    repin(row, artifact, report)
    assert (await ingest.ingest_row(row))["status"] == "indexed"
    second = chunk_texts(database)
    assert not first.keys() & second.keys()
    assert any("পুনরায়" in text for text in second.values())
    assert not (await hybrid_search("অনলাইন আবেদনের")).evidence
    with Session(database) as session:
        assert session.get(Document, row["source_id"]).text_sha256 == row["reviewed_text_sha256"]


@pytest.mark.parametrize(
    "case,error",
    [
        ("stale", "changed after review"),
        ("other_pdf", "different PDF"),
        ("other_filename", "different PDF"),
        ("partial", "partial preview"),
        ("missing_page", "every PDF page"),
    ],
)
@pytest.mark.asyncio
async def test_unusable_reviewed_text_is_rejected(database, reviewed, case, error):
    row, pdf, artifact, report = reviewed
    if case == "stale":
        # Edited after the reviewer pinned its hash.
        artifact.write_text(json.dumps({**report, "status": "edited"}), encoding="utf-8")
    elif case == "other_pdf":
        repin(row, artifact, {**report, "sha256": "0" * 64})
    elif case == "other_filename":
        repin(row, artifact, {**report, "filename": "another.pdf"})
    elif case == "partial":
        repin(row, artifact, inspect_pdf(pdf, selected_pages={1}))
    else:
        repin(row, artifact, {**report, "pages": report["pages"][:1]})
    with pytest.raises(ValueError, match=error):
        await ingest.ingest_row(row)
    with Session(database) as session:
        assert session.scalar(select(func.count()).select_from(Chunk)) == 0


@pytest.mark.asyncio
async def test_unchanged_reviewed_text_still_checks_approved_bytes(database, reviewed):
    row, _, artifact, report = reviewed
    await ingest.ingest_row(row)
    original = chunk_texts(database)
    report["pages"][0]["text"] = "Altered after approval without repinning the hash."
    artifact.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError, match="changed after review"):
        await ingest.ingest_row(row)
    assert chunk_texts(database) == original


@pytest.mark.parametrize(
    "change,error",
    [
        ({}, None),
        ({"reviewed_text_sha256": ""}, "needs both"),
        ({"reviewed_text_file": ""}, "needs both"),
        ({"reviewed_text_sha256": "not-a-hash"}, "invalid reviewed text SHA-256"),
        ({"reviewed_text_file": "../outside.json"}, "JSON file in data/"),
        ({"reviewed_text_file": "reviewed/fixture.txt"}, "JSON file in data/"),
        ({"reviewed_text_file": "reviewed/missing.json"}, "does not exist"),
    ],
)
def test_manifest_validates_reviewed_text_columns(reviewed, tmp_path, change, error):
    row = {
        **reviewed[0],
        "source_page_url": "https://cabinet.gov.bd/pages/policies/synthetic",
        "official_pdf_url": "https://cabinet.gov.bd/synthetic.pdf",
        "verification_status": "verified",
        **change,
    }
    register = tmp_path / "register.csv"
    with register.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)
    if error is None:
        assert manifest.read_manifest(register)[0]["reviewed_text_file"] == "reviewed/fixture.json"
    else:
        with pytest.raises(ValueError, match=error):
            manifest.read_manifest(register)


@pytest.mark.asyncio
async def test_text_hash_migration_downgrades_and_upgrades_with_data(database, reviewed):
    await ingest.ingest_row(reviewed[0])
    config = Config(str(ROOT / "apps/api/alembic.ini"))
    command.downgrade(config, "0001")
    assert "text_sha256" not in {
        column["name"] for column in inspect(database).get_columns("documents")
    }
    assert len(chunk_texts(database)) == 2
    command.upgrade(config, "head")
    assert "text_sha256" in {
        column["name"] for column in inspect(database).get_columns("documents")
    }


@pytest.mark.asyncio
async def test_metadata_update_applies_without_reindexing(database, reviewed):
    row, _, _, _ = reviewed
    assert (await ingest.ingest_row(row))["status"] == "indexed"
    first_chunks = chunk_texts(database)

    # Correct title, agency and official URL in the manifest row
    row["title"] = "সংশোধিত শিরোনাম"
    row["agency"] = "Cabinet Division"
    row["official_pdf_url"] = "https://cabinet.gov.bd/updated.pdf"

    result = await ingest.ingest_row(row)
    assert result["status"] == "metadata_updated"

    # Chunks should be preserved identically
    assert chunk_texts(database) == first_chunks

    # Document table must reflect the corrected metadata
    with Session(database) as session:
        doc = session.get(Document, row["source_id"])
        assert doc.title == "সংশোধিত শিরোনাম"
        assert doc.agency == "Cabinet Division"
        assert doc.official_url == "https://cabinet.gov.bd/updated.pdf"

    # Rerun with no changes returns unchanged
    assert (await ingest.ingest_row(row))["status"] == "unchanged"


@pytest.mark.asyncio
async def test_deapproved_sources_purged_on_reconciliation(database, reviewed, tmp_path):
    row, _, _, _ = reviewed
    row["source_page_url"] = "https://cabinet.gov.bd/pages/policies/synthetic"
    row["official_pdf_url"] = "https://cabinet.gov.bd/synthetic.pdf"
    row["verification_status"] = "verified"

    register = tmp_path / "register.csv"
    with register.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)

    run_result = await ingest.run(register)
    assert run_result["ingested"][0]["status"] == "indexed"
    assert len(chunk_texts(database)) == 2

    # Now de-approve the source (change status to 'rejected')
    row["verification_status"] = "rejected"
    with register.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)

    reconcile = await ingest.run(register)
    assert row["source_id"] in reconcile["purged"]

    # Both Document and its Chunks should be purged from database
    with Session(database) as session:
        assert session.get(Document, row["source_id"]) is None
    assert len(chunk_texts(database)) == 0
