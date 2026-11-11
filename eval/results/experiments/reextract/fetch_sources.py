"""Download the approved source PDFs listed in data/source_register.csv and verify SHA-256.

Run from the repository root:  python eval/results/experiments/reextract/fetch_sources.py
Files go to data/raw/<local_filename>. A file whose hash does not match is deleted and reported.
No GPU or model is needed.
"""

import csv
import hashlib
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
REGISTER = ROOT / "data" / "source_register.csv"
MAX_DOWNLOAD_BYTES = 50 * 1024 * 1024  # 50 MB safeguard limit
CHUNK_SIZE = 64 * 1024


def safe_local_path(base_dir: Path, filename: str) -> Path:
    clean_name = Path(filename).name
    if not clean_name or clean_name in (".", "..") or clean_name != filename:
        raise ValueError(f"Unsafe filename: {filename!r}")
    target = (base_dir / clean_name).resolve()
    if target.parent != base_dir.resolve():
        raise ValueError(f"Path traversal detected: {filename!r}")
    return target


def download_with_safeguards(url: str, target: Path, max_bytes: int = MAX_DOWNLOAD_BYTES) -> None:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Unsupported URL scheme: {parsed.scheme}")

    request = urllib.request.Request(url, headers={"User-Agent": "GovCopilot"})
    temp_target = target.with_suffix(target.suffix + ".tmp")
    downloaded = 0
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            content_length = response.headers.get("Content-Length")
            if content_length and int(content_length) > max_bytes:
                raise ValueError(
                    f"Content-Length {content_length} exceeds max allowed ({max_bytes} bytes)"
                )
            with temp_target.open("wb") as f:
                while True:
                    chunk = response.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    downloaded += len(chunk)
                    if downloaded > max_bytes:
                        raise ValueError(f"Download exceeded maximum limit of {max_bytes} bytes")
                    f.write(chunk)
        temp_target.replace(target)
    except Exception:
        if temp_target.exists():
            temp_target.unlink()
        raise


def main() -> int:
    raw = ROOT / "data" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    failures = 0
    for row in csv.DictReader(REGISTER.open(encoding="utf-8-sig")):
        if row["verification_status"] != "approved":
            continue
        try:
            target = safe_local_path(raw, row["local_filename"])
        except ValueError as err:
            print(f"{row['source_id']}: invalid filename - {err}")
            failures += 1
            continue

        if not target.exists():
            try:
                download_with_safeguards(row["official_pdf_url"], target)
            except Exception as err:
                print(f"{row['source_id']}: download failed - {err}")
                failures += 1
                continue

        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        if digest != row["sha256"].lower():
            target.unlink(missing_ok=True)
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
