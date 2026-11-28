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
    agency: str
    host: str
    archive: str
    storage_office: str


SITES = {
    "cabinet": SourceSite(
        "Cabinet Division", "cabinet.gov.bd", "/pages/policies/", "office-cabinet"
    ),
    "mopa": SourceSite(
        "Ministry of Public Administration", "mopa.gov.bd", "/pages/policies", "office-mopa"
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


def attachment_url(value: str, page_url: str) -> bool:
    if not government_url(page_url) or not secure_url(value):
        return False
    if government_url(value):
        return True
    url = urlsplit(value)
    for site in SITES.values():
        prefix = STORAGE_ROOT + site.storage_office + "/"
        path = unquote(url.path)
        if (
            publisher_url(page_url, site)
            and url.hostname == STORAGE_HOST
            and path.startswith(prefix)
            and not any(part in {".", ".."} for part in path.split("/"))
        ):
            return True
    return False
