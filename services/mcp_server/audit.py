import hashlib
import json
import logging
import os
import threading
from datetime import UTC, datetime

from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from services.common.config import get_settings
from services.common.database import get_engine
from services.common.models import AuditEvent

logger = logging.getLogger(__name__)
_anchor_lock = threading.Lock()


class AnchorUnreadable(ValueError):
    pass


def event_digest(previous: str, created_at: str, action: str, payload: dict) -> str:
    body = json.dumps([previous, created_at, action, payload], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(body.encode()).hexdigest()


def database_key() -> str:
    """Anchor entries are per database, so switching SQLite/PostgreSQL does not mix chains."""
    url = make_url(get_settings().database_url).render_as_string(hide_password=True)
    return hashlib.sha256(url.encode()).hexdigest()[:16]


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


def write_anchor(event_id: int, digest: str) -> None:
    """Record the newest event outside the database, so deleting or rewriting it is detected."""
    path = get_settings().audit_anchor_file
    with _anchor_lock:
        try:
            anchors = read_anchors()
            key = database_key()
            current = anchors.get(key)
            if isinstance(current, dict) and current.get("id", 0) >= event_id:
                return
            anchors[key] = {"id": event_id, "hash": digest}
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
            temporary.write_text(json.dumps(anchors, sort_keys=True), encoding="utf-8")
            os.replace(temporary, path)
        except (OSError, AnchorUnreadable) as error:
            # The event is already committed; verification reports an unreadable anchor.
            logger.warning("audit_anchor_not_updated: %s", type(error).__name__)


def log_event(action: str, payload: dict) -> dict:
    # Only metadata is logged: never raw query text, model prompts, or PII.
    engine = get_engine()
    with Session(engine) as session:
        if engine.dialect.name == "sqlite":
            session.execute(text("BEGIN IMMEDIATE"))
        else:
            session.execute(text("SELECT pg_advisory_xact_lock(714023)"))
        last = session.scalar(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(1))
        previous = last.event_hash if last else "0" * 64
        created_at = datetime.now(UTC).isoformat()
        digest = event_digest(previous, created_at, action, payload)
        event = AuditEvent(
            created_at=created_at,
            action=action,
            payload=payload,
            previous_hash=previous,
            event_hash=digest,
        )
        session.add(event)
        session.commit()
        event_id = event.id
    write_anchor(event_id, digest)
    return {"id": event_id, "hash": digest}


def verify_chain() -> dict:
    unreadable = {"valid": False, "checked": 0, "reason": "anchor_unreadable"}
    try:
        anchor = read_anchors().get(database_key())
    except AnchorUnreadable:
        return unreadable
    if anchor is not None and not (
        isinstance(anchor, dict) and isinstance(anchor.get("id"), int) and anchor.get("hash")
    ):
        return unreadable
    anchor_seen = False
    with Session(get_engine()) as session:
        events = session.scalars(
            select(AuditEvent).order_by(AuditEvent.id).execution_options(yield_per=500)
        )
        previous = "0" * 64
        verified = 0
        # IDs can have gaps (sequence skips, deleted rows), so count verified events directly.
        for event in events:
            expected = event_digest(previous, event.created_at, event.action, event.payload)
            if event.previous_hash != previous or event.event_hash != expected:
                return {"valid": False, "checked": verified, "failed_event": event.id}
            if anchor and event.id == anchor["id"]:
                if event.event_hash != anchor["hash"]:
                    return {
                        "valid": False,
                        "checked": verified,
                        "failed_event": event.id,
                        "reason": "anchor_mismatch",
                    }
                anchor_seen = True
            previous = event.event_hash
            verified += 1
    if anchor and not anchor_seen:
        # The newest recorded event is gone: the end of the chain was deleted or rewritten.
        return {
            "valid": False,
            "checked": verified,
            "failed_event": anchor["id"],
            "reason": "anchored_event_missing",
        }
    return {"valid": True, "checked": verified, "head": previous, "anchored": anchor is not None}
