from typing import Literal

from pydantic import BaseModel, Field, field_validator


class EditionLink(BaseModel):
    """The other side of a recorded amendment, from data/amendment_map.csv."""

    relation: Literal["amended_by", "amends"]
    document_id: str
    title: str
    # The original's clause number, or the amending notification's item number.
    section: str
    page: int
    chunk_id: str | None = None
    change: Literal["replaced", "inserted"]
    review_status: Literal["approved", "pending", "unresolved"]
    effective_on: str | None = None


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
    # Additive: the exact document version, the clause heading and a verbatim
    # substring of `text` that matched the question (with any following exception).
    pdf_sha256: str = ""
    reviewed_text_sha256: str | None = None
    section: str | None = None
    quote: str | None = None
    # Only an approved amendment-map row sets amending/superseded/amended. A recorded
    # but unreviewed relation is "unresolved"; "no_mapping" makes no claim of force.
    applicability: Literal["no_mapping", "amending", "superseded", "amended", "unresolved"] = (
        "no_mapping"
    )
    editions: list[EditionLink] = Field(default_factory=list)


class SearchResult(BaseModel):
    evidence: list[Evidence] = []
    mode: str = "lexical"
    warnings: list[str] = []
    diagnostic_codes: list[str] = Field(default_factory=list)
    versions: dict[str, str] = Field(default_factory=dict)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    language: Literal["bn", "en"] = "bn"
    top_k: int = Field(default=5, ge=1, le=10)
    document_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,128}$")

    @field_validator("question")
    @classmethod
    def nonempty_question(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Question must not be blank.")
        return value.strip()


class Citation(BaseModel):
    chunk_id: str
    title: str
    page: int
    quote: str
    official_url: str


class TraceStep(BaseModel):
    action: Literal["retrieve_via_mcp", "answer_with_citations"]
    duration_ms: int = Field(ge=0)
    result_count: int = Field(ge=0)
    status: str


class DocumentSummary(BaseModel):
    id: str
    title: str
    agency: str
    official_url: str
    pdf_sha256: str
    reviewed_text_sha256: str | None = None
    embedding_model: str | None = None
    indexed_pages: list[int]


class DocumentMetadata(DocumentSummary):
    local_filename: str


class PagePassage(BaseModel):
    chunk_id: str
    text: str


class DocumentPage(BaseModel):
    document: DocumentSummary
    page: int = Field(ge=1)
    passages: list[PagePassage]


class AskResponse(BaseModel):
    answer: str
    status: Literal["grounded", "not_found", "model_unavailable", "invalid_citations"]
    language: str
    citations: list[Citation] = []
    evidence: list[Evidence] = []
    warnings: list[str] = []
    trace_id: str = ""
    trace: list[TraceStep] = Field(default_factory=list)
    diagnostic_codes: list[str] = Field(default_factory=list)
    generation_attempts: int = Field(default=0, ge=0, le=2)
    versions: dict[str, str] = Field(default_factory=dict)


# --- Simplify (WORK_ALLOCATION Sojib item 3; contract: docs/guideline/simplify-contract.md) ---

VERSION_PATTERN = r"^[0-9a-f]{64}$"


class SimplifyRequest(BaseModel):
    """One section of one document version, explained in one language."""

    document_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,128}$")
    # The PDF SHA-256 a citation carries (`Evidence.pdf_sha256`).
    version: str = Field(pattern=VERSION_PATTERN)
    # A section label or number as search returns it: "৭.২ উচ্চশিক্ষার ক্ষেত্রে" or "7.2".
    section: str = Field(min_length=1, max_length=160)
    # The cited page: the section is the one open on this page.
    page: int = Field(ge=1, le=1000)
    language: Literal["bn", "en"] = "bn"


class SectionPage(BaseModel):
    page: int = Field(ge=1)
    text: str


class SimplifyStatement(BaseModel):
    text: str
    kind: Literal["rule", "condition", "exception", "deadline", "amount"]
    # Verbatim span of `source_pages[].text` on `page`.
    quote: str
    page: int = Field(ge=1)
    chunk_id: str | None = None


class ExplanationInfo(BaseModel):
    id: int
    revision: int = Field(ge=1)
    review_status: Literal["draft", "reviewed", "rejected"]
    reviewed_by: str | None = None
    reviewed_at: float | None = None


class SimplifyResponse(BaseModel):
    # reviewed: a reviewer approved these statements for this exact source text.
    # generated: a validated draft no one has reviewed yet.
    # model_unavailable / invalid_output: no statements; read `source_pages`.
    status: Literal["reviewed", "generated", "model_unavailable", "invalid_output"]
    language: Literal["bn", "en"]
    document_id: str
    version: str
    title: str
    section: str
    source_pages: list[SectionPage]
    source_sha256: str
    truncated: bool = False
    statements: list[SimplifyStatement] = Field(default_factory=list)
    explanation: ExplanationInfo | None = None
    applicability: Literal["no_mapping", "amending", "superseded", "amended", "unresolved"] = (
        "no_mapping"
    )
    editions: list[EditionLink] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    diagnostic_codes: list[str] = Field(default_factory=list)
    versions: dict[str, str] = Field(default_factory=dict)
    trace_id: str = ""


class ExplanationReview(BaseModel):
    decision: Literal["approve", "reject"]
