import csv
import re
from pathlib import Path

from services.common.config import ROOT
from services.ingestion.csv_safety import decode_identity
from services.ingestion.source_policy import attachment_url, government_url

REQUIRED = {
    "source_id",
    "agency",
    "title",
    "source_page_url",
    "official_pdf_url",
    "local_filename",
    "sha256",
    "verification_status",
}


def official_url(value: str) -> bool:
    return government_url(value)


def read_manifest(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not REQUIRED.issubset(set(reader.fieldnames or [])):
            raise ValueError("Source register is missing required provenance columns.")
        rows = []
        ids = set()
        for number, row in enumerate(reader, 2):
            if not any(row.values()):
                continue
            row = {key: (value or "").strip() for key, value in row.items() if key}
            row = decode_identity(row)
            if row["verification_status"] not in {"verified", "approved"}:
                continue
            if any(not row.get(key) for key in REQUIRED):
                raise ValueError(f"Row {number}: approved source has missing provenance.")
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", row["source_id"]):
                raise ValueError(f"Row {number}: invalid source ID.")
            if row["source_id"] in ids:
                raise ValueError(f"Row {number}: duplicate source ID.")
            if not attachment_url(row["official_pdf_url"], row["source_page_url"]):
                raise ValueError(f"Row {number}: publisher or attachment URL is not approved.")
            if not re.fullmatch(r"[a-fA-F0-9]{64}", row["sha256"]):
                raise ValueError(f"Row {number}: invalid SHA-256.")
            raw = (ROOT / "data/raw").resolve()
            file = (raw / row["local_filename"]).resolve()
            if not file.is_relative_to(raw) or file.suffix.lower() != ".pdf":
                raise ValueError(f"Row {number}: PDF path must stay inside data/raw.")
            if not file.is_file():
                raise ValueError(f"Row {number}: source PDF does not exist.")
            text_file = row.get("reviewed_text_file", "")
            text_sha256 = row.get("reviewed_text_sha256", "")
            if bool(text_file) != bool(text_sha256):
                raise ValueError(f"Row {number}: reviewed text needs both its file and SHA-256.")
            if text_file:
                if not re.fullmatch(r"[a-fA-F0-9]{64}", text_sha256):
                    raise ValueError(f"Row {number}: invalid reviewed text SHA-256.")
                data = (ROOT / "data").resolve()
                artifact = (data / text_file).resolve()
                if not artifact.is_relative_to(data) or artifact.suffix.lower() != ".json":
                    raise ValueError(f"Row {number}: reviewed text must be a JSON file in data/.")
                if not artifact.is_file():
                    raise ValueError(f"Row {number}: reviewed text file does not exist.")
            ids.add(row["source_id"])
            rows.append(row)
    return rows
