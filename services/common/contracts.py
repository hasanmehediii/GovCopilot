from typing import Literal

from pydantic import BaseModel, Field


class Evidence(BaseModel):
    chunk_id: str
    document_id: str
    title: str
    agency: str
    page: int
    text: str
    official_url: str
    score: float
    retrieval_methods: list[str]


class SearchResult(BaseModel):
    evidence: list[Evidence] = []
    mode: str = "lexical"
    warnings: list[str] = []


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    language: Literal["bn", "en"] = "bn"
    top_k: int = Field(default=5, ge=1, le=10)


class Citation(BaseModel):
    chunk_id: str
    title: str
    page: int
    quote: str
    official_url: str


class AskResponse(BaseModel):
    answer: str
    status: Literal["grounded", "not_found", "model_unavailable", "invalid_citations"]
    language: str
    citations: list[Citation] = []
    evidence: list[Evidence] = []
    warnings: list[str] = []
    trace_id: str = ""
