"""Login, logout, current user and document access (access contract §2–§4)."""

import asyncio
import time
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Path, Request, Response
from pydantic import BaseModel, Field

from app.security import COOKIE, audit, current_principal, http_error, require
from services.auth import access
from services.common.config import get_settings

router = APIRouter()


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=1024)


def _iso(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, UTC).isoformat().replace("+00:00", "Z")


@router.post("/auth/login")
async def login(body: LoginRequest, response: Response):
    settings = get_settings()
    try:
        token, principal, expires_at = await asyncio.to_thread(
            access.login, body.username, body.password, settings
        )
    except access.AuthError as error:
        await audit("login_failed", {"code": error.code})
        headers = {"Retry-After": str(settings.login_window_seconds)} if error.status == 429 else {}
        exception = http_error(error.status, error.code, error.message)
        exception.headers.update(headers)
        raise exception from None
    response.set_cookie(
        COOKIE,
        token,
        max_age=settings.session_absolute_seconds,
        path="/",
        httponly=True,
        samesite="strict",
        secure=settings.session_cookie_secure,
    )
    await audit("login_succeeded", {"user_id": principal.user_id})
    return {
        "user": principal.public_view(),
        "session": {
            "expires_at": _iso(expires_at),
            "idle_timeout_seconds": settings.session_idle_seconds,
        },
    }


@router.post("/auth/logout", status_code=204)
async def logout(request: Request):
    token = request.cookies.get(COOKIE)
    if token:
        await asyncio.to_thread(access.logout, token)
        await audit("logout", {"session": "revoked"})
    response = Response(status_code=204)
    response.delete_cookie(COOKIE, path="/", samesite="strict", httponly=True)
    return response


@router.get("/auth/me")
async def me(request: Request):
    principal = await current_principal(request)
    return {"user": principal.public_view(), "auth_mode": get_settings().auth_mode}


@router.get("/documents/{document_id}/access")
async def read_document_access(
    response: Response,
    document_id: str = Path(pattern=r"^[A-Za-z0-9_-]{1,128}$"),
    _principal: access.Principal = require("source_admin"),
):
    if get_settings().auth_mode != "required":
        raise http_error(403, "forbidden", "Document access requires sign-in.")
    response.headers["Cache-Control"] = "no-store"
    try:
        return await asyncio.to_thread(access.get_document_access, document_id)
    except access.AuthError as error:
        raise http_error(error.status, error.code, error.message) from None


class AccessUpdate(BaseModel):
    classification: Literal["public", "internal", "restricted"]
    office_ids: list[str] = Field(default_factory=list, max_length=100)
    user_ids: list[str] = Field(default_factory=list, max_length=100)
    expected_updated_at: float | None = Field(default=None, ge=0, allow_inf_nan=False)


@router.put("/documents/{document_id}/access")
async def document_access(
    body: AccessUpdate,
    document_id: str = Path(pattern=r"^[A-Za-z0-9_-]{1,128}$"),
    principal: access.Principal = require("source_admin"),
):
    try:
        result = await asyncio.to_thread(
            access.set_document_access,
            document_id,
            body.classification,
            body.office_ids,
            body.user_ids,
            principal.user_id,
            time.time(),
            expected_updated_at=body.expected_updated_at,
        )
    except access.AuthError as error:
        raise http_error(error.status, error.code, error.message) from None
    return result
