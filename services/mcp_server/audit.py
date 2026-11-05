import hashlib
import json
from datetime import UTC, datetime

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from services.common.database import get_engine
from services.common.models import AuditEvent


def event_digest(previous: str, created_at: str, action: str, payload: dict) -> str:
    body = json.dumps([previous, created_at, action, payload], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(body.encode()).hexdigest()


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
        return {"id": event.id, "hash": digest}


def verify_chain() -> dict:
    with Session(get_engine()) as session:
        events = session.scalars(select(AuditEvent).order_by(AuditEvent.id)).all()
        previous = "0" * 64
        # IDs can have gaps (sequence skips, deleted rows), so count verified events directly.
        for verified, event in enumerate(events):
            expected = event_digest(previous, event.created_at, event.action, event.payload)
            if event.previous_hash != previous or event.event_hash != expected:
                return {"valid": False, "checked": verified, "failed_event": event.id}
            previous = event.event_hash
        return {"valid": True, "checked": len(events), "head": previous}
