"""Check or restore the approved PDFs in data/raw without changing the source register.

PDFs are not in git. A new checkout gets them from a shared package folder (`--from`) or from
the official URL in the register (`--download`). A file is written only when its SHA-256 equals
the register's. A different file means the publisher changed it: that needs a new reviewed
version (Nafisha), so this tool never edits the register or overwrites a local PDF.
"""

import argparse
import csv
import hashlib
import json
import os
import re
import sys
from pathlib import Path

from services.common.config import ROOT
from services.ingestion.csv_safety import decode_identity
from services.ingestion.source_policy import attachment_url

APPROVED = {"verified", "approved"}
MAX_PDF_BYTES = 20 * 1024 * 1024
SHA256 = re.compile(r"[a-f0-9]{64}")


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def approved_rows(register: Path) -> list[dict]:
    """Approved rows with the checks restore relies on (the PDF itself may be missing)."""
    with register.open(encoding="utf-8-sig", newline="") as stream:
        rows = [
            decode_identity({k: (v or "").strip() for k, v in row.items() if k})
            for row in csv.DictReader(stream)
        ]
    approved = []
    for row in rows:
        if row.get("verification_status") not in APPROVED:
            continue
        sha = row.get("sha256", "").lower()
        name = row.get("local_filename", "")
        if (
            not SHA256.fullmatch(sha)
            or not name.lower().endswith(".pdf")
            or Path(name).name != name
        ):
            raise ValueError(
                f"{row.get('source_id')}: invalid sha256 or local_filename in register."
            )
        approved.append({**row, "sha256": sha})
    return approved


def write_atomic(target: Path, data: bytes) -> None:
    partial = target.with_name(target.name + ".part")
    try:
        partial.write_bytes(data)
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)


def package_index(folder: Path) -> dict[str, Path]:
    """SHA-256 → file for every PDF in a shared package folder (names may differ)."""
    found = {}
    for path in folder.rglob("*"):
        if (
            path.is_file()
            and path.suffix.lower() == ".pdf"
            and path.stat().st_size <= MAX_PDF_BYTES
        ):
            found.setdefault(digest(path), path)
    return found


def download(row: dict) -> bytes:
    import httpx

    from services.ingestion.acquire import SourceHTTP

    url, page = row["official_pdf_url"], row["source_page_url"]
    if not attachment_url(url, page):
        raise ValueError("official_pdf_url is outside the approved publisher policy.")
    with httpx.Client(
        timeout=30, follow_redirects=False, transport=httpx.HTTPTransport(retries=2)
    ) as client:
        _, _, data = SourceHTTP(client).fetch(
            url, lambda target: attachment_url(target, page), MAX_PDF_BYTES
        )
    return data


def restore(register: Path, raw: Path, package: Path | None, fetch: bool, fetcher=download) -> dict:
    raw.mkdir(parents=True, exist_ok=True)
    index = package_index(package) if package else {}
    results = []
    for row in approved_rows(register):
        target = raw / row["local_filename"]
        state = {"source_id": row["source_id"], "file": row["local_filename"]}
        if target.exists():
            ok = digest(target) == row["sha256"]
            # Never overwrite: a different local file needs a human decision.
            state["status"] = "ok" if ok else "local_mismatch"
        elif row["sha256"] in index:
            write_atomic(target, index[row["sha256"]].read_bytes())
            state.update(status="restored", origin="package")
        elif fetch:
            try:
                data = fetcher(row)
            except Exception as error:  # noqa: BLE001 - report per source, keep going
                state.update(status="download_failed", detail=f"{type(error).__name__}: {error}")
            else:
                if hashlib.sha256(data).hexdigest() == row["sha256"]:
                    write_atomic(target, data)
                    state.update(status="restored", origin="official_url")
                else:
                    state.update(
                        status="publisher_changed",
                        detail="Downloaded bytes differ from the register; not saved. "
                        "Review it as a new version; do not edit the register hash.",
                    )
        else:
            state["status"] = "missing"
        results.append(state)
    ready = bool(results) and all(r["status"] in {"ok", "restored"} for r in results)
    return {"ready": ready, "sources": results}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--register", type=Path, default=ROOT / "data/source_register.csv")
    parser.add_argument("--raw", type=Path, default=ROOT / "data/raw")
    parser.add_argument("--from", dest="package", type=Path, help="Folder with the shared PDFs.")
    parser.add_argument(
        "--download", action="store_true", help="Fetch missing PDFs from the official URL."
    )
    args = parser.parse_args()
    if args.package and not args.package.is_dir():
        parser.exit(1, f"Package folder not found: {args.package}\n")
    try:
        report = restore(args.register, args.raw, args.package, args.download)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Corpus restore failed: {error}\n")
    print(json.dumps(report, ensure_ascii=True, indent=2))
    if not report["ready"]:
        print(
            "Not ready. missing: use --from <folder> or --download; "
            "local_mismatch/publisher_changed: ask the corpus owner, never edit the hash.",
            file=sys.stderr,
        )
    return 0 if report["ready"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
