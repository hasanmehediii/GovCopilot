"""Registered sources (WORK_ALLOCATION.md, Akram item 1): source_admin only."""

import asyncio

from fastapi import APIRouter, Path

from app.security import audit, http_error, require
from services.auth.access import Principal
from services.ingestion import source_registry
from services.ingestion.source_registry import SourceDefinition, SourceUnavailable

router = APIRouter()
SOURCE_PATH = Path(pattern=source_registry.SOURCE_ID)


@router.get("/sources")
async def sources(_: Principal = require("source_admin", "operator")):
    return {"sources": await asyncio.to_thread(source_registry.list_sources)}


@router.put("/sources/{source_id}")
async def register_source(
    body: SourceDefinition,
    source_id: str = SOURCE_PATH,
    principal: Principal = require("source_admin"),
):
    if body.id != source_id:
        raise http_error(422, "source_id_mismatch", "Path and body source IDs differ.")
    result = await asyncio.to_thread(source_registry.register, body, principal.user_id)
    await audit(
        "source_registered" if result["created"] else "source_updated",
        {"user_id": principal.user_id, "source": source_id, "method": body.method},
    )
    return result


async def _set_status(source_id: str, status: str, principal: Principal) -> dict:
    try:
        result = await asyncio.to_thread(
            source_registry.set_status, source_id, status, principal.user_id
        )
    except SourceUnavailable:
        raise http_error(404, "source_not_found", "Registered source not found.") from None
    await audit(f"source_{status}", {"user_id": principal.user_id, "source": source_id})
    return result


@router.post("/sources/{source_id}/pause")
async def pause_source(source_id: str = SOURCE_PATH, principal=require("source_admin")):
    return await _set_status(source_id, "paused", principal)


@router.post("/sources/{source_id}/resume")
async def resume_source(source_id: str = SOURCE_PATH, principal=require("source_admin")):
    return await _set_status(source_id, "active", principal)
