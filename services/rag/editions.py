"""Return an amended clause together with its other edition.

`data/amendment_map.csv` records, per amended clause, the original clause and the
clause that amends it, each as verbatim text bound to an exact PDF version. Only a
row with a recorded reviewer may be `approved`; every other recorded relation is
shown as `unresolved`, with both editions, so an officer sees the uncertainty.
"""

import csv
import hashlib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from services.common.contracts import EditionLink, Evidence
from services.common.database import get_engine
from services.common.models import Chunk, Document
from services.rag.passages import (
    heading_before,
    headings,
    last_heading,
    loose_find,
    order_chunks,
    quote_span,
    section_number,
)

COLUMNS = (
    "relation_id",
    "original_document_id",
    "original_pdf_sha256",
    "original_section",
    "original_page",
    "original_clause",
    "amending_document_id",
    "amending_pdf_sha256",
    "amending_item",
    "amending_page",
    "amending_clause",
    "change",
    "effective_on",
    "effective_evidence",
    "review_status",
    "reviewer",
    "reviewed_on",
    "notes",
)
REQUIRED = COLUMNS[:12]
# "verified" is the register's word for a recorded review; it is served as "approved".
REVIEW_STATUSES = {"approved", "verified", "pending", "unresolved", "rejected"}
APPROVALS = {"approved", "verified"}
CHANGES = {"replaced", "inserted"}
# How many earlier pages to read when a passage starts inside a section.
SECTION_LOOKBACK_PAGES = 6
# Covers unreviewed rows, changed document versions and partners that cannot be shown.
UNRESOLVED_WARNING = (
    "Applicability of an amended clause is unresolved; both editions are shown where available."
)


@dataclass(frozen=True)
class Side:
    document_id: str
    pdf_sha256: str
    label: str
    page: int
    clause: str


@dataclass(frozen=True)
class Relation:
    relation_id: str
    original: Side
    amending: Side
    change: str
    effective_on: str | None
    review_status: str


def load_edition_map(path: Path) -> tuple[Relation, ...]:
    """Parse and validate the map; rejected rows are kept on file but never served."""
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != COLUMNS:
            raise ValueError("Amendment map columns do not match the expected header.")
        rows = [{key: (value or "").strip() for key, value in row.items()} for row in reader]
    relations, seen = [], set()
    for row in rows:
        if any(not row[name] for name in REQUIRED):
            raise ValueError("Amendment map row is missing a required field.")
        if row["relation_id"] in seen:
            raise ValueError("Amendment map relation_id is duplicated.")
        seen.add(row["relation_id"])
        if row["change"] not in CHANGES or row["review_status"] not in REVIEW_STATUSES:
            raise ValueError("Amendment map row has an unknown change or review status.")
        if row["review_status"] in APPROVALS and not (row["reviewer"] and row["reviewed_on"]):
            raise ValueError("An approved amendment link needs a recorded reviewer and date.")
        if row["review_status"] == "rejected":
            continue
        sides = []
        for prefix, label in (("original", "original_section"), ("amending", "amending_item")):
            page = int(row[f"{prefix}_page"])
            if page < 1:
                raise ValueError("Amendment map page numbers start at 1.")
            sides.append(
                Side(
                    document_id=row[f"{prefix}_document_id"],
                    pdf_sha256=row[f"{prefix}_pdf_sha256"],
                    label=row[label],
                    page=page,
                    clause=row[f"{prefix}_clause"],
                )
            )
        relations.append(
            Relation(
                relation_id=row["relation_id"],
                original=sides[0],
                amending=sides[1],
                change=row["change"],
                effective_on=row["effective_on"] or None,
                review_status=(
                    "approved" if row["review_status"] in APPROVALS else row["review_status"]
                ),
            )
        )
    return tuple(relations)


@lru_cache(maxsize=4)
def _cached_map(path: str, modified_ns: int, size: int) -> tuple[tuple[Relation, ...], str]:
    digest = hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    return load_edition_map(Path(path)), digest


def edition_map(path: Path) -> tuple[tuple[Relation, ...], str | None]:
    """The served relations and the map's SHA-256 (None when no map is installed)."""
    try:
        stat = path.stat()
    except FileNotFoundError:
        return (), None
    return _cached_map(str(path), stat.st_mtime_ns, stat.st_size)


class _Annotator:
    def __init__(self, session: Session, document_ids: frozenset | None):
        self.session = session
        self.document_ids = document_ids
        self.pages: dict[tuple[str, int], list[tuple[str, str]]] = {}
        self.quotes: dict[str, tuple[int, int]] = {}
        self.diagnostics: list[str] = []

    def prefetch(self, evidence: list[Evidence]) -> None:
        """Read each document's cited pages and the pages before them in one query."""
        wanted: dict[str, set[int]] = {}
        for item in evidence:
            first = max(1, item.page - SECTION_LOOKBACK_PAGES)
            wanted.setdefault(item.document_id, set()).update(range(first, item.page + 1))
        for document_id, pages in wanted.items():
            self._load(document_id, pages)

    def _load(self, document_id: str, pages: set[int]) -> None:
        missing = {page for page in pages if (document_id, page) not in self.pages}
        if not missing:
            return
        for page in missing:
            self.pages[(document_id, page)] = []
        rows = self.session.execute(
            select(Chunk.id, Chunk.page, Chunk.text)
            .where(Chunk.document_id == document_id)
            .where(Chunk.page.between(min(missing), max(missing)))
            .order_by(Chunk.page, Chunk.id)
        )
        for chunk_id, page, text in rows:
            if page in missing:
                self.pages[(document_id, page)].append((chunk_id, text))

    def page_chunks(self, document_id: str, page: int) -> list[tuple[str, str]]:
        self._load(document_id, {page})
        return self.pages[(document_id, page)]

    def open_section(self, item: Evidence) -> str | None:
        """The section still open where `item` begins: earlier chunks first, then pages."""
        chunks = self.page_chunks(item.document_id, item.page)
        texts = [text for _, text in chunks]
        ids = [chunk_id for chunk_id, _ in chunks]
        if item.chunk_id in ids:
            order = order_chunks(texts)
            for index in reversed(order[: order.index(ids.index(item.chunk_id))]):
                found = headings(texts[index])
                if found:
                    return found[-1][1]
        for page in range(item.page - 1, max(0, item.page - SECTION_LOOKBACK_PAGES - 1), -1):
            label = last_heading([text for _, text in self.page_chunks(item.document_id, page)])
            if label:
                return label
        return None

    def describe(self, item: Evidence, span: tuple[int, int] | None) -> None:
        if span:
            item.quote = item.text[span[0] : span[1]]
            self.quotes[item.chunk_id] = span
        heading = heading_before(item.text, span[0] if span else 0)
        item.section = heading[1] if heading else self.open_section(item)

    def matches(self, item: Evidence, side: Side, relation: Relation) -> bool:
        if item.document_id != side.document_id:
            return False
        if relation.change == "inserted" and side is relation.original:
            # The whole section gains a clause; it can continue across pages.
            return bool(item.section) and section_number(item.section) == section_number(side.label)
        clause = loose_find(item.text, side.clause)
        if clause is None:
            return False
        # Without a matched statement the passage as a whole contains the clause.
        quote = self.quotes.get(item.chunk_id)
        return quote is None or (quote[0] < clause[1] and clause[0] < quote[1])

    def partner(self, side: Side) -> Evidence | None:
        if self.document_ids is not None and side.document_id not in self.document_ids:
            # Say that a relation exists, but nothing about a document the caller cannot read.
            self.diagnostics.append("edition_partner_restricted")
            return None
        best = None
        for chunk_id, text in self.page_chunks(side.document_id, side.page):
            span = loose_find(text, side.clause)
            if span and (best is None or span[1] - span[0] > best[2][1] - best[2][0]):
                best = (chunk_id, text, span)
        doc = self.session.get(Document, side.document_id)
        if best is None or doc is None:
            self.diagnostics.append("edition_clause_missing")
            return None
        chunk_id, text, span = best
        item = Evidence(
            chunk_id=chunk_id,
            document_id=doc.id,
            title=doc.title,
            agency=doc.agency,
            page=side.page,
            text=text,
            official_url=doc.official_url,
            score=0,
            retrieval_methods=["edition_link"],
            pdf_sha256=doc.sha256,
            reviewed_text_sha256=doc.text_sha256,
        )
        self.describe(item, span)
        return item


def _link(relation: Relation, side: Side, item: Evidence | None, title: str, status: str):
    return EditionLink(
        relation="amended_by" if side is relation.amending else "amends",
        document_id=side.document_id,
        title=title,
        section=side.label,
        page=item.page if item else side.page,
        chunk_id=item.chunk_id if item else None,
        change=relation.change,
        review_status=status,
        effective_on=relation.effective_on,
    )


def _applicability(relation: Relation, side: Side, status: str) -> str:
    if status != "approved":
        return "unresolved"
    if side is relation.amending:
        return "amending"
    return "superseded" if relation.change == "replaced" else "amended"


def annotate(
    question: str,
    evidence: list[Evidence],
    top_k: int,
    relations: tuple[Relation, ...],
    *,
    document_ids: frozenset | None = None,
    include_partners: bool = True,
) -> tuple[list[Evidence], list[str]]:
    """Add quote and section to each passage; place each amended clause beside its pair.

    The ranked list is cut at `top_k` groups' worth of passages, never between a
    clause and its other edition, so the result can exceed `top_k` by those partners.
    With `include_partners=False` (a search confined to one document) a partner from
    another document is linked by `editions` but not returned as a passage.
    """
    with Session(get_engine()) as session:
        annotator = _Annotator(session, document_ids)
        annotator.prefetch(evidence)
        for item in evidence:
            annotator.describe(item, quote_span(question, item.text))
        by_chunk = {item.chunk_id: item for item in evidence}
        retrieved = set(by_chunk)
        partners: dict[str, list[Evidence]] = {}
        linked = set()
        for item in evidence:
            for relation in relations:
                for side, other in (
                    (relation.original, relation.amending),
                    (relation.amending, relation.original),
                ):
                    if not annotator.matches(item, side, relation):
                        continue
                    pair = annotator.partner(other)
                    if pair is not None and pair.chunk_id in by_chunk:
                        pair = by_chunk[pair.chunk_id]
                    if pair is not None:
                        # Both passages may be retrieved; link each pair once.
                        key = (relation.relation_id, frozenset({item.chunk_id, pair.chunk_id}))
                        if key in linked:
                            continue
                        linked.add(key)
                    current = (
                        item.pdf_sha256 == side.pdf_sha256
                        and pair is not None
                        and pair.pdf_sha256 == other.pdf_sha256
                    )
                    status = relation.review_status if current else "unresolved"
                    if relation.review_status == "approved" and not current:
                        annotator.diagnostics.append("edition_version_mismatch")
                    item.applicability = _merge(
                        item.applicability, _applicability(relation, side, status)
                    )
                    if pair is None:
                        continue
                    item.editions.append(_link(relation, other, pair, pair.title, status))
                    if not include_partners and pair.chunk_id not in retrieved:
                        continue
                    pair.editions.append(_link(relation, side, item, item.title, status))
                    pair.applicability = _merge(
                        pair.applicability, _applicability(relation, other, status)
                    )
                    by_chunk.setdefault(pair.chunk_id, pair)
                    partners.setdefault(item.chunk_id, []).append(pair)
        ordered, placed = [], set()
        for item in evidence:
            if len(ordered) >= top_k:
                break
            for member in [item, *partners.get(item.chunk_id, [])]:
                if member.chunk_id not in placed:
                    placed.add(member.chunk_id)
                    ordered.append(member)
        if any(item.applicability == "unresolved" for item in ordered):
            annotator.diagnostics.append("edition_unresolved")
        return ordered, list(dict.fromkeys(annotator.diagnostics))


# A clause with any unreviewed relation stays unresolved whatever else is recorded.
PRECEDENCE = ("no_mapping", "amending", "amended", "superseded", "unresolved")


def _merge(current: str, new: str) -> str:
    return max(current, new, key=PRECEDENCE.index)
