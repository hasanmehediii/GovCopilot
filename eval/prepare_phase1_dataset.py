"""Prepare reproducible CANDIDATE labels for independent review, never approval.

Legacy Bangla labels are retained, not silently certified. English translations
and coverage cases are assistant-authored candidates. Related amendments
share a split. Previously inspected material is explicitly not a blind holdout.
"""

import argparse
import json
from pathlib import Path

from eval.phase1 import file_hash, review_template
from eval.run import GoldenCase
from services.common.config import ROOT
from services.ingestion.legal_chunker import chunk_pages
from services.ingestion.manifest import read_manifest
from services.ingestion.reviewed_text import load_reviewed_pages

TRANSLATIONS = [
    "What is the minimum educational qualification for an internship applicant?",
    "What internship duration is permitted in government or state-owned institutions?",
    "What citizenship condition applies to internship applicants?",
    "What are the grounds for termination or cancellation of an internship?",
    "When was the Internship Policy 2023 issued, and which constitutional article is cited?",
    "How many people may administer or moderate an institution's social media account?",
    "Which institutions fall within the scope of the social media guideline 2019?",
    "What posts or content must not be published on an official social media account?",
    "What information must be prominently displayed on an official social media page banner?",
    "What password and confidentiality rules are specified in the government email policy 2018?",
    "When was the government email policy 2018 issued and when does it take effect?",
    "What server requirements apply if an institution does not use the government email service?",
    "What is recommended when exchanging classified email?",
    "Who chairs the trainer-pool member selection committee?",
    "On what date was the trainer-pool formation and management policy 2022 issued?",
    "How many marks are allocated to the presentation in trainer-pool member selection?",
    "What is the main purpose of establishing a trainer pool?",
    "What deputation provisions apply when an employee receives a full or partial scholarship?",
    "Under which Act was the amendment to the training and higher education policy 2023 issued?",
    "What is the issue date of the higher education policy amendment notification?",
    "What exact monthly allowance amount does the internship policy specify for interns?",
    "What is the application fee for a Bangladesh electronic passport?",
    "What is the new rate used to calculate government officers' pension gratuity?",
    "What Facebook page licensing fee is specified by the social media guideline?",
    "What daily maximum does the email policy set for an officer's personal emails?",
    "What exact per-session honorarium is specified for trainer-pool members?",
    "What is the gazette number raising government retirement age to 65?",
    "How many months of maternity leave does the internship policy grant an intern?",
    "What is the traffic fine for not wearing a helmet?",
    "Where must a government institution keep its YouTube Silver Button at 100000 subscribers?",
]


def prepare(destination: Path) -> None:
    if any(
        (destination / name).exists()
        for name in (
            "cases.jsonl",
            "corpus.json",
            "manifest.json",
            "reviews.pending.json",
            "REVIEW.md",
        )
    ):
        raise ValueError("Dataset exists; choose a new version. No files changed.")
    destination.mkdir(parents=True, exist_ok=True)
    rows = read_manifest(ROOT / "data/source_register.csv")
    corpus = {}
    for row in rows:
        if file_hash(ROOT / "data/raw" / row["local_filename"]) != row["sha256"]:
            raise ValueError("Source PDF differs from its approved hash.")
        pages = load_reviewed_pages(
            ROOT / "data" / row["reviewed_text_file"],
            ROOT / "data/raw" / row["local_filename"],
            row["sha256"],
            row["reviewed_text_sha256"],
        )
        corpus[row["source_id"]] = {
            "pdf_sha256": row["sha256"],
            "reviewed_text_sha256": row["reviewed_text_sha256"],
            "indexed_pages": sorted({page for page, _ in chunk_pages(pages)}),
            "embedding_model": None,
        }
    original = [
        json.loads(line)
        for line in (ROOT / "eval/golden_qa.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    identities = [
        f"QA-{document}-{index:02d}"
        for document, count in [
            ("MOPA-003", 5),
            ("CAB-008", 4),
            ("MOPA-005", 4),
            ("MOPA-004", 4),
            ("MOPA-001", 3),
        ]
        for index in range(1, count + 1)
    ] + [f"UNANS-{index:03d}" for index in range(1, 11)]
    translations = dict(zip(identities, TRANSLATIONS, strict=True))
    if {case["id"] for case in original} != set(translations):
        raise ValueError("Legacy IDs changed; update the explicit translation mapping.")
    cases = []
    for case in original:
        translation = translations[case["id"]]
        cases.extend(
            [case, {**case, "id": case["id"] + "-EN", "question": translation, "language": "en"}]
        )
    for identity, question, translation, page in [
        (
            "P1-MOPA-002-01",
            "প্রশিক্ষণ ও উচ্চশিক্ষা নীতিমালা ২০২৩ কাদের জন্য প্রযোজ্য?",
            "To whom does the training and higher education policy 2023 apply?",
            3,
        ),
        (
            "P1-MOPA-002-02",
            "নীতিমালায় প্রশিক্ষণ প্রতিষ্ঠান সরেজমিনে পরিদর্শনের ব্যবধান কী বলা হয়েছে?",
            "What interval does the policy specify for on-site inspection "
            "of training institutions?",
            4,
        ),
    ]:
        base = {
            "id": identity,
            "question": question,
            "language": "bn",
            "document_id": "MOPA-002",
            "answerable": True,
            "expected_pages": [{"document_id": "MOPA-002", "page": page}],
            "expected_points": [],
            "top_k": 5,
        }
        cases.extend(
            [base, {**base, "id": identity + "-EN", "question": translation, "language": "en"}]
        )
    for document in ("MOPA-001", "MOPA-002"):
        base = {
            "id": f"P1-{document}-UNANS-01",
            "question": "এই নথিতে সরকারি ইমেইলের দৈনিক সর্বোচ্চ attachment size কত বলা হয়েছে?",
            "language": "bn",
            "document_id": document,
            "answerable": False,
            "expected_pages": [],
            "expected_points": [],
            "top_k": 5,
        }
        cases.extend(
            [
                base,
                {
                    **base,
                    "id": base["id"] + "-EN",
                    "language": "en",
                    "question": "What daily maximum attachment size for government email "
                    "does this document specify?",
                },
            ]
        )
    validated = [GoldenCase.model_validate(case) for case in cases]
    families = {
        "MOPA-001": "training-2023",
        "MOPA-002": "training-2023",
        "MOPA-003": "internship-2023",
        "MOPA-004": "trainer-pool-2022",
        "MOPA-005": "email-2018",
        "CAB-008": "social-media-2019",
    }
    splits = {
        "internship-2023": "dev",
        "out-of-corpus": "dev",
        "social-media-2019": "validation",
        "training-2023": "test",
        "trainer-pool-2022": "test",
        "email-2018": "test",
    }
    cases_path, corpus_path = destination / "cases.jsonl", destination / "corpus.json"
    cases_path.write_text(
        "".join(
            json.dumps(case.model_dump(), ensure_ascii=False, sort_keys=True) + "\n"
            for case in validated
        ),
        encoding="utf-8",
        newline="\n",
    )
    corpus_path.write_text(
        json.dumps(corpus, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    manifest = {
        "schema_version": 1,
        "source_register_sha256": file_hash(ROOT / "data/source_register.csv"),
        "name": destination.name,
        "classification": "public",
        "cases_file": cases_path.name,
        "cases_sha256": file_hash(cases_path),
        "corpus_file": corpus_path.name,
        "corpus_sha256": file_hash(corpus_path),
        "document_families": families,
        "label_status": "candidate_pending_independent_review",
        "holdout_status": "provisional_previously_inspected",
        "holdout_note": "Legacy questions and source material were previously inspected. "
        "Grouped splits prevent amendment/translation leakage inside this dataset but do not "
        "establish a genuinely unseen release holdout. Do not tune using validation/test results.",
        "assignments": {},
    }
    for case in validated:
        family = families[case.document_id] if case.document_id else "out-of-corpus"
        manifest["assignments"][case.id] = {
            "family": family,
            "split": splits[family],
            "label_origin": "assistant_candidate",
        }
    (destination / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    review_path = destination / "reviews.pending.json"
    if review_path.exists():
        raise ValueError("Review file exists; never overwrite reviewer work. Choose a new version.")
    review_path.write_text(
        json.dumps(review_template(manifest, validated), indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    guide = [
        "# Phase 1: independent review handoff",
        "",
        "All labels are candidates. Record AI review separately from human/domain approval.",
        "Do not tune prompts/retrieval using validation/test questions. Read the source PDF,",
        "verify page labels and answerability, and record reviewer identity/time per case.",
        "Updating cases invalidates their hashes and requires new reviews.",
        "",
        "| Case | Split | Question | Expected pages |",
        "| --- | --- | --- | --- |",
    ]
    for case in validated:
        pages = ", ".join(f"{p.document_id}:p{p.page}" for p in case.expected_pages)
        guide.append(
            f"| {case.id} | {manifest['assignments'][case.id]['split']} | "
            f"{case.question} | {pages or 'unanswerable'} |"
        )
    guide.extend(["", "## Source evidence", ""])
    for row in rows:
        guide.append(
            f"- {row['source_id']}: [publisher]({row['source_page_url']}); "
            f"[pinned PDF](../../../data/raw/{row['local_filename']}); "
            f"[pinned text](../../../data/{row['reviewed_text_file']}); "
            f"PDF SHA-256 `{row['sha256']}`."
        )
    (destination / "REVIEW.md").write_text("\n".join(guide) + "\n", encoding="utf-8", newline="\n")
    print(
        f"Prepared {len(validated)} bilingual candidate cases; "
        "no review or release approval recorded."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "eval/datasets/phase1-v2")
    prepare(parser.parse_args().output_dir)
