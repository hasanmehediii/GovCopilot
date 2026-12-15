"""Versioned documents: immutable editions, provenance, review and publication.

A work has a stable document ID; each distinct file is a version identified by its SHA-256.
- PDF bytes and page text live in a content-addressed object store (OBJECT_STORE_DIR);
  an object is written once and never replaced.
- A repeat download of the same bytes reuses the existing version (outcome `duplicate`).
- Different bytes for a known document create a `pending` edition (`new_edition`).
- Only a source_admin's publication makes a version `published`; the previous published
  version becomes `superseded` and keeps opening its original bytes for old citations.
- Recording and publication append their audit event in the same database transaction.

    npm run versions:backfill   # record the current register PDFs as published versions
    npm run source:submit -- --source <id> --document-id <id> --file <pdf> ...
"""

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from services.common.config import ROOT, get_settings
from services.common.database import get_engine
from services.common.models import (
    Chunk,
    Document,
    DocumentAccess,
    DocumentVersion,
    RegisteredSource,
)
from services.ingestion.legal_chunker import chunk_pages
from services.ingestion.ocr_pipeline import MAX_PDF_BYTES
from services.mcp_server.audit import append_event, audited_session
from services.rag.indexes import invalidate_indexes

READER_STATUSES = ("published", "superseded")
DOCUMENT_ID = r"^[A-Za-z0-9_-]{1,128}$"


class VersionError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


# --- object store ------------------------------------------------------------------


def _object_path(kind: str, sha256: str, suffix: str) -> Path:
    return Path(kind) / sha256[:2] / sha256[2:4] / f"{sha256}{suffix}"


def _write_once(relative: Path, data: bytes, sha256: str | None = None) -> None:
    """Write an object if absent; an existing object must already hold the same bytes."""
    root = get_settings().object_store_dir
    path = root / relative
    if path.exists():
        existing = hashlib.sha256(path.read_bytes()).hexdigest()
        if existing != (sha256 or hashlib.sha256(data).hexdigest()):
            raise VersionError("object_corrupt", f"Stored object {relative} does not match.")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{os.getpid()}.part")
    try:
        temporary.write_bytes(data)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def store_pdf(data: bytes) -> tuple[str, str]:
    if not data.lstrip().startswith(b"%PDF-"):
        raise VersionError("not_pdf", "Only PDF files are stored as document versions.")
    if len(data) > MAX_PDF_BYTES:
        raise VersionError("too_large", "PDF exceeds the size limit.")
    sha256 = hashlib.sha256(data).hexdigest()
    relative = _object_path("pdf", sha256, ".pdf")
    _write_once(relative, data, sha256)
    return sha256, relative.as_posix()


def store_text(sha256: str, pages_jsonl: bytes) -> str:
    relative = _object_path("text", sha256, ".pages.jsonl")
    _write_once(relative, pages_jsonl)
    return relative.as_posix()


def read_object(relative: str, expected_sha256: str | None = None) -> bytes:
    root = get_settings().object_store_dir.resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise VersionError("object_invalid", "Object path is outside the store.")
    try:
        data = path.read_bytes()
    except OSError as error:
        raise VersionError("object_missing", "Stored version bytes are unavailable.") from error
    if expected_sha256 and hashlib.sha256(data).hexdigest() != expected_sha256:
        raise VersionError("object_corrupt", "Stored version bytes do not match their digest.")
    return data


# --- versions ------------------------------------------------------------------------


def view(version: DocumentVersion) -> dict:
    return {
        "document_id": version.document_id,
        "version": version.sha256,
        "status": version.status,
        "source": version.source,
        "publisher": version.publisher,
        "issuer": version.issuer,
        "title": version.title,
        "original_url": version.original_url,
        "final_url": version.final_url,
        "source_page_url": version.source_page_url,
        "retrieved_at": version.retrieved_at,
        "byte_size": version.byte_size,
        "page_count": version.page_count,
        "has_page_text": bool(version.text_path),
        "supplied_by": version.supplied_by,
        "supplied_at": version.supplied_at,
        "permitted_use": version.permitted_use,
        "created_by": version.created_by,
        "reviewed_by": version.reviewed_by,
        "reviewed_at": version.reviewed_at,
    }


def record_version(
    *,
    document_id: str,
    data: bytes,
    source: str,
    publisher: str,
    actor: str,
    issuer: str | None = None,
    title: str | None = None,
    original_url: str | None = None,
    final_url: str | None = None,
    source_page_url: str | None = None,
    page_text: bytes | None = None,
    page_count: int | None = None,
    supplied_by: str | None = None,
    supplied_at: float | None = None,
    permitted_use: str | None = None,
    status: str = "pending",
    now: float | None = None,
) -> dict:
    """Store the bytes and record the version. Returns the version and its outcome."""
    if status not in {"pending", "published"}:
        raise VersionError("invalid_status", "New versions are pending (or backfilled published).")
    sha256, object_path = store_pdf(data)
    now = now or time.time()
    with audited_session() as session:
        existing = session.get(DocumentVersion, (document_id, sha256))
        if existing is not None:
            return {"outcome": "duplicate", "version": view(existing)}
        other = session.scalar(
            select(DocumentVersion.document_id).where(
                DocumentVersion.sha256 == sha256, DocumentVersion.document_id != document_id
            )
        )
        if other:
            raise VersionError(
                "duplicate_content", f"These bytes already belong to document {other}."
            )
        known = session.scalar(
            select(DocumentVersion.sha256).where(DocumentVersion.document_id == document_id)
        )
        if status == "published" and session.scalar(
            select(DocumentVersion.sha256).where(
                DocumentVersion.document_id == document_id,
                DocumentVersion.status == "published",
            )
        ):
            raise VersionError("already_published", "Document already has a published version.")
        text_path = store_text(sha256, page_text) if page_text else None
        version = DocumentVersion(
            document_id=document_id, sha256=sha256, status=status, source=source,
            publisher=publisher, issuer=issuer, title=title, original_url=original_url,
            final_url=final_url, source_page_url=source_page_url, retrieved_at=now,
            byte_size=len(data), page_count=page_count, object_path=object_path,
            text_path=text_path, supplied_by=supplied_by, supplied_at=supplied_at,
            permitted_use=permitted_use, created_by=actor,
            reviewed_by=actor if status == "published" else None,
            reviewed_at=now if status == "published" else None,
        )
        session.add(version)
        outcome = "new_edition" if known else "new_document"
        append_event(
            session,
            "version_recorded",
            {
                "user_id": actor, "document_id": document_id, "version": sha256,
                "source": source, "status": status, "kind": outcome,
            },
        )
        session.flush()
        return {"outcome": outcome, "version": view(version)}


def get_published_version(session: Session, document_id: str) -> DocumentVersion | None:
    return session.scalar(select(DocumentVersion).where(
        DocumentVersion.document_id == document_id,
        DocumentVersion.status == "published",
    ))


def _index_approved(session: Session, version: DocumentVersion, actor: str, now: float) -> None:
    # Older, metadata-only submissions continue to support versioned PDF access.
    if version.page_count is None:
        return
    pages, text_sha256 = reviewed_version_pages(version)
    passages = list(chunk_pages(pages))
    if not passages:
        raise VersionError("text_unavailable", "No searchable passages. Review the PDF extraction.")
    replace_indexed_version(session, version, passages, text_sha256, actor, now)


def reviewed_version_pages(version: DocumentVersion) -> tuple[list[tuple[int, str]], str]:
    if not version.text_path or not version.page_count:
        raise VersionError("text_unavailable", "Extract page text before publishing this version.")
    read_object(version.object_path, version.sha256)
    text = read_object(version.text_path)
    try:
        records = [json.loads(line) for line in text.splitlines()]
        pages = [(record["page"], record["text"]) for record in records]
        if any(type(page) is not int or not isinstance(value, str) for page, value in pages):
            raise ValueError
        if [page for page, _ in pages] != list(range(1, version.page_count + 1)):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise VersionError("invalid_page_text", "Page text must match every PDF page.") from None
    if any(record.get("warnings") for record in records):
        raise VersionError("text_unavailable", "Resolve page extraction warnings before indexing.")
    return pages, hashlib.sha256(text).hexdigest()


def replace_indexed_version(
    session: Session, version: DocumentVersion, passages: list[tuple[int, str]],
    text_sha256: str | None, actor: str, now: float, *,
    register_row: dict | None = None, vectors: list | None = None,
) -> None:
    doc = session.get(Document, version.document_id)
    if doc is None:
        doc = Document(id=version.document_id)
    elif doc.sha256 != version.sha256:
        _archive_indexed_pdf(session, doc, actor, now)
    invalidate_indexes(session)
    session.execute(delete(Chunk).where(Chunk.document_id == version.document_id))
    if register_row is None:
        doc.title = version.title or doc.title or version.document_id
        doc.agency = version.issuer or version.publisher
        doc.official_url = (
            version.final_url or version.original_url or version.source_page_url or ""
        )
        doc.local_filename = ""  # The current PDF is in the immutable version store.
    else:
        doc.title = register_row["title"]
        doc.agency = register_row["agency"]
        doc.official_url = register_row["official_pdf_url"]
        doc.local_filename = register_row["local_filename"]
    doc.sha256 = version.sha256
    doc.embedding_model = get_settings().embedding_model if vectors else None
    doc.text_sha256 = text_sha256 if passages else None
    session.add(doc)
    session.flush()
    if passages and session.get(DocumentAccess, doc.id) is None:
        source = session.get(RegisteredSource, version.source)
        if register_row is not None or (
            source and source.method in {"discovery", "external_publisher"}
            and version.supplied_by is None and version.source_page_url
        ):
            session.add(DocumentAccess(
                document_id=doc.id, classification="public", updated_by=actor, updated_at=now,
            ))
    for index, (page, passage) in enumerate(passages):
        key = f"{doc.id}:{doc.sha256}:{page}:{index}"
        if doc.text_sha256:
            key += f":{doc.text_sha256}"
        session.add(Chunk(
            id=hashlib.sha256(key.encode()).hexdigest(), document_id=doc.id,
            page=page, text=passage, embedding=vectors[index] if vectors else None,
        ))


def _archive_indexed_pdf(session: Session, doc: Document, actor: str, now: float) -> None:
    if session.get(DocumentVersion, (doc.id, doc.sha256)) is not None:
        return
    from services.common.source_files import SourceSnapshotUnavailable, read_raw_pdf

    try:
        content = read_raw_pdf(doc.local_filename, doc.sha256)
    except SourceSnapshotUnavailable as error:
        raise VersionError(
            "object_missing", "Restore the previously indexed PDF before publishing."
        ) from error
    digest, path = store_pdf(content)
    session.add(DocumentVersion(
        document_id=doc.id, sha256=digest, status="superseded", source="register",
        publisher=doc.agency, title=doc.title, original_url=doc.official_url, retrieved_at=now,
        byte_size=len(content), object_path=path, created_by=actor,
    ))


def _review(document_id: str, sha256: str, actor: str, target: str, now: float | None) -> dict:
    now = now or time.time()
    with audited_session() as session:
        version = session.get(DocumentVersion, (document_id, sha256))
        if version is None:
            raise VersionError("version_not_found", "Document version not found.")
        if version.status != "pending":
            raise VersionError("not_pending", f"Version is {version.status}, not pending.")
        previous = None
        if target == "published":
            _index_approved(session, version, actor, now)
            for current in session.scalars(
                select(DocumentVersion).where(
                    DocumentVersion.document_id == document_id,
                    DocumentVersion.status == "published",
                )
            ):
                current.status = "superseded"
                previous = current.sha256
        version.status, version.reviewed_by, version.reviewed_at = target, actor, now
        append_event(
            session,
            "version_published" if target == "published" else "version_rejected",
            {
                "user_id": actor, "document_id": document_id, "version": sha256,
                "from": previous, "to": target,
            },
        )
        session.flush()
        return view(version)


def publish(document_id: str, sha256: str, actor: str, now: float | None = None) -> dict:
    """Activate a pending version; the previous published one becomes superseded."""
    return _review(document_id, sha256, actor, "published", now)


def reject(document_id: str, sha256: str, actor: str, now: float | None = None) -> dict:
    return _review(document_id, sha256, actor, "rejected", now)


def list_versions(document_id: str, statuses=READER_STATUSES) -> list[dict]:
    with Session(get_engine()) as session:
        return [
            view(item)
            for item in session.scalars(
                select(DocumentVersion)
                .where(
                    DocumentVersion.document_id == document_id,
                    DocumentVersion.status.in_(statuses),
                )
                .order_by(DocumentVersion.retrieved_at.desc())
            )
        ]


def review_queue(limit: int = 100) -> list[dict]:
    with Session(get_engine()) as session:
        pending = list(session.scalars(
            select(DocumentVersion)
            .where(DocumentVersion.status == "pending")
            .order_by(DocumentVersion.retrieved_at, DocumentVersion.sha256)
            .limit(limit)
        ))
        published = dict(session.execute(
            select(DocumentVersion.document_id, DocumentVersion.sha256).where(
                DocumentVersion.status == "published",
                DocumentVersion.document_id.in_({item.document_id for item in pending}),
            )
        ).all()) if pending else {}
        return [
            {
                **view(item),
                "previous_version": published.get(item.document_id),
                "ocr_review_items": ocr_review_items(item.text_path),
            }
            for item in pending
        ]


def ocr_review_items(text_path: str | None) -> list[dict]:
    """Low-confidence OCR numbers, dates and exception words a reviewer checks first.

    Page text written before review items existed simply has none.
    """
    if not text_path:
        return []
    try:
        lines = read_object(text_path).splitlines()
        return [
            item
            for line in lines
            for item in (json.loads(line).get("review_items") or [])
            if isinstance(item, dict)
        ]
    except (VersionError, ValueError, AttributeError):
        return []


def version_pdf(document_id: str, sha256: str, statuses=READER_STATUSES) -> bytes:
    """The original bytes of a version (old citations open these), digest-checked."""
    with Session(get_engine()) as session:
        version = session.get(DocumentVersion, (document_id, sha256))
        if version is None or version.status not in statuses:
            raise VersionError("version_not_found", "Document version not found.")
        path = version.object_path
    return read_object(path, sha256)


def annotate_candidates(candidates: list[dict]) -> list[dict]:
    """Mark discovery candidates whose URL is already a recorded version."""
    urls = {item.get("official_pdf_url") for item in candidates} - {None}
    if not urls:
        return candidates
    with Session(get_engine()) as session:
        rows = session.execute(
            select(
                DocumentVersion.document_id, DocumentVersion.sha256,
                DocumentVersion.original_url, DocumentVersion.final_url,
            ).where(
                or_(DocumentVersion.original_url.in_(urls), DocumentVersion.final_url.in_(urls))
            ).order_by(DocumentVersion.retrieved_at.desc(), DocumentVersion.sha256)
        ).all()
    known = {}
    for document_id, sha256, original, final in rows:
        for url in (original, final):
            if url:
                known.setdefault(url, (document_id, sha256))
    for item in candidates:
        match = known.get(item.get("official_pdf_url"))
        item["known_document_id"] = match[0] if match else None
        item["known_version"] = match[1] if match else None
    return candidates


def record_download(
    provenance: dict, source, requested_url: str, actor: str, root: Path | None = None
) -> dict:
    """Record a collector download (worker) as a version of its document ID."""
    root = root or ROOT
    raw = root / "data/raw" / provenance["local_filename"]
    pages = root / "data/processed" / f"{Path(provenance['local_filename']).stem}.pages.jsonl"
    return record_version(
        document_id=provenance["source_id"],
        data=raw.read_bytes(),
        source=source.id,
        publisher=source.agency,
        issuer=source.agency,
        title=provenance.get("title") or None,
        original_url=requested_url,
        final_url=provenance.get("official_pdf_url"),
        source_page_url=provenance.get("source_page_url"),
        page_text=pages.read_bytes() if pages.exists() else None,
        page_count=provenance.get("page_count"),
        actor=actor,
    )


def recorded_download(document_id: str, digest: str) -> dict | None:
    with Session(get_engine()) as session:
        version = session.get(DocumentVersion, (document_id, digest))
        return {"outcome": "duplicate", "version": view(version)} if version else None


# --- commands ------------------------------------------------------------------------


def backfill(register: Path = ROOT / "data/source_register.csv") -> list[dict]:
    """Record the approved register PDFs as published versions (idempotent)."""
    import csv

    results = []
    with register.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        if row.get("verification_status") != "approved":
            continue
        path = ROOT / "data/raw" / row["local_filename"]
        if not path.exists():
            results.append({"document_id": row["source_id"], "outcome": "missing_pdf"})
            continue
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != row["sha256"].lower():
            results.append({"document_id": row["source_id"], "outcome": "hash_mismatch"})
            continue
        try:
            result = record_version(
                document_id=row["source_id"], data=data, source="register",
                publisher=row["agency"], issuer=row["agency"], title=row["title"],
                original_url=row["official_pdf_url"], source_page_url=row["source_page_url"],
                actor="backfill", status="published",
            )
        except VersionError as error:
            results.append({"document_id": row["source_id"], "outcome": error.code})
            continue
        results.append({"document_id": row["source_id"], "outcome": result["outcome"]})
    return results


def submit(args) -> dict:
    """Record an operator-submitted document with its provenance (pending review)."""
    from datetime import date, datetime, timezone

    from services.ingestion.extraction_cache import write_extraction
    from services.ingestion.source_registry import resolve

    source = resolve(args.source, collectable=False)
    if source.method != "operator_submitted":
        raise VersionError("wrong_method", "Use a source registered as operator_submitted.")
    data = Path(args.file).read_bytes()
    supplied_at = datetime.combine(
        date.fromisoformat(args.supplied_on), datetime.min.time(), timezone.utc
    ).timestamp()
    page_text = page_count = None
    if not args.skip_text:
        work = ROOT / "data/processed/submitted"
        report = write_extraction(Path(args.file), work, expected_language=args.language)
        pages = work / f"{Path(args.file).stem}.pages.jsonl"
        page_text, page_count = pages.read_bytes(), report.get("page_count")
    return record_version(
        document_id=args.document_id, data=data, source=source.id, publisher=source.agency,
        issuer=args.issuer, title=args.title, page_text=page_text, page_count=page_count,
        supplied_by=args.supplied_by, supplied_at=supplied_at,
        permitted_use=args.permitted_use, actor=f"cli:{args.submitted_by}",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("backfill", help="Record approved register PDFs as published.")
    supplied = commands.add_parser("submit", help="Record a supplied document (pending).")
    supplied.add_argument("--source", required=True, help="An operator_submitted source ID.")
    supplied.add_argument("--document-id", required=True)
    supplied.add_argument("--file", required=True)
    supplied.add_argument("--title", required=True)
    supplied.add_argument("--issuer", required=True, help="Issuing authority.")
    supplied.add_argument("--supplied-by", required=True, help="Person/office that supplied it.")
    supplied.add_argument("--supplied-on", required=True, help="Date supplied, YYYY-MM-DD.")
    supplied.add_argument("--permitted-use", required=True, help="Permission to store/display.")
    supplied.add_argument("--submitted-by", required=True, help="Operator running this.")
    supplied.add_argument("--language", default="bn")
    supplied.add_argument("--skip-text", action="store_true", help="No page-text extraction.")
    args = parser.parse_args()
    try:
        if args.command == "backfill":
            result = backfill()
        else:
            import re

            if not re.fullmatch(DOCUMENT_ID[1:-1], args.document_id):
                raise VersionError("invalid_document_id", "Invalid document ID.")
            result = submit(args)
    except (OSError, ValueError) as error:
        print(f"{args.command} failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
