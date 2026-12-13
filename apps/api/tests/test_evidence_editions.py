import csv
import json
import random

import pytest
from sqlalchemy.orm import Session

from services.common.config import ROOT, get_settings
from services.common.models import Chunk, Document
from services.ingestion.legal_chunker import chunk_pages
from services.rag import editions, retriever
from services.rag.editions import COLUMNS, load_edition_map
from services.rag.passages import heading_before, loose_find, order_chunks, quote_span
from services.rag.retriever import hybrid_search

ORIGINAL_SHA = "a" * 64
AMENDING_SHA = "b" * 64
ORIGINAL_PAGE_1 = (
    "০৭। প্রশিক্ষণ ও উচ্চশিক্ষার বয়সসীমা\n"
    "৭.১ পেশাগত প্রশিক্ষণের ক্ষেত্রে\n"
    "(খ) এসিএডি কোর্সে অংশগ্রহণের সর্বোচ্চ বয়সসীমা হবে ৫০ বছর। "
    "তবে, পলিসি ডায়ালগে কোনো বয়সসীমা থাকবে না।\n"
    "৭.২ উচ্চশিক্ষার ক্ষেত্রে\n"
    "পিএইচ.ডি অর্জনের ক্ষেত্রে সর্বোচ্চ বয়সসীমা হবে ৪৫ বছর।"
)
ORIGINAL_PAGE_2 = "কর্মকালীন উচ্চশিক্ষা গ্রহণের ক্ষেত্রে এ বয়সসীমা হবে ৫০ বছর।"
AMENDING_PAGE_1 = (
    "প্রজ্ঞাপন\n"
    "ii) নীতিমালার ৭.২ উপানুচ্ছেদ নিম্নোক্তভাবে প্রতিস্থাপিত হবে:\n"
    '"পিএইচ.ডি অর্জনের ক্ষেত্রে সর্বোচ্চ বয়সসীমা হবে ৪৭\nবছর।"'
)
RELATION = {
    "relation_id": "AMND-ii",
    "original_document_id": "ORIG",
    "original_pdf_sha256": ORIGINAL_SHA,
    "original_section": "৭.২",
    "original_page": "1",
    "original_clause": ("৭.২ উচ্চশিক্ষার ক্ষেত্রে পিএইচ.ডি অর্জনের ক্ষেত্রে সর্বোচ্চ বয়সসীমা হবে ৪৫ বছর।"),
    "amending_document_id": "AMND",
    "amending_pdf_sha256": AMENDING_SHA,
    "amending_item": "ii",
    "amending_page": "1",
    "amending_clause": (
        "ii) নীতিমালার ৭.২ উপানুচ্ছেদ নিম্নোক্তভাবে প্রতিস্থাপিত হবে: "
        '"পিএইচ.ডি অর্জনের ক্ষেত্রে সর্বোচ্চ বয়সসীমা হবে ৪৭ বছর।"'
    ),
    "change": "replaced",
    "effective_on": "2026-01-18",
    "effective_evidence": "Issued and effective on the same day.",
    "review_status": "pending",
    "reviewer": "",
    "reviewed_on": "",
    "notes": "",
}
QUESTION = "উচ্চশিক্ষার ক্ষেত্রে বয়সসীমা"


def write_map(path, *rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return path


@pytest.fixture
def editions_corpus(database, tmp_path, monkeypatch):
    with Session(database) as session, session.begin():
        for doc_id, title, sha in (
            ("ORIG", "প্রশিক্ষণ ও উচ্চশিক্ষা নীতিমালা", ORIGINAL_SHA),
            ("AMND", "নীতিমালা সংশোধন প্রজ্ঞাপন", AMENDING_SHA),
        ):
            session.add(
                Document(
                    id=doc_id,
                    title=title,
                    agency="Test",
                    official_url=f"https://example.test/{doc_id}.pdf",
                    sha256=sha,
                    local_filename=f"{doc_id}.pdf",
                )
            )
        session.flush()
        session.add_all(
            [
                Chunk(id="ORIG-1", document_id="ORIG", page=1, text=ORIGINAL_PAGE_1),
                Chunk(id="ORIG-2", document_id="ORIG", page=2, text=ORIGINAL_PAGE_2),
                Chunk(id="AMND-1", document_id="AMND", page=1, text=AMENDING_PAGE_1),
            ]
        )
    path = tmp_path / "amendment_map.csv"
    monkeypatch.setattr(get_settings(), "edition_map_file", path)
    return path


def test_quote_keeps_the_exception_that_follows_a_rule():
    start, end = quote_span("এসিএডি কোর্সে বয়সসীমা কত?", ORIGINAL_PAGE_1)
    quote = ORIGINAL_PAGE_1[start:end]
    assert quote.startswith("(খ) এসিএডি কোর্সে")
    assert quote.endswith("কোনো বয়সসীমা থাকবে না।")
    assert heading_before(ORIGINAL_PAGE_1, start)[1] == "৭.১ পেশাগত প্রশিক্ষণের ক্ষেত্রে"


def test_quote_is_never_a_heading_and_abbreviations_match():
    start, end = quote_span("পিএইচডি বয়সসীমা", ORIGINAL_PAGE_1)
    assert ORIGINAL_PAGE_1[start:end] == "পিএইচ.ডি অর্জনের ক্ষেত্রে সর্বোচ্চ বয়সসীমা হবে ৪৫ বছর।"
    # "০৭।" is a heading number, not the end of a sentence.
    start, end = quote_span("প্রশিক্ষণ ও উচ্চশিক্ষার বয়সসীমা", ORIGINAL_PAGE_1)
    assert not ORIGINAL_PAGE_1[start:end].startswith(("০৭", "প্রশিক্ষণ ও উচ্চশিক্ষার"))
    assert quote_span("unrelated english words", ORIGINAL_PAGE_1) is None


def test_semicolon_keeps_a_condition_with_its_qualifier():
    text = '"(ক) পূর্ণবৃত্তিপ্রাপ্ত হলে প্রেষণ মঞ্জুর করা যাবে; আংশিক বৃত্তিপ্রাপ্ত হলেও প্রেষণ মঞ্জুর করা যাবে।"'
    start, end = quote_span("আংশিক বৃত্তিপ্রাপ্ত হলে প্রেষণ", text)
    assert text[start:end].startswith('"(ক) পূর্ণবৃত্তিপ্রাপ্ত')


def test_loose_find_ignores_line_breaks_and_accepts_a_leading_part():
    text = "শুরু পিএইচ.ডি অর্জনের ক্ষেত্রে সর্বোচ্চ বয়সসীমা হবে ৪৭\nবছর।"
    span = loose_find(text, "পিএইচ.ডি অর্জনের ক্ষেত্রে সর্বোচ্চ বয়সসীমা হবে ৪৭ বছর।")
    assert text[span[0] : span[1]].endswith("৪৭\nবছর।")
    truncated = loose_find(text, "পিএইচ.ডি অর্জনের ক্ষেত্রে সর্বোচ্চ বয়সসীমা হবে ৪৭ বছর। পরের বাক্য")
    assert truncated == span
    assert loose_find(text, "সম্পূর্ণ ভিন্ন একটি বাক্য যা এখানে নেই") is None


def test_chunk_order_is_rebuilt_from_overlaps():
    words = [f"শব্দ{index}" for index in range(900)]
    passages = [text for _, text in chunk_pages([(1, " ".join(words))], size=400, overlap=80)]
    shuffled = passages[:]
    random.Random(7).shuffle(shuffled)
    assert [shuffled[index] for index in order_chunks(shuffled)] == passages


def test_map_rejects_unrecorded_approval_and_skips_rejected_rows(tmp_path):
    approved = {**RELATION, "review_status": "approved"}
    with pytest.raises(ValueError, match="reviewer"):
        load_edition_map(write_map(tmp_path / "a.csv", approved))
    rejected = {**RELATION, "relation_id": "R2", "review_status": "rejected"}
    assert [
        r.relation_id for r in load_edition_map(write_map(tmp_path / "b.csv", RELATION, rejected))
    ] == ["AMND-ii"]
    (tmp_path / "c.csv").write_text("relation_id,notes\nx,y\n", encoding="utf-8")
    with pytest.raises(ValueError, match="columns"):
        load_edition_map(tmp_path / "c.csv")


def test_verified_is_an_approval_that_needs_a_recorded_review(tmp_path):
    verified = {**RELATION, "review_status": "verified"}
    with pytest.raises(ValueError, match="reviewer"):
        load_edition_map(write_map(tmp_path / "a.csv", verified))
    reviewed = {**verified, "reviewer": "Nafisha", "reviewed_on": "2026-11-29"}
    [relation] = load_edition_map(write_map(tmp_path / "b.csv", reviewed))
    assert relation.review_status == "approved"


def test_committed_map_quotes_the_pinned_reviewed_pages():
    relations = load_edition_map(ROOT / "data/amendment_map.csv")
    assert relations
    for relation in relations:
        for side in (relation.original, relation.amending):
            reviewed = ROOT / f"data/reviewed/{side.document_id}-{side.pdf_sha256[:16]}.json"
            pages = {p["page"]: p["text"] for p in json.loads(reviewed.read_text("utf-8"))["pages"]}
            found = loose_find(pages[side.page], side.clause, min_words=10**6)
            assert found, (relation.relation_id, side.document_id)


@pytest.mark.asyncio
async def test_unreviewed_amendment_shows_both_editions(editions_corpus):
    write_map(editions_corpus, RELATION)
    result = await hybrid_search(QUESTION, top_k=1)
    original, amending = result.evidence
    assert (original.chunk_id, amending.chunk_id) == ("ORIG-1", "AMND-1")
    assert original.pdf_sha256 == ORIGINAL_SHA and original.section == "৭.২ উচ্চশিক্ষার ক্ষেত্রে"
    assert original.quote == "পিএইচ.ডি অর্জনের ক্ষেত্রে সর্বোচ্চ বয়সসীমা হবে ৪৫ বছর।"
    assert amending.quote in amending.text and "৪৭" in amending.quote
    assert amending.retrieval_methods == ["edition_link"]
    assert original.applicability == amending.applicability == "unresolved"
    [link] = original.editions
    assert (link.relation, link.document_id, link.section, link.chunk_id) == (
        "amended_by",
        "AMND",
        "ii",
        "AMND-1",
    )
    assert link.review_status == "pending" and amending.editions[0].relation == "amends"
    assert "edition_unresolved" in result.diagnostic_codes
    assert any("unresolved" in warning for warning in result.warnings)
    assert len(result.versions["edition_map_sha256"]) == 64


@pytest.mark.asyncio
async def test_single_document_search_links_but_does_not_return_the_other_edition(
    editions_corpus,
):
    write_map(editions_corpus, RELATION)
    result = await hybrid_search(QUESTION, top_k=3, document_id="ORIG")
    assert {item.document_id for item in result.evidence} == {"ORIG"}
    original = next(item for item in result.evidence if item.chunk_id == "ORIG-1")
    assert original.applicability == "unresolved"
    assert [(link.document_id, link.chunk_id) for link in original.editions] == [("AMND", "AMND-1")]


@pytest.mark.asyncio
async def test_approved_amendment_marks_the_original_superseded(editions_corpus):
    approved = {
        **RELATION,
        "review_status": "approved",
        "reviewer": "Nafisha",
        "reviewed_on": "2026-11-28",
    }
    write_map(editions_corpus, approved)
    result = await hybrid_search(QUESTION, top_k=1)
    assert [item.applicability for item in result.evidence] == ["superseded", "amending"]
    assert result.evidence[0].editions[0].review_status == "approved"
    assert "edition_unresolved" not in result.diagnostic_codes


@pytest.mark.asyncio
async def test_a_changed_document_version_is_unresolved(editions_corpus):
    stale = {
        **RELATION,
        "review_status": "approved",
        "reviewer": "Nafisha",
        "reviewed_on": "2026-11-28",
        "amending_pdf_sha256": "c" * 64,
    }
    write_map(editions_corpus, stale)
    result = await hybrid_search(QUESTION, top_k=1)
    assert [item.applicability for item in result.evidence] == ["unresolved", "unresolved"]
    assert {"edition_version_mismatch", "edition_unresolved"} <= set(result.diagnostic_codes)


@pytest.mark.asyncio
async def test_an_unreadable_partner_is_not_disclosed(editions_corpus):
    write_map(editions_corpus, RELATION)
    result = await hybrid_search(QUESTION, top_k=1, document_ids=frozenset({"ORIG"}))
    [original] = result.evidence
    assert original.applicability == "unresolved" and original.editions == []
    assert "edition_partner_restricted" in result.diagnostic_codes


@pytest.mark.asyncio
async def test_section_continues_from_the_previous_page(editions_corpus):
    result = await hybrid_search("কর্মকালীন উচ্চশিক্ষা", top_k=1, document_id="ORIG")
    [item] = result.evidence
    assert item.page == 2 and item.section == "৭.২ উচ্চশিক্ষার ক্ষেত্রে"
    assert item.applicability == "no_mapping" and "edition_map_sha256" not in result.versions


@pytest.mark.asyncio
async def test_map_or_annotation_failure_keeps_the_evidence(editions_corpus, monkeypatch):
    editions_corpus.write_text("broken,header\n", encoding="utf-8")
    result = await hybrid_search(QUESTION, top_k=1)
    assert [item.chunk_id for item in result.evidence] == ["ORIG-1"]
    assert "edition_map_unavailable" in result.diagnostic_codes

    def explode(*args, **kwargs):
        raise RuntimeError("annotation bug")

    monkeypatch.setattr(editions, "annotate", explode)
    result = await hybrid_search(QUESTION, top_k=1)
    [item] = result.evidence
    assert item.chunk_id == "ORIG-1" and item.quote is None and item.section is None
    assert "evidence_annotation_failed" in result.diagnostic_codes
    assert retriever.RETRIEVAL_VERSION == result.versions["retrieval"]
