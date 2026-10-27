"""Baseline cited Q&A graph. Legal compliance verdicts are not implemented."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.services.mcp_client import call_tool
from services.common.contracts import AskResponse, SearchResult
from services.rag.generator import generate_answer


class QuestionState(TypedDict, total=False):
    question: str
    language: str
    top_k: int
    search: SearchResult
    response: AskResponse


async def retrieve(state: QuestionState) -> dict:
    result = await call_tool(
        "search_laws",
        {
            "query": state["question"],
            "top_k": state["top_k"],
        },
    )
    return {"search": SearchResult.model_validate(result)}


async def answer(state: QuestionState) -> dict:
    return {
        "response": await generate_answer(
            state["question"],
            state["language"],
            state["search"],
        )
    }


builder = StateGraph(QuestionState)
builder.add_node("retrieve_via_mcp", retrieve)
builder.add_node("answer_with_citations", answer)
builder.add_edge(START, "retrieve_via_mcp")
builder.add_edge("retrieve_via_mcp", "answer_with_citations")
builder.add_edge("answer_with_citations", END)
question_graph = builder.compile()
