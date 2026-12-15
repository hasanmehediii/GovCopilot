"""Small, explicit publisher/attachment policy; never a general-purpose URL fetcher."""

import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import unquote, urlsplit

STORAGE_HOST = "objectstorage.ap-dcc-gazipur-1.oraclecloud15.com"
STORAGE_ROOT = "/n/axvjbnqprylg/b/V2Ministry/o/"
EMBEDDED_IPV4 = tuple(
    ipaddress.IPv6Network(prefix) for prefix in ("::/96", "::ffff:0:0/96", "64:ff9b::/96")
)


def require_public_address(value: str) -> None:
    """Fail closed on private, local, reserved or mixed DNS answers before each hop.

    This is a DNS preflight, not connection pinning; deployment egress rules must
    still prevent DNS rebinding between this check and the transport's resolution.
    """
    try:
        answers = socket.getaddrinfo(urlsplit(value).hostname, 443, type=socket.SOCK_STREAM)
    except OSError as error:
        raise ValueError("Source hostname could not be resolved safely.") from error
    addresses = [ipaddress.ip_address(item[4][0]) for item in answers]
    if not addresses or any(
        not addr.is_global or addr.is_multicast or any(addr in prefix for prefix in EMBEDDED_IPV4)
        for addr in addresses
    ):
        raise ValueError("Source hostname resolves to a non-public IP address.")


@dataclass(frozen=True)
class SourceSite:
    """A registered source (services/ingestion/source_registry.py).

    `archive` is the first entry page; `storage_office` is the legacy attachment rule.
    """

    agency: str
    host: str
    archive: str
    storage_office: str = ""
    id: str = ""
    entry_pages: tuple[str, ...] = ()
    attachment_rules: tuple[tuple[str, str], ...] = ()
    document_types: tuple[str, ...] = ()
    method: str = "discovery"
    relevance: str = ""
    status: str = "active"

    def pages(self) -> tuple[str, ...]:
        return self.entry_pages or (self.archive,)

    def rules(self) -> tuple[tuple[str, str], ...]:
        if self.attachment_rules:
            return self.attachment_rules
        if self.storage_office:
            return ((STORAGE_HOST, STORAGE_ROOT + self.storage_office + "/"),)
        return ()


# Built-in definitions: the registry's seed and the fallback before migration 0007.
SITES = {
    "cabinet": SourceSite(
        "Cabinet Division", "cabinet.gov.bd", "/pages/policies/", "office-cabinet", "cabinet"
    ),
    "mopa": SourceSite(
        "Ministry of Public Administration", "mopa.gov.bd", "/pages/policies", "office-mopa",
        "mopa",
    ),
}


def secure_url(value: str) -> bool:
    try:
        url = urlsplit(value)
        return (
            url.scheme == "https"
            and bool(url.hostname)
            and url.port in {None, 443}
            and url.username is None
            and url.password is None
            and not url.fragment
            and not any(char.isspace() or ord(char) < 32 for char in value)
            and "\\" not in value
        )
    except ValueError:
        return False


def government_url(value: str) -> bool:
    return secure_url(value) and urlsplit(value).hostname.endswith(".gov.bd")


def publisher_url(value: str, site: SourceSite) -> bool:
    return secure_url(value) and urlsplit(value).hostname == site.host


def attachment_url(value: str, page_url: str, site: SourceSite | None = None) -> bool:
    """A PDF linked from `page_url` that the source's attachment policy allows.

    With `site`: the page must be on that source's host; the file must be on the same
    host, on a government host (for a government publisher), or under one of its rules.
    Without `site`: the built-in sources (legacy callers such as the corpus register).
    """
    if not secure_url(value) or not secure_url(page_url):
        return False
    sites = [site] if site is not None else list(SITES.values())
    url = urlsplit(value)
    path = unquote(url.path)
    if any(part in {".", ".."} for part in path.split("/")):
        return False
    for candidate in sites:
        if not publisher_url(page_url, candidate):
            continue
        if url.hostname == candidate.host:
            return True
        if government_url(page_url) and government_url(value):
            return True
        rules = candidate.rules()
        if any(url.hostname == host and path.startswith(prefix) for host, prefix in rules):
            return True
    # Legacy behaviour: a government page may link a government-hosted file.
    return site is None and government_url(page_url) and government_url(value)
