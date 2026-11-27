"""MCP-side check of the API's signed scope (access contract §4, enforcement point E4).

Being on the private network is not authorization. With AUTH_MODE=required every tool call
needs a valid scope; with AUTH_MODE=off an absent scope means the pre-login behaviour
(local development, stdio clients), but a scope that is present is always verified.
"""

from services.auth.scope import ScopeError, verify_scope
from services.common.config import get_settings

READERS = frozenset({"officer", "reviewer", "source_admin", "operator"})
CONTENT = frozenset({"officer", "reviewer", "source_admin"})
CASE_WORKERS = frozenset({"officer", "reviewer"})
SOURCE_ADMIN = frozenset({"source_admin"})
OPERATOR = frozenset({"operator"})


def check(scope: str | None, roles: frozenset, *, service: bool = False) -> dict | None:
    """Return the verified scope, or None when unrestricted (auth off, no scope sent)."""
    if scope is None:
        if get_settings().auth_mode == "required":
            raise ScopeError("Scope required.")
        return None
    payload = verify_scope(scope)
    if "service" in payload:
        if not service:
            raise ScopeError("Service scope cannot use this tool.")
        return payload
    if not set(payload.get("roles", [])) & roles:
        raise ScopeError("Role not allowed for this tool.")
    return payload


def allowed_documents(payload: dict | None) -> frozenset | None:
    """Document IDs the caller may read; None = no restriction. A service scope reads none."""
    if payload is None:
        return None
    return frozenset(payload.get("document_ids", []))
