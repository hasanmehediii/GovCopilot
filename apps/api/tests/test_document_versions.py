"""Versioned documents (WORK_ALLOCATION.md, Akram item 2). All PDFs are synthetic."""

import csv
import functools
import hashlib
import json
from types import SimpleNamespace

import pymupdf
import pytest
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from services.auth.seed_demo import seed
from services.common.config import get_settings
from services.common.contracts import DocumentMetadata
from services.common.database import get_engine
from services.common.models import AuditEvent, Document, DocumentAccess, DocumentVersion
from services.common.source_files import source_pdf_bytes
from services.ingestion import embed_and_index, source_registry, versions
from services.ingestion.versions import VersionError
from services.mcp_server import audit
from services.rag.retriever import retrieve

URL = "https://mopa.gov.bd/files/training-policy.pdf"


@functools.cache
def pdf(text: str) -> bytes:
    """Same text, same bytes (pymupdf stamps each new file with a time and an ID)."""
    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 72), f"Synthetic fixture: {text}")
        return doc.tobytes()


@pytest.fixture
def store(database, tmp_path, monkeypatch):
    monkeypatch.setenv("OBJECT_STORE_DIR", str(tmp_path / "objects"))
    get_settings.cache_clear()
    return tmp_path / "objects"


def record(data: bytes, document_id="MOPA-002", **extra):
    return versions.record_version(
        document_id=document_id, data=data, source="mopa",
        publisher="Ministry of Public Administration", actor="worker",
        original_url=URL, final_url=URL, **extra,
    )


def rows() -> int:
    with Session(get_engine()) as session:
        return session.scalar(select(func.count()).select_from(DocumentVersion))


def test_duplicate_download_reuses_the_existing_bytes(store):
    first = record(pdf("edition 1"), page_text=b'{"page": 1}\n')
    again = record(pdf("edition 1"))
    assert first["outcome"] == "new_document" and again["outcome"] == "duplicate"
    assert again["version"]["version"] == first["version"]["version"] and rows() == 1
    sha = first["version"]["version"]
    stored = store / "pdf" / sha[:2] / sha[2:4] / f"{sha}.pdf"
    assert hashlib.sha256(stored.read_bytes()).hexdigest() == sha
    assert first["version"]["has_page_text"] and first["version"]["status"] == "pending"


def test_changed_pdf_at_the_same_url_is_a_pending_edition(store):
    record(pdf("edition 1"))
    changed = record(pdf("edition 2 with a changed clause"))
    assert changed["outcome"] == "new_edition" and changed["version"]["status"] == "pending"
    assert rows() == 2


def test_same_bytes_cannot_belong_to_two_documents(store):
    record(pdf("shared"), document_id="MOPA-002")
    with pytest.raises(VersionError) as error:
        record(pdf("shared"), document_id="MOPA-009")
    assert error.value.code == "duplicate_content"


def test_publication_activates_and_old_citations_open_original_bytes(store):
    old_bytes, new_bytes = pdf("edition 1"), pdf("edition 2")
    old = record(old_bytes)["version"]["version"]
    versions.publish("MOPA-002", old, "u-source-admin")
    new = record(new_bytes)["version"]["version"]
    # Pending versions are not visible to readers before review.
    with pytest.raises(VersionError):
        versions.version_pdf("MOPA-002", new)
    published = versions.publish("MOPA-002", new, "u-source-admin")
    assert published["status"] == "published" and published["reviewed_by"] == "u-source-admin"
    statuses = {item["version"]: item["status"] for item in versions.list_versions("MOPA-002")}
    assert statuses == {old: "superseded", new: "published"}
    # An officer's old citation still opens the original bytes.
    assert versions.version_pdf("MOPA-002", old) == old_bytes
    assert versions.version_pdf("MOPA-002", new) == new_bytes
    with pytest.raises(VersionError) as error:
        versions.publish("MOPA-002", new, "u-source-admin")
    assert error.value.code == "not_pending"
    assert audit.verify_chain()["valid"]


def test_failed_audit_write_rolls_back_publication(store, monkeypatch):
    sha = record(pdf("edition 1"))["version"]["version"]
    events = audit.list_events(limit=200)["events"]

    def broken(*args):
        raise OSError("audit storage unavailable")

    monkeypatch.setattr(audit, "event_digest", broken)
    with pytest.raises(OSError):
        versions.publish("MOPA-002", sha, "u-source-admin")
    monkeypatch.undo()
    assert versions.list_versions("MOPA-002", ("pending",))[0]["status"] == "pending"
    assert audit.list_events(limit=200)["events"] == events


def test_publication_updates_search_and_preserves_previous_pdf(store, monkeypatch):
    def pending(keyword):
        content = pdf(keyword)
        text = json.dumps({"page": 1, "text": f"Verified synthetic rule: {keyword}."}).encode()
        result = record(content, page_text=text, page_count=1,
                        source_page_url="https://mopa.gov.bd/pages/policies/training-policy")
        return result["version"]["version"], content

    old, old_bytes = pending("firstpolicy")
    assert not retrieve("firstpolicy", 5, "MOPA-002", None)
    versions.publish("MOPA-002", old, "u-source-admin")
    assert retrieve("firstpolicy", 5, "MOPA-002", None)[0].pdf_sha256 == old
    new, new_bytes = pending("replacementpolicy")
    assert not retrieve("replacementpolicy", 5, "MOPA-002", None)

    with monkeypatch.context() as fault:
        def broken(*args):
            raise OSError("audit storage unavailable")

        fault.setattr(audit, "event_digest", broken)
        with pytest.raises(OSError):
            versions.publish("MOPA-002", new, "u-source-admin")
    assert retrieve("firstpolicy", 5, "MOPA-002", None)[0].pdf_sha256 == old
    versions.publish("MOPA-002", new, "u-source-admin")
    assert not retrieve("firstpolicy", 5, "MOPA-002", None)
    assert retrieve("replacementpolicy", 5, "MOPA-002", None)[0].pdf_sha256 == new
    assert embed_and_index.purge_deapproved_sources(set()) == []
    with Session(get_engine()) as session:
        document = session.get(Document, "MOPA-002")
        access = session.get(DocumentAccess, "MOPA-002")
        metadata = DocumentMetadata(
            id=document.id, title=document.title, agency=document.agency,
            official_url=document.official_url, pdf_sha256=document.sha256,
            local_filename=document.local_filename, indexed_pages=[1],
        )
        assert access.classification == "public"
    assert source_pdf_bytes(metadata) == new_bytes
    assert source_pdf_bytes(metadata, old) == old_bytes


def test_incomplete_page_text_cannot_publish(store):
    version = record(pdf("partial"), page_count=2, page_text=b'{"page":1,"text":"first"}\n')
    with pytest.raises(VersionError, match="every PDF page"):
        versions.publish("MOPA-002", version["version"]["version"], "u-source-admin")
    assert len(versions.review_queue()) == 1


def test_rejection_and_corrupted_objects(store):
    sha = record(pdf("edition 1"))["version"]["version"]
    assert versions.reject("MOPA-002", sha, "u-source-admin")["status"] == "rejected"
    other = record(pdf("edition 2"))["version"]["version"]
    versions.publish("MOPA-002", other, "u-source-admin")
    path = store / "pdf" / other[:2] / other[2:4] / f"{other}.pdf"
    path.write_bytes(b"%PDF-1.7 tampered")
    with pytest.raises(VersionError) as error:
        versions.version_pdf("MOPA-002", other)
    assert error.value.code == "object_corrupt"
    # A tampered object is never silently replaced either.
    with pytest.raises(VersionError):
        versions.store_pdf(pdf("edition 2"))


def test_discovery_marks_previously_unknown_documents(store):
    record(pdf("edition 1"))
    candidates = versions.annotate_candidates(
        [{"official_pdf_url": URL}, {"official_pdf_url": "https://mopa.gov.bd/files/new.pdf"}]
    )
    assert candidates[0]["known_document_id"] == "MOPA-002"
    assert candidates[1]["known_version"] is None


def test_worker_download_records_a_version(store, tmp_path, monkeypatch):
    raw = tmp_path / "data/raw"
    processed = tmp_path / "data/processed"
    raw.mkdir(parents=True)
    processed.mkdir(parents=True)
    data = pdf("downloaded")
    (raw / "MOPA-002-abc.pdf").write_bytes(data)
    (processed / "MOPA-002-abc.pages.jsonl").write_bytes(b'{"page": 1}\n')
    monkeypatch.setattr(versions, "ROOT", tmp_path)
    provenance = {
        "source_id": "MOPA-002", "local_filename": "MOPA-002-abc.pdf", "title": "নীতিমালা",
        "official_pdf_url": URL, "source_page_url": "https://mopa.gov.bd/pages/policies/x",
        "page_count": 1,
    }
    site = SimpleNamespace(id="mopa", agency="Ministry of Public Administration")
    result = versions.record_download(provenance, site, URL, actor="worker")
    assert result["outcome"] == "new_document"
    assert result["version"]["title"] == "নীতিমালা" and result["version"]["has_page_text"]
    assert versions.record_download(provenance, site, URL, "worker")["outcome"] == "duplicate"


def test_operator_submitted_document_keeps_its_provenance(store, tmp_path):
    source_registry.register(
        source_registry.SourceDefinition(
            id="mopa-supplied", publisher="Ministry of Public Administration (supplied)",
            method="operator_submitted",
            relevance="Documents the ministry supplies with permission to use them.",
        ),
        "u-source-admin",
    )
    file = tmp_path / "supplied.pdf"
    file.write_bytes(pdf("supplied by the ministry"))
    args = SimpleNamespace(
        source="mopa-supplied", document_id="MOPA-SUP-1", file=str(file),
        title="Supplied circular", issuer="MoPA Training Wing", supplied_by="Deputy Secretary",
        supplied_on="2026-11-28", permitted_use="Store and display for the pilot",
        submitted_by="u-source-admin", language="bn", skip_text=True,
    )
    result = versions.submit(args)
    version = result["version"]
    assert version["status"] == "pending" and version["supplied_by"] == "Deputy Secretary"
    assert version["permitted_use"] == "Store and display for the pilot"
    assert version["issuer"] == "MoPA Training Wing" and version["created_by"].startswith("cli:")
    with pytest.raises(VersionError, match="operator_submitted"):
        versions.submit(SimpleNamespace(**{**vars(args), "source": "mopa"}))


def test_backfill_records_register_pdfs_as_published(store, tmp_path, monkeypatch):
    data = pdf("approved register pdf")
    (tmp_path / "data/raw").mkdir(parents=True)
    (tmp_path / "data/raw/a.pdf").write_bytes(data)
    register = tmp_path / "register.csv"
    with register.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=[
                "source_id", "agency", "title", "official_pdf_url", "source_page_url",
                "local_filename", "sha256", "verification_status",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "source_id": "MOPA-001", "agency": "MoPA", "title": "Amendment",
                "official_pdf_url": URL, "source_page_url": "https://mopa.gov.bd/p",
                "local_filename": "a.pdf", "sha256": hashlib.sha256(data).hexdigest(),
                "verification_status": "approved",
            }
        )
    monkeypatch.setattr(versions, "ROOT", tmp_path)
    assert versions.backfill(register) == [{"document_id": "MOPA-001", "outcome": "new_document"}]
    assert versions.backfill(register) == [{"document_id": "MOPA-001", "outcome": "duplicate"}]
    assert versions.list_versions("MOPA-001")[0]["status"] == "published"


def test_version_api_roles_and_scope(store, monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "required")
    monkeypatch.setenv("MCP_SCOPE_KEY", "k" * 48)
    get_settings.cache_clear()
    passwords = seed()
    with Session(get_engine()) as session, session.begin():
        session.add(
            Document(
                id="MOPA-002", title="Training policy", agency="MoPA", official_url=URL,
                sha256="0" * 64, local_filename="x.pdf",
            )
        )
        session.flush()
        session.add(
            DocumentAccess(
                document_id="MOPA-002", classification="public", updated_by="t", updated_at=1
            )
        )
    old_bytes = pdf("edition 1")
    old = record(old_bytes)["version"]["version"]
    versions.publish("MOPA-002", old, "u-source-admin")
    new = record(pdf("edition 2"))["version"]["version"]
    restricted = record(pdf("restricted"), document_id="DEMO-RESTRICTED-B")["version"]["version"]
    versions.publish("DEMO-RESTRICTED-B", restricted, "u-source-admin")

    with TestClient(app) as client:

        def login(user):
            client.cookies.clear()
            client.post("/api/auth/login", json={"username": user, "password": passwords[user]})

        login("officer.a")
        listed = client.get("/api/documents/MOPA-002/versions").json()["versions"]
        assert [item["version"] for item in listed] == [old]  # pending is hidden
        response = client.get(f"/api/documents/MOPA-002/versions/{old}/pdf")
        assert response.status_code == 200 and response.content == old_bytes
        assert response.headers["x-document-version"] == old
        assert client.get(f"/api/documents/MOPA-002/versions/{new}/pdf").status_code == 404
        hidden = client.get(f"/api/documents/DEMO-RESTRICTED-B/versions/{restricted}/pdf")
        assert hidden.status_code == 404 and hidden.json()["error"]["code"] == "document_not_found"
        assert client.post(f"/api/documents/MOPA-002/versions/{new}/publish").status_code == 403
        assert client.get("/api/versions/review").status_code == 403

        login("source.admin")
        queue = client.get("/api/versions/review").json()["versions"]
        assert [item["version"] for item in queue] == [new]
        published = client.post(f"/api/documents/MOPA-002/versions/{new}/publish")
        assert published.status_code == 200 and published.json()["status"] == "published"
        again = client.post(f"/api/documents/MOPA-002/versions/{new}/publish")
        assert again.status_code == 409 and again.json()["error"]["code"] == "not_pending"

        login("officer.a")
        old_citation = client.get(f"/api/documents/MOPA-002/versions/{old}/pdf")
        assert old_citation.status_code == 200 and old_citation.content == old_bytes

    with Session(get_engine()) as session:
        actions = list(session.scalars(select(AuditEvent.action)))
    assert actions.count("version_published") == 3 and "version_recorded" in actions


def test_backup_restores_database_version_bytes_and_audit_together(store, tmp_path):
    import shutil

    from services.ops import backup as ops_backup

    old_bytes = pdf("edition 1")
    old = record(old_bytes, page_text=b'{"page": 1}\n')["version"]["version"]
    versions.publish("MOPA-002", old, "u-source-admin")
    made = ops_backup.backup(tmp_path / "backups", "versions")
    assert made["objects"] == {"count": 2, "missing_at_backup": []}
    # Lose the object store and change the database after the backup.
    shutil.rmtree(store)
    new = record(pdf("edition 2"))["version"]["version"]
    versions.publish("MOPA-002", new, "u-source-admin")
    result = ops_backup.restore(ops_backup.Path(made["backup"]), force=True)
    assert result["objects"]["missing"] == [] and result["objects"]["copied"] == 2
    assert result["audit"]["valid"] and result["counts_match"]
    assert versions.version_pdf("MOPA-002", old) == old_bytes
    assert [item["version"] for item in versions.list_versions("MOPA-002")] == [old]
