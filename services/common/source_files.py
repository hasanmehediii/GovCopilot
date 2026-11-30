"""Read an indexed source snapshot without allowing arbitrary local file access."""

import hashlib

from services.common.config import ROOT
from services.common.contracts import DocumentMetadata
from services.ingestion.ocr_pipeline import MAX_PDF_BYTES


class SourceSnapshotUnavailable(ValueError):
    pass


def source_pdf_bytes(document: DocumentMetadata, version: str | None = None) -> bytes:
    digest = version or document.pdf_sha256.lower()
    if document.local_filename and digest == document.pdf_sha256.lower():
        try:
            return read_raw_pdf(document.local_filename, digest)
        except SourceSnapshotUnavailable as error:
            if not isinstance(error.__cause__, FileNotFoundError):
                raise

    from services.ingestion.versions import VersionError, version_pdf

    try:
        return version_pdf(document.id, digest)
    except VersionError as error:
        raise SourceSnapshotUnavailable("The requested source snapshot is unavailable.") from error


def read_raw_pdf(filename: str, digest: str) -> bytes:
    raw = (ROOT / "data/raw").resolve()
    path = (raw / filename).resolve()
    if not path.is_relative_to(raw) or path.suffix.lower() != ".pdf":
        raise SourceSnapshotUnavailable("Stored source path is invalid.")
    try:
        with path.open("rb") as stream:
            content = stream.read(MAX_PDF_BYTES + 1)
    except OSError as error:
        raise SourceSnapshotUnavailable("Source snapshot is unavailable locally.") from error
    if len(content) > MAX_PDF_BYTES or not content.startswith(b"%PDF-"):
        raise SourceSnapshotUnavailable("Source snapshot is invalid or exceeds the size limit.")
    if hashlib.sha256(content).hexdigest() != digest.lower():
        raise SourceSnapshotUnavailable("Source snapshot changed since indexing. Review it again.")
    return content
