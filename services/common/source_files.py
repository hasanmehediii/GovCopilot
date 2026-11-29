"""Read an indexed source snapshot without allowing arbitrary local file access."""

import hashlib

from services.common.config import ROOT
from services.common.contracts import DocumentMetadata
from services.ingestion.ocr_pipeline import MAX_PDF_BYTES


class SourceSnapshotUnavailable(ValueError):
    pass


def _stored_version(document: DocumentMetadata) -> bytes | None:
    from services.ingestion.versions import VersionError, version_pdf

    try:
        return version_pdf(document.id, document.pdf_sha256.lower())
    except VersionError:
        return None


def source_pdf_bytes(document: DocumentMetadata) -> bytes:
    raw = (ROOT / "data/raw").resolve()
    path = (raw / document.local_filename).resolve()
    if not path.is_relative_to(raw) or path.suffix.lower() != ".pdf":
        raise SourceSnapshotUnavailable("Stored source path is invalid.")
    try:
        with path.open("rb") as stream:
            content = stream.read(MAX_PDF_BYTES + 1)
    except OSError as error:
        # An edition indexed from the version store has no copy in data/raw.
        content = _stored_version(document)
        if content is None:
            raise SourceSnapshotUnavailable("Source snapshot is unavailable locally.") from error
    if len(content) > MAX_PDF_BYTES or not content.startswith(b"%PDF-"):
        raise SourceSnapshotUnavailable("Source snapshot is invalid or exceeds the size limit.")
    if hashlib.sha256(content).hexdigest() != document.pdf_sha256.lower():
        raise SourceSnapshotUnavailable("Source snapshot changed since indexing. Review it again.")
    return content
