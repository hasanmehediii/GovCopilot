"""Registered sources (WORK_ALLOCATION.md, Akram item 1). Network responses are synthetic."""

import json

import httpx
import pytest
from app.main import app
from fastapi.testclient import TestClient
from pydantic import ValidationError

import services.ingestion.acquire as acquire
from services.auth.seed_demo import seed
from services.common.config import ROOT, get_settings
from services.ingestion import source_registry
from services.ingestion.acquire import SourceHTTP, discover
from services.ingestion.job_contracts import AcquisitionRequest
from services.ingestion.source_policy import attachment_url
from services.ingestion.source_registry import SourceDefinition, SourceUnavailable, resolve

GAZETTE = {
    "id": "dpp-gazette",
    "publisher": "Department of Printing and Publications (Bangladesh Gazette)",
    "method": "external_publisher",
    "host": "dpp.gov.bd",
    "entry_pages": [],
    "attachment_rules": [],
    "document_types": ["gazette"],
    "relevance": "Official gazette editions of rules that MoPA policies cite.",
}
GAZETTE_PAGE = "https://dpp.gov.bd/upload_file/gazettes/fixture"
GAZETTE_PDF = "https://dpp.gov.bd/upload_file/gazettes/fixture.pdf"


def write_config(tmp_path, extra=()):
    config = json.loads((ROOT / "data/source_registry.json").read_text(encoding="utf-8"))
    config["sources"].extend(extra)
    path = tmp_path / "registry.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    return path


def test_repository_configuration_is_valid():
    ids = [item.id for item in source_registry.load_config()]
    assert ids == ["mopa", "cabinet"]  # existing IDs stay: queued jobs refer to them


@pytest.mark.parametrize(
    "change, message",
    [
        ({"method": "operator_submitted"}, "no host"),
        ({"host": "dpp.gov.bd:8443"}, "lowercase DNS host"),
        ({"method": "discovery"}, "listing"),
        ({"entry_pages": ["/pages/../admin"]}, "absolute paths"),
        ({"attachment_rules": [{"host": "x.gov.bd", "path_prefix": "/files"}]}, "start and end"),
        ({"id": "Bad ID"}, "pattern"),
    ],
)
def test_definitions_are_validated(change, message):
    with pytest.raises(ValidationError, match=message):
        SourceDefinition.model_validate({**GAZETTE, **change})


def test_second_publisher_through_configuration(database, tmp_path):
    with pytest.raises(ValueError, match="Unknown source"):
        AcquisitionRequest(
            kind="download", site="dpp-gazette", source_id="GAZ-1",
            source_page_url=GAZETTE_PAGE, pdf_url=GAZETTE_PDF,
        )
    result = source_registry.sync(write_config(tmp_path, [GAZETTE]))
    assert [item["id"] for item in result] == ["mopa", "cabinet", "dpp-gazette"]
    request = AcquisitionRequest(
        kind="download", site="dpp-gazette", source_id="GAZ-1",
        source_page_url=GAZETTE_PAGE, pdf_url=GAZETTE_PDF,
    )
    assert request.site == "dpp-gazette"
    # An external publisher is collected by explicit download only, not by discovery.
    with pytest.raises(ValidationError, match="explicit download"):
        AcquisitionRequest(kind="discover", site="dpp-gazette")
    # Its pages cannot borrow another source's attachment rules.
    with pytest.raises(ValidationError, match="Publisher page"):
        AcquisitionRequest(
            kind="download", site="dpp-gazette", source_id="GAZ-2",
            source_page_url="https://mopa.gov.bd/pages/policies/x", pdf_url=GAZETTE_PDF,
        )


def test_pause_stops_new_and_queued_work_and_sync_does_not_resume(database, tmp_path):
    source_registry.sync(write_config(tmp_path))
    assert AcquisitionRequest(kind="discover", site="mopa").site == "mopa"
    source_registry.set_status("mopa", "paused", "u-source-admin")
    with pytest.raises(ValidationError, match="paused"):
        AcquisitionRequest(kind="discover", site="mopa")
    # The worker validates persisted requests again, so queued jobs stop too.
    with pytest.raises(SourceUnavailable):
        resolve("mopa")
    source_registry.sync(write_config(tmp_path))
    with pytest.raises(SourceUnavailable, match="paused"):
        resolve("mopa")
    source_registry.set_status("mopa", "active", "u-source-admin")
    assert resolve("mopa").pages()[0] == "/pages/policies"


def test_operator_submitted_source_is_not_collectable(database):
    source_registry.register(
        SourceDefinition.model_validate(
            {
                "id": "mopa-supplied",
                "publisher": "Ministry of Public Administration (supplied)",
                "method": "operator_submitted",
                "relevance": "Documents the ministry supplies with permission to use them.",
            }
        ),
        "u-source-admin",
    )
    with pytest.raises(SourceUnavailable, match="no web collection"):
        resolve("mopa-supplied")
    assert resolve("mopa-supplied", collectable=False).method == "operator_submitted"


def test_attachment_rules_are_per_source(database, tmp_path):
    source_registry.sync(write_config(tmp_path, [GAZETTE]))
    gazette, mopa = resolve("dpp-gazette"), resolve("mopa")
    assert attachment_url(GAZETTE_PDF, GAZETTE_PAGE, gazette)
    assert not attachment_url(GAZETTE_PDF, GAZETTE_PAGE, mopa)
    storage = "https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com"
    mopa_file = f"{storage}/n/axvjbnqprylg/b/V2Ministry/o/office-mopa/2026/x.pdf"
    cabinet_file = f"{storage}/n/axvjbnqprylg/b/V2Ministry/o/office-cabinet/2026/x.pdf"
    page = "https://mopa.gov.bd/pages/policies/x"
    assert attachment_url(mopa_file, page, mopa)
    assert not attachment_url(cabinet_file, page, mopa)


def test_discovery_reads_every_registered_listing(database, tmp_path, monkeypatch):
    source_registry.sync(write_config(tmp_path))
    storage = "https://objectstorage.ap-dcc-gazipur-1.oraclecloud15.com"
    files = {
        "/pages/policies": f"{storage}/n/axvjbnqprylg/b/V2Ministry/o/office-mopa/p.pdf",
        "/pages/notification-circulars": (
            f"{storage}/n/axvjbnqprylg/b/V2Ministry/o/office-mopa/c.pdf"
        ),
    }

    def handler(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        link = files.get(request.url.path.rstrip("/"))
        html = f'<h2>তালিকা</h2><a href="{link}">PDF</a>' if link else "<p>empty</p>"
        return httpx.Response(200, text=html, headers={"content-type": "text/html"})

    monkeypatch.setattr("services.ingestion.acquire.time.sleep", lambda _: None)
    monkeypatch.setattr(acquire, "require_public_address", lambda _: None)
    with httpx.MockTransport(handler) as transport:
        result = discover(SourceHTTP(transport), resolve("mopa"), tmp_path, max_pages=6)
    assert result["source"] == "mopa" and len(result["entry_pages"]) == 6
    found = {item["official_pdf_url"]: item["entry_page"] for item in result["candidates"]}
    assert found == {url: path for path, url in files.items()}
    assert all(item["source"] == "mopa" for item in result["candidates"])


def test_source_api_is_source_admin_only(database, monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "required")
    monkeypatch.setenv("MCP_SCOPE_KEY", "k" * 48)
    get_settings.cache_clear()
    passwords = seed()
    with TestClient(app) as client:

        def login(user):
            client.cookies.clear()
            client.post(
                "/api/auth/login", json={"username": user, "password": passwords[user]}
            )

        login("officer.a")
        assert client.get("/api/sources").status_code == 403
        assert client.put("/api/sources/dpp-gazette", json=GAZETTE).status_code == 403
        login("source.admin")
        created = client.put("/api/sources/dpp-gazette", json=GAZETTE)
        assert created.status_code == 200 and created.json()["created"] is True
        mismatch = client.put("/api/sources/other", json=GAZETTE)
        assert mismatch.json()["error"]["code"] == "source_id_mismatch"
        paused = client.post("/api/sources/dpp-gazette/pause")
        assert paused.json()["status"] == "paused"
        missing = client.post("/api/sources/nothing-here/pause")
        assert missing.status_code == 404 and missing.json()["error"]["code"] == "source_not_found"
        rows = client.get("/api/sources").json()["sources"]
        listed = {item["id"]: item["status"] for item in rows}
        assert listed == {"mopa": "active", "cabinet": "active", "dpp-gazette": "paused"}
