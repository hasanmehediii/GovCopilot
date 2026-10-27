import csv
import re
from pathlib import Path
from urllib.parse import urlparse

from services.common.config import ROOT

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
    url = urlparse(value)
    return url.scheme == "https" and bool(url.hostname and url.hostname.endswith(".gov.bd"))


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
            if row["verification_status"] not in {"verified", "approved"}:
                continue
            if any(not row.get(key) for key in REQUIRED):
                raise ValueError(f"Row {number}: approved source has missing provenance.")
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", row["source_id"]):
                raise ValueError(f"Row {number}: invalid source ID.")
            if row["source_id"] in ids:
                raise ValueError(f"Row {number}: duplicate source ID.")
            if not all(official_url(row[key]) for key in ["source_page_url", "official_pdf_url"]):
                raise ValueError(f"Row {number}: use exact HTTPS official .gov.bd URLs.")
            if not re.fullmatch(r"[a-fA-F0-9]{64}", row["sha256"]):
                raise ValueError(f"Row {number}: invalid SHA-256.")
            raw = (ROOT / "data/raw").resolve()
            file = (raw / row["local_filename"]).resolve()
            if not file.is_relative_to(raw) or file.suffix.lower() != ".pdf":
                raise ValueError(f"Row {number}: PDF path must stay inside data/raw.")
            if not file.is_file():
                raise ValueError(f"Row {number}: source PDF does not exist.")
            ids.add(row["source_id"])
            rows.append(row)
    return rows
