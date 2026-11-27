"""API enforcement points E1–E3 and E5 (docs/guideline/access-contract.md)."""

import asyncio
from dataclasses import dataclass

import structlog
from fastapi import Depends, HTTPException, Request

from services.auth import access
from services.auth.scope import ScopeError, service_scope, user_scope
from services.common.config import get_settings
from services.mcp_server.audit import log_event

COOKIE = "gc_session"
logger = structlog.get_logger()

READERS = ("officer", "reviewer", "source_admin", "operator")
CONTENT = ("officer", "reviewer", "source_admin")
CASE_WORKERS = ("officer", "reviewer")


def http_error(status: int, code: str, message: str) -> HTTPException:
    # main.http_error copies X-Diagnostic-Code into error.code.
    return HTTPException(status, message, headers={"X-Diagnostic-Code": code})


async def audit(action: str, payload: dict) -> None:
    """Metadata only (user ID, route, code); never passwords, tokens or query text."""
    try:
        await asyncio.to_thread(log_event, action, payload)
    except Exception:
        logger.warning("audit_write_failed", action=action)


async def current_principal(request: Request) -> access.Principal:
    """E1: a valid session. With AUTH_MODE=off every request is the development principal."""
    settings = get_settings()
    if settings.auth_mode == "off":
        principal = access.DEVELOPMENT_PRINCIPAL
    else:
        try:
            principal = await asyncio.to_thread(
                access.resolve, request.cookies.get(COOKIE), settings
            )
        except access.AuthError as error:
            raise http_error(error.status, error.code, error.message) from None
    request.state.principal = principal
    return principal


def require(*roles: str):
    """E2: the route's roles (matrix in access contract §3)."""

    async def dependency(request: Request) -> access.Principal:
        principal = await current_principal(request)
        if not principal.roles & set(roles):
            await audit(
                "access_denied",
                {"user_id": principal.user_id, "route": request.url.path, "code": "forbidden"},
            )
            raise http_error(403, "forbidden", "Your role cannot use this action.")
        return principal

    return Depends(dependency)


@dataclass(frozen=True)
class Scope:
    """E3: the documents this principal may read, and the signed scope for MCP."""

    principal: access.Principal
    documents: dict[str, str] | None  # ID → classification; None = unrestricted (auth off)
    token: str | None

    def args(self, arguments: dict | None = None) -> dict:
        return {**(arguments or {}), **({"scope": self.token} if self.token else {})}

    def require_document(self, document_id: str) -> None:
        # Outside scope and nonexistent get the same answer.
        if self.documents is not None and document_id not in self.documents:
            raise http_error(404, "document_not_found", "Indexed document not found.")

    @property
    def public_documents(self) -> frozenset | None:
        if self.documents is None:
            return None
        return frozenset(key for key, value in self.documents.items() if value == "public")


async def scope_for(principal: access.Principal) -> Scope:
    if get_settings().auth_mode == "off":
        return Scope(principal, None, None)
    documents = await asyncio.to_thread(access.document_scope, principal)
    try:
        token = user_scope(principal, documents)
    except ScopeError:
        logger.error("mcp_scope_key_missing")
        raise http_error(503, "scope_unavailable", "Access service is not configured.") from None
    return Scope(principal, documents, token)


def service_args(arguments: dict | None = None) -> dict:
    """Health/status calls: the service scope when auth is required."""
    if get_settings().auth_mode == "off":
        return dict(arguments or {})
    return {**(arguments or {}), "scope": service_scope()}
