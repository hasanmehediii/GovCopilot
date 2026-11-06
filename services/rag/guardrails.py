import re
import unicodedata

from pydantic import BaseModel, Field

from services.common.contracts import Citation, Evidence

MIN_QUOTE_LENGTH = 5

# Quotation marks and punctuation a model may add or swap at the very start or end of a
# copied span. Trimming them only shortens the quote; the rest must still match verbatim.
EDGE_MARKS = "\"'`“”‘’„«»‹›()[]{}।॥;:,.!?…-–—*"

_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_NUMBER = re.compile(r"[0-9০-৯]+")


class ModelCitation(BaseModel):
    chunk_id: str
    quote: str = Field(min_length=MIN_QUOTE_LENGTH)


class GroundedOutput(BaseModel):
    answer: str = Field(min_length=1, max_length=12000)
    citations: list[ModelCitation]


def normalize_quote(value: str) -> str:
    """Permit Unicode canonical/whitespace differences, never paraphrases or new facts."""
    return " ".join(unicodedata.normalize("NFC", value).split())


def trim_edge_marks(value: str) -> str:
    """Drop quotation marks and punctuation around a quote; never touches its inside."""
    return normalize_quote(value).strip(EDGE_MARKS + " ")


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
        if source is None or not citation.quote.strip():
            raise ValueError("Unknown citation or quote absent from retrieved source.")
        text = normalize_quote(source.text)
        if normalized in text:
            quote = citation.quote
        else:
            trimmed = trim_edge_marks(citation.quote)
            if len(trimmed) < MIN_QUOTE_LENGTH or trimmed not in text:
                raise ValueError("Unknown citation or quote absent from retrieved source.")
            # Return the verbatim span, so the UI and evaluator find it in the passage.
            quote = trimmed
        result.append(
            Citation(
                chunk_id=source.chunk_id,
                title=source.title,
                page=source.page,
                quote=quote,
                official_url=source.official_url,
            )
        )
    return result


def numbers_in(value: str) -> set[int]:
    """Bangla or ASCII digit runs as integers, so ০৬ and 6 compare equal."""
    return {int(match.translate(_DIGITS)) for match in _NUMBER.findall(value)}


def check_numbers_supported(answer: str, citations: list[Citation], question: str) -> None:
    """Reject an answer that states a number found in neither its quotes nor the question.

    Amounts, durations and dates are the facts a small model most often invents. Cited
    document titles are allowed because answers name the policy and its year.
    """
    allowed = numbers_in(question)
    for citation in citations:
        allowed |= numbers_in(citation.quote) | numbers_in(citation.title)
    unsupported = numbers_in(answer) - allowed
    if unsupported:
        raise ValueError(f"Answer states numbers absent from its citations: {sorted(unsupported)}")
