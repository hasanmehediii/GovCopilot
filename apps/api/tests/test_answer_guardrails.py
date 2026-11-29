"""Abstention, quote edge tolerance, short evidence ids and the number check."""

import json

import httpx
import pytest

from services.common.contracts import Evidence, SearchResult
from services.rag import generator
from services.rag.guardrails import (
    GroundedOutput,
    check_claim_grounding,
    check_numbers_supported,
    trim_edge_marks,
    validate_citations,
)

TEXT = "(ক) প্রার্থীকে বাংলাদেশের নাগরিক হইতে হইবে;\nমেয়াদ সর্বনিম্ন ৩ (তিন) মাস।"


def evidence(chunk_id="CHUNK-A", text=TEXT):
    return Evidence(
        chunk_id=chunk_id,
        document_id="SYN-1",
        title="Synthetic policy 2023",
        agency="Test",
        page=2,
        text=text,
        official_url="https://example.test/a.pdf",
        score=1,
        retrieval_methods=["lexical"],
    )


def output(quote, chunk_id="CHUNK-A", answer="Synthetic"):
    return GroundedOutput(answer=answer, citations=[{"chunk_id": chunk_id, "quote": quote}])


@pytest.mark.parametrize(
    "quote",
    [
        "“প্রার্থীকে বাংলাদেশের নাগরিক হইতে হইবে”",  # added quotation marks
        "প্রার্থীকে বাংলাদেশের নাগরিক হইতে হইবে।",  # ; swapped for ।
        "(ক) প্রার্থীকে বাংলাদেশের নাগরিক হইতে হইবে;",  # exact
    ],
)
def test_edge_marks_are_tolerated_and_the_verbatim_span_is_returned(quote):
    citation = validate_citations(output(quote), [evidence()])[0]
    assert citation.quote.strip(" ;।“”") in TEXT
    assert "“" not in citation.quote and "।" not in citation.quote


@pytest.mark.parametrize(
    "quote",
    [
        "প্রার্থীকে ভারতের নাগরিক হইতে হইবে",  # changed word
        "মেয়াদ সর্বনিম্ন ৪ (চার) মাস",  # changed number
        "“।;”",  # only marks
    ],
)
def test_inner_changes_are_still_rejected(quote):
    with pytest.raises(ValueError):
        validate_citations(output(quote), [evidence()])


def test_trim_never_touches_the_inside():
    assert trim_edge_marks("“ক; খ।”") == "ক; খ"


def test_numbers_must_come_from_quotes_question_or_title():
    cited = validate_citations(output("মেয়াদ সর্বনিম্ন ৩ (তিন) মাস"), [evidence()])
    check_numbers_supported("মেয়াদ ৩ মাস; নীতিমালা 2023।", cited, "মেয়াদ কত?")
    check_numbers_supported("৫ নম্বর প্রশ্নের উত্তর ৩ মাস।", cited, "প্রশ্ন ৫")
    with pytest.raises(ValueError, match="12"):
        check_numbers_supported("মাসিক ভাতা টাকা ১২:০০।", cited, "ভাতা কত?")


def fake_chat(monkeypatch, content, seen=None):
    def respond(request):
        if seen is not None:
            seen.append(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": content}})

    client = httpx.AsyncClient
    monkeypatch.setattr(
        generator.httpx,
        "AsyncClient",
        lambda **kwargs: client(transport=httpx.MockTransport(respond), **kwargs),
    )


@pytest.mark.asyncio
async def test_empty_citations_mean_not_found_and_hide_model_text(monkeypatch):
    fake_chat(monkeypatch, json.dumps({"answer": "Invented 99 days", "citations": []}))
    answer = await generator.generate_answer("q", "en", SearchResult(evidence=[evidence()]))
    assert answer.status == "not_found"
    assert "99" not in answer.answer
    assert answer.evidence and not answer.citations


@pytest.mark.asyncio
async def test_short_ids_map_back_to_chunk_ids(monkeypatch):
    seen = []
    content = json.dumps(
        {"answer": "৩ মাস", "citations": [{"chunk_id": "E2", "quote": "সর্বনিম্ন ৩ (তিন) মাস"}]}
    )
    fake_chat(monkeypatch, content, seen)
    search = SearchResult(evidence=[evidence("CHUNK-A", "অন্য অংশ"), evidence("CHUNK-B")])
    answer = await generator.generate_answer("মেয়াদ?", "bn", search)
    assert answer.status == "grounded"
    assert answer.citations[0].chunk_id == "CHUNK-B"
    prompt = json.loads(seen[0]["messages"][1]["content"])
    assert [item["id"] for item in prompt["excerpts"]] == ["E1", "E2"]
    assert "CHUNK-B" not in seen[0]["messages"][1]["content"]
    system = seen[0]["messages"][0]["content"]
    assert "Answer language: bn." in system and '{"answer": "NOT_FOUND"' in system


@pytest.mark.asyncio
async def test_unsupported_number_is_rejected(monkeypatch):
    content = json.dumps(
        {"answer": "ভাতা ১২ টাকা", "citations": [{"chunk_id": "E1", "quote": "সর্বনিম্ন ৩ (তিন) মাস"}]}
    )
    fake_chat(monkeypatch, content)
    answer = await generator.generate_answer("ভাতা?", "bn", SearchResult(evidence=[evidence()]))
    assert answer.status == "invalid_citations"
    assert not answer.citations


def test_question_numbers_cannot_bypass_unsupported_facts():
    # Question asks "Is the leave 90 days?" but quote has no 90
    cited = validate_citations(output("মেয়াদ সর্বনিম্ন ৩ (তিন) মাস"), [evidence()])
    with pytest.raises(ValueError, match="90"):
        check_numbers_supported("ছুটি ৯০ দিন।", cited, "ছুটি কি ৯০ দিন?")


def test_spelled_out_numbers_are_enforced():
    cited = validate_citations(output("মেয়াদ সর্বনিম্ন ৩ (তিন) মাস"), [evidence()])
    # Spelled-out 3 / তিন matches quote
    check_numbers_supported("মেয়াদ তিন মাস।", cited, "মেয়াদ কত?")

    # Spelled-out 90 / ninety absent from quote is rejected
    with pytest.raises(ValueError, match="90"):
        check_numbers_supported("মেয়াদ নব্বই দিন।", cited, "মেয়াদ কত?")
    with pytest.raises(ValueError, match="90"):
        check_numbers_supported("Leave is ninety days.", cited, "Leave duration?")


def test_claim_grounding_rejects_hallucinated_and_contradictory_claims():
    ev = evidence(
        chunk_id="C1",
        text="Officers may take earned leave subject to approval of the controlling officer.",
    )
    # The snippet "earned leave" is cited, but the claim contradicts the source
    cited = validate_citations(
        output(quote="earned leave", chunk_id="C1"),
        [ev],
    )
    with pytest.raises(ValueError, match="unsupported modifier|not sufficiently grounded"):
        check_claim_grounding(
            "Officers are entitled to unlimited leave without any approval.", cited
        )


@pytest.mark.asyncio
async def test_contradicting_answer_fails_guardrail_in_generator(monkeypatch):
    ev = evidence(
        chunk_id="C1",
        text="Officers may take earned leave subject to approval of the controlling officer.",
    )
    content = json.dumps(
        {
            "answer": "Officers are entitled to unlimited leave without any approval.",
            "citations": [{"chunk_id": "E1", "quote": "earned leave"}],
        }
    )
    fake_chat(monkeypatch, content)
    answer = await generator.generate_answer("Leave rules?", "en", SearchResult(evidence=[ev]))
    assert answer.status == "invalid_citations"
    assert not answer.citations


@pytest.mark.asyncio
async def test_generator_handles_ollama_timeout_explicitly(monkeypatch):
    def timeout_respond(request):
        raise httpx.ReadTimeout("Ollama took too long")

    client = httpx.AsyncClient
    monkeypatch.setattr(
        generator.httpx,
        "AsyncClient",
        lambda **kwargs: client(transport=httpx.MockTransport(timeout_respond), **kwargs),
    )
    answer = await generator.generate_answer("q", "en", SearchResult(evidence=[evidence()]))
    assert answer.status == "model_unavailable"
    assert "model_timeout" in answer.warnings
    assert "too long" in answer.answer


@pytest.mark.asyncio
async def test_generation_can_be_disabled_without_losing_evidence(monkeypatch):
    monkeypatch.setenv("ENABLE_ANSWER_GENERATION", "false")

    async def unexpected_request(*args, **kwargs):
        pytest.fail("The evidence-only path must not call a model.")

    monkeypatch.setattr(generator, "_ollama_content", unexpected_request)
    monkeypatch.setattr(generator, "generate_content", unexpected_request)
    passages = [evidence()]
    answer = await generator.generate_answer("মেয়াদ?", "bn", SearchResult(evidence=passages))
    assert answer.status == "model_unavailable" and answer.generation_attempts == 0
    assert "generation_disabled" in answer.diagnostic_codes
    assert answer.evidence == passages and not answer.citations
    empty = await generator.generate_answer("মেয়াদ?", "bn", SearchResult())
    assert empty.status == "not_found"


@pytest.mark.asyncio
async def test_not_found_answer_with_citations_treated_as_abstention(monkeypatch):
    # Issue #62: Abstention with citations must return status="not_found"
    content = json.dumps(
        {
            "answer": "NOT_FOUND",
            "citations": [{"chunk_id": "E1", "quote": "সর্বনিম্ন ৩ (তিন) মাস"}],
        }
    )
    fake_chat(monkeypatch, content)
    answer = await generator.generate_answer("মেয়াদ?", "bn", SearchResult(evidence=[evidence()]))
    assert answer.status == "not_found"
    assert not answer.citations


@pytest.mark.asyncio
async def test_null_message_content_handled_gracefully(monkeypatch):
    # Issue #62: Null Ollama response content returns invalid_citations
    def respond(request):
        return httpx.Response(200, json={"message": {"content": None}})

    client = httpx.AsyncClient
    monkeypatch.setattr(
        generator.httpx,
        "AsyncClient",
        lambda **kwargs: client(transport=httpx.MockTransport(respond), **kwargs),
    )
    answer = await generator.generate_answer("q", "en", SearchResult(evidence=[evidence()]))
    assert answer.status == "invalid_citations"


@pytest.mark.asyncio
async def test_bracketed_and_case_insensitive_chunk_ids_mapped(monkeypatch):
    # Issue #62: [E1] and lowercase e1 mapped properly
    content = json.dumps(
        {"answer": "মেয়াদ ৩ মাস", "citations": [{"chunk_id": "[e1]", "quote": "সর্বনিম্ন ৩ (তিন) মাস"}]}
    )
    fake_chat(monkeypatch, content)
    answer = await generator.generate_answer("মেয়াদ?", "bn", SearchResult(evidence=[evidence()]))
    assert answer.status == "grounded"
    assert answer.citations[0].chunk_id == "CHUNK-A"


@pytest.mark.asyncio
async def test_ollama_request_includes_num_ctx(monkeypatch):
    # Issue #49: Ollama context window configuration
    seen = []
    fake_chat(
        monkeypatch,
        json.dumps(
            {"answer": "৩ মাস", "citations": [{"chunk_id": "E1", "quote": "সর্বনিম্ন ৩ (তিন) মাস"}]}
        ),
        seen,
    )
    await generator.generate_answer("মেয়াদ?", "bn", SearchResult(evidence=[evidence()]))
    assert seen[0]["options"]["num_ctx"] == 8192


def test_bangla_negation_noy_not_treated_as_number():
    # Issue #62: 'নয়' (is not) must not trigger unsupported number 9
    ev = evidence(chunk_id="C1", text="এই ক্ষেত্রে অর্জিত ছুটি প্রযোজ্য হইবে না।")
    cited = validate_citations(
        output(quote="প্রযোজ্য হইবে না", chunk_id="C1"),
        [ev],
    )
    # 'নয়' in answer should NOT extract number 9
    check_numbers_supported("এই ক্ষেত্রে অর্জিত ছুটি প্রযোজ্য নয়।", cited)


def test_excerpt_labels_stripped_from_number_check():
    # Issue #62: [E3] or E3 repeated in answer must not extract 3
    ev = evidence(chunk_id="C1", text="প্রার্থীকে বাংলাদেশের নাগরিক হইতে হইবে।")
    cited = validate_citations(
        output(quote="প্রার্থীকে বাংলাদেশের নাগরিক হইতে হইবে", chunk_id="C1"),
        [ev],
    )
    check_numbers_supported("প্রার্থীকে নাগরিক হতে হবে [E3]।", cited)


def test_akram_security_review_grounding_bypass_cases():
    # Issue #31: Verified against reviewer test cases
    quote_text = "Officers are entitled to 30 days of earned leave each year."
    ev = evidence(chunk_id="C1", text=quote_text)
    cited = validate_citations(
        output(quote=quote_text, chunk_id="C1"),
        [ev],
    )

    # 1. Meaning reversal via negation
    with pytest.raises(ValueError, match="reverses meaning|unsupported modifier"):
        check_claim_grounding(
            "Officers are not entitled to 30 days of earned leave each year.", cited
        )

    # 2. Question-reference allowance bypass
    with pytest.raises(ValueError, match="90"):
        check_numbers_supported(
            "Officers are entitled to 90 days of earned leave (question 90).",
            cited,
            "Is leave 90 days?",
        )

    # 3. Word boundary on 'q' (Iraq)
    with pytest.raises(ValueError, match="90"):
        check_numbers_supported(
            "Officers in Iraq 90 days.",
            cited,
            "Iraq 90",
        )

    # 4. Fullwidth digits
    with pytest.raises(ValueError, match="90"):
        check_numbers_supported(
            "Officers are entitled to ９０ days.",
            cited,
        )

    # 5. Arabic-Indic digits
    with pytest.raises(ValueError, match="90"):
        check_numbers_supported(
            "Officers are entitled to ٩٠ days.",
            cited,
        )

    # 6. Ordinals and multipliers
    with pytest.raises(ValueError, match="5"):
        check_numbers_supported(
            "Officers get the fifth grade leave each year.",
            cited,
        )

    # 7. Un-grounded short sentences
    ungrounded_text = (
        "Officers dismissed. Pension revoked. "
        "Officers are entitled to 30 days of earned leave each year."
    )
    with pytest.raises(ValueError, match="not grounded"):
        check_claim_grounding(ungrounded_text, cited)

    # 10. Number swap between entities
    ev_swap = evidence(chunk_id="C2", text="Section 3 allows 10 days of leave.")
    cited_swap = validate_citations(
        output(quote="Section 3 allows 10 days of leave.", chunk_id="C2"),
        [ev_swap],
    )
    with pytest.raises(ValueError, match="not associated with its cited context"):
        check_numbers_supported("Section 10 allows 3 days of leave.", cited_swap)
