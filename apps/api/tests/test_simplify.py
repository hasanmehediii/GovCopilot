"""Section-based Simplify (WORK_ALLOCATION Sojib item 3; docs/guideline/simplify-contract.md)."""

import asyncio
import csv
import hashlib
import inspect
import json
import os
import time

import pytest
from app.main import app
from app.routers import api as routes
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from services.auth.seed_demo import seed
from services.common.config import ROOT, get_settings
from services.common.database import get_engine
from services.common.models import AuditEvent, Chunk, Document, DocumentAccess
from services.ingestion.legal_chunker import chunk_pages
from services.mcp_server.tools import law_tools
from services.rag import simplify
from services.rag.editions import COLUMNS
from services.rag.section_text import SectionError, merge_page, read_section
from services.rag.simplify import Section, SimplifyOutput, explain, validate

SHA = "a" * 64
AMENDING_SHA = "b" * 64
PAGE_1 = (
    "০৭। প্রশিক্ষণ ও উচ্চশিক্ষার বয়সসীমা\n"
    "৭.১ পেশাগত প্রশিক্ষণের ক্ষেত্রে\n"
    "(খ) এসিএডি কোর্সে অংশগ্রহণের সর্বোচ্চ বয়সসীমা হবে ৫০ বছর। "
    "তবে, সচিবগণের পলিসি ডায়ালগে অংশগ্রহণের ক্ষেত্রে কোনো বয়সসীমা নির্ধারিত থাকবে না।\n"
    "৭.২ উচ্চশিক্ষার ক্ষেত্রে\n"
    "পিএইচ.ডি অর্জনের ক্ষেত্রে সর্বোচ্চ বয়সসীমা হবে ৪৫ বছর।"
)
PAGE_2 = (
    "১০৭৩২\nবাংলাদেশ গেজেট, অতিরিক্ত, আগস্ট ১০, ২০২৩\n"
    "কর্মকালীন উচ্চশিক্ষা গ্রহণের ক্ষেত্রে এ বয়সসীমা হবে ৫০ বছর।\n"
    "০৮। আবশ্যিক প্রশিক্ষণ\n"
    "চাকরি স্থায়ীকরণের শর্ত হিসেবে আবশ্যিক প্রশিক্ষণ সম্পন্ন করতে হবে।"
)
AGE_RULE = "পিএইচ.ডি অর্জনের ক্ষেত্রে সর্বোচ্চ বয়সসীমা হবে ৪৫ বছর।"
IN_SERVICE = "কর্মকালীন উচ্চশিক্ষা গ্রহণের ক্ষেত্রে এ বয়সসীমা হবে ৫০ বছর।"
GOOD_OUTPUT = {
    "statements": [
        {
            "text": "পিএইচ.ডি অর্জনের সর্বোচ্চ বয়সসীমা ৪৫ বছর।",
            "kind": "amount",
            "quote": AGE_RULE,
        },
        {
            "text": "কর্মকালীন উচ্চশিক্ষা গ্রহণের বয়সসীমা ৫০ বছর।",
            "kind": "condition",
            "quote": IN_SERVICE,
        },
    ]
}


def add_document(document_id, sha, pages, classification="public", chunk_size=None):
    with Session(get_engine()) as session, session.begin():
        session.add(
            Document(
                id=document_id, title=f"{document_id} নীতিমালা", agency="test",
                official_url="about:blank", sha256=sha, local_filename="missing.pdf",
            )
        )
        session.flush()
        for page, text in pages:
            parts = [text] if chunk_size is None else [
                part for _, part in chunk_pages([(page, text)], chunk_size, 70)
            ]
            for index, part in enumerate(parts):
                session.add(
                    Chunk(
                        id=hashlib.sha256(f"{document_id}:{page}:{index}".encode()).hexdigest(),
                        document_id=document_id, page=page, text=part,
                    )
                )
        if classification:
            session.add(
                DocumentAccess(
                    document_id=document_id, classification=classification,
                    updated_by="test", updated_at=time.time(),
                )
            )


def write_map(path, review_status):
    row = {
        "relation_id": "AMND-ii",
        "original_document_id": "ORIG",
        "original_pdf_sha256": SHA,
        "original_section": "৭.২",
        "original_page": "1",
        "original_clause": AGE_RULE,
        "amending_document_id": "AMND",
        "amending_pdf_sha256": AMENDING_SHA,
        "amending_item": "ii",
        "amending_page": "1",
        "amending_clause": "ii) সর্বোচ্চ বয়সসীমা হবে ৪৭ বছর।",
        "change": "replaced",
        "effective_on": "2026-01-18",
        "effective_evidence": "Same day.",
        "review_status": review_status,
        "reviewer": "Nafisha" if review_status == "verified" else "",
        "reviewed_on": "2026-11-29" if review_status == "verified" else "",
        "notes": "",
    }
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerow(row)


@pytest.fixture
def corpus(database, tmp_path, monkeypatch):
    path = tmp_path / "amendment_map.csv"
    write_map(path, "verified")
    monkeypatch.setenv("EDITION_MAP_FILE", str(path))
    get_settings.cache_clear()
    add_document("ORIG", SHA, [(1, PAGE_1), (2, PAGE_2)], chunk_size=200)
    add_document("AMND", AMENDING_SHA, [(1, "ii) সর্বোচ্চ বয়সসীমা হবে ৪৭ বছর।")])
    return path


def section(label="৭.২", page=1, document_id="ORIG", version=SHA) -> Section:
    result = law_tools.get_section(document_id, version, label, page)
    assert result["code"] is None, result
    return Section.model_validate(result["section"])


def fake_model(monkeypatch, *outputs, delay=0.0):
    calls = []

    async def model_output(messages):
        calls.append(messages)
        if delay:
            await asyncio.sleep(delay)
        output = outputs[min(len(calls), len(outputs)) - 1]
        return output if isinstance(output, str) else json.dumps(output, ensure_ascii=False)

    monkeypatch.setattr(simplify, "_model_output", model_output)
    return calls


# --- reading the section ---------------------------------------------------------------


def test_merge_page_removes_chunk_overlap():
    # Like the real chunker (1600/200): each chunk starts inside the second half of the last.
    parts = [part for _, part in chunk_pages([(1, PAGE_1)], 200, 70)]
    assert len(parts) >= 2
    assert merge_page(list(reversed(parts))) == PAGE_1


def test_section_runs_across_pages_to_the_next_heading(corpus):
    item = section()
    assert item.label == "৭.২ উচ্চশিক্ষার ক্ষেত্রে"
    assert [page.page for page in item.pages] == [1, 2]
    # The gazette page number and running title are not section text.
    assert item.pages[1].text == IN_SERVICE
    assert AGE_RULE in item.pages[0].text and "৭.১" not in item.pages[0].text
    assert not item.truncated


def test_parent_section_keeps_its_subsections(corpus):
    item = section("০৭।")
    assert "৭.১ পেশাগত" in item.pages[0].text and "৭.২ উচ্চশিক্ষার" in item.pages[0].text
    assert "০৮।" not in " ".join(page.text for page in item.pages)


def test_cited_page_inside_a_section_finds_its_heading(corpus):
    assert section("7.2", page=2).label.startswith("৭.২")


@pytest.mark.parametrize(
    ("label", "version", "code"),
    [("৯.১", SHA, "section_not_found"), ("উচ্চশিক্ষা", SHA, "section_invalid"),
     ("৭.২", "c" * 64, "version_not_indexed")],
)
def test_unreadable_requests_name_their_reason(corpus, label, version, code):
    with Session(get_engine()) as session, pytest.raises(SectionError) as error:
        read_section(session, "ORIG", version, label, 1)
    assert error.value.code == code


def test_scope_hides_a_document_and_its_amendment_partner(corpus, monkeypatch):
    monkeypatch.setattr(law_tools, "check", lambda scope, roles: {"documents": ["ORIG"]})
    monkeypatch.setattr(law_tools, "allowed_documents", lambda payload: frozenset({"ORIG"}))
    assert law_tools.get_section("AMND", AMENDING_SHA, "১", 1)["code"] == "document_not_found"
    item = Section.model_validate(law_tools.get_section("ORIG", SHA, "৭.২", 1)["section"])
    assert item.editions == []
    assert "edition_partner_restricted" in item.diagnostic_codes


def test_approved_amendment_marks_the_section_superseded(corpus):
    item = section()
    assert item.applicability == "superseded"
    assert [(link.document_id, link.section, link.review_status) for link in item.editions] == [
        ("AMND", "ii", "approved")
    ]


def test_unreviewed_amendment_is_unresolved(corpus):
    write_map(corpus, "pending")
    item = section()
    assert item.applicability == "unresolved"
    # The link keeps the recorded review state, as search does.
    assert item.editions[0].review_status == "pending"


# --- validation ------------------------------------------------------------------------


def test_valid_statements_keep_page_quote_and_passage(corpus):
    statements = validate(SimplifyOutput.model_validate(GOOD_OUTPUT), section(), "bn")
    assert [(s.page, s.quote) for s in statements] == [(1, AGE_RULE), (2, IN_SERVICE)]
    assert statements[1].chunk_id is not None


@pytest.mark.parametrize(
    ("statement", "code"),
    [
        ({"text": "বয়সসীমা ৪৫ বছর।", "kind": "rule", "quote": "বয়সসীমা হবে ৬০ বছর"},
         "citation_quote_invalid"),
        ({"text": "পিএইচ.ডি অর্জনের সর্বোচ্চ বয়সসীমা ৪৭ বছর।", "kind": "rule", "quote": AGE_RULE},
         "unsupported_number"),
    ],
)
def test_invalid_statements_are_rejected(corpus, statement, code):
    with pytest.raises(ValueError) as error:
        validate(SimplifyOutput(statements=[statement]), section(), "bn")
    assert error.value.code == code


def test_an_omitted_exception_is_rejected(corpus):
    output = {"statements": [{
        "text": "এসিএডি কোর্সে অংশগ্রহণের সর্বোচ্চ বয়সসীমা ৫০ বছর।", "kind": "rule",
        "quote": "এসিএডি কোর্সে অংশগ্রহণের সর্বোচ্চ বয়সসীমা হবে ৫০ বছর।",
    }]}
    with pytest.raises(ValueError) as error:
        validate(SimplifyOutput.model_validate(output), section("৭.১"), "bn")
    assert error.value.code == "missed_exception"
    output["statements"].append({
        "text": "তবে সচিবগণের পলিসি ডায়ালগে কোনো বয়সসীমা নির্ধারিত থাকবে না।",
        "kind": "exception",
        "quote": "তবে, সচিবগণের পলিসি ডায়ালগে অংশগ্রহণের ক্ষেত্রে কোনো বয়সসীমা নির্ধারিত থাকবে না।",
    })
    assert len(validate(SimplifyOutput.model_validate(output), section("৭.১"), "bn")) == 2


# --- generation, cache and review --------------------------------------------------------


def test_generated_draft_is_cached_then_served_reviewed(corpus, monkeypatch):
    calls = fake_model(monkeypatch, GOOD_OUTPUT)
    first = asyncio.run(explain(section(), "bn", external_allowed=True, actor="u1"))
    assert first.status == "generated" and first.explanation.review_status == "draft"
    assert first.explanation.revision == 1
    again = asyncio.run(explain(section(), "bn", external_allowed=True, actor="u1"))
    assert again.status == "generated" and "explanation_cached" in again.diagnostic_codes
    assert len(calls) == 1

    info = simplify.review(first.explanation.id, "approve", "u-reviewer", None)
    assert info.review_status == "reviewed"
    reviewed = asyncio.run(explain(section(), "bn", external_allowed=True, actor="u1"))
    assert reviewed.status == "reviewed" and reviewed.statements == first.statements
    # Another language is a different explanation.
    english = asyncio.run(explain(section(), "en", external_allowed=True, actor="u1"))
    assert english.status == "generated" and len(calls) == 2
    with Session(get_engine()) as session:
        assert session.query(AuditEvent).filter_by(action="explanation_review").count() == 1


def test_changed_source_text_is_not_served_from_cache(corpus, monkeypatch):
    calls = fake_model(monkeypatch, GOOD_OUTPUT)
    first = asyncio.run(explain(section(), "bn", external_allowed=True, actor="u1"))
    simplify.review(first.explanation.id, "approve", "u-reviewer", None)
    with Session(get_engine()) as session, session.begin():
        session.execute(
            update(Chunk)
            .where(Chunk.document_id == "ORIG", Chunk.page == 2)
            .values(text="কর্মকালীন উচ্চশিক্ষা গ্রহণের ক্ষেত্রে এ বয়সসীমা হবে ৫২ বছর।")
        )
    changed = asyncio.run(explain(section(), "bn", external_allowed=True, actor="u1"))
    assert changed.status != "reviewed" and len(calls) == 2


def test_rejected_explanation_is_not_served(corpus, monkeypatch):
    fake_model(monkeypatch, GOOD_OUTPUT)
    first = asyncio.run(explain(section(), "bn", external_allowed=True, actor="u1"))
    simplify.review(first.explanation.id, "approve", "u-reviewer", None)
    simplify.review(first.explanation.id, "reject", "u-reviewer", None)
    fake_model(monkeypatch, "not json")
    after = asyncio.run(explain(section(), "bn", external_allowed=True, actor="u1"))
    assert after.status == "invalid_output" and after.statements == []
    with pytest.raises(simplify.ReviewError):
        simplify.review(first.explanation.id, "approve", "u-reviewer", None)


def test_timeout_keeps_the_original_section_readable(corpus, monkeypatch):
    monkeypatch.setenv("ANSWER_TIME_BUDGET_SECONDS", "1")
    get_settings.cache_clear()
    fake_model(monkeypatch, GOOD_OUTPUT, delay=3)
    result = asyncio.run(explain(section(), "bn", external_allowed=True, actor="u1"))
    assert result.status == "model_unavailable" and "model_timeout" in result.diagnostic_codes
    assert [page.page for page in result.source_pages] == [1, 2]
    assert result.editions and result.statements == []


def test_hosted_model_never_receives_a_non_public_section(corpus, monkeypatch):
    monkeypatch.setenv("ANSWER_PROVIDER", "groq")
    get_settings.cache_clear()
    calls = fake_model(monkeypatch, GOOD_OUTPUT)
    result = asyncio.run(explain(section(), "bn", external_allowed=False, actor="u1"))
    assert result.status == "model_unavailable" and "egress_not_allowed" in result.diagnostic_codes
    assert calls == []


def test_generation_disabled_returns_the_section(corpus, monkeypatch):
    monkeypatch.setenv("ENABLE_ANSWER_GENERATION", "false")
    get_settings.cache_clear()
    result = asyncio.run(explain(section(), "en", external_allowed=True, actor="u1"))
    assert result.status == "model_unavailable" and result.source_pages


# --- HTTP contract with sign-in ---------------------------------------------------------


async def direct_call(name, arguments=None):
    tool = getattr(law_tools, name)
    result = tool(**(arguments or {}))
    return await result if inspect.isawaitable(result) else result


@pytest.fixture
def signed_in(corpus, monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "required")
    monkeypatch.setenv("MCP_SCOPE_KEY", "k" * 48)
    get_settings.cache_clear()
    monkeypatch.setattr(routes, "call_tool", direct_call)
    passwords = seed()
    with TestClient(app) as client:
        def login(username):
            client.cookies.clear()
            response = client.post(
                "/api/auth/login", json={"username": username, "password": passwords[username]}
            )
            assert response.status_code == 200, response.text

        yield client, login


BODY = {"document_id": "ORIG", "version": SHA, "section": "৭.২", "page": 1, "language": "bn"}


def test_officer_simplifies_and_reviewer_approves(signed_in, monkeypatch):
    client, login = signed_in
    fake_model(monkeypatch, GOOD_OUTPUT)
    login("officer.a")
    response = client.post("/api/simplify", json=BODY)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "generated" and body["trace_id"]
    assert body["statements"][0]["page"] == 1 and body["editions"][0]["document_id"] == "AMND"
    explanation = body["explanation"]["id"]

    review_path = f"/api/simplify/explanations/{explanation}/review"
    assert client.post(review_path, json={"decision": "approve"}).status_code == 403
    login("reviewer.a")
    assert client.post(review_path, json={"decision": "approve"}).json()["review_status"] == (
        "reviewed"
    )
    login("officer.a")
    assert client.post("/api/simplify", json=BODY).json()["status"] == "reviewed"


def test_out_of_scope_and_missing_sections_look_alike(signed_in, monkeypatch):
    client, login = signed_in
    fake_model(monkeypatch, GOOD_OUTPUT)
    add_document("HIDDEN", "d" * 64, [(1, PAGE_1)], classification=None)
    login("officer.a")
    hidden = client.post(
        "/api/simplify", json={**BODY, "document_id": "HIDDEN", "version": "d" * 64}
    )
    missing = client.post("/api/simplify", json={**BODY, "document_id": "NOPE"})
    assert hidden.status_code == missing.status_code == 404
    old = client.post("/api/simplify", json={**BODY, "version": "c" * 64})
    assert old.status_code == 409
    assert old.headers["X-Diagnostic-Code"] == "version_not_indexed"
    no_section = client.post("/api/simplify", json={**BODY, "section": "৯.৯"})
    assert no_section.status_code == 404
    assert no_section.headers["X-Diagnostic-Code"] == "section_not_found"


def test_busy_answer_model_still_serves_a_cached_explanation(signed_in, monkeypatch):
    """The shared /ask limit is taken only before a model call, not before the cache."""
    client, login = signed_in
    calls = fake_model(monkeypatch, GOOD_OUTPUT)
    login("officer.a")
    assert client.post("/api/simplify", json=BODY).json()["status"] == "generated"
    monkeypatch.setattr(routes, "questions_in_progress", get_settings().ask_max_concurrent)
    cached = client.post("/api/simplify", json=BODY)
    assert cached.status_code == 200
    assert "explanation_cached" in cached.json()["diagnostic_codes"]
    english = client.post("/api/simplify", json={**BODY, "language": "en"})
    assert english.status_code == 429 and len(calls) == 1
    assert routes.questions_in_progress == get_settings().ask_max_concurrent


def test_signed_out_request_is_refused(signed_in):
    client, _ = signed_in
    client.cookies.clear()
    assert client.post("/api/simplify", json=BODY).status_code == 401


# --- response fixtures for the web app (docs/guideline/simplify-contract.md) ----------

FIXTURES = ROOT / "apps/api/tests/fixtures/simplify"
EXCEPTION_OUTPUT = {"statements": [
    {
        "text": "এসিএডি কোর্সে অংশগ্রহণের সর্বোচ্চ বয়সসীমা ৫০ বছর।",
        "kind": "amount",
        "quote": "এসিএডি কোর্সে অংশগ্রহণের সর্বোচ্চ বয়সসীমা হবে ৫০ বছর।",
    },
    {
        "text": "তবে সচিবগণের পলিসি ডায়ালগে অংশগ্রহণের কোনো বয়সসীমা নির্ধারিত থাকবে না।",
        "kind": "exception",
        "quote": "তবে, সচিবগণের পলিসি ডায়ালগে অংশগ্রহণের ক্ষেত্রে কোনো বয়সসীমা নির্ধারিত থাকবে না।",
    },
]}


def stable(response) -> dict:
    """No trace IDs, clock values or build digests, so the fixtures change only with the
    contract."""
    body = response.json()
    if "error" in body:
        body["error"]["trace_id"] = "<trace-id>"
    if body.get("trace_id"):
        body["trace_id"] = "<trace-id>"
    if body.get("reviewed_at"):
        body["reviewed_at"] = "<unix-time>"
    if (body.get("explanation") or {}).get("reviewed_at"):
        body["explanation"]["reviewed_at"] = "<unix-time>"
    for key in body.get("versions", {}):
        if key != "answer_provider":
            body["versions"][key] = f"<{key}>"
    return {"status": response.status_code, "body": body}


def simplify_cases(client, login, monkeypatch) -> dict:
    cases = {}

    def case(name, request, response):
        cases[name] = {"request": request, **stable(response)}
        return response

    login("officer.a")
    fake_model(monkeypatch, EXCEPTION_OUTPUT)
    body = {**BODY, "section": "৭.১ পেশাগত প্রশিক্ষণের ক্ষেত্রে"}
    case("supported-clause", f"POST /api/simplify {json.dumps(body, ensure_ascii=False)}",
         client.post("/api/simplify", json=body))
    fake_model(monkeypatch, GOOD_OUTPUT)
    generated = case(
        "amended-clause", f"POST /api/simplify {json.dumps(BODY, ensure_ascii=False)}",
        client.post("/api/simplify", json=BODY),
    )
    explanation = generated.json()["explanation"]["id"]
    path = f"/api/simplify/explanations/{explanation}/review"
    case("review-forbidden", f'POST {path} {{"decision": "approve"}} (officer.a)',
         client.post(path, json={"decision": "approve"}))
    login("reviewer.a")
    case("review-approved", f'POST {path} {{"decision": "approve"}} (reviewer.a)',
         client.post(path, json={"decision": "approve"}))
    login("officer.a")
    case("reviewed", "POST /api/simplify (same body, after approval)",
         client.post("/api/simplify", json=BODY))
    english = {**BODY, "language": "en"}
    fake_model(monkeypatch, "{\"statements\": [")
    case("invalid-output", "POST /api/simplify (language en; model output fails validation)",
         client.post("/api/simplify", json=english))
    monkeypatch.setenv("ENABLE_ANSWER_GENERATION", "false")
    get_settings.cache_clear()
    case("model-unavailable", "POST /api/simplify (language en; generation off or timed out)",
         client.post("/api/simplify", json=english))
    case("section-not-found", 'POST /api/simplify {"section": "৯.৯", ...}',
         client.post("/api/simplify", json={**BODY, "section": "৯.৯"}))
    case("version-not-indexed", 'POST /api/simplify {"version": "ccc…", ...}',
         client.post("/api/simplify", json={**BODY, "version": "c" * 64}))
    case("out-of-scope", 'POST /api/simplify {"document_id": "DEMO-RESTRICTED-B", ...}',
         client.post("/api/simplify", json={**BODY, "document_id": "DEMO-RESTRICTED-B"}))
    return cases


def test_web_fixtures_match_the_api(signed_in, monkeypatch):
    """apps/api/tests/fixtures/simplify/*.json are real responses; regenerate with
    UPDATE_SIMPLIFY_FIXTURES=1 when the contract changes on purpose."""
    client, login = signed_in
    cases = simplify_cases(client, login, monkeypatch)
    if os.environ.get("UPDATE_SIMPLIFY_FIXTURES") == "1":
        FIXTURES.mkdir(parents=True, exist_ok=True)
        for name, case in cases.items():
            (FIXTURES / f"{name}.json").write_text(
                json.dumps(case, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
    for name, case in cases.items():
        stored = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
        assert stored == case, name
