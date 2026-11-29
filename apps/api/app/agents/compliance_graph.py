"""Baseline cited Q&A graph. Legal compliance verdicts are not implemented."""

from time import perf_counter
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.tool_policy import call_qa_tool
from services.common.contracts import AskResponse, SearchResult, TraceStep
from services.pii.analyzer import detect
from services.rag.diagnostics import RetrievalUnavailable
from services.rag.generator import generate_answer


class QuestionState(TypedDict, total=False):
    question: str
    language: str
    top_k: int
    document_id: str | None
    # Signed MCP scope and the public document IDs (None when AUTH_MODE=off).
    scope: str | None
    public_documents: frozenset | None
    trace: list[TraceStep]
    search: SearchResult
    response: AskResponse


async def retrieve(state: QuestionState) -> dict:
    started = perf_counter()
    try:
        result = await call_qa_tool(
            "search_laws",
            {
                "query": state["question"],
                "top_k": state["top_k"],
                "document_id": state.get("document_id"),
                **({"scope": state["scope"]} if state.get("scope") else {}),
            },
        )
        search = SearchResult.model_validate(result)
    except Exception as error:
        raise RetrievalUnavailable("Evidence retrieval unavailable") from error
    return {
        "search": search,
        "trace": [
            TraceStep(
                action="retrieve_via_mcp",
                duration_ms=round((perf_counter() - started) * 1000),
                result_count=len(search.evidence),
                status=search.mode,
            )
        ],
    }


def question_has_personal_data(question: str) -> bool:
    """Regex PII candidates (phone, NID, TIN, email...). Too long to scan counts as personal."""
    try:
        return bool(detect(question))
    except ValueError:
        return True


async def answer(state: QuestionState) -> dict:
    started = perf_counter()
    public = state.get("public_documents")
    # E6 (access contract §6): an external provider receives only public evidence and a
    # question without detected personal data. The whole outgoing request is checked.
    evidence_public = public is not None and all(
        item.document_id in public for item in state["search"].evidence
    )
    question_personal = question_has_personal_data(state["question"])
    response = await generate_answer(
        state["question"],
        state["language"],
        state["search"],
        external_allowed=evidence_public and not question_personal,
    )
    if "egress_not_allowed" in response.diagnostic_codes:
        response.diagnostic_codes += [
            code
            for code, applies in (
                ("egress_non_public_evidence", not evidence_public),
                ("egress_question_personal_data", question_personal),
            )
            if applies and code not in response.diagnostic_codes
        ]
    response.trace = state.get("trace", []) + [
        TraceStep(
            action="answer_with_citations",
            duration_ms=round((perf_counter() - started) * 1000),
            result_count=len(response.citations),
            status=response.status,
        )
    ]
    return {"response": response}


builder = StateGraph(QuestionState)
builder.add_node("retrieve_via_mcp", retrieve)
builder.add_node("answer_with_citations", answer)
builder.add_edge(START, "retrieve_via_mcp")
builder.add_edge("retrieve_via_mcp", "answer_with_citations")
builder.add_edge("answer_with_citations", END)
question_graph = builder.compile()
