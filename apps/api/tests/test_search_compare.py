"""Lexical vs hybrid vs reranked search comparison (WORK_ALLOCATION.md, Sojib item 2)."""

import json
import os

import pytest

from eval import search_compare
from services.common.config import get_settings
from services.common.contracts import Evidence, SearchResult
from services.rag import retriever

CASES = [
    {"id": "Q1", "question": "training allowance", "language": "en", "answerable": True,
     "expected_pages": [{"document_id": "D1", "page": 2}], "top_k": 5},
    {"id": "Q2", "question": "leave rules", "language": "en", "answerable": True,
     "expected_pages": [{"document_id": "D1", "page": 9}], "top_k": 5},
    {"id": "Q3", "question": "weather", "language": "en", "answerable": False, "top_k": 5},
]


def item(page, methods=("lexical",), score=0.01, chunk=None):
    return Evidence(
        chunk_id=chunk or f"C{page}", document_id="D1", title="Synthetic", agency="Test",
        page=page, text=f"Passage on page {page}.", official_url="https://example.gov.bd/a.pdf",
        score=score, retrieval_methods=list(methods),
    )


def agreed():
    """Rank 1 in both lexical and dense search."""
    return [item(2, ("lexical", "dense"), 2 / 61), item(3)]


def test_first_stage_agreement_needs_both_methods_at_rank_one():
    assert retriever.first_stage_agrees(agreed())
    assert not retriever.first_stage_agrees([item(2, ("lexical", "dense"), 1 / 61 + 1 / 62)])
    assert not retriever.first_stage_agrees([item(2, ("lexical",), 2 / 61)])
    assert not retriever.first_stage_agrees([])


@pytest.mark.parametrize("policy, first, reranked", [
    ("always", agreed, True),
    ("selective", agreed, False),
    ("selective", lambda: [item(3), item(2, ("dense",))], True),
])
async def test_selective_policy_skips_the_reranker_only_on_agreement(
    monkeypatch, policy, first, reranked
):
    settings = get_settings()
    settings.enable_reranker, settings.reranker_policy = True, policy
    settings.enable_embeddings = False
    calls = []
    monkeypatch.setattr(retriever, "retrieve", lambda *args, **kw: first())

    def rerank(query, items):
        calls.append(query)
        return list(reversed(items))

    monkeypatch.setattr(retriever, "rerank", rerank)
    result = await retriever.hybrid_search("training")
    assert bool(calls) is reranked and ("reranker" in result.versions) is reranked
    assert ("rerank_skipped_agreement" in result.diagnostic_codes) is (not reranked)
    assert ("reranker_policy" in result.versions) is (policy == "selective")
    assert not result.warnings


async def test_always_policy_never_consults_agreement(monkeypatch):
    """The default keeps the pre-policy path: rerank, no policy key, no skip code."""
    settings = get_settings()
    settings.enable_reranker, settings.reranker_policy = True, "always"
    settings.enable_embeddings = False
    monkeypatch.setattr(retriever, "retrieve", lambda *args, **kw: agreed())
    monkeypatch.setattr(retriever, "rerank", lambda query, items: list(reversed(items)))

    def consulted(evidence):
        raise AssertionError("always must not check first-stage agreement")

    monkeypatch.setattr(retriever, "first_stage_agrees", consulted)
    result = await retriever.hybrid_search("training")
    assert [item.page for item in result.evidence] == [3, 2]
    assert "reranker_policy" not in result.versions and "reranker" in result.versions
    assert not any(code.startswith("rerank") for code in result.diagnostic_codes)


@pytest.fixture
def cases(tmp_path):
    path = tmp_path / "cases.jsonl"
    path.write_text("".join(json.dumps(case) + "\n" for case in CASES), encoding="utf-8")
    return search_compare.load_cases(path)


def fake_search(monkeypatch, answer):
    seen = []

    async def search(query, top_k, document_id=None):
        settings = get_settings()
        seen.append((settings.enable_embeddings, settings.enable_reranker))
        return answer(query, settings)

    monkeypatch.setattr(retriever, "hybrid_search", search)
    return seen


async def test_scores_rank_of_first_expected_page(monkeypatch, cases):
    pages = {"training allowance": [3, 2], "leave rules": [4, 5], "weather": [7]}
    fake_search(monkeypatch, lambda query, settings: SearchResult(
        evidence=[item(page) for page in pages[query]], mode="lexical"))
    report = await search_compare.run_mode("lexical", cases, 5)
    assert report["status"] == "ok" and report["case_count"] == 3
    assert report["hit_at_1"] == {"count": 0, "of": 2, "rate": 0.0}
    assert report["hit_at_k"] == {"count": 1, "of": 2, "rate": 0.5}
    assert report["mrr"] == 0.25 and report["mean_page_recall"] == 0.5
    q1, q2, q3 = report["cases"]
    assert q1["first_hit_rank"] == 2 and q2["first_hit_rank"] is None
    assert q3["evidence_returned"] == 1 and "first_hit_rank" not in q3


async def test_modes_set_flags_and_restore_the_environment(monkeypatch, cases):
    monkeypatch.setenv("ENABLE_EMBEDDINGS", "false")
    monkeypatch.delenv("RERANKER_POLICY", raising=False)
    seen = fake_search(monkeypatch, lambda query, settings: SearchResult(
        evidence=[item(2)], mode="hybrid",
        versions={"reranker": "m@1"} if settings.enable_reranker else {}))
    report = await search_compare.run_mode("selective", cases, 5)
    assert set(seen) == {(True, True)} and report["reranked_count"] == 3
    assert os.environ["ENABLE_EMBEDDINGS"] == "false" and "RERANKER_POLICY" not in os.environ
    assert get_settings().enable_embeddings is False


async def test_a_mode_without_its_models_is_unrun_not_lexical(monkeypatch, cases):
    fake_search(monkeypatch, lambda query, settings: SearchResult(
        evidence=[item(2)], mode="lexical", diagnostic_codes=["embedding_index_unavailable"]))
    report = await search_compare.run_mode("hybrid", cases, 5)
    assert report["status"] == "unrun" and report["degraded_reasons"] == [
        "embeddings_unavailable"]
    assert report["hit_at_1"]["of"] == 0 and report["mrr"] is None

    fake_search(monkeypatch, lambda query, settings: SearchResult(
        evidence=[item(2)], mode="hybrid",
        diagnostic_codes=["reranker_timeout"] if query == "leave rules" else []))
    report = await search_compare.run_mode("rerank", cases, 5)
    assert report["status"] == "degraded" and report["degraded_count"] == 1
    assert report["hit_at_1"] == {"count": 1, "of": 1, "rate": 1.0}


def test_table_shows_counts_beside_rates():
    summary = search_compare.summarize([
        {"answerable": True, "degraded": None, "latency_ms": 9.0, "reranked": False,
         "hit_at_1": True, "hit_at_k": True, "reciprocal_rank": 1.0, "page_recall": 1.0},
    ])
    text = search_compare.table({"modes": [{"mode": "lexical", **summary}]})
    assert "| lexical | ok | 1/1 | 1/1 | 1.0 | 0 | 9.0 | – / – |" in text
