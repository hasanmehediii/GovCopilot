"""Evaluation must reject missing labels and must not hide failed requests in metrics."""

import json
from types import SimpleNamespace

import httpx
import pytest
from pydantic import ValidationError

from eval.run import GoldenCase, evaluate_case, evaluate_cases, load_cases, summarize, validate_lock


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


@pytest.mark.asyncio
@pytest.mark.parametrize("code", ["model_rate_limited", "model_authentication_failed"])
async def test_provider_limit_stops_requests_and_retains_unexecuted_cases(monkeypatch, code):
    import eval.run as runner

    calls = []

    async def limited(client, case, mode):
        calls.append(case.id)
        return {"id": case.id, "answerable": False, "status": "model_unavailable",
                "error": "model_unavailable", "diagnostic_codes": [code], "duration_ms": 0}

    monkeypatch.setattr(runner, "evaluate_case", limited)
    cases = [GoldenCase(id=str(i), question="unsupported", answerable=False) for i in range(3)]
    rows = await evaluate_cases(None, cases, "answers")
    assert calls == ["0"] and len(rows) == 3
    assert rows[1]["status"] == "not_run" and rows[2]["executed"] is False
    metrics = summarize(rows, "answers")
    assert metrics["failures"] == 3 and metrics["not_run_cases"] == 2
    assert metrics["correct_abstention_rate"] == 0


@pytest.mark.asyncio
async def test_answer_request_budget_is_enforced(monkeypatch):
    import eval.run as runner

    calls = []

    async def answer(client, case, mode):
        calls.append(case.id)
        return {"diagnostic_codes": []}

    monkeypatch.setattr(runner, "evaluate_case", answer)
    cases = [GoldenCase(id=str(i), question="unsupported", answerable=False) for i in range(3)]
    rows = await evaluate_cases(None, cases, "answers", max_answer_requests=1)
    assert calls == ["0"]
    assert rows[1]["diagnostic_codes"] == ["evaluation_request_budget_exhausted"]


@pytest.mark.asyncio
async def test_gateway_rate_limit_also_stops_the_benchmark():
    calls = []

    def limited(request):
        calls.append(request.url.path)
        return httpx.Response(429, json={"error": "limited"})

    cases = [GoldenCase(id=str(i), question="unsupported", answerable=False) for i in range(2)]
    async with httpx.AsyncClient(
        base_url="http://test", transport=httpx.MockTransport(limited)
    ) as client:
        rows = await evaluate_cases(client, cases, "answers")
    assert len(calls) == 1 and rows[0]["diagnostic_codes"] == ["api_rate_limited"]
    assert rows[1]["executed"] is False


@pytest.mark.asyncio
async def test_answer_benchmark_cannot_call_the_application_server(monkeypatch, tmp_path):
    import eval.run as runner

    questions = tmp_path / "cases.jsonl"
    questions.write_text(json.dumps({"id": "one", "question": "unsupported", "answerable": False}))
    lock = tmp_path / "corpus.json"
    lock.write_text("{}")

    async def snapshot(client):
        return {}

    monkeypatch.setattr(runner, "corpus_snapshot", snapshot)
    calls = []

    def application(request):
        calls.append(request.url.path)
        return httpx.Response(200, json={"dependencies": {"mcp": {"configuration": {
            "answer_provider": "groq", "evaluation_isolated": False,
        }}}})

    args = SimpleNamespace(command="evaluate", mode="answers", api_url="http://test",
                           questions=questions, corpus_lock=lock)
    with pytest.raises(ValueError, match="isolated evaluation"):
        await runner.run(args, transport=httpx.MockTransport(application))
    assert calls == ["/api/health"]


@pytest.mark.asyncio
async def test_checkpoint_survives_interruption_and_preserves_failed_prefix(monkeypatch, tmp_path):
    import eval.run as runner

    cases = [GoldenCase(id=str(i), question="unsupported", answerable=False) for i in range(3)]
    path = tmp_path / "progress.json"
    binding = {"configuration": {"model": "pinned"}, "corpus": {"hash": "a"}}
    calls = []

    async def interrupted(client, case, mode):
        calls.append(case.id)
        if case.id == "1":
            raise KeyboardInterrupt()
        return {**runner.skipped_case(case, "model_timeout"), "executed": True,
                "status": "model_unavailable", "error": "model_unavailable"}

    def checkpoint(rows):
        runner.write_checkpoint(path, {**binding, "results": rows + [
            runner.skipped_case(case, "evaluation_in_progress") for case in cases[len(rows):]
        ]})

    monkeypatch.setattr(runner, "evaluate_case", interrupted)
    with pytest.raises(KeyboardInterrupt):
        await runner.evaluate_cases(None, cases, "answers", checkpoint=checkpoint)
    previous = json.loads(path.read_text())
    completed = runner.resume_rows(previous, binding, cases)
    assert len(completed) == 1 and completed[0]["error"] == "model_unavailable"

    async def success(client, case, mode):
        calls.append(case.id)
        return {**runner.skipped_case(case, "none"), "executed": True, "status": "not_found",
                "error": None, "diagnostic_codes": []}

    monkeypatch.setattr(runner, "evaluate_case", success)
    rows = await runner.evaluate_cases(None, cases, "answers", completed=completed,
                                       max_answer_requests=2)
    assert calls == ["0", "1", "1"]  # Interrupted request had no completed response.
    assert rows[0] == completed[0] and rows[2]["executed"] is False
    assert runner.summarize(rows, "answers")["failures"] == 2
    with pytest.raises(ValueError, match="changed"):
        runner.resume_rows(previous, {**binding, "corpus": {"hash": "b"}}, cases)
    with pytest.raises(ValueError, match="metadata"):
        runner.resume_rows(
            {**previous, "results": list(reversed(previous["results"]))}, binding, cases
        )


def test_resume_rejects_completed_rows_after_an_unrun_case():
    from eval.run import resume_rows, skipped_case

    cases = [GoldenCase(id=str(i), question="unsupported", answerable=False) for i in range(2)]
    rows = [skipped_case(case, "stopped") for case in cases]
    rows[1]["executed"] = True
    with pytest.raises(ValueError, match="prefix"):
        resume_rows({"results": rows}, {}, cases)
