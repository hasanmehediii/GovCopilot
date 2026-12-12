"""Read one numbered section of an indexed document version as verbatim page text.

The store keeps overlapping chunks, not page text, so each page is rebuilt from its
chunks in reading order. The section runs from its heading to the next heading that is
not one of its own subsections, across pages, up to a fixed size.
"""

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from services.common.contracts import EditionLink
from services.common.models import Chunk, Document
from services.rag.editions import Relation, edition_map
from services.rag.passages import _heading_lines, order_chunks, section_number

# The cited page may sit inside a section that started earlier.
LOOKBACK_PAGES = 6
# A section longer than this is cut, and the response says so.
MAX_PAGES = 4
MAX_CHARS = 6000
OVERLAP_PROBE = 60
# A gazette page opens with its page number and running title; neither is section text.
RUNNING_HEADER = re.compile(r"\A(?:[ \t]*(?:[০-৯0-9]{1,6}|বাংলাদেশ গেজেট[^\n]*)[ \t]*\n)+")


class SectionError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass
class SectionText:
    document_id: str
    version: str
    title: str
    label: str
    number: tuple[int, ...]
    # (page, text) in reading order; `text` is the section's part of that page.
    pages: list[tuple[int, str]]
    truncated: bool
    # page -> [(chunk_id, chunk text)] for mapping a quote back to a stored passage.
    chunks: dict[int, list[tuple[str, str]]] = field(default_factory=dict)

    @property
    def key(self) -> str:
        return ".".join(map(str, self.number))

    @property
    def sha256(self) -> str:
        joined = "\n\f".join(f"{page}\n{text}" for page, text in self.pages)
        return hashlib.sha256(joined.encode()).hexdigest()


def merge_page(texts: list[str]) -> str:
    """One page's text from its overlapping chunks (each begins inside the one before)."""
    merged = ""
    for index in order_chunks(texts):
        text = texts[index]
        if not merged:
            merged = text
            continue
        at = merged.rfind(text[:OVERLAP_PROBE])
        merged = merged[:at] + text if at >= 0 else merged + "\n" + text
    return unicodedata.normalize("NFC", merged)


def _numbered(text: str) -> list[tuple[int, int, tuple[int, ...], str]]:
    """(start, end, number, label) of each heading; an appendix has the number ()."""
    return [
        (start, end, section_number(label), label) for start, end, label in _heading_lines(text)
    ]


def _header_end(text: str) -> int:
    match = RUNNING_HEADER.match(text)
    return match.end() if match else 0


def _ends(target: tuple[int, ...], number: tuple[int, ...]) -> bool:
    """A later heading closes the section unless it is one of its subsections."""
    return number[: len(target)] != target or number == target


def read_section(
    session: Session, document_id: str, version: str, label: str, page: int
) -> SectionText:
    target = section_number(label)
    if not target:
        raise SectionError("section_invalid", "Give a numbered section, such as ৭.২.")
    doc = session.get(Document, document_id)
    if doc is None:
        raise SectionError("document_not_found", "Indexed document not found.")
    if doc.sha256 != version:
        # Only the indexed (published) version has stored text; old citations open the PDF.
        raise SectionError(
            "version_not_indexed", "This version is not the indexed version of the document."
        )
    first = max(1, page - LOOKBACK_PAGES)
    by_page: dict[int, list[tuple[str, str]]] = {}
    for chunk_id, chunk_page, text in session.execute(
        select(Chunk.id, Chunk.page, Chunk.text)
        .where(Chunk.document_id == document_id)
        .where(Chunk.page.between(first, page + MAX_PAGES))
        .order_by(Chunk.page, Chunk.id)
    ):
        by_page.setdefault(chunk_page, []).append((chunk_id, text))
    texts = {number: merge_page([t for _, t in rows]) for number, rows in by_page.items()}

    start = None
    for candidate in range(page, first - 1, -1):
        found = [h for h in _numbered(texts.get(candidate, "")) if h[2] == target]
        if found:
            # On the cited page the heading may follow other text; take the last one there.
            heading = found[-1]
            start = (candidate, heading[0], heading[3])
            break
    if start is None:
        raise SectionError("section_not_found", "The section was not found near that page.")

    heading_page, offset, heading_label = start
    pages: list[tuple[int, str]] = []
    used = 0
    truncated = True
    for number in range(heading_page, heading_page + MAX_PAGES):
        text = texts.get(number)
        if text is None:
            truncated = False
            break
        begin = offset if number == heading_page else _header_end(text)
        end = len(text)
        for h_start, _, h_number, _ in _numbered(text):
            # The section's own heading starts the first page; any heading can end it.
            if (h_start > begin or number != heading_page) and h_start >= begin and _ends(
                target, h_number
            ):
                end = h_start
                break
        part = text[begin:end].strip()
        if used + len(part) > MAX_CHARS:
            cut = text.rfind("।", begin, begin + MAX_CHARS - used)
            part = text[begin : cut + 1 if cut > begin else begin + MAX_CHARS - used].strip()
            if part:
                pages.append((number, part))
            break
        if part:
            pages.append((number, part))
            used += len(part)
        if end < len(text):
            truncated = False
            break
    return SectionText(
        document_id=doc.id,
        version=doc.sha256,
        title=doc.title,
        label=heading_label,
        number=target,
        pages=pages,
        truncated=truncated,
        chunks={number: by_page.get(number, []) for number, _ in pages},
    )


def section_editions(
    session: Session,
    section: SectionText,
    relations: tuple[Relation, ...],
    allowed: frozenset | None,
) -> tuple[str, list[EditionLink], list[str]]:
    """Amendments recorded for this section, with the same review rules as search."""
    from services.rag.editions import _applicability, _merge

    applicability, links, diagnostics = "no_mapping", [], []
    for relation in relations:
        for side, other in (
            (relation.original, relation.amending),
            (relation.amending, relation.original),
        ):
            if side.document_id != section.document_id:
                continue
            if section_number(side.label) != section.number:
                continue
            partner = session.get(Document, other.document_id)
            if allowed is not None and other.document_id not in allowed:
                diagnostics.append("edition_partner_restricted")
                partner = None
            current = (
                section.version == side.pdf_sha256
                and partner is not None
                and partner.sha256 == other.pdf_sha256
            )
            status = relation.review_status if current else "unresolved"
            if relation.review_status == "approved" and not current:
                diagnostics.append("edition_version_mismatch")
            applicability = _merge(applicability, _applicability(relation, side, status))
            if partner is None:
                continue
            links.append(
                EditionLink(
                    relation="amended_by" if other is relation.amending else "amends",
                    document_id=other.document_id,
                    title=partner.title,
                    section=other.label,
                    page=other.page,
                    change=relation.change,
                    review_status=status,
                    effective_on=relation.effective_on,
                )
            )
    if applicability == "unresolved":
        diagnostics.append("edition_unresolved")
    return applicability, links, list(dict.fromkeys(diagnostics))


def section_payload(
    session: Session, request: dict, allowed: frozenset | None, map_path
) -> dict:
    """The MCP result: section text, chunk ids per page, and amendment links."""
    section = read_section(
        session, request["document_id"], request["version"], request["section"], request["page"]
    )
    relations, map_sha256 = edition_map(map_path)
    applicability, editions, diagnostics = section_editions(session, section, relations, allowed)
    return {
        "document_id": section.document_id,
        "version": section.version,
        "title": section.title,
        "label": section.label,
        "number": list(section.number),
        "pages": [{"page": p, "text": t} for p, t in section.pages],
        "truncated": section.truncated,
        "chunks": {str(p): [list(row) for row in rows] for p, rows in section.chunks.items()},
        "applicability": applicability,
        "editions": [link.model_dump() for link in editions],
        "diagnostic_codes": diagnostics,
        "edition_map_sha256": map_sha256 or "",
    }
