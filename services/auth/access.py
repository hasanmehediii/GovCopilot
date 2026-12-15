"""Sessions, roles and document scope (access contract §2–§4)."""

import hashlib
import json
import secrets
import time
from dataclasses import dataclass, field

import structlog
from sqlalchemy import and_, delete, func, select
from sqlalchemy.orm import Session

from services.auth.passwords import DUMMY_HASH, verify_password
from services.common.config import get_settings
from services.common.database import get_engine
from services.common.models import (
    Document,
    DocumentAccess,
    DocumentGrant,
    LoginAttempt,
    Office,
    User,
    UserRole,
    UserSession,
)
from services.mcp_server.audit import append_event, audited_session

logger = structlog.get_logger()
ROLES = frozenset({"officer", "reviewer", "source_admin", "operator"})
CLASSIFICATIONS = ("public", "internal", "restricted")
# Roles that may read internal/restricted documents. The operator role sees public only.
CONTENT_ROLES = frozenset({"officer", "reviewer", "source_admin"})
TOUCH_INTERVAL_SECONDS = 60


class AuthError(Exception):
    """An access decision with the contract's HTTP status and stable code."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


@dataclass(frozen=True)
class Principal:
    user_id: str
    username: str
    display_name: str
    office_id: str | None
    roles: frozenset = field(default_factory=frozenset)
    # The token's hash, so logout can revoke the session that made the request.
    session_sha256: str | None = None

    def public_view(self) -> dict:
        return {
            "id": self.user_id,
            "display_name": self.display_name,
            "office_id": self.office_id,
            "roles": sorted(self.roles),
        }


# AUTH_MODE=off: the pre-login behaviour (every route, every document) for local development.
DEVELOPMENT_PRINCIPAL = Principal(
    user_id="local-development", username="local-development",
    display_name="Local development (auth off)", office_id=None, roles=ROLES,
)


def token_sha256(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _username_key(username: str) -> str:
    return hashlib.sha256(username.strip().lower().encode()).hexdigest()


def _load_principal(session: Session, user: User, session_sha256: str | None) -> Principal:
    roles = frozenset(
        session.scalars(select(UserRole.role).where(UserRole.user_id == user.id))
    ) & ROLES
    return Principal(
        user_id=user.id, username=user.username, display_name=user.display_name,
        office_id=user.office_id, roles=roles, session_sha256=session_sha256,
    )


def login(username: str, password: str, settings, now: float | None = None):
    """Return (token, principal, expires_at). Unknown and disabled users look the same."""
    now = now or time.time()
    key = _username_key(username)
    error = None
    # Errors are raised after the transaction commits, so a failed attempt is recorded.
    with Session(get_engine()) as session, session.begin():
        window_start = now - settings.login_window_seconds
        session.execute(delete(LoginAttempt).where(LoginAttempt.attempted_at < window_start))
        failures = session.scalar(
            select(func.count()).select_from(LoginAttempt).where(
                LoginAttempt.username_sha256 == key, LoginAttempt.attempted_at >= window_start
            )
        )
        user = session.scalar(select(User).where(User.username == username.strip().lower()))
        if failures >= settings.login_max_failures:
            error = AuthError(429, "too_many_attempts", "Too many failed attempts. Try later.")
        elif not (
            verify_password(password, user.password_hash if user else DUMMY_HASH)
            and user
            and user.disabled_at is None
        ):
            session.add(LoginAttempt(username_sha256=key, attempted_at=now))
            error = AuthError(401, "invalid_credentials", "Wrong username or password.")
        else:
            token = secrets.token_urlsafe(32)
            expires_at = now + settings.session_absolute_seconds
            session.add(
                UserSession(
                    token_sha256=token_sha256(token), user_id=user.id, created_at=now,
                    last_seen_at=now, expires_at=expires_at,
                )
            )
            session.execute(delete(LoginAttempt).where(LoginAttempt.username_sha256 == key))
            principal = _load_principal(session, user, token_sha256(token))
    if error:
        raise error
    return token, principal, expires_at


def resolve(token: str | None, settings, now: float | None = None) -> Principal:
    """Session cookie → principal, extending the idle timeout (enforcement point E1)."""
    if not token:
        raise AuthError(401, "unauthenticated", "Sign in to continue.")
    now = now or time.time()
    digest = token_sha256(token)
    error = None
    with Session(get_engine()) as session, session.begin():
        record = session.get(UserSession, digest)
        user = session.get(User, record.user_id) if record else None
        if record is None or record.revoked_at is not None or user is None:
            error = AuthError(401, "unauthenticated", "Sign in to continue.")
        elif user.disabled_at is not None:
            record.revoked_at = now
            error = AuthError(401, "unauthenticated", "Sign in to continue.")
        elif now >= record.expires_at or now - record.last_seen_at > settings.session_idle_seconds:
            record.revoked_at = now
            error = AuthError(401, "session_expired", "Your session has expired. Sign in again.")
        else:
            if now - record.last_seen_at >= TOUCH_INTERVAL_SECONDS:
                record.last_seen_at = now
            principal = _load_principal(session, user, digest)
    if error:
        raise error
    return principal


def logout(token: str | None, now: float | None = None) -> None:
    if not token:
        return
    with Session(get_engine()) as session, session.begin():
        record = session.get(UserSession, token_sha256(token))
        if record is not None and record.revoked_at is None:
            record.revoked_at = now or time.time()


def pilot_documents() -> frozenset | None:
    """Pilot-relevant document IDs, or None when no pilot list is configured.

    A configured list that cannot be read allows nothing (fail closed).
    """
    path = get_settings().pilot_scope_file
    if path is None:
        return None
    try:
        ids = json.loads(path.read_text(encoding="utf-8"))["document_ids"]
        if not isinstance(ids, list) or not all(isinstance(item, str) for item in ids):
            raise ValueError("document_ids must be a list of IDs")
        return frozenset(ids)
    except (OSError, ValueError, KeyError, TypeError):
        logger.error("pilot_scope_unreadable")
        return frozenset()


def document_scope(principal: Principal) -> dict[str, str]:
    """Allowed document ID → classification (§4). Unclassified documents are never included.

    Pilot relevance (PILOT_SCOPE_FILE) and the user's grants both apply.
    """
    with Session(get_engine()) as session:
        rows = session.execute(
            select(DocumentAccess.document_id, DocumentAccess.classification).join(
                Document, Document.id == DocumentAccess.document_id
            )
        ).all()
        office_grants: set[str] = set()
        user_grants: set[str] = set()
        if principal.roles & CONTENT_ROLES:
            for document_id, office_id, user_id in session.execute(
                select(
                    DocumentGrant.document_id, DocumentGrant.office_id, DocumentGrant.user_id
                ).where(
                    DocumentGrant.revoked_at.is_(None),
                    (DocumentGrant.user_id == principal.user_id)
                    | (DocumentGrant.office_id == principal.office_id),
                )
            ):
                (user_grants if user_id == principal.user_id else office_grants).add(document_id)
    pilot = pilot_documents()
    allowed = {}
    for document_id, classification in rows:
        if pilot is not None and document_id not in pilot:
            continue
        if (
            classification == "public"
            or (classification == "internal" and document_id in office_grants | user_grants)
            or (classification == "restricted" and document_id in user_grants)
        ):
            allowed[document_id] = classification
    return allowed


def public_document_ids() -> frozenset:
    """Documents classified public. Used for the egress check even when AUTH_MODE=off."""
    with Session(get_engine()) as session:
        return frozenset(
            session.scalars(
                select(DocumentAccess.document_id).where(
                    DocumentAccess.classification == "public"
                )
            )
        )


def get_document_access(document_id: str) -> dict:
    """Return an indexed document's classification and active grant identifiers."""
    with Session(get_engine()) as session:
        rows = session.execute(
            select(Document.title, DocumentAccess.classification, DocumentAccess.updated_at,
                   DocumentGrant.office_id, DocumentGrant.user_id)
            .select_from(Document)
            .outerjoin(DocumentAccess, DocumentAccess.document_id == Document.id)
            .outerjoin(DocumentGrant, and_(DocumentGrant.document_id == Document.id,
                                           DocumentGrant.revoked_at.is_(None)))
            .where(Document.id == document_id)
        ).all()
    if not rows:
        raise AuthError(404, "document_not_found", "Indexed document not found.")
    title, classification, updated_at, _, _ = rows[0]
    return {
        "document_id": document_id, "title": title, "classification": classification,
        "office_ids": sorted({row.office_id for row in rows if row.office_id}),
        "user_ids": sorted({row.user_id for row in rows if row.user_id}),
        "updated_at": updated_at or 0,
    }


def set_document_access(
    document_id: str,
    classification: str,
    office_ids: list[str],
    user_ids: list[str],
    actor: str,
    now: float | None = None,
    *,
    expected_updated_at: float | None = None,
) -> dict:
    """Replace a document's class and active grants (source_admin)."""
    if classification not in CLASSIFICATIONS:
        raise AuthError(422, "invalid_classification", "Unknown classification.")
    now = now or time.time()
    with audited_session() as session:
        if session.get(Document, document_id) is None:
            raise AuthError(404, "document_not_found", "Indexed document not found.")
        known_offices = set(session.scalars(select(Office.id).where(Office.id.in_(office_ids))))
        known_users = set(session.scalars(select(User.id).where(User.id.in_(user_ids))))
        if set(office_ids) - known_offices or set(user_ids) - known_users:
            raise AuthError(422, "unknown_grant_target", "Unknown office or user in grants.")
        access = session.get(DocumentAccess, document_id)
        previous = access.updated_at if access else 0
        if expected_updated_at is not None and previous != expected_updated_at:
            raise AuthError(409, "access_changed", "Permissions changed. Load the document again.")
        if access is None:
            access = DocumentAccess(document_id=document_id)
            session.add(access)
        access.classification, access.updated_by, access.updated_at = classification, actor, now
        for grant in session.scalars(
            select(DocumentGrant).where(
                DocumentGrant.document_id == document_id, DocumentGrant.revoked_at.is_(None)
            )
        ):
            grant.revoked_at = now
        for office_id in sorted(set(office_ids)):
            session.add(
                DocumentGrant(
                    document_id=document_id, office_id=office_id, granted_by=actor,
                    granted_at=now,
                )
            )
        for user_id in sorted(set(user_ids)):
            session.add(
                DocumentGrant(
                    document_id=document_id, user_id=user_id, granted_by=actor, granted_at=now
                )
            )
        append_event(
            session, "document_access_changed",
            {
                "user_id": actor, "document_id": document_id, "classification": classification,
                "office_grants": len(set(office_ids)), "user_grants": len(set(user_ids)),
            },
        )
    return {
        "document_id": document_id, "classification": classification,
        "office_ids": sorted(set(office_ids)), "user_ids": sorted(set(user_ids)),
    }
