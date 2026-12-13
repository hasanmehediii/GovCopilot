import hashlib
import json

import pymupdf
import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from services.common.config import get_settings
from services.common.contracts import DocumentMetadata
from services.common.database import get_engine
from services.common.models import Chunk, Document, DocumentAccess, DocumentVersion
from services.common.source_files import source_pdf_bytes
from services.ingestion import embed_and_index, published_index, versions
from services.rag.retriever import hybrid_search

URL = "https://mopa.gov.bd/sites/default/files/files/mopa.portal.gov.bd/policies/fixture.pdf"


def pdf(text: str) -> bytes:
    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 72), f"Synthetic fixture: {text}")
        return doc.tobytes()


def page_text(text: str, warnings=()) -> bytes:
    return (json.dumps({"page": 1, "text": text, "warnings": list(warnings)}) + "\n").encode()


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@pytest.fixture
def store(database, tmp_path, monkeypatch):
    monkeypatch.setenv("OBJECT_STORE_DIR", str(tmp_path / "objects"))
    get_settings.cache_clear()
    return tmp_path


def record(data: bytes, document_id="DOC-1", **extra):
    return versions.record_version(
        document_id=document_id,
        data=data,
        source="mopa",
        title="Training policy",
        publisher="Ministry of Public Administration",
        actor="worker",
        original_url=URL,
        final_url=URL,
        **extra,
    )


def indexed_edition(data: bytes, text: str, document_id="DOC-1"):
    """An edition already in the answer index, as `npm run ingest` left it."""
    with Session(get_engine()) as session, session.begin():
        session.add(
            Document(
                id=document_id,
                title="Training policy",
                agency="MoPA",
                official_url=URL,
                sha256=sha(data),
                local_filename=f"{document_id}.pdf",
            )
        )
        session.flush()
        session.add(Chunk(id=f"{document_id}-old", document_id=document_id, page=1, text=text))
        session.add(
            DocumentAccess(
                document_id=document_id,
                classification="public",
                updated_by="test",
                updated_at=1.0,
            )
        )


def state(document_id="DOC-1"):
    with Session(get_engine()) as session:
        doc = session.get(Document, document_id)
        texts = session.scalars(select(Chunk.text).where(Chunk.document_id == document_id)).all()
        access = session.get(DocumentAccess, document_id)
        return doc, list(texts), access


async def run(store):
    return await published_index.run(store / "no-register.csv")


@pytest.mark.asyncio
async def test_published_edition_replaces_the_indexed_one_in_place(store):
    old, new = pdf("old"), pdf("new")
    record(old, status="published")
    indexed_edition(old, "পুরোনো সংস্করণ: বয়সসীমা ৪৫ বছর।")
    record(new, page_text=page_text("নতুন সংস্করণ: বয়সসীমা ৪৭ বছর।"), page_count=1)
    versions.publish("DOC-1", sha(new), actor="admin")
    assert (await run(store))[0]["status"] == "current"
    with Session(get_engine()) as session, session.begin():
        session.execute(delete(Chunk).where(Chunk.document_id == "DOC-1"))

    [result] = await run(store)
    assert (result["status"], result["version"], result["chunks"]) == ("indexed", sha(new), 1)
    doc, texts, access = state()
    assert doc.sha256 == sha(new) and texts == ["নতুন সংস্করণ: বয়সসীমা ৪৭ বছর।"]
    assert access.classification == "public"  # kept: the row was updated, not recreated
    assert doc.local_filename == ""
    search = await hybrid_search("সংস্করণ বয়সসীমা", top_k=5)
    assert [item.text for item in search.evidence] == texts
    assert [r["status"] for r in await run(store)] == ["current"]

    # The viewer serves the published bytes from the version store.
    metadata = DocumentMetadata(
        id="DOC-1",
        title=doc.title,
        agency=doc.agency,
        official_url=doc.official_url,
        pdf_sha256=doc.sha256,
        indexed_pages=[1],
        local_filename=doc.local_filename,
    )
    assert source_pdf_bytes(metadata) == new


@pytest.mark.asyncio
async def test_pending_versions_never_reach_the_index(store):
    old, new = pdf("old"), pdf("new")
    record(old, page_text=page_text("পুরোনো সংস্করণ"), page_count=1)
    versions.publish("DOC-1", sha(old), actor="admin")
    record(new, page_text=page_text("অপর্যালোচিত নতুন সংস্করণ"), page_count=1)
    record(pdf("unknown"), document_id="DOC-2", page_text=page_text("নতুন নথি"), page_count=1)

    results = await run(store)
    assert [(r["document_id"], r["status"]) for r in results] == [
        ("DOC-1", "current"),
        ("DOC-2", "awaiting_review"),
    ]
    assert state()[1] == ["পুরোনো সংস্করণ"] and state("DOC-2")[0] is None


@pytest.mark.asyncio
async def test_flagged_text_withdraws_the_superseded_edition(store, monkeypatch):
    old, new = pdf("old"), pdf("new")
    record(old, status="published")
    indexed_edition(old, "পুরোনো সংস্করণ")
    garbled = page_text("cq<t{qffsil", warnings=["broken_bengali_text_review"])
    record(new, page_text=garbled, page_count=1)
    with pytest.raises(versions.VersionError, match="extraction warnings"):
        versions.publish("DOC-1", sha(new), actor="admin")

    # Emulate a publication from before warning validation and atomic indexing.
    with Session(get_engine()) as session, session.begin():
        session.get(DocumentVersion, ("DOC-1", sha(old))).status = "superseded"
        session.flush()
        session.get(DocumentVersion, ("DOC-1", sha(new))).status = "published"

    [result] = await run(store)
    assert (result["status"], result["chunks"]) == ("needs_text_review", 0)
    doc, texts, access = state()
    assert doc.sha256 == sha(new) and texts == [] and access is not None
    assert (await hybrid_search("পুরোনো সংস্করণ", top_k=5)).evidence == []

    calls = []
    monkeypatch.setattr(versions, "invalidate_indexes", lambda session: calls.append(1))
    [again] = await run(store)
    assert again["status"] == "needs_text_review" and calls == []  # nothing rewritten


@pytest.mark.asyncio
async def test_register_pinned_version_uses_its_reviewed_text(store, monkeypatch):
    data = pdf("register edition")
    record(data, status="published")
    report = {
        "filename": "DOC-1-register.pdf",
        "sha256": sha(data),
        "status": "extracted",
        "page_count": 1,
        "pages": [{"page": 1, "text": "পর্যালোচিত পাঠ: প্রেষণ মঞ্জুর করা যাবে।"}],
    }
    artifact = store / "reviewed.json"
    artifact.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    row = {
        "source_id": "DOC-1",
        "sha256": sha(data),
        "title": "প্রশিক্ষণ নীতিমালা",
        "agency": "Ministry of Public Administration",
        "official_pdf_url": URL,
        "local_filename": "DOC-1-register.pdf",
        "reviewed_text_file": str(artifact),
        "reviewed_text_sha256": sha(artifact.read_bytes()),
    }
    register = store / "register.csv"
    register.write_text("placeholder", encoding="utf-8")
    monkeypatch.setattr(published_index, "read_manifest", lambda path: [row])

    [result] = await published_index.run(register)
    assert result["status"] == "indexed"
    doc, texts, access = state()
    assert texts == ["পর্যালোচিত পাঠ: প্রেষণ মঞ্জুর করা যাবে।"]
    assert doc.text_sha256 == row["reviewed_text_sha256"] and doc.title == row["title"]
    assert access.classification == "public"  # register rows are public, as in ingest
    metadata = DocumentMetadata(
        id=doc.id, title=doc.title, agency=doc.agency, official_url=doc.official_url,
        pdf_sha256=doc.sha256, local_filename=doc.local_filename, indexed_pages=[1],
    )
    assert source_pdf_bytes(metadata) == data


@pytest.mark.asyncio
async def test_ingest_skips_a_superseded_register_row_and_keeps_published_documents(
    store, monkeypatch
):
    old, new = pdf("old"), pdf("new")
    record(old, status="published")
    record(new, page_text=page_text("নতুন সংস্করণ"), page_count=1)
    versions.publish("DOC-1", sha(new), actor="admin")
    supplied = pdf("supplied")
    record(supplied, document_id="DOC-2", status="published")
    indexed_edition(supplied, "সরবরাহকৃত নথি", document_id="DOC-2")
    row = {"source_id": "DOC-1", "sha256": sha(old)}
    monkeypatch.setattr(embed_and_index, "read_manifest", lambda path: [row])

    result = await embed_and_index.run(store / "register.csv")
    assert result["purged"] == []
    assert result["ingested"] == [
        {"source_id": "DOC-1", "status": "superseded_by_published_version"}
    ]
    assert state("DOC-2")[1] == ["সরবরাহকৃত নথি"]


@pytest.mark.asyncio
async def test_repair_cannot_overwrite_a_newer_publication(store, monkeypatch):
    old, new = pdf("legacy publication"), pdf("new publication")
    record(old, status="published", page_text=page_text("Legacy approved text"), page_count=1)
    record(new, page_text=page_text("New approved text"), page_count=1)
    original = versions.reviewed_version_pages

    def publish_while_preparing(version):
        versions.publish("DOC-1", sha(new), actor="admin")
        return original(version)

    monkeypatch.setattr(published_index, "reviewed_version_pages", publish_while_preparing)
    [result] = await run(store)
    assert result["status"] == "publication_changed"
    doc, texts, _ = state()
    assert doc.sha256 == sha(new) and texts == ["New approved text"]
