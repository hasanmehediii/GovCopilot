"""Evaluation must reject missing labels and must not hide failed requests in metrics."""

import json

import httpx
import pytest
from pydantic import ValidationError

from eval.run import GoldenCase, evaluate_case, load_cases, summarize, validate_lock


def test_golden_set_requires_nonempty_unique_consistent_cases(tmp_path):
    path = tmp_path / "questions.jsonl"
    path.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="empty"):
        load_cases(path)
    with pytest.raises(ValidationError):
        GoldenCase(id="bad", question="checklist", answerable=True)
    with pytest.raises(ValidationError):
        GoldenCase(
            id="bad",
            question="checklist",
            document_id="A",
            answerable=True,
            expected_pages=[{"document_id": "B", "page": 1}],
        )
    case = {"id": "one", "question": "unknown", "answerable": False}
    path.write_text(json.dumps(case) + "\n" + json.dumps(case), encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate"):
        load_cases(path)


def test_corpus_lock_rejects_changed_review_or_missing_page():
    case = GoldenCase(
        id="one",
        question="checklist",
        answerable=True,
        expected_pages=[{"document_id": "A", "page": 2}],
    )
    actual = {"A": {"pdf_sha256": "a" * 64, "reviewed_text_sha256": None, "indexed_pages": [1]}}
    with pytest.raises(ValueError, match="labelled source page"):
        validate_lock(actual, actual, [case])
    with pytest.raises(ValueError, match="differs from lock"):
        validate_lock({"A": {**actual["A"], "reviewed_text_sha256": "b" * 64}}, actual, [])


@pytest.mark.asyncio
async def test_failed_requests_stay_in_recall_and_abstention_denominators():
    positive = GoldenCase(
        id="one",
        question="checklist",
        answerable=True,
        expected_pages=[{"document_id": "A", "page": 1}],
    )
    negative = GoldenCase(id="two", question="unknown", answerable=False)
    async with httpx.AsyncClient(
        base_url="http://test",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(503, json={"error": "unavailable"}),
        ),
    ) as client:
        results = [await evaluate_case(client, case, "answers") for case in [positive, negative]]
    report = summarize(results, "answers")
    assert report["failures"] == 2
    assert report["mean_expected_page_recall_at_k"] == 0
    assert report["correct_abstention_rate"] == 0


@pytest.mark.asyncio
async def test_grounded_without_valid_citations_is_a_failure():
    case = GoldenCase(id="one", question="checklist", answerable=False)
    async with httpx.AsyncClient(
        base_url="http://test",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={
                    "answer": "Unsupported synthetic answer",
                    "status": "grounded",
                    "language": "en",
                    "citations": [],
                    "evidence": [],
                },
            ),
        ),
    ) as client:
        result = await evaluate_case(client, case, "answers")
    assert result["error"] == "citation_integrity_failed"
    assert summarize([result], "answers")["grounded_citation_integrity_rate"] == 0


def test_production_golden_set_is_valid():
    from services.common.config import ROOT

    golden_path = ROOT / "eval/golden_qa.jsonl"
    cases = load_cases(golden_path)
    assert len(cases) >= 30
    answerable = [c for c in cases if c.answerable]
    unanswerable = [c for c in cases if not c.answerable]
    assert len(answerable) >= 20
    assert len(unanswerable) >= 10
