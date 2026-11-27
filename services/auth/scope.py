"""HMAC-signed scope that the API attaches to every MCP tool call (enforcement point E4).

Format: base64url(JSON payload) + "." + base64url(HMAC-SHA256). The key (MCP_SCOPE_KEY) is
shared by API and MCP only. A user scope lists the document IDs the user may read; the
service scope ({"service": "api"}) is for health/status and reaches no document content.
"""

import base64
import hashlib
import hmac
import json
import time

from services.common.config import get_settings

LIFETIME_SECONDS = 60
MIN_KEY_LENGTH = 32


class ScopeError(PermissionError):
    code = "scope_invalid"


def _key() -> bytes:
    key = get_settings().mcp_scope_key.get_secret_value()
    if len(key) < MIN_KEY_LENGTH:
        raise ScopeError(f"MCP_SCOPE_KEY must be at least {MIN_KEY_LENGTH} characters.")
    return key.encode()


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def sign_scope(payload: dict, now: float | None = None) -> str:
    body = {**payload, "exp": (now or time.time()) + LIFETIME_SECONDS}
    raw = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
    signature = hmac.new(_key(), raw, hashlib.sha256).digest()
    return _b64(raw) + "." + _b64(signature)


def verify_scope(token: str, now: float | None = None) -> dict:
    try:
        raw_part, signature_part = token.split(".")
        raw, signature = _unb64(raw_part), _unb64(signature_part)
    except (ValueError, AttributeError) as error:
        raise ScopeError("Malformed scope.") from error
    if not hmac.compare_digest(hmac.new(_key(), raw, hashlib.sha256).digest(), signature):
        raise ScopeError("Scope signature is invalid.")
    payload = json.loads(raw)
    if payload.get("exp", 0) < (now or time.time()):
        raise ScopeError("Scope expired.")
    return payload


def user_scope(principal, document_ids) -> str:
    return sign_scope(
        {
            "user_id": principal.user_id,
            "office_id": principal.office_id,
            "roles": sorted(principal.roles),
            "document_ids": sorted(document_ids),
        }
    )


def service_scope() -> str:
    return sign_scope({"service": "api"})
