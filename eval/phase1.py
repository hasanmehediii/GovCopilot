"""Versioned bilingual datasets, grouped splits, candidate comparisons and review gates.

This runner reads an explicitly selected database. It never migrates, indexes,
activates a candidate, changes .env, or calls an answer model during retrieval tests.
"""

import argparse
import asyncio
import hashlib
import json
import math
import os
import platform
import statistics
import subprocess
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from eval.run import load_cases
from services.common.config import ROOT, get_settings
from services.common.database import get_engine
from services.common.models import Document
from services.rag.indexes import active_index, corpus_fingerprint
from services.rag.provenance import (
    PIPELINE_VERSION,
    RUNTIME_PATHS,
    digest_text,
    runtime_source_sha256,
)
from services.rag.retriever import hybrid_search

DEFAULT_DATASET = ROOT / "eval/datasets/phase1-v3/manifest.json"
VARIANTS = {"lexical": (False, False), "hybrid": (True, False), "hybrid_rerank": (True, True)}


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def case_hash(case) -> str:
    return digest_text(json.dumps(case.model_dump(), sort_keys=True, ensure_ascii=False))


def load_dataset(path: Path) -> tuple[dict, list, dict]:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("source_register_sha256") and manifest["source_register_sha256"] != file_hash(
        ROOT / "data/source_register.csv"
    ):
        raise ValueError("Source approvals changed; version and review the dataset again.")
    cases_file = (path.parent / manifest["cases_file"]).resolve()
    corpus_file = (path.parent / manifest["corpus_file"]).resolve()
    if not all(p.is_relative_to(path.parent.resolve()) for p in [cases_file, corpus_file]):
        raise ValueError("Dataset members must stay in the dataset directory.")
    if file_hash(cases_file) != manifest["cases_sha256"]:
        raise ValueError("Dataset cases changed; create a new manifest and reviews.")
    if file_hash(corpus_file) != manifest["corpus_sha256"]:
        raise ValueError("Dataset corpus lock changed.")
    cases = load_cases(cases_file)
    corpus = json.loads(corpus_file.read_text(encoding="utf-8"))
    assignments = manifest["assignments"]
    if set(assignments) != {case.id for case in cases}:
        raise ValueError("Every case must have exactly one split assignment.")
    families = manifest["document_families"]
    family_splits = defaultdict(set)
    question_splits = defaultdict(set)
    coverage = defaultdict(set)
    negatives = defaultdict(set)
    for case in cases:
        assignment = assignments[case.id]
        split = assignment["split"]
        if split not in {"dev", "validation", "test"}:
            raise ValueError("Invalid dataset split.")
        family_splits[assignment["family"]].add(split)
        question_splits[" ".join(case.question.casefold().split())].add(split)
        docs = {page.document_id for page in case.expected_pages}
        if case.document_id:
            docs.add(case.document_id)
        for doc in docs:
            if doc not in corpus or families.get(doc) != assignment["family"]:
                raise ValueError("Case belongs to an incorrect document family.")
        for page in case.expected_pages:
            if page.page not in corpus[page.document_id]["indexed_pages"]:
                raise ValueError("Expected page is absent from the pinned corpus.")
            coverage[page.document_id].add(case.language)
        if not case.answerable and case.document_id:
            negatives[case.document_id].add(case.language)
    if any(len(splits) > 1 for splits in family_splits.values()):
        raise ValueError("Document/amendment family leaks across dataset splits.")
    if any(len(splits) > 1 for splits in question_splits.values()):
        raise ValueError("Duplicate question leaks across dataset splits.")
    if any(coverage[doc] != {"bn", "en"} for doc in corpus):
        raise ValueError("Every approved document needs answerable Bangla and English cases.")
    if any(negatives[doc] != {"bn", "en"} for doc in corpus):
        raise ValueError("Every approved document needs unanswerable Bangla and English cases.")
    return manifest, cases, corpus


def validate_database(corpus: dict) -> str:
    with Session(get_engine()) as session:
        documents = {doc.id: doc for doc in session.scalars(select(Document))}
        if set(documents) != set(corpus):
            raise ValueError("Database documents differ from the dataset corpus.")
        for identity, expected in corpus.items():
            doc = documents[identity]
            if doc.sha256 != expected["pdf_sha256"] or (
                doc.text_sha256 != expected["reviewed_text_sha256"]
            ):
                raise ValueError("Database source bytes differ from the dataset lock.")
        return corpus_fingerprint(session)


def code_version() -> dict:
    paths = [
        *RUNTIME_PATHS,
        "eval/run.py",
        "eval/phase1.py",
        "scripts/phase1_smoke.py",
    ]
    hashes = {
        path: digest_text((ROOT / path).read_text(encoding="utf-8")) for path in paths
    }
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False
        )
        commit = result.stdout.strip() if result.returncode == 0 else "unknown"
        dirty = subprocess.run(
            ["git", "diff", "--quiet", "HEAD", "--", *paths, "uv.lock"],
            cwd=ROOT, capture_output=True, check=False,
        ).returncode
    except OSError:
        # Runtime/test images intentionally omit Git and the .git directory.
        commit = "unknown"
        dirty = None
    return {
        "pipeline": PIPELINE_VERSION,
        "git_commit": commit or "unknown",
        "git_source_dirty": bool(dirty) if dirty in (0, 1) else None,
        "source_sha256": digest_text(json.dumps(hashes, sort_keys=True)),
        "runtime_source_sha256": runtime_source_sha256(),
        "dependency_lock_sha256": file_hash(ROOT / "uv.lock"),
        "files": hashes,
    }


def review_template(manifest: dict, cases: list) -> dict:
    return {
        "dataset_sha256": manifest["cases_sha256"],
        "corpus_sha256": manifest["corpus_sha256"],
        "instructions": "Check original PDF/source page and answerability; record actual reviewer. "
        "AI review and human/domain approval are separate evidence.",
        "label_reviews": [
            {
                "case_id": case.id,
                "case_sha256": case_hash(case),
                "decision": "pending",
                "reviewer_id": "",
                "reviewer_kind": "",
                "reviewed_at": "",
                "notes": "",
            }
            for case in cases
        ],
        "answer_reviews": [],
    }


def valid_review_time(value) -> bool:
    try:
        reviewed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return reviewed.utcoffset() is not None and reviewed <= datetime.now(UTC)
    except (AttributeError, TypeError, ValueError):
        return False


def rate_at_least(value, minimum: float) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and minimum <= value <= 1
    )


def review_status(manifest: dict, cases: list, review: dict) -> dict:
    if review.get("dataset_sha256") != manifest["cases_sha256"] or (
        review.get("corpus_sha256") != manifest["corpus_sha256"]
    ):
        raise ValueError("Review refers to another dataset/corpus.")
    records = review.get("label_reviews", [])
    if len({item["case_id"] for item in records}) != len(records):
        raise ValueError("Duplicate review entries.")
    by_id = {item["case_id"]: item for item in records}
    approved = human = 0
    for case in cases:
        record = by_id.get(case.id, {})
        if record.get("case_sha256") != case_hash(case):
            continue
        if record.get("decision") != "approved" or not record.get("reviewer_id", "").strip():
            continue
        if record.get("reviewer_kind") not in {"human", "ai"}:
            continue
        if not valid_review_time(record.get("reviewed_at")):
            continue
        approved += 1
        human += record["reviewer_kind"] == "human"
    return {
        "cases": len(cases),
        "approved": approved,
        "human_approved": human,
        "label_review_complete": approved == len(cases),
        "human_review_complete": human == len(cases),
    }


def metrics(rows: list[dict]) -> dict:
    answerable = [row for row in rows if row["answerable"]]
    by_language = {}
    for language in ("bn", "en"):
        subset = [row for row in answerable if row["language"] == language]
        by_language[language] = (
            statistics.mean(row["page_recall"] for row in subset) if subset else None
        )
    latency = sorted(row["duration_ms"] for row in rows)
    return {
        "cases": len(rows),
        "failures": sum(row["error"] is not None for row in rows),
        "mean_page_recall_at_k": statistics.mean(row["page_recall"] for row in answerable)
        if answerable
        else None,
        "recall_by_language": by_language,
        "mrr": statistics.mean(row["reciprocal_rank"] for row in answerable)
        if answerable
        else None,
        "latency_p95_ms": latency[max(0, (95 * len(latency) + 99) // 100 - 1)] if latency else None,
        "diagnostic_counts": dict(
            Counter(code for row in rows for code in row["diagnostic_codes"])
        ),
        "note": "Retrieval metrics do not establish answer correctness or abstention quality.",
    }


async def benchmark(path: Path, variants: list[str], split: str) -> dict:
    versions = code_version()
    manifest, cases, corpus = load_dataset(path)
    selected = [
        case
        for case in cases
        if split == "all" or (manifest["assignments"][case.id]["split"] == split)
    ]
    if not selected:
        raise ValueError("The selected split is empty.")
    fingerprint = validate_database(corpus)
    selected_index = active_index()
    settings = get_settings()
    original = settings.enable_embeddings, settings.enable_reranker
    reports = {}
    try:
        for variant in variants:
            settings.enable_embeddings, settings.enable_reranker = VARIANTS[variant]
            rows = []
            for case in selected:
                started = perf_counter()
                row = {
                    "id": case.id,
                    "language": case.language,
                    "answerable": case.answerable,
                    "error": None,
                    "page_recall": 0.0,
                    "reciprocal_rank": 0.0,
                    "diagnostic_codes": [],
                }
                try:
                    found = await hybrid_search(case.question, case.top_k, case.document_id)
                    expected = {(page.document_id, page.page) for page in case.expected_pages}
                    pages = [(item.document_id, item.page) for item in found.evidence]
                    if case.document_id and any(doc != case.document_id for doc, _ in pages):
                        raise ValueError("Evidence escaped document scope.")
                    row.update(
                        page_recall=len(expected & set(pages)) / len(expected) if expected else 0.0,
                        reciprocal_rank=next(
                            (1 / rank for rank, page in enumerate(pages, 1) if page in expected),
                            0.0,
                        ),
                        diagnostic_codes=found.diagnostic_codes,
                        versions=found.versions,
                        mode=found.mode,
                        evidence_pages=[list(page) for page in pages],
                    )
                    if variant != "lexical" and found.mode != "hybrid":
                        row["error"] = "candidate_unavailable"
                    if (
                        variant == "hybrid_rerank"
                        and found.evidence
                        and ("reranker" not in found.versions)
                    ):
                        row["error"] = "candidate_unavailable"
                except Exception as error:
                    row["error"] = type(error).__name__
                row["duration_ms"] = round((perf_counter() - started) * 1000)
                rows.append(row)
            reports[variant] = {
                "metrics": metrics(rows),
                "metrics_by_split": {
                    group: metrics(
                        [
                            row
                            for row in rows
                            if manifest["assignments"][row["id"]]["split"] == group
                        ]
                    )
                    for group in ("dev", "validation", "test")
                    if any(manifest["assignments"][row["id"]]["split"] == group for row in rows)
                },
                "eligible_for_comparison": not any(row["error"] for row in rows),
                "results": rows,
            }
            if variant != "lexical" and not reports[variant]["eligible_for_comparison"]:
                for summary in [
                    reports[variant]["metrics"],
                    *reports[variant]["metrics_by_split"].values(),
                ]:
                    for key in ("mean_page_recall_at_k", "recall_by_language", "mrr"):
                        summary[key] = None
    finally:
        settings.enable_embeddings, settings.enable_reranker = original
    if validate_database(corpus) != fingerprint or active_index() != selected_index:
        raise ValueError("Corpus changed during benchmark; results discarded.")
    after_versions = code_version()
    if any(
        versions[key] != after_versions[key]
        for key in ("source_sha256", "dependency_lock_sha256")
    ):
        raise ValueError("Source code changed during benchmark; results discarded.")
    return {
        "created_at": datetime.now(UTC).isoformat(),
        "dataset": manifest["name"],
        "dataset_sha256": manifest["cases_sha256"],
        "corpus_sha256": manifest["corpus_sha256"],
        "corpus_content_sha256": fingerprint,
        "split": split,
        "database_backend": get_engine().dialect.name,
        "runtime": {"python": platform.python_version(), "platform": platform.platform()},
        "versions": versions,
        "embedding_index": selected_index,
        "embedding_configuration": {
            "backend": settings.embedding_backend,
            "model": settings.embedding_model,
            "revision": settings.embedding_model_revision,
            "dimensions": settings.embedding_dimensions,
            "max_tokens": settings.embedding_max_tokens,
            "timeout_seconds": settings.embedding_timeout_seconds,
        },
        "reranker_configuration": {
            "model": settings.reranker_model,
            "revision": settings.reranker_revision,
            "max_tokens": settings.reranker_max_tokens,
            "candidate_k": settings.retrieval_candidate_k,
            "timeout_seconds": settings.reranker_timeout_seconds,
        },
        "variants": reports,
        "recommendation": "retain_current_defaults",
        "release_approved": False,
        "review_status": "pending independent label/answer review; no automatic promotion",
        "holdout_note": manifest["holdout_note"],
    }


def release_check(
    manifest: dict,
    cases: list,
    review: dict,
    report: dict,
    answers: dict | None = None,
    answers_sha256: str | None = None,
) -> dict:
    status = review_status(manifest, cases, review)
    reasons = []
    current = code_version()
    if any(
        report.get("versions", {}).get(key) != current[key]
        for key in ("source_sha256", "runtime_source_sha256", "dependency_lock_sha256")
    ):
        reasons.append("benchmark_code_version_mismatch")
    if not status["human_review_complete"]:
        reasons.append("human_label_review_pending")
    if manifest.get("holdout_status") != "independent_unseen":
        reasons.append("independent_holdout_pending")
    if report.get("dataset_sha256") != manifest["cases_sha256"] or (
        report.get("corpus_sha256") != manifest["corpus_sha256"]
    ):
        reasons.append("benchmark_version_mismatch")
    if report.get("split") != "all":
        reasons.append("full_split_benchmark_required")
    for variant in VARIANTS:
        if not report.get("variants", {}).get(variant, {}).get("eligible_for_comparison"):
            reasons.append(variant + "_benchmark_pending")
    if not answers or not answers_sha256 or review.get("answer_report_sha256") != answers_sha256:
        reasons.append("independent_answer_release_review_required")
    else:
        configuration = answers.get("configuration", {})
        if (
            digest_text(json.dumps(answers.get("corpus"), sort_keys=True, indent=2) + "\n")
            != manifest["corpus_sha256"]
            or not answers.get("corpus_content_sha256")
            or answers.get("corpus_content_sha256") != report.get("corpus_content_sha256")
        ):
            reasons.append("answer_corpus_version_mismatch")
        if any(
            answers.get("configuration", {}).get(key) != current[key]
            for key in ("runtime_source_sha256", "dependency_lock_sha256")
        ):
            reasons.append("answer_code_version_mismatch")
        results = answers.get("results", [])
        if any(
            row.get("versions", {}).get(key) != configuration.get(key)
            or not configuration.get(key)
            for row in results
            for key in ("answer_provider", "answer_model", "answer_model_revision", "prompt_sha256")
        ):
            reasons.append("answer_model_prompt_version_mismatch")
        if configuration.get("answer_provider") == "ollama" and (
            configuration.get("answer_model_revision") in {None, "", "unverified"}
        ):
            reasons.append("answer_model_revision_unverified")
        records = review.get("answer_reviews", [])
        if any(
            row.get("versions", {}).get(key) != current[key]
            for row in results
            for key in ("runtime_source_sha256", "dependency_lock_sha256")
        ):
            reasons.append("answer_code_version_mismatch")
        if (
            answers.get("golden_set_sha256") != manifest["cases_sha256"]
            or answers.get("mode") != "answers"
            or len(results) != len(cases)
            or {row["id"] for row in results} != {case.id for case in cases}
            or len({row["case_id"] for row in records}) != len(records)
        ):
            reasons.append("answer_benchmark_version_mismatch")
        by_id = {row["case_id"]: row for row in records}
        for row in results:
            record = by_id.get(row["id"], {})
            if (
                record.get("result_sha256") != digest_text(json.dumps(row, sort_keys=True))
                or record.get("reviewer_kind") != "human"
                or not record.get("reviewer_id", "").strip()
                or record.get("decision") != "approved"
                or not valid_review_time(record.get("reviewed_at"))
            ):
                reasons.append("human_answer_review_pending")
                break
        if answers.get("metrics", {}).get("failures", 1) or any(
            row.get("error") or row.get("status") not in {"grounded", "not_found"}
            or (row.get("status") == "grounded" and row.get("citations_valid") is not True)
            for row in results
        ):
            reasons.append("answer_benchmark_failures")
        expected = {case.id: case.answerable for case in cases}
        negatives = [row for row in results if expected.get(row["id"]) is False]
        if not negatives or (
            sum(row.get("status") == "grounded" for row in negatives) / len(negatives) > 0.01
        ):
            reasons.append("false_confident_answer_limit_exceeded")
        positives = [row for row in results if expected.get(row["id"])]
        if (
            not positives
            or sum(row.get("status") == "grounded" for row in positives) / len(positives) < 0.9
        ):
            reasons.append("answer_coverage_target_not_met")
    chosen = review.get("recommended_variant", "lexical")
    if answers:
        configuration = answers.get("configuration", {})
        profile = VARIANTS.get(chosen)
        if profile != (
            configuration.get("embeddings_enabled"), configuration.get("reranker_enabled")
        ) or (profile and profile[0] and (
            not report.get("embedding_index")
            or configuration.get("embedding_index_id") != report["embedding_index"].get("id")
        )):
            reasons.append("answer_retrieval_configuration_mismatch")
        if profile and profile[0]:
            expected_profile = report.get("embedding_configuration", {})
            if any(
                configuration.get("embedding_" + key) != expected_profile.get(key)
                for key in ("backend", "model", "dimensions", "max_tokens")
            ) or configuration.get("embedding_model_revision") != expected_profile.get("revision"):
                reasons.append("answer_retrieval_configuration_mismatch")
            if any(
                row.get("versions", {}).get("embedding_index")
                != configuration.get("embedding_index_id")
                for row in answers.get("results", [])
            ):
                reasons.append("answer_retrieval_configuration_mismatch")
        if profile and profile[1]:
            expected_reranker = report.get("reranker_configuration", {})
            if any(
                configuration.get("reranker_" + key) != expected_reranker.get(key)
                for key in ("model", "revision", "max_tokens")
            ) or configuration.get("retrieval_candidate_k") != expected_reranker.get("candidate_k"):
                reasons.append("answer_retrieval_configuration_mismatch")
            identity = (
                str(configuration.get("reranker_model")) + "@"
                + str(configuration.get("reranker_revision"))
            )
            if any(
                row.get("evidence_pages") and row.get("versions", {}).get("reranker") != identity
                for row in answers.get("results", [])
            ):
                reasons.append("answer_retrieval_configuration_mismatch")
    chosen_metrics = report.get("variants", {}).get(chosen, {}).get("metrics", {})
    recall = chosen_metrics.get("mean_page_recall_at_k")
    by_language = chosen_metrics.get("recall_by_language") or {}
    if (
        not rate_at_least(recall, 0.9)
        or any(
            not rate_at_least(by_language.get(language), 0.9)
            for language in ("bn", "en")
        )
    ):
        reasons.append("selected_retrieval_target_not_met")
    heldout = report.get("variants", {}).get(chosen, {}).get("metrics_by_split", {}).get("test", {})
    heldout_recall = heldout.get("recall_by_language") or {}
    if heldout.get("failures", 1) or any(
        not rate_at_least(heldout_recall.get(language), 0.9)
        for language in ("bn", "en")
    ):
        reasons.append("heldout_retrieval_target_not_met")
    return {"release_approved": not reasons, "review": status, "blockers": sorted(set(reasons))}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", choices=["validate", "review-template", "benchmark", "release-check"]
    )
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--database-url", help="Explicit read-only benchmark target; never saved.")
    parser.add_argument("--variants", default="lexical,hybrid,hybrid_rerank")
    parser.add_argument("--split", choices=["dev", "validation", "test", "all"], default="dev")
    parser.add_argument("--reviews", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--answers-report", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        manifest, cases, _ = load_dataset(args.dataset)
        if args.command == "benchmark":
            if not args.database_url:
                parser.error(
                    "benchmark requires --database-url (use an isolated benchmark database)"
                )
            variants = args.variants.split(",")
            if not variants or any(variant not in VARIANTS for variant in variants):
                parser.error("Unknown retrieval variant")
            os.environ["DATABASE_URL"] = args.database_url
            get_settings.cache_clear()
            get_engine.cache_clear()
            report = asyncio.run(benchmark(args.dataset, variants, args.split))
        elif args.command == "review-template":
            report = review_template(manifest, cases)
            if args.answers_report:
                answers = json.loads(args.answers_report.read_text(encoding="utf-8"))
                report["answer_report_sha256"] = file_hash(args.answers_report)
                report["answer_reviews"] = [
                    {
                        "case_id": row["id"],
                        "result_sha256": digest_text(json.dumps(row, sort_keys=True)),
                        "decision": "pending",
                        "reviewer_id": "",
                        "reviewer_kind": "",
                        "reviewed_at": "",
                        "notes": "",
                    }
                    for row in answers["results"]
                ]
        elif args.command == "release-check":
            if not args.reviews or not args.report:
                parser.error("release-check requires --reviews and --report")
            report = release_check(
                manifest,
                cases,
                json.loads(args.reviews.read_text(encoding="utf-8")),
                json.loads(args.report.read_text(encoding="utf-8")),
                json.loads(args.answers_report.read_text(encoding="utf-8"))
                if args.answers_report
                else None,
                file_hash(args.answers_report) if args.answers_report else None,
            )
        else:
            report = {
                "dataset": manifest["name"],
                "cases": len(cases),
                "valid": True,
                "review_status": "pending; schema validity is not label approval",
            }
        if args.output:
            if args.command == "review-template" and args.output.exists():
                raise ValueError("Refusing to overwrite an existing review file.")
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            print("Report written:", args.output)
        else:
            print(json.dumps(report, ensure_ascii=True, indent=2))
        if args.command == "release-check" and not report["release_approved"]:
            return 1
        if args.command == "benchmark" and any(
            not item["eligible_for_comparison"] for item in report["variants"].values()
        ):
            return 1
        return 0
    except Exception as error:
        print(json.dumps({"error": "phase1_operation_failed", "error_type": type(error).__name__}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
