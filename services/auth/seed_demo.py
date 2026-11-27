"""Create the contract's demo accounts and the DEMO-RESTRICTED-B fixture (access contract §8).

Passwords are random, printed once and never stored in git. Re-running rotates them and
revokes the accounts' sessions. Refuses to run when ENVIRONMENT=production.

    npm run auth:seed-demo
"""

import hashlib
import json
import secrets
import sys
import time

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from services.auth.passwords import hash_password
from services.common.config import get_settings
from services.common.database import get_engine, schema_status
from services.common.models import (
    Chunk,
    Document,
    DocumentAccess,
    DocumentGrant,
    Office,
    User,
    UserRole,
    UserSession,
)

OFFICES = {
    "mopa-training": "MOPA training wing (demo)",
    "mopa-admin": "MOPA administration wing (demo)",
    "platform": "Platform operations (demo)",
}
ACCOUNTS = [
    ("u-officer-a", "officer.a", "Officer A", "mopa-training", ["officer"]),
    ("u-reviewer-a", "reviewer.a", "Reviewer A", "mopa-training", ["reviewer"]),
    ("u-officer-b", "officer.b", "Officer B", "mopa-admin", ["officer"]),
    ("u-source-admin", "source.admin", "Source admin", "mopa-training", ["source_admin"]),
    ("u-operator", "operator", "Platform operator", "platform", ["operator"]),
]
FIXTURE_ID = "DEMO-RESTRICTED-B"
# Unique phrase used by the denied-access tests D7/D8.
FIXTURE_PHRASE = "ZX7341 কাল্পনিক সংরক্ষিত নির্দেশনা"
FIXTURE_PAGES = [
    (
        1,
        "FICTIONAL TEST DOCUMENT. Not a government source. "
        f"{FIXTURE_PHRASE}: উচ্চশিক্ষা ছুটির কাল্পনিক অভ্যন্তরীণ পর্যালোচনা কোড ZX7341। "
        "Restricted fixture for access-control tests only.",
    )
]


def seed(now: float | None = None) -> dict:
    now = now or time.time()
    passwords = {}
    with Session(get_engine()) as session, session.begin():
        for office_id, name in OFFICES.items():
            office = session.get(Office, office_id) or Office(id=office_id)
            office.name = name
            session.add(office)
        session.flush()
        for user_id, username, display, office_id, roles in ACCOUNTS:
            password = secrets.token_urlsafe(12)
            passwords[username] = password
            user = session.get(User, user_id) or User(id=user_id, created_at=now)
            user.username, user.display_name, user.office_id = username, display, office_id
            user.password_hash, user.disabled_at = hash_password(password), None
            session.add(user)
            session.flush()
            session.execute(delete(UserRole).where(UserRole.user_id == user_id))
            session.add_all(UserRole(user_id=user_id, role=role) for role in roles)
            session.execute(
                update(UserSession)
                .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
                .values(revoked_at=now)
            )

        text = "\n".join(page_text for _, page_text in FIXTURE_PAGES)
        document = session.get(Document, FIXTURE_ID) or Document(id=FIXTURE_ID)
        document.title = "DEMO restricted fixture (fictional)"
        document.agency = "GovCopilot test fixture"
        document.official_url = "about:blank"
        document.sha256 = hashlib.sha256(text.encode()).hexdigest()
        document.local_filename = ""
        document.text_sha256 = document.sha256
        session.add(document)
        session.flush()
        session.execute(delete(Chunk).where(Chunk.document_id == FIXTURE_ID))
        for index, (page, page_text) in enumerate(FIXTURE_PAGES):
            session.add(
                Chunk(
                    id=hashlib.sha256(f"{FIXTURE_ID}:{page}:{index}".encode()).hexdigest(),
                    document_id=FIXTURE_ID,
                    page=page,
                    text=page_text,
                )
            )
        access = session.get(DocumentAccess, FIXTURE_ID) or DocumentAccess(
            document_id=FIXTURE_ID
        )
        access.classification, access.updated_by, access.updated_at = "restricted", "seed", now
        session.add(access)
        active = session.scalars(
            select(DocumentGrant).where(
                DocumentGrant.document_id == FIXTURE_ID, DocumentGrant.revoked_at.is_(None)
            )
        ).all()
        if not any(grant.user_id == "u-officer-b" for grant in active):
            session.add(
                DocumentGrant(
                    document_id=FIXTURE_ID, user_id="u-officer-b", granted_by="seed",
                    granted_at=now,
                )
            )
    return passwords


def main() -> int:
    settings = get_settings()
    if settings.environment.lower() == "production":
        print("Refusing to create demo accounts when ENVIRONMENT=production.", file=sys.stderr)
        return 1
    if schema_status()["status"] != "ready":
        print("Database is not migrated: run npm run db:migrate first.", file=sys.stderr)
        return 1
    passwords = seed()
    print(json.dumps({"accounts": passwords, "fixture": FIXTURE_ID}, indent=2))
    print(
        "Passwords are shown once. Hand them to testers outside git; re-run to rotate.",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
