"""Bounded official-source discovery and PDF acquisition into a pending-review register."""

import argparse
import asyncio
import csv
import hashlib
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from services.common.config import ROOT
from services.ingestion.collector_lock import collector_lock
from services.ingestion.csv_safety import csv_cell, decode_identity
from services.ingestion.ocr_pipeline import MAX_PDF_BYTES
from services.ingestion.pdf_sandbox import write_extraction
from services.ingestion.source_policy import (
    SourceSite,
    attachment_url,
    publisher_url,
    require_public_address,
    secure_url,
)
from services.ingestion.source_registry import resolve

USER_AGENT = "GovCopilotSourceCollector/0.1"
HTML_LIMIT = 4 * 1024 * 1024
MAX_DISCOVERY_PAGES = 100
MAX_ARCHIVE_PAGES = 20
RETRY_STATUSES = {429, 500, 502, 503, 504}
MAX_RETRIES = 2
MAX_RETRY_WAIT = 60
DOWNLOAD_DEADLINE_SECONDS = 120
BENGALI_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
# Archive table headers -> discovery fields. প্রকাশের তারিখ is the date the item was
# posted on the site, not the document's issue date, so it never fills published_on.
LISTING_COLUMNS = {
    "title": "শিরোনাম",
    "listed_memo_number": "স্মারক নম্বর",
    "listed_on_site": "প্রকাশের তারিখ",
}
FIELDS = (
    "source_id,agency,title,source_page_url,official_pdf_url,document_number,published_on,"
    "effective_on,edition_group,edition_label,downloaded_on,license_status,"
    "verification_status,local_filename,sha256,notes,reviewed_text_file,reviewed_text_sha256"
).split(",")


class SourceHTML(HTMLParser):
    """Read ordinary links and embedded PDF URLs, without executing scripts."""

    def __init__(self, html: str):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.text = []
        self.headings = []
        self.rows = []
        self._link = None
        self._heading = None
        self._row = None
        self._cell = None
        self._hidden = 0
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag in {"script", "style"}:
            self._hidden += 1
        if self._hidden:
            return
        if tag == "tr":
            self._row = {"cells": [], "links": []}
        elif tag in {"td", "th"} and self._row is not None:
            self._cell = []
        if tag == "a" and values.get("href"):
            self._link = [values["href"], []]
            if self._row is not None:
                self._row["links"].append(values["href"])
        if tag in {"iframe", "embed", "object"}:
            value = values.get("src") or values.get("data")
            if value:
                self.links.append((value, ""))
        if tag in {"h1", "h2"}:
            self._heading = []

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self._hidden = max(0, self._hidden - 1)
        if tag == "a" and self._link:
            self.links.append((self._link[0], " ".join(self._link[1])))
            self._link = None
        if tag in {"h1", "h2"} and self._heading is not None:
            self.headings.append(" ".join(self._heading))
            self._heading = None
        if tag in {"td", "th"} and self._row is not None and self._cell is not None:
            self._row["cells"].append(" ".join(self._cell))
            self._cell = None
        if tag == "tr" and self._row is not None:
            if self._row["cells"]:
                self.rows.append(self._row)
            self._row = None

    def handle_data(self, data):
        value = " ".join(data.split())
        if self._hidden or not value:
            return
        self.text.append(value)
        if self._link is not None:
            self._link[1].append(value)
        if self._heading is not None:
            self._heading.append(value)
        if self._cell is not None:
            self._cell.append(value)


def retry_delay(retry_after: str | None, attempt: int) -> float:
    """Seconds before retrying a 429/5xx: the server's Retry-After seconds, else 2 s then 4 s."""
    if retry_after and retry_after.strip().isdigit():
        return int(retry_after)
    return 2 ** (attempt + 1)


class SourceHTTP:
    def __init__(
        self,
        transport: httpx.AsyncBaseTransport | None = None,
        delay: float = 1.0,
        deadline_seconds: float = DOWNLOAD_DEADLINE_SECONDS,
    ):
        self.transport = transport
        self.delay = max(1.0, delay)
        self.last_request = 0.0
        self.robots = {}
        self.deadline_seconds = deadline_seconds

    def _request(self, url, allowed, limit):
        deadline = time.monotonic() + self.deadline_seconds

        def remaining():
            budget = deadline - time.monotonic()
            if budget <= 0:
                raise ValueError("Source download exceeded the overall deadline.")
            return budget

        def pause(seconds):
            if seconds >= remaining():
                raise ValueError("Source download exceeded the overall deadline.")
            time.sleep(seconds)
            remaining()

        redirects = retries = 0
        while redirects < 6:
            if not allowed(url):
                raise ValueError("URL or redirect is outside the selected source policy.")
            require_public_address(url)
            pause(max(0, self.last_request + self.delay - time.monotonic()))
            self.last_request = time.monotonic()
            status, headers, data = asyncio.run(self._read(url, limit, remaining, retries))
            if 300 <= status < 400:
                location = headers.get("location")
                if not location:
                    raise ValueError("Redirect has no Location header.")
                url = urljoin(url, location)
                redirects += 1
                continue
            if data is not None:
                return url, status, headers, data
            wait = retry_delay(headers.get("retry-after"), retries)
            # Transient overload/server error: wait outside the open response, then retry.
            retries += 1
            pause(wait)
        raise ValueError("Too many redirects.")

    async def _read(self, url, limit, remaining, retries):
        # Cancellation closes the transport even while HTTPX is waiting for headers.
        try:
            async with (
                asyncio.timeout(remaining()),
                httpx.AsyncClient(
                    transport=self.transport
                    or httpx.AsyncHTTPTransport(retries=2, trust_env=False),
                    trust_env=False,
                ) as client,
                client.stream(
                    "GET", url, headers={"User-Agent": USER_AGENT}, timeout=min(30, remaining())
                ) as response,
            ):
                remaining()
                status, headers = response.status_code, response.headers
                retrying = (
                    status in RETRY_STATUSES
                    and retries < MAX_RETRIES
                    and retry_delay(headers.get("retry-after"), retries) <= MAX_RETRY_WAIT
                )
                if response.is_redirect or retrying:
                    return status, headers, None
                if int(headers.get("content-length", "0")) > limit:
                    raise ValueError("Response exceeds the download size limit.")
                data = bytearray()
                async for chunk in response.aiter_bytes():
                    remaining()
                    if len(data) + len(chunk) > limit:
                        raise ValueError("Response exceeds the download size limit.")
                    data.extend(chunk)
                remaining()
                return status, headers, bytes(data)
        except TimeoutError as error:
            raise ValueError("Source download exceeded the overall deadline.") from error

    def _check_robots(self, url):
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self.robots:
            _, status, _, data = self._request(
                origin + "/robots.txt",
                lambda target: secure_url(target) and urlsplit(target).netloc == parts.netloc,
                256 * 1024,
            )
            if status == 404:
                lines = ["User-agent: *", "Allow: /"]
            elif status == 200:
                if data.lstrip().lower().startswith((b"<!doctype", b"<html")):
                    raise ValueError("robots.txt returned HTML; review source access manually.")
                lines = data.decode("utf-8-sig", errors="replace").splitlines()
            else:
                raise ValueError(f"Cannot establish robots.txt policy (HTTP {status}).")
            robot = RobotFileParser()
            robot.parse(lines)
            self.robots[origin] = robot
        robot = self.robots[origin]
        if not robot.can_fetch(USER_AGENT, url):
            raise ValueError("robots.txt disallows this URL.")
        self.delay = max(self.delay, robot.crawl_delay(USER_AGENT) or 0)

    def fetch(self, url, allowed, limit=HTML_LIMIT):
        if not allowed(url):
            raise ValueError("URL is outside the selected source policy.")
        self._check_robots(url)

        # Check every redirect's robots policy before the request, too.
        def checked(target):
            if not allowed(target):
                return False
            self._check_robots(target)
            return True

        resolved, status, headers, data = self._request(url, checked, limit)
        if status != 200:
            raise ValueError(f"Source request failed (HTTP {status}); retry later.")
        return resolved, headers, data


def read_page(http: SourceHTTP, url: str, site: SourceSite, output: Path):
    resolved, headers, data = http.fetch(url, lambda target: publisher_url(target, site))
    if "html" not in headers.get("content-type", "").lower():
        raise ValueError("Source page must be HTML.")
    parsed = SourceHTML(httpx.Response(200, headers=headers, content=data).text)
    snapshot = output / "source_snapshots"
    snapshot.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(data).hexdigest()
    (snapshot / f"{key}.html").write_bytes(data)
    (snapshot / f"{key}.txt").write_text("\n".join(parsed.text), encoding="utf-8")
    return resolved, parsed, key


def pdf_links(parsed: SourceHTML, page_url: str, site: SourceSite | None = None):
    found = {}
    for href, label in parsed.links:
        url = urldefrag(urljoin(page_url, href))[0]
        if urlsplit(url).path.lower().endswith(".pdf") and attachment_url(url, page_url, site):
            found.setdefault(url, label)
    return found


def listing_rows(parsed: SourceHTML, page_url: str) -> list[tuple[dict, list[str]]]:
    """Each archive table row's listed metadata and the absolute URLs that row links to."""
    header = next(
        (row["cells"] for row in parsed.rows if LISTING_COLUMNS["title"] in row["cells"]), None
    )
    if header is None:
        return []
    columns = {
        key: header.index(label) for key, label in LISTING_COLUMNS.items() if label in header
    }
    rows = []
    for row in parsed.rows:
        if row["cells"] is header or len(row["cells"]) != len(header):
            continue
        metadata = {
            key: row["cells"][index] for key, index in columns.items() if row["cells"][index]
        }
        rows.append((metadata, [urldefrag(urljoin(page_url, href))[0] for href in row["links"]]))
    return rows


def archive_total(parsed: SourceHTML) -> int | None:
    match = re.search(r"মোট\s+([০-৯0-9]+)\s+এন্ট্রি", " ".join(parsed.text))
    return int(match.group(1).translate(BENGALI_DIGITS)) if match else None


def discover(http: SourceHTTP, site: SourceSite, output: Path, max_pages=3):
    if not 1 <= max_pages <= MAX_DISCOVERY_PAGES:
        raise ValueError(f"max-pages must be between 1 and {MAX_DISCOVERY_PAGES}.")
    # Every registered entry (listing) page, each with its own pagination and detail pages.
    entries = list(site.pages())
    queue = [(f"https://{site.host}{entry}", entry) for entry in entries]
    visited = set()
    candidates = {}
    listing = {}
    listed = dict.fromkeys(entries, 0)
    archive_pages = dict.fromkeys(entries, 1)
    totals: dict[str, int] = {}
    while queue and len(visited) < max_pages:
        page_url, entry = queue.pop(0)
        if page_url in visited:
            continue
        visited.add(page_url)
        resolved, parsed, checksum = read_page(http, page_url, site, output)
        is_archive = urlsplit(resolved).path.rstrip("/") == entry.rstrip("/")
        if is_archive:
            # A row usually links several URLs (detail page, file); count rows, not links.
            new_rows = [
                row for row in listing_rows(parsed, resolved) if set(row[1]) - listing.keys()
            ]
            for metadata, urls in new_rows:
                for url in urls:
                    listing.setdefault(url, metadata)
            listed[entry] += len(new_rows)
            total = archive_total(parsed) or totals.get(entry)
            if total:
                totals[entry] = total
            # The archive's page links are script-driven, but each page is served at ?page=N.
            if (
                total
                and new_rows
                and listed[entry] < total
                and archive_pages[entry] < MAX_ARCHIVE_PAGES
            ):
                archive_pages[entry] += 1
                queue.append(
                    (f"https://{site.host}{entry}?page={archive_pages[entry]}", entry)
                )
        for url in pdf_links(parsed, resolved, site):
            row = listing.get(resolved) or listing.get(url) or {}
            candidate = {
                "source_page_url": resolved,
                "official_pdf_url": url,
                "title": (
                    parsed.headings[-1]
                    if parsed.headings and not is_archive
                    else row.get("title", "")
                ),
                **{key: value for key, value in row.items() if key != "title"},
                "source": site.id or None,
                "entry_page": entry,
                "source_page_sha256": checksum,
                "verification_status": "pending_review",
            }
            if url not in candidates or (candidate["title"] and not is_archive):
                candidates[url] = candidate
        queued = {url for url, _ in queue}
        for href, _ in parsed.links:
            target = urldefrag(urljoin(resolved, href))[0]
            if (
                publisher_url(target, site)
                and urlsplit(target).path.startswith(entry.rstrip("/") + "/")
                and target not in visited
                and target not in queued
            ):
                queue.append((target, entry))
                queued.add(target)
    result = {
        "agency": site.agency,
        "source": site.id or None,
        "entry_pages": entries,
        "visited_pages": sorted(visited),
        "candidates": list(candidates.values()),
        "remaining_pages": len(queue),
        "archive_total": sum(totals.values()) if totals else None,
        "listed_entries": sum(listed.values()),
        "requires_human_review": True,
        "note": (
            "Static HTML only. Zero results may mean layout/JavaScript changes. "
            "listed_on_site is the publisher's listing date, not the issue date."
        ),
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / f"{site.host}.discovery.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return result


def file_sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_source_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return [decode_identity(row) for row in csv.DictReader(stream)]


def download(http, site, page_url, pdf_url, source_id, root=ROOT, *, progress=None):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", source_id):
        raise ValueError("Invalid source ID; use letters, numbers, underscores or hyphens.")
    output = root / "data/processed"
    page_url, parsed, page_hash = read_page(http, page_url, site, output)
    if pdf_url not in pdf_links(parsed, page_url):
        raise ValueError("PDF must be linked by the selected official source page.")
    if progress:
        progress("downloading_pdf")
    resolved, headers, data = http.fetch(
        pdf_url, lambda target: attachment_url(target, page_url, site), MAX_PDF_BYTES
    )
    if not data.lstrip().startswith(b"%PDF-"):
        raise ValueError("Download is not a PDF; HTML error pages are never saved as PDFs.")
    checksum = hashlib.sha256(data).hexdigest()
    register = output / "source_candidates.csv"
    rows = []
    if register.exists():
        rows = read_source_rows(register)
    known = list(rows)
    approved = root / "data/source_register.csv"
    if approved.exists():
        known.extend(read_source_rows(approved))
    filename = f"{source_id}-{checksum[:16]}.pdf"
    for row in known:
        stored_hash = row.get("sha256", "").lower()
        if row["source_id"] == source_id and stored_hash and stored_hash != checksum:
            raise ValueError("Source ID has changed content; assign a new edition/source ID.")
        if stored_hash == checksum:
            if row["source_id"] != source_id:
                raise ValueError(f"Duplicate PDF content already belongs to {row['source_id']}.")
            filename = row["local_filename"]
    raw = root / "data/raw"
    raw.mkdir(parents=True, exist_ok=True)
    file = raw / filename
    if not file.resolve().is_relative_to(raw.resolve()) or file.suffix.lower() != ".pdf":
        raise ValueError("Stored PDF path must stay inside data/raw.")
    # Include orphan files left by an interrupted extraction, before any exports or
    # register rows were written. A fresh source ID must not duplicate those either.
    for existing in raw.rglob("*"):
        if existing.is_file() and existing.suffix.lower() == ".pdf" and existing != file:
            if existing.stat().st_size == len(data) and file_sha256(existing) == checksum:
                raise ValueError(f"Duplicate PDF content already stored as {existing.name}.")
    if file.exists() and file_sha256(file) != checksum:
        raise ValueError("Existing local PDF checksum mismatch; investigate before retrying.")
    provenance_file = output / f"{file.stem}.provenance.json"
    if file.exists() and any(row["source_id"] == source_id for row in rows):
        exports = [output / f"{file.stem}{suffix}" for suffix in (".json", ".pages.jsonl", ".txt")]
        if provenance_file.exists() and all(path.exists() for path in exports):
            saved = json.loads(provenance_file.read_text(encoding="utf-8"))
            if saved.get("sha256") == checksum and saved.get("source_id") == source_id:
                return saved
    # Write beside the target and rename, so an interrupted run never leaves a partial PDF.
    partial = file.with_name(file.name + ".part")
    try:
        if not file.exists():
            partial.write_bytes(data)
            os.replace(partial, file)
    finally:
        partial.unlink(missing_ok=True)
    title = (
        parsed.headings[-1]
        if parsed.headings and urlsplit(page_url).path.rstrip("/") != site.archive.rstrip("/")
        else ""
    )
    language = "bn" if any("\u0980" <= char <= "\u09ff" for char in title) else None
    if progress:
        progress("extracting_text")
    report = write_extraction(file, output, expected_language=language)
    now = datetime.now(timezone.utc)
    row = dict.fromkeys(FIELDS, "")
    row.update(
        {
            "source_id": source_id,
            "agency": site.agency,
            "title": title,
            "source_page_url": page_url,
            "official_pdf_url": resolved,
            "downloaded_on": now.astimezone(timezone(timedelta(hours=6))).date().isoformat(),
            "license_status": "to-review",
            "verification_status": "pending_review",
            "local_filename": filename,
            "sha256": checksum,
            "notes": (
                f"Extraction: {report['status']}; verify title, dates, rights and text manually."
            ),
        }
    )
    rows = [previous for previous in rows if previous["source_id"] != source_id] + [row]
    temporary = register.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows({key: csv_cell(value) for key, value in row.items()} for row in rows)
    temporary.replace(register)
    provenance = {
        **row,
        "requested_pdf_url": pdf_url,
        "source_page_sha256": page_hash,
        "downloaded_at": now.isoformat(),
        "content_type": headers.get("content-type", ""),
        "extraction_status": report["status"],
        "page_count": report["page_count"],
    }
    provenance_file.write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return provenance


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    discovery = commands.add_parser("discover")
    discovery.add_argument("--site", required=True, help="Registered source ID.")
    discovery.add_argument(
        "--max-pages",
        type=int,
        default=3,
        help=f"Pages to visit, archive pages included (1-{MAX_DISCOVERY_PAGES}).",
    )
    acquire = commands.add_parser("download")
    acquire.add_argument("--site", required=True, help="Registered source ID.")
    acquire.add_argument("--page-url", required=True)
    acquire.add_argument("--pdf-url", required=True)
    acquire.add_argument("--source-id", required=True)
    args = parser.parse_args()
    try:
        with collector_lock(ROOT) as acquired:
            if not acquired:
                raise RuntimeError("Collector busy; another CLI/worker holds the shared data lock.")
            http = SourceHTTP()
            if args.command == "discover":
                result = discover(http, resolve(args.site), ROOT / "data/processed", args.max_pages)
            else:
                result = download(
                    http, resolve(args.site), args.page_url, args.pdf_url, args.source_id
                )
    except (ValueError, OSError, RuntimeError, httpx.HTTPError) as error:
        parser.exit(1, f"Acquisition failed: {error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
