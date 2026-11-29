"""Document versions: review queue, publication and original bytes (Akram item 2)."""

import asyncio

from fastapi import APIRouter, Path, Query, Response

from app.security import READERS, audit, http_error, require, scope_for
from services.auth.access import Principal
from services.ingestion import versions
from services.ingestion.versions import VersionError

router = APIRouter()
DOCUMENT = Path(pattern=versions.DOCUMENT_ID)
VERSION = Path(pattern=r"^[0-9a-f]{64}$")
STATUS = {
    "version_not_found": 404,
    "not_pending": 409,
    "object_missing": 409,
    "object_corrupt": 409,
    "object_invalid": 409,
}


def failure(error: VersionError):
    return http_error(STATUS.get(error.code, 422), error.code, str(error))


async def statuses_for(principal: Principal, document_id: str) -> tuple:
    """Readers see published and superseded versions of documents in their scope; a
    source_admin also sees pending and rejected ones, before any classification exists."""
    if "source_admin" in principal.roles:
        return ("pending", "published", "superseded", "rejected")
    (await scope_for(principal)).require_document(document_id)
    return versions.READER_STATUSES


@router.get("/versions/review")
async def review_queue(
    limit: int = Query(default=100, ge=1, le=500), _: Principal = require("source_admin")
):
    return {"versions": await asyncio.to_thread(versions.review_queue, limit)}


@router.get("/documents/{document_id}/versions")
async def document_versions(document_id: str = DOCUMENT, principal=require(*READERS)):
    statuses = await statuses_for(principal, document_id)
    return {"versions": await asyncio.to_thread(versions.list_versions, document_id, statuses)}


@router.get("/documents/{document_id}/versions/{version}/pdf")
async def version_pdf(
    document_id: str = DOCUMENT, version: str = VERSION, principal=require(*READERS)
):
    statuses = await statuses_for(principal, document_id)
    try:
        content = await asyncio.to_thread(versions.version_pdf, document_id, version, statuses)
    except VersionError as error:
        raise failure(error) from None
    return Response(
        content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{document_id}-{version[:12]}.pdf"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Document-Version": version,
        },
    )


async def _review(document_id: str, version: str, principal: Principal, action) -> dict:
    try:
        return await asyncio.to_thread(action, document_id, version, principal.user_id)
    except VersionError as error:
        await audit(
            "access_denied" if error.code == "version_not_found" else "version_review_refused",
            {"user_id": principal.user_id, "document_id": document_id, "code": error.code},
        )
        raise failure(error) from None


@router.post("/documents/{document_id}/versions/{version}/publish")
async def publish_version(
    document_id: str = DOCUMENT, version: str = VERSION, principal=require("source_admin")
):
    return await _review(document_id, version, principal, versions.publish)


@router.post("/documents/{document_id}/versions/{version}/reject")
async def reject_version(
    document_id: str = DOCUMENT, version: str = VERSION, principal=require("source_admin")
):
    return await _review(document_id, version, principal, versions.reject)
