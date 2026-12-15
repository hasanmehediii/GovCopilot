import argparse
import hashlib
import json
import logging
import os
import threading
import time
from contextlib import contextmanager
from datetime import UTC, datetime

from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from services.common.config import get_settings
from services.common.database import get_engine
from services.common.models import AuditEvent

logger = logging.getLogger(__name__)
_anchor_lock = threading.Lock()
LOCK_ATTEMPTS = 6  # Windows LK_LOCK already retries for ~10 s per attempt


class AnchorUnreadable(ValueError):
    pass


def event_digest(previous: str, created_at: str, action: str, payload: dict) -> str:
    body = json.dumps([previous, created_at, action, payload], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(body.encode()).hexdigest()


def database_key() -> str:
    """Anchor entry of this process's DATABASE_URL (password hidden)."""
    url = make_url(get_settings().database_url).render_as_string(hide_password=True)
    return hashlib.sha256(url.encode()).hexdigest()[:16]


@contextmanager
def _file_lock(path):
    """Serialise anchor updates across threads and processes (API, MCP, worker, tools)."""
    lock_path = path.with_name(path.name + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with _anchor_lock, open(lock_path, "a+b") as handle:
        if os.name == "nt":
            import msvcrt

            handle.seek(0)
            for attempt in range(LOCK_ATTEMPTS):
                try:
                    msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
                    break
                except OSError:
                    if attempt == LOCK_ATTEMPTS - 1:
                        raise
                    time.sleep(0.1)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)


def read_anchors() -> dict:
    path = get_settings().audit_anchor_file
    try:
        anchors = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        raise AnchorUnreadable(str(path)) from error
    if not isinstance(anchors, dict):
        raise AnchorUnreadable(str(path))
    return anchors


def _save_anchors(anchors: dict) -> None:
    path = get_settings().audit_anchor_file
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(anchors, sort_keys=True), encoding="utf-8")
    os.replace(temporary, path)


def _valid_entry(entry) -> bool:
    return isinstance(entry, dict) and isinstance(entry.get("id"), int) and bool(entry.get("hash"))


def write_anchor(event_id: int, digest: str, genesis: str, first_event: bool) -> None:
    """Record the newest event outside the database, so deleting or rewriting it is detected.

    An anchor is only created for a new chain (its first event) or a chain another entry already
    anchors (the same database under another URL spelling). A chain that has events but no anchor
    is never re-anchored silently: that is what deleting the anchor file would look like.
    """
    path = get_settings().audit_anchor_file
    try:
        with _file_lock(path):
            anchors = read_anchors()
            key = database_key()
            current = anchors.get(key)
            if _valid_entry(current) and current["id"] >= event_id:
                return
            known_chain = (
                first_event
                or _valid_entry(current)
                or any(
                    _valid_entry(entry) and entry.get("genesis") == genesis
                    for entry in anchors.values()
                )
            )
            if not known_chain:
                logger.warning("audit_anchor_missing: run the reset-anchor command after review")
                return
            anchors[key] = {"id": event_id, "hash": digest, "genesis": genesis}
            _save_anchors(anchors)
    except (OSError, AnchorUnreadable) as error:
        # The event is already committed; verification reports the anchor problem.
        logger.warning("audit_anchor_not_updated: %s", type(error).__name__)


# Event payloads hold identifiers and counts only: never document text, questions,
# credentials or personal data. Values longer than this are refused.
MAX_PAYLOAD_TEXT = 200


def _check_payload(payload: dict) -> None:
    def scalar(value) -> bool:
        return value is None or isinstance(value, bool | int | float) or (
            isinstance(value, str) and len(value) <= MAX_PAYLOAD_TEXT
        )

    for key, value in payload.items():
        if not isinstance(key, str) or len(key) > 64:
            raise ValueError("Audit payload keys are short identifiers.")
        if isinstance(value, list | tuple):
            if len(value) > 50 or not all(scalar(item) for item in value):
                raise ValueError(f"Audit payload field {key!r} is not metadata.")
        elif not scalar(value):
            raise ValueError(f"Audit payload field {key!r} is not metadata.")


def _lock_chain(session: Session) -> None:
    """Serialise chain writers; must be the transaction's first statement."""
    if session.get_bind().dialect.name == "sqlite":
        session.execute(text("BEGIN IMMEDIATE"))
    else:
        session.execute(text("SELECT pg_advisory_xact_lock(714023)"))


def append_event(session: Session, action: str, payload: dict) -> dict:
    """Append one event inside the caller's transaction (opened by audited_session).

    The event commits or rolls back together with the state change it records.
    """
    if not session.info.get("audit_chain_locked"):
        raise RuntimeError("append_event needs a session from audited_session().")
    _check_payload(payload)
    last = session.scalar(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(1))
    previous = last.event_hash if last else "0" * 64
    created_at = datetime.now(UTC).isoformat()
    digest = event_digest(previous, created_at, action, payload)
    genesis = _genesis(session) if last else digest
    event = AuditEvent(
        created_at=created_at,
        action=action,
        payload=payload,
        previous_hash=previous,
        event_hash=digest,
    )
    session.add(event)
    session.flush()
    session.info.setdefault("audit_anchors", []).append(
        (event.id, digest, genesis, last is None)
    )
    return {"id": event.id, "hash": digest}


@contextmanager
def audited_session():
    """A transaction whose state changes and audit events commit together, or not at all.

    The external anchor (checkpoint) is written only after the commit succeeds.
    """
    with Session(get_engine()) as session:
        _lock_chain(session)
        session.info["audit_chain_locked"] = True
        try:
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise
        anchors = session.info.get("audit_anchors", [])
    for event_id, digest, genesis, first_event in anchors:
        write_anchor(event_id, digest, genesis, first_event=first_event)


def log_event(action: str, payload: dict) -> dict:
    # Only metadata is logged: never raw query text, model prompts, or PII.
    with audited_session() as session:
        return append_event(session, action, payload)


# Identifier fields shown in the operator's event history; anything else stays hidden.
SUBJECT_KEYS = (
    "user_id", "document_id", "version", "source", "job_id", "classification", "status",
    "kind", "method", "code", "route", "from", "to",
)


def list_events(before: int | None = None, limit: int = 50) -> dict:
    """Newest first, paginated by event ID (operator history)."""
    if not 1 <= limit <= 200:
        raise ValueError("limit must be between 1 and 200.")
    with Session(get_engine()) as session:
        query = select(AuditEvent).order_by(AuditEvent.id.desc()).limit(limit + 1)
        if before is not None:
            query = query.where(AuditEvent.id < before)
        rows = list(session.scalars(query))
    page = rows[:limit]
    return {
        "events": [
            {
                "id": row.id,
                "created_at": row.created_at,
                "action": row.action,
                "subjects": {
                    key: row.payload[key]
                    for key in SUBJECT_KEYS
                    if isinstance(row.payload, dict) and key in row.payload
                },
            }
            for row in page
        ],
        "next_before": page[-1].id if len(rows) > limit else None,
    }


def _genesis(session) -> str | None:
    return session.scalar(select(AuditEvent.event_hash).order_by(AuditEvent.id).limit(1))


def _walk(session, anchors_to_check: list[dict]):
    """Check hash links and anchored events. Returns (failure or None, verified, head)."""
    expected_at = {}
    for entry in anchors_to_check:
        expected_at.setdefault(entry["id"], []).append(entry["hash"])
    seen = set()
    events = session.scalars(
        select(AuditEvent).order_by(AuditEvent.id).execution_options(yield_per=500)
    )
    previous = "0" * 64
    verified = 0
    # IDs can have gaps (sequence skips, deleted rows), so count verified events directly.
    for event in events:
        digest = event_digest(previous, event.created_at, event.action, event.payload)
        if event.previous_hash != previous or event.event_hash != digest:
            return {"valid": False, "checked": verified, "failed_event": event.id}, verified, None
        if event.id in expected_at:
            if any(anchored != event.event_hash for anchored in expected_at[event.id]):
                failure = {
                    "valid": False,
                    "checked": verified,
                    "failed_event": event.id,
                    "reason": "anchor_mismatch",
                }
                return failure, verified, None
            seen.add(event.id)
        previous = event.event_hash
        verified += 1
    missing = sorted(set(expected_at) - seen)
    if missing:
        # A recorded event is gone: the end of the chain was deleted or rewritten.
        failure = {
            "valid": False,
            "checked": verified,
            "failed_event": missing[-1],
            "reason": "anchored_event_missing",
        }
        return failure, verified, None
    return None, verified, previous


def verify_chain() -> dict:
    unreadable = {"valid": False, "checked": 0, "reason": "anchor_unreadable"}
    try:
        anchors = read_anchors()
    except AnchorUnreadable:
        return unreadable
    own = anchors.get(database_key())
    if own is not None and not _valid_entry(own):
        return unreadable
    with Session(get_engine()) as session:
        genesis = _genesis(session)
        # This process's entry plus every entry for the same chain under another URL spelling.
        check = [own] if own is not None else []
        check += [
            entry
            for key, entry in anchors.items()
            if key != database_key()
            and _valid_entry(entry)
            and genesis
            and entry.get("genesis") == genesis
        ]
        failure, verified, head = _walk(session, check)
    if failure:
        return failure
    if verified and not check:
        # Events exist but nothing anchors them: the anchor was deleted or never written.
        return {"valid": False, "checked": verified, "reason": "anchor_missing"}
    return {"valid": True, "checked": verified, "head": head, "anchored": bool(check)}


def reset_anchor() -> dict:
    """Deliberately re-anchor the current head (after a reviewed database reset or upgrade).

    Refuses when the hash links are broken. It cannot tell a legitimate reset from tampering,
    so record who ran it and why.
    """
    path = get_settings().audit_anchor_file
    with Session(get_engine()) as session:
        failure, verified, head = _walk(session, [])
        if failure:
            return {"reset": False, "reason": "chain_broken", **failure}
        last = session.scalar(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(1))
        genesis = _genesis(session)
    with _file_lock(path):
        try:
            anchors = read_anchors()
        except AnchorUnreadable:
            anchors = {}
        key = database_key()
        if last is None:
            anchors.pop(key, None)
        else:
            anchors[key] = {"id": last.id, "hash": last.event_hash, "genesis": genesis}
        _save_anchors(anchors)
    logger.warning("audit_anchor_reset: events=%s", verified)
    return {"reset": True, "checked": verified, "head": head}


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit chain maintenance.")
    parser.add_argument("command", choices=["verify", "reset-anchor"])
    args = parser.parse_args()
    result = verify_chain() if args.command == "verify" else reset_anchor()
    print(json.dumps(result))
    raise SystemExit(0 if result.get("valid", result.get("reset")) else 1)


if __name__ == "__main__":
    main()
