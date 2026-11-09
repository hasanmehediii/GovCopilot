"""Operations tools: corpus package restore and database backup/restore drills."""

import csv
import hashlib

import pytest

from services.common.database import expected_revision
from services.mcp_server.audit import log_event, verify_chain
from services.ops import backup as ops_backup
from services.ops.corpus_restore import restore as restore_corpus

PDF = b"%PDF-1.4 synthetic approved source\n%%EOF"
SHA = hashlib.sha256(PDF).hexdigest()
FIELDS = [
    "source_id",
    "agency",
    "title",
    "source_page_url",
    "official_pdf_url",
    "verification_status",
    "local_filename",
    "sha256",
]


@pytest.fixture
def register(tmp_path):
    path = tmp_path / "source_register.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerow(
            {
                "source_id": "SYN-001",
                "agency": "Synthetic",
                "title": "Synthetic policy",
                "source_page_url": "https://mopa.gov.bd/pages/policies/synthetic",
                "official_pdf_url": "https://mopa.gov.bd/files/synthetic.pdf",
                "verification_status": "approved",
                "local_filename": f"SYN-001-{SHA[:16]}.pdf",
                "sha256": SHA,
            }
        )
        writer.writerow({**dict.fromkeys(FIELDS, "x"), "verification_status": "pending_review"})
    return path


def test_missing_pdf_is_reported_without_writing(register, tmp_path):
    raw = tmp_path / "raw"
    report = restore_corpus(register, raw, None, fetch=False)
    assert report == {
        "ready": False,
        "sources": [
            {"source_id": "SYN-001", "file": f"SYN-001-{SHA[:16]}.pdf", "status": "missing"}
        ],
    }
    assert list(raw.iterdir()) == []


def test_package_restore_matches_by_hash_not_by_name(register, tmp_path):
    package = tmp_path / "shared"
    (package / "nested").mkdir(parents=True)
    (package / "other.pdf").write_bytes(b"%PDF-1.4 a different file")
    (package / "nested" / "renamed by a teammate.pdf").write_bytes(PDF)
    before = register.read_bytes()
    report = restore_corpus(register, tmp_path / "raw", package, fetch=False)
    assert report["ready"] and report["sources"][0]["origin"] == "package"
    assert (tmp_path / "raw" / f"SYN-001-{SHA[:16]}.pdf").read_bytes() == PDF
    assert register.read_bytes() == before  # the register is never edited


def test_changed_publisher_file_is_not_saved(register, tmp_path):
    report = restore_corpus(
        register, tmp_path / "raw", None, fetch=True, fetcher=lambda row: PDF + b"changed"
    )
    assert report["sources"][0]["status"] == "publisher_changed" and not report["ready"]
    assert not any((tmp_path / "raw").iterdir())


def test_download_with_the_pinned_hash_is_restored(register, tmp_path):
    report = restore_corpus(register, tmp_path / "raw", None, fetch=True, fetcher=lambda row: PDF)
    assert report["ready"] and report["sources"][0]["origin"] == "official_url"


def test_a_different_local_pdf_is_never_overwritten(register, tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    local = raw / f"SYN-001-{SHA[:16]}.pdf"
    local.write_bytes(b"%PDF-1.4 edited locally")
    report = restore_corpus(register, raw, None, fetch=True, fetcher=lambda row: PDF)
    assert report["sources"][0]["status"] == "local_mismatch"
    assert local.read_bytes() == b"%PDF-1.4 edited locally"


def test_backup_and_restore_drill_rolls_back_with_its_audit_anchor(database, tmp_path):
    for n in range(3):
        log_event("drill", {"n": n})
    made = ops_backup.backup(tmp_path / "backups", "drill")
    assert made["counts"]["audit_events"] == 3 and made["revision"] == expected_revision()
    for n in range(2):
        log_event("after_backup", {"n": n})
    assert verify_chain()["checked"] == 5

    result = ops_backup.restore(ops_backup.Path(made["backup"]), force=True)
    assert result["counts_match"] and result["schema"]["status"] == "ready"
    assert result["audit"]["valid"] and result["audit"]["checked"] == 3
    assert (ops_backup.Path(result["safety_copy"]) / "govcopilot.db").is_file()
    # The chain keeps working after the rollback.
    log_event("after_restore", {})
    assert verify_chain()["valid"]


def test_restore_refuses_running_services_and_tampered_backups(database, tmp_path, monkeypatch):
    log_event("drill", {})
    folder = ops_backup.Path(ops_backup.backup(tmp_path / "backups")["backup"])
    monkeypatch.setattr(ops_backup, "services_running", lambda: ["api:8000"])
    with pytest.raises(RuntimeError, match="Stop the services"):
        ops_backup.restore(folder)
    with (folder / "govcopilot.db").open("ab") as stream:
        stream.write(b"tampered")
    with pytest.raises(ValueError, match="checksum"):
        ops_backup.restore(folder, force=True)
