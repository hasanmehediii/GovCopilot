import unicodedata

from pydantic import BaseModel, Field

from services.common.contracts import Citation, Evidence

MIN_QUOTE_LENGTH = 5


class ModelCitation(BaseModel):
    chunk_id: str
    quote: str = Field(min_length=MIN_QUOTE_LENGTH)


class GroundedOutput(BaseModel):
    answer: str = Field(min_length=1, max_length=12000)
    citations: list[ModelCitation]


def normalize_quote(value: str) -> str:
    """Permit Unicode canonical/whitespace differences, never paraphrases or new facts."""
    return " ".join(unicodedata.normalize("NFC", value).split())


def validate_citations(output: GroundedOutput, evidence: list[Evidence]) -> list[Citation]:
    by_id = {item.chunk_id: item for item in evidence}
    if not output.citations:
        raise ValueError("No evidence cited.")
    result = []
    for citation in output.citations:
        source = by_id.get(citation.chunk_id)
        normalized = normalize_quote(citation.quote)
        if len(normalized) < MIN_QUOTE_LENGTH:
            raise ValueError(
                f"Citation quote is too short to serve as evidence "
                f"(minimum {MIN_QUOTE_LENGTH} characters)."
            )
        if (
            source is None
            or not citation.quote.strip()
            or normalized not in normalize_quote(source.text)
        ):
            raise ValueError("Unknown citation or quote absent from retrieved source.")
        result.append(
            Citation(
                chunk_id=source.chunk_id,
                title=source.title,
                page=source.page,
                quote=citation.quote,
                official_url=source.official_url,
            )
        )
    return result
