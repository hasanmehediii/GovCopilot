"""Bounded official-source discovery and PDF acquisition into a pending-review register."""

import argparse
import csv
import hashlib
import json
import re
import time
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from services.common.config import ROOT
from services.ingestion.ocr_pipeline import MAX_PDF_BYTES, write_extraction
from services.ingestion.source_policy import (
    SITES,
    SourceSite,
    attachment_url,
    publisher_url,
    secure_url,
)

USER_AGENT = "GovCopilotSourceCollector/0.1"
HTML_LIMIT = 4 * 1024 * 1024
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
        self._link = None
        self._heading = None
        self._hidden = 0
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag in {"script", "style"}:
            self._hidden += 1
        if self._hidden:
            return
        if tag == "a" and values.get("href"):
            self._link = [values["href"], []]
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

    def handle_data(self, data):
        value = " ".join(data.split())
        if self._hidden or not value:
            return
        self.text.append(value)
        if self._link is not None:
            self._link[1].append(value)
        if self._heading is not None:
            self._heading.append(value)


class SourceHTTP:
    def __init__(self, client: httpx.Client, delay: float = 1.0):
        self.client = client
        self.delay = max(1.0, delay)
        self.last_request = 0.0
        self.robots = {}

    def _request(self, url, allowed, limit):
        for _ in range(6):
            if not allowed(url):
                raise ValueError("URL or redirect is outside the selected source policy.")
            time.sleep(max(0, self.last_request + self.delay - time.monotonic()))
            self.last_request = time.monotonic()
            with self.client.stream("GET", url, headers={"User-Agent": USER_AGENT}) as response:
                if response.is_redirect:
                    location = response.headers.get("location")
                    if not location:
                        raise ValueError("Redirect has no Location header.")
                    url = urljoin(url, location)
                    continue
                if int(response.headers.get("content-length", "0")) > limit:
                    raise ValueError("Response exceeds the download size limit.")
                data = bytearray()
                for chunk in response.iter_bytes():
                    data.extend(chunk)
                    if len(data) > limit:
                        raise ValueError("Response exceeds the download size limit.")
                return url, response.status_code, response.headers, bytes(data)
        raise ValueError("Too many redirects.")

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


def pdf_links(parsed: SourceHTML, page_url: str):
    found = {}
    for href, label in parsed.links:
        url = urldefrag(urljoin(page_url, href))[0]
        if urlsplit(url).path.lower().endswith(".pdf") and attachment_url(url, page_url):
            found.setdefault(url, label)
    return found


def discover(http: SourceHTTP, site: SourceSite, output: Path, max_pages=3):
    if not 1 <= max_pages <= 20:
        raise ValueError("max-pages must be between 1 and 20.")
    queue = [f"https://{site.host}{site.archive}"]
    visited = set()
    candidates = {}
    while queue and len(visited) < max_pages:
        page_url = queue.pop(0)
        if page_url in visited:
            continue
        visited.add(page_url)
        resolved, parsed, checksum = read_page(http, page_url, site, output)
        for url in pdf_links(parsed, resolved):
            candidate = {
                "source_page_url": resolved,
                "official_pdf_url": url,
                "title": (
                    parsed.headings[-1]
                    if parsed.headings
                    and urlsplit(resolved).path.rstrip("/") != site.archive.rstrip("/")
                    else ""
                ),
                "source_page_sha256": checksum,
                "verification_status": "pending_review",
            }
            if url not in candidates or candidate["title"]:
                candidates[url] = candidate
        for href, _ in parsed.links:
            target = urldefrag(urljoin(resolved, href))[0]
            if (
                publisher_url(target, site)
                and urlsplit(target).path.startswith(site.archive.rstrip("/") + "/")
                and target not in visited
                and target not in queue
            ):
                queue.append(target)
    result = {
        "agency": site.agency,
        "visited_pages": sorted(visited),
        "candidates": list(candidates.values()),
        "remaining_pages": len(queue),
        "requires_human_review": True,
        "note": "Static HTML only. Zero results may mean layout/JavaScript changes.",
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / f"{site.host}.discovery.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return result


def download(http, site, page_url, pdf_url, source_id, root=ROOT):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", source_id):
        raise ValueError("Invalid source ID; use letters, numbers, underscores or hyphens.")
    output = root / "data/processed"
    page_url, parsed, page_hash = read_page(http, page_url, site, output)
    if pdf_url not in pdf_links(parsed, page_url):
        raise ValueError("PDF must be linked by the selected official source page.")
    resolved, headers, data = http.fetch(
        pdf_url, lambda target: attachment_url(target, page_url), MAX_PDF_BYTES
    )
    if not data.lstrip().startswith(b"%PDF-"):
        raise ValueError("Download is not a PDF; HTML error pages are never saved as PDFs.")
    checksum = hashlib.sha256(data).hexdigest()
    register = output / "source_candidates.csv"
    rows = []
    if register.exists():
        with register.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
    for row in rows:
        if row["source_id"] == source_id and row["sha256"] != checksum:
            raise ValueError("Source ID has changed content; assign a new edition/source ID.")
    filename = f"{source_id}-{checksum[:16]}.pdf"
    raw = root / "data/raw"
    raw.mkdir(parents=True, exist_ok=True)
    file = raw / filename
    if file.exists() and hashlib.sha256(file.read_bytes()).hexdigest() != checksum:
        raise ValueError("Existing local PDF checksum mismatch; investigate before retrying.")
    file.write_bytes(data)
    title = (
        parsed.headings[-1]
        if parsed.headings and urlsplit(page_url).path.rstrip("/") != site.archive.rstrip("/")
        else ""
    )
    language = "bn" if any("\u0980" <= char <= "\u09ff" for char in title) else None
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
        writer.writerows(rows)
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
    (output / f"{file.stem}.provenance.json").write_text(
        json.dumps(provenance, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return provenance


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    discovery = commands.add_parser("discover")
    discovery.add_argument("--site", choices=SITES, required=True)
    discovery.add_argument("--max-pages", type=int, default=3)
    acquire = commands.add_parser("download")
    acquire.add_argument("--site", choices=SITES, required=True)
    acquire.add_argument("--page-url", required=True)
    acquire.add_argument("--pdf-url", required=True)
    acquire.add_argument("--source-id", required=True)
    args = parser.parse_args()
    try:
        with httpx.Client(
            timeout=30, follow_redirects=False, transport=httpx.HTTPTransport(retries=2)
        ) as client:
            http = SourceHTTP(client)
            if args.command == "discover":
                result = discover(http, SITES[args.site], ROOT / "data/processed", args.max_pages)
            else:
                result = download(
                    http, SITES[args.site], args.page_url, args.pdf_url, args.source_id
                )
    except (ValueError, OSError, RuntimeError, httpx.HTTPError) as error:
        parser.exit(1, f"Acquisition failed: {error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
