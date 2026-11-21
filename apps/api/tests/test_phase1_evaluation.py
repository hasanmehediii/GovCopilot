import copy
import json
from datetime import UTC, datetime

import pytest

from eval.phase1 import (
    DEFAULT_DATASET,
    case_hash,
    code_version,
    load_dataset,
    release_check,
    review_status,
    review_template,
)


def dataset_copy(tmp_path):
    manifest = json.loads(DEFAULT_DATASET.read_text(encoding="utf-8"))
    for name in ("cases_file", "corpus_file"):
        (tmp_path / manifest[name]).write_bytes(
            (DEFAULT_DATASET.parent / manifest[name]).read_bytes()
        )
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path, manifest


def test_bilingual_dataset_covers_all_sources_and_keeps_amendments_together():
    manifest, cases, corpus = load_dataset(DEFAULT_DATASET)
    assert len(cases) == 68 and len(corpus) == 6
    assignments = manifest["assignments"]
    assert {
        assignments[c.id]["split"] for c in cases if c.document_id in {"MOPA-001", "MOPA-002"}
    } == {"test"}
    assert manifest["holdout_status"] != "independent_unseen"


def test_source_review_corrections_remain_ai_only():
    manifest, cases, _ = load_dataset(DEFAULT_DATASET)
    by_id = {case.id: case for case in cases}
    assert [page.page for page in by_id["QA-CAB-008-03"].expected_pages] == [5, 6]
    assert [page.page for page in by_id["P1-MOPA-002-01"].expected_pages] == [3, 4]
    assert all(case.expected_points for case in cases if case.answerable)
    reviewed = json.loads((DEFAULT_DATASET.parent / "reviews.ai.json").read_text(encoding="utf-8"))
    status = review_status(manifest, cases, reviewed)
    assert status["approved"] == 68 and status["human_approved"] == 0
    assert status["label_review_complete"] and not status["human_review_complete"]


def test_hash_bound_dataset_files_use_git_canonical_lf():
    manifest, _, _ = load_dataset(DEFAULT_DATASET)
    for name in [
        manifest["cases_file"],
        manifest["corpus_file"],
        "manifest.json",
        "reviews.pending.json",
    ]:
        assert b"\r\n" not in (DEFAULT_DATASET.parent / name).read_bytes()


def test_dataset_content_mutation_invalidates_version(tmp_path):
    path, manifest = dataset_copy(tmp_path)
    with (tmp_path / manifest["cases_file"]).open("a", encoding="utf-8") as stream:
        stream.write("\n")
    with pytest.raises(ValueError, match="cases changed"):
        load_dataset(path)


def test_amendment_family_leakage_is_rejected(tmp_path):
    path, manifest = dataset_copy(tmp_path)
    manifest["assignments"]["P1-MOPA-002-01"]["split"] = "dev"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="family leaks"):
        load_dataset(path)


def test_ai_review_is_recorded_without_becoming_human_approval():
    manifest, cases, _ = load_dataset(DEFAULT_DATASET)
    review = review_template(manifest, cases)
    for row in review["label_reviews"]:
        row.update(
            decision="approved",
            reviewer_kind="ai",
            reviewer_id="test-review-agent",
            reviewed_at=datetime.now(UTC).isoformat(),
        )
    status = review_status(manifest, cases, review)
    assert status["label_review_complete"] and not status["human_review_complete"]
    review["label_reviews"][0]["case_sha256"] = "changed"
    assert not review_status(manifest, cases, review)["label_review_complete"]


def test_source_provenance_does_not_require_git_in_runtime_image(monkeypatch):
    import eval.phase1 as phase1

    def unavailable(*args, **kwargs):
        raise FileNotFoundError("git")

    monkeypatch.setattr(phase1.subprocess, "run", unavailable)
    version = code_version()
    assert version["git_commit"] == "unknown"
    assert len(version["runtime_source_sha256"]) == 64


def test_release_gate_reports_real_missing_evidence():
    manifest, cases, _ = load_dataset(DEFAULT_DATASET)
    review = review_template(manifest, cases)
    report = {
        "dataset_sha256": manifest["cases_sha256"],
        "corpus_sha256": manifest["corpus_sha256"],
        "split": "all",
        "variants": {},
    }
    result = release_check(manifest, cases, review, report)
    assert not result["release_approved"]
    assert "human_label_review_pending" in result["blockers"]
    assert "independent_holdout_pending" in result["blockers"]
    assert "hybrid_benchmark_pending" in result["blockers"]


@pytest.fixture
def release_evidence():
    # This is synthetic test data only, never written into the real reviews.
    manifest, all_cases, corpus = load_dataset(DEFAULT_DATASET)
    manifest = copy.deepcopy(manifest)
    manifest["holdout_status"] = "independent_unseen"
    cases = [all_cases[0], next(case for case in all_cases if not case.answerable)]
    review = review_template(manifest, cases)
    for record in review["label_reviews"]:
        record.update(
            decision="approved",
            reviewer_kind="human",
            reviewer_id="synthetic-reviewer",
            reviewed_at=datetime.now(UTC).isoformat(),
        )
    rows = [
        {
            "id": case.id,
            "status": "grounded" if case.answerable else "not_found",
            "citations_valid": True if case.answerable else None,
            "error": None,
            "versions": {
                **{key: code_version()[key]
                   for key in ("runtime_source_sha256", "dependency_lock_sha256")},
                "answer_provider": "ollama", "answer_model": "synthetic",
                "answer_model_revision": "sha256:" + "d" * 64,
                "prompt_sha256": "synthetic-prompt",
            },
        }
        for case in cases
    ]
    answers = {
        "mode": "answers",
        "configuration": {
            **{key: code_version()[key]
               for key in ("runtime_source_sha256", "dependency_lock_sha256")},
            "answer_provider": "ollama", "answer_model": "synthetic",
            "answer_model_revision": "sha256:" + "d" * 64,
            "prompt_sha256": "synthetic-prompt",
            "embeddings_enabled": False, "reranker_enabled": False,
        },
        "corpus": corpus,
        "corpus_content_sha256": "c" * 64,
        "golden_set_sha256": manifest["cases_sha256"],
        "metrics": {"failures": 0, "false_confident_answer_rate": 0},
        "results": rows,
    }
    review["answer_report_sha256"] = "synthetic-report-hash"
    from services.rag.provenance import digest_text

    review["answer_reviews"] = [
        {
            "case_id": row["id"],
            "result_sha256": digest_text(json.dumps(row, sort_keys=True)),
            "reviewer_kind": "human",
            "reviewer_id": "synthetic-reviewer",
            "decision": "approved",
            "reviewed_at": datetime.now(UTC).isoformat(),
        }
        for row in rows
    ]
    report = {
        "dataset_sha256": manifest["cases_sha256"],
        "corpus_sha256": manifest["corpus_sha256"],
        "corpus_content_sha256": "c" * 64,
        "split": "all",
        "versions": code_version(),
        "variants": {
            name: {
                "eligible_for_comparison": True,
                "metrics": {
                    "mean_page_recall_at_k": 1.0,
                    "recall_by_language": {"bn": 1.0, "en": 1.0},
                },
                "metrics_by_split": {
                    "test": {"failures": 0, "recall_by_language": {"bn": 1.0, "en": 1.0}}
                },
            }
            for name in ("lexical", "hybrid", "hybrid_rerank")
        },
    }
    return manifest, cases, review, report, answers, "synthetic-report-hash"


def test_gate_can_accept_complete_synthetic_review_evidence(release_evidence):
    manifest, cases, review, report, answers, answer_hash = release_evidence
    assert release_check(*release_evidence)[
        "release_approved"
    ]
    assert case_hash(cases[0]) == review["label_reviews"][0]["case_sha256"]
    report["variants"]["lexical"]["metrics_by_split"]["test"]["recall_by_language"]["en"] = 0.1
    assert (
        "heldout_retrieval_target_not_met"
        in release_check(manifest, cases, review, report, answers, answer_hash)[
            "blockers"
        ]
    )


@pytest.mark.parametrize("kind", ["retrieval", "answers", "answer_row", "dependencies"])
def test_stale_code_cannot_pass_release_gate(release_evidence, kind):
    _, _, _, report, answers, _ = release_evidence
    if kind == "retrieval":
        report["versions"]["source_sha256"] = "old-code"
        blocker = "benchmark_code_version_mismatch"
    elif kind == "answers":
        answers["configuration"]["runtime_source_sha256"] = "old-code"
        blocker = "answer_code_version_mismatch"
    else:
        key = "dependency_lock_sha256" if kind == "dependencies" else "runtime_source_sha256"
        answers["results"][0]["versions"][key] = "old-code"
        blocker = "answer_code_version_mismatch"
    assert blocker in release_check(*release_evidence)["blockers"]


@pytest.mark.parametrize("value", ["yesterday", "2026-01-01", None, "2099-01-01T00:00:00Z"])
def test_invalid_answer_review_timestamp_blocks_release(release_evidence, value):
    release_evidence[2]["answer_reviews"][0]["reviewed_at"] = value
    assert "human_answer_review_pending" in release_check(*release_evidence)["blockers"]


@pytest.mark.parametrize("value", [float("nan"), float("inf"), True, 1.1, "1"])
def test_invalid_retrieval_metrics_cannot_pass_release(release_evidence, value):
    release_evidence[3]["variants"]["lexical"]["metrics"]["mean_page_recall_at_k"] = value
    assert "selected_retrieval_target_not_met" in release_check(*release_evidence)["blockers"]


def test_false_confident_result_cannot_hide_behind_summary(release_evidence):
    from services.rag.provenance import digest_text

    _, _, review, _, answers, _ = release_evidence
    row = answers["results"][1]
    row.update(status="grounded", citations_valid=True)
    review["answer_reviews"][1]["result_sha256"] = digest_text(json.dumps(row, sort_keys=True))
    assert answers["metrics"]["false_confident_answer_rate"] == 0
    assert "false_confident_answer_limit_exceeded" in release_check(*release_evidence)["blockers"]


@pytest.mark.parametrize("kind", ["corpus", "chunks", "model", "prompt", "retrieval"])
def test_mixed_benchmark_provenance_never_passes(release_evidence, kind):
    answers = release_evidence[4]
    if kind == "corpus":
        answers["corpus"] = {}
        blocker = "answer_corpus_version_mismatch"
    elif kind == "chunks":
        answers["corpus_content_sha256"] = "different-text"
        blocker = "answer_corpus_version_mismatch"
    elif kind in {"model", "prompt"}:
        key = "answer_model_revision" if kind == "model" else "prompt_sha256"
        answers["results"][0]["versions"][key] = "different-version"
        blocker = "answer_model_prompt_version_mismatch"
    else:
        answers["configuration"]["reranker_enabled"] = True
        blocker = "answer_retrieval_configuration_mismatch"
    assert blocker in release_check(*release_evidence)["blockers"]


@pytest.mark.asyncio
async def test_source_change_during_comparison_discards_metrics(monkeypatch):
    import eval.phase1 as runner
    from services.common.contracts import SearchResult

    versions = iter([
        {"source_sha256": "before", "dependency_lock_sha256": "same"},
        {"source_sha256": "after", "dependency_lock_sha256": "same"},
    ])
    monkeypatch.setattr(runner, "code_version", lambda: next(versions))
    monkeypatch.setattr(runner, "validate_database", lambda corpus: "same-corpus")
    monkeypatch.setattr(runner, "active_index", lambda: None)

    async def search(*args):
        return SearchResult(evidence=[])

    monkeypatch.setattr(runner, "hybrid_search", search)
    with pytest.raises(ValueError, match="Source code changed"):
        await runner.benchmark(DEFAULT_DATASET, ["lexical"], "dev")


def test_reranker_fallback_cannot_claim_the_measured_candidate(release_evidence):
    from services.rag.provenance import digest_text

    _, _, review, report, answers, _ = release_evidence
    review["recommended_variant"] = "hybrid_rerank"
    report["embedding_index"] = {"id": "synthetic-index"}
    report["embedding_configuration"] = {
        "backend": "synthetic", "model": "embedding", "revision": "revision",
        "dimensions": 2, "max_tokens": 256,
    }
    report["reranker_configuration"] = {
        "model": "reranker", "revision": "revision", "max_tokens": 256, "candidate_k": 10,
    }
    answers["configuration"].update(
        embeddings_enabled=True, reranker_enabled=True, embedding_index_id="synthetic-index",
        embedding_backend="synthetic", embedding_model="embedding",
        embedding_model_revision="revision", embedding_dimensions=2, embedding_max_tokens=256,
        reranker_model="reranker", reranker_revision="revision", reranker_max_tokens=256,
        retrieval_candidate_k=10,
    )
    for row, record in zip(answers["results"], review["answer_reviews"], strict=True):
        row["evidence_pages"] = [["synthetic", 1]]
        row["versions"].update(embedding_index="synthetic-index", reranker="reranker@revision")
        record["result_sha256"] = digest_text(json.dumps(row, sort_keys=True))
    assert release_check(*release_evidence)["release_approved"]
    del answers["results"][0]["versions"]["reranker"]
    review["answer_reviews"][0]["result_sha256"] = digest_text(
        json.dumps(answers["results"][0], sort_keys=True)
    )
    assert "answer_retrieval_configuration_mismatch" in release_check(*release_evidence)["blockers"]
