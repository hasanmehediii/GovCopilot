"""Inference path comparison (WORK_ALLOCATION.md, Sojib item 4); models are faked."""

import hashlib
import os

import pytest
from sqlalchemy.orm import Session

from eval import inference_compare as compare
from eval.run import GoldenCase
from services.common.config import get_settings
from services.common.contracts import AskResponse, Citation
from services.common.database import get_engine
from services.common.models import Chunk, Document
from services.rag import generator

PAGE_2 = "ভাতার দাবি ৩০ দিনের মধ্যে দাখিল করিতে হইবে। তবে, অনুমোদন সাপেক্ষে ১৫ দিন বাড়ানো যাইবে।"


@pytest.fixture
def corpus(database, monkeypatch):
    monkeypatch.setenv("ENABLE_EMBEDDINGS", "false")
    get_settings.cache_clear()
    with Session(get_engine()) as session, session.begin():
        for doc in ("PUB", "SECRET"):
            session.add(Document(id=doc, title=doc, agency="t", official_url="about:blank",
                                 sha256=doc[0] * 64, local_filename="x.pdf"))
        session.flush()
        for doc, page, text in [("PUB", 1, "সংজ্ঞা ও প্রয়োগ।"), ("PUB", 2, PAGE_2),
                                ("SECRET", 1, "ভাতার দাবি গোপন নির্দেশনা।")]:
            session.add(Chunk(id=hashlib.sha256(f"{doc}{page}".encode()).hexdigest(),
                              document_id=doc, page=page, text=text))


def case(**extra):
    return GoldenCase.model_validate({
        "id": "Q1", "question": "ভাতার দাবি কত দিনের মধ্যে?", "language": "bn",
        "answerable": True, "expected_pages": [{"document_id": "PUB", "page": 2}], **extra,
    })


def fake_answer(monkeypatch, quote=PAGE_2, status="grounded", codes=()):
    seen = []

    async def generate(question, language, search, *, external_allowed=True):
        seen.append({"provider": get_settings().answer_provider,
                     "external_allowed": external_allowed,
                     "pages": [(item.document_id, item.page) for item in search.evidence]})
        cited = [item for item in search.evidence if item.page == 2 and item.document_id == "PUB"]
        citations = [Citation(chunk_id=item.chunk_id, title=item.title, page=item.page,
                              quote=quote, official_url=item.official_url)
                     for item in cited] if status == "grounded" else []
        return AskResponse(answer=quote, status=status, language=language, citations=citations,
                           evidence=search.evidence, diagnostic_codes=list(codes),
                           versions={"answer_model": "fake"})

    monkeypatch.setattr(generator, "generate_answer", generate)
    return seen


def test_oracle_context_supplies_exactly_the_expected_page(corpus):
    result = compare.oracle_evidence(case())
    assert [(item.document_id, item.page) for item in result.evidence] == [("PUB", 2)]


def test_only_questions_on_public_documents_are_eligible():
    secret = case(id="Q2", expected_pages=[{"document_id": "SECRET", "page": 1}])
    unanswerable = GoldenCase.model_validate({
        "id": "Q3", "question": "নৌকা বাইচ?", "language": "bn", "answerable": False})
    assert [item.id for item in compare.eligible(
        [case(), secret, unanswerable], frozenset({"PUB"}))] == ["Q1"]


async def test_accepted_needs_a_grounded_citation_on_the_expected_page(corpus, monkeypatch):
    seen = fake_answer(monkeypatch)
    row = await compare.run_case(case(), "oracle", "groq", 5, frozenset({"PUB"}))
    assert row["accepted"] is True and row["missed_exception"] is False
    assert row["time_to_validated_ms"] >= row["time_to_first_evidence_ms"]
    assert seen[0]["external_allowed"] is True


async def test_dropping_the_exception_is_counted(corpus, monkeypatch):
    fake_answer(monkeypatch, quote="ভাতার দাবি ৩০ দিনের মধ্যে দাখিল করিতে হইবে।")
    row = await compare.run_case(case(), "oracle", "ollama", 5, frozenset({"PUB"}))
    assert row["accepted"] is True and row["missed_exception"] is True


async def test_non_public_retrieved_evidence_never_goes_to_a_hosted_model(corpus, monkeypatch):
    seen = fake_answer(monkeypatch)
    await compare.run_case(case(), "retrieved", "groq", 5, frozenset({"PUB"}))
    assert ("SECRET", 1) in seen[0]["pages"] and seen[0]["external_allowed"] is False


async def test_timeouts_and_passage_only_rows(corpus, monkeypatch):
    fake_answer(monkeypatch, status="model_unavailable", codes=["model_timeout"])
    row = await compare.run_case(case(), "oracle", "ollama", 5, frozenset({"PUB"}))
    assert row["timeout"] and row["accepted"] is False and row["time_to_validated_ms"] is None
    passage = await compare.run_case(case(), "retrieved", "passage", 5, frozenset({"PUB"}))
    assert passage["status"] == "passages_only" and passage["expected_page_in_evidence"]


async def test_each_path_sets_its_provider_and_restores_the_environment(corpus, monkeypatch):
    monkeypatch.setenv("ANSWER_PROVIDER", "ollama")
    seen = fake_answer(monkeypatch)
    report = await compare.compare([case()], ["groq"], 5, {}, frozenset({"PUB"}))
    assert {item["provider"] for item in seen} == {"groq"}
    assert [item["context"] for item in report["results"]] == ["oracle", "retrieved"]
    assert os.environ["ANSWER_PROVIDER"] == "ollama" and "ENABLE_ANSWER_GENERATION" not in (
        os.environ)


def test_cost_per_accepted_answer():
    rows = [
        {"accepted": True, "missed_exception": None, "timeout": False, "status": "grounded",
         "generation_ms": 1_800_000.0, "time_to_validated_ms": 10.0,
         "time_to_first_evidence_ms": 1.0, "estimated_input_tokens": 1_000_000,
         "estimated_output_tokens": 0, "expected_page_in_evidence": True},
        {"accepted": False, "missed_exception": None, "timeout": True,
         "status": "model_unavailable",
         "generation_ms": 1_800_000.0, "time_to_validated_ms": None,
         "time_to_first_evidence_ms": 1.0, "estimated_input_tokens": 1_000_000,
         "estimated_output_tokens": 0, "expected_page_in_evidence": True},
    ]
    local = compare.summarize(rows, "ollama", {"gpu_hour_usd": 0.8})
    assert local["cost_usd"] == 0.8 and local["cost_per_accepted_usd"] == 0.8
    assert local["accepted"] == 1 and local["timeouts"] == 1
    hosted = compare.summarize(rows, "groq", {"groq_input": 0.25})
    assert hosted["cost_per_accepted_usd"] == 0.5
    assert compare.summarize(rows, "groq", {})["cost_per_accepted_usd"] is None
