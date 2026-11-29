"""Registered sources: which publishers the collector may read, and how.

A source resolves an ID to its publisher, host, entry pages, permitted attachment hosts and
paths, document types and collection method. Three methods:
- `discovery`: scheduled discovery from the publisher's listing pages (the ministry website);
- `external_publisher`: another issuer (gazette, a circular a ministry policy cites), with
  its own host and attachment rules, collected by explicit download requests;
- `operator_submitted`: documents supplied by the ministry, with recorded provenance and no
  web collection.

`data/source_registry.json` is the configuration (`npm run sources:sync`); a source_admin
can also register, update, pause and resume sources through the API. IDs are permanent:
queued jobs and old citations refer to them.
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from services.common.config import ROOT
from services.common.database import get_engine
from services.common.models import RegisteredSource
from services.ingestion.source_policy import SITES, SourceSite

CONFIG = ROOT / "data/source_registry.json"
SOURCE_ID = r"^[a-z0-9][a-z0-9-]{1,63}$"
HOST = re.compile(r"^(?=.{4,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")


class SourceUnavailable(ValueError):
    """Unknown, paused, or not collectable by this method."""


class AttachmentRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    host: str = Field(max_length=253)
    path_prefix: str = Field(max_length=512)

    @field_validator("host")
    @classmethod
    def valid_host(cls, value: str) -> str:
        if not HOST.match(value):
            raise ValueError("Attachment host must be a lowercase DNS name without a port.")
        return value

    @field_validator("path_prefix")
    @classmethod
    def valid_prefix(cls, value: str) -> str:
        if not (value.startswith("/") and value.endswith("/")) or ".." in value.split("/"):
            raise ValueError("Path prefix must start and end with '/' and contain no '..'.")
        return value


class SourceDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=SOURCE_ID)
    publisher: str = Field(min_length=2, max_length=200)
    method: Literal["discovery", "external_publisher", "operator_submitted"]
    host: str | None = Field(default=None, max_length=253)
    entry_pages: list[str] = Field(default_factory=list, max_length=30)
    attachment_rules: list[AttachmentRule] = Field(default_factory=list, max_length=20)
    document_types: list[str] = Field(default_factory=list, max_length=20)
    # Why this resource applies to MoPA; shown from collection through citation.
    relevance: str = Field(min_length=10, max_length=1000)

    @field_validator("entry_pages")
    @classmethod
    def valid_pages(cls, pages: list[str]) -> list[str]:
        for page in pages:
            if (
                not page.startswith("/")
                or any(char in page for char in "?#\\ ")
                or ".." in page.split("/")
                or len(page) > 512
            ):
                raise ValueError("Entry pages are absolute paths without query or '..'.")
        return pages

    @field_validator("document_types")
    @classmethod
    def valid_types(cls, values: list[str]) -> list[str]:
        if any(not re.fullmatch(r"[a-z][a-z_-]{1,31}", value) for value in values):
            raise ValueError("Document types are short lowercase words.")
        return values

    @model_validator(mode="after")
    def method_needs(self):
        if self.method == "operator_submitted":
            if self.host or self.entry_pages or self.attachment_rules:
                raise ValueError("An operator-submitted source has no host or web pages.")
            return self
        if not self.host or not HOST.match(self.host):
            raise ValueError("A web source needs a lowercase DNS host without a port.")
        if self.method == "discovery" and not self.entry_pages:
            raise ValueError("A discovery source needs at least one listing (entry) page.")
        return self


def to_site(record: RegisteredSource) -> SourceSite:
    pages = tuple(record.entry_pages or ())
    return SourceSite(
        agency=record.publisher,
        host=record.host or "",
        archive=pages[0] if pages else "/",
        id=record.id,
        entry_pages=pages,
        attachment_rules=tuple(
            (rule["host"], rule["path_prefix"]) for rule in record.attachment_rules or ()
        ),
        document_types=tuple(record.document_types or ()),
        method=record.method,
        relevance=record.relevance,
        status=record.status,
    )


def public_view(record: RegisteredSource) -> dict:
    return {
        "id": record.id,
        "publisher": record.publisher,
        "method": record.method,
        "host": record.host,
        "entry_pages": list(record.entry_pages or ()),
        "attachment_rules": list(record.attachment_rules or ()),
        "document_types": list(record.document_types or ()),
        "relevance": record.relevance,
        "status": record.status,
        "updated_by": record.updated_by,
        "updated_at": record.updated_at,
    }


def resolve(source_id: str, *, collectable: bool = True) -> SourceSite:
    """The active source for a request.

    Without a reachable, migrated registry only the built-in sources resolve. No job can be
    queued or claimed without the database, so this fallback cannot run paused work.
    """
    try:
        with Session(get_engine()) as session:
            record = session.get(RegisteredSource, source_id)
            site = to_site(record) if record else None
    except (SQLAlchemyError, OSError):
        site = SITES.get(source_id)
    if site is None:
        raise SourceUnavailable(f"Unknown source {source_id!r}.")
    if site.status != "active":
        raise SourceUnavailable(f"Source {source_id!r} is paused.")
    if collectable and site.method == "operator_submitted":
        raise SourceUnavailable(f"Source {source_id!r} has no web collection.")
    return site


def list_sources() -> list[dict]:
    with Session(get_engine()) as session:
        return [
            public_view(record)
            for record in session.scalars(select(RegisteredSource).order_by(RegisteredSource.id))
        ]


def upsert(definition: SourceDefinition, actor: str, session: Session, now: float) -> dict:
    """Create or update a definition. Status is kept: syncing never resumes a paused source."""
    record = session.get(RegisteredSource, definition.id)
    created = record is None
    if created:
        record = RegisteredSource(id=definition.id, status="active")
        session.add(record)
    data = definition.model_dump()
    for field in ("publisher", "method", "host", "entry_pages", "document_types", "relevance"):
        setattr(record, field, data[field])
    record.attachment_rules = data["attachment_rules"]
    record.updated_by, record.updated_at = actor, now
    return {"created": created, **public_view(record)}


def register(definition: SourceDefinition, actor: str, now: float | None = None) -> dict:
    with Session(get_engine()) as session, session.begin():
        return upsert(definition, actor, session, now or time.time())


def set_status(source_id: str, status: str, actor: str, now: float | None = None) -> dict:
    if status not in {"active", "paused"}:
        raise ValueError("Status is active or paused.")
    with Session(get_engine()) as session, session.begin():
        record = session.get(RegisteredSource, source_id)
        if record is None:
            raise SourceUnavailable(f"Unknown source {source_id!r}.")
        record.status, record.updated_by, record.updated_at = status, actor, now or time.time()
        return public_view(record)


def load_config(path: Path = CONFIG) -> list[SourceDefinition]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    definitions = [SourceDefinition.model_validate(item) for item in raw["sources"]]
    ids = [item.id for item in definitions]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate source IDs in the registry configuration.")
    return definitions


def sync(path: Path = CONFIG, actor: str = "config") -> list[dict]:
    definitions = load_config(path)
    now = time.time()
    with Session(get_engine()) as session, session.begin():
        return [upsert(item, actor, session, now) for item in definitions]


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply data/source_registry.json.")
    parser.add_argument("--file", type=Path, default=CONFIG)
    args = parser.parse_args()
    try:
        result = sync(args.file)
    except (OSError, ValueError, KeyError) as error:
        print(f"Registry not applied: {error}", file=sys.stderr)
        return 1
    print(json.dumps([{key: item[key] for key in ("id", "created", "status")} for item in result]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
