"""Download the approved source PDFs listed in data/source_register.csv and verify SHA-256.

Run from the repository root:  python eval/results/experiments/reextract/fetch_sources.py
Files go to data/raw/<local_filename>. A file whose hash does not match is deleted and reported.
No GPU or model is needed.
"""

import csv
import hashlib
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
REGISTER = ROOT / "data" / "source_register.csv"


def main() -> int:
    raw = ROOT / "data" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    failures = 0
    for row in csv.DictReader(REGISTER.open(encoding="utf-8-sig")):
        if row["verification_status"] != "approved":
            continue
        target = raw / row["local_filename"]
        if not target.exists():
            request = urllib.request.Request(
                row["official_pdf_url"], headers={"User-Agent": "GovCopilot"}
            )
            with urllib.request.urlopen(request, timeout=120) as response:
                target.write_bytes(response.read())
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        if digest != row["sha256"].lower():
            target.unlink()
            failures += 1
            print(
                f"{row['source_id']}: SHA-256 mismatch, file removed. "
                "The publisher may have changed it."
            )
        else:
            print(f"{row['source_id']}: ok ({target.name})")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
