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

# Spelled-out number words in Bengali and English
BANGLA_WORD_NUMBERS = {
    "শূন্য": 0, "এক": 1, "দুই": 2, "তিন": 3, "চার": 4, "পাঁচ": 5,
    "ছয়": 6, "ছয়": 6, "সাত": 7, "আট": 8, "নয়": 9, "নয়": 9, "দশ": 10,
    "এগারো": 11, "এগার": 11, "বারো": 12, "বার": 12, "তেরো": 13, "তের": 13,
    "চৌদ্দ": 14, "পনেরো": 15, "পনের": 15, "ষোলো": 16, "ষোল": 16,
    "সতেরো": 17, "সতের": 17, "আঠারো": 18, "আঠার": 18, "উনিশ": 19,
    "বিশ": 20, "কুড়ি": 20, "কুড়ি": 20, "একুশ": 21, "বাইশ": 22,
    "তেইশ": 23, "চব্বিশ": 24, "পঁচিশ": 25, "ছাব্বিশ": 26, "সাতাশ": 27,
    "আঠাশ": 28, "উনত্রিশ": 29, "তিরিশ": 30, "ত্রিশ": 30,
    "চল্লিশ": 40, "পঞ্চাশ": 50, "ষাট": 60, "সত্তর": 70, "আশি": 80,
    "নব্বই": 90, "শত": 100, "একশত": 100, "হাজার": 1000,
    "লাখ": 100000, "লক্ষ": 100000, "কোটি": 10000000,
}

ENGLISH_WORD_NUMBERS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90, "hundred": 100, "thousand": 1000,
    "million": 1000000, "billion": 1000000000,
}

QUESTION_REF_RE = re.compile(
    r"(?:প্রশ্ন\s*নং?\s*|প্রশ্ন\s*নম্বর\s*|question\s*#?\s*|q\s*#?\s*)([0-9০-৯]+)|"
    r"([0-9০-৯]+)\s*(?:নং\s*প্রশ্ন|নম্বর\s*প্রশ্ন)",
    re.IGNORECASE,
)

UNGROUNDED_NEGATIONS = {
    "without", "never", "unlimited",
    "অননুমোদিত", "অনুমোদনহীন", "অনুমতিহীন", "ছাড়া", "ছাড়াই", "বিনা", "ব্যতীত",
}

STOP_WORDS = {
    # English
    "a", "an", "the", "in", "on", "at", "to", "for", "of", "with", "by", "from",
    "as", "is", "are", "was", "were", "be", "been", "being", "have", "has", "had",
    "do", "does", "did", "and", "or", "but", "if", "then", "else", "when", "up",
    "down", "out", "over", "under", "again", "further", "once", "here", "there",
    "all", "any", "both", "each", "few", "more", "most", "other", "some", "such",
    "than", "too", "very", "can", "will", "just", "should", "now", "it", "its",
    # Bengali
    "এই", "সেই", "একটি", "এবং", "ও", "বা", "কিন্তু", "হবে", "হইতে", "হলো", "হল",
    "করা", "করে", "হলে", "জন্য", "এর", "দেওয়া", "দেয়া", "থাকে", "থাকবে", "না",
    "নি", "কি", "কী", "হয়", "হয়ে", "টি", "টা", "কে", "তে", "রে", "থেকে", "চেয়ে",
    "পর্যন্ত",
}


def question_reference_numbers(text: str) -> set[int]:
    """Find numbers explicitly tied to question references, e.g. '৫ নম্বর প্রশ্ন' or 'Question 5'."""
    refs = set()
    for m in QUESTION_REF_RE.finditer(text):
        num_str = m.group(1) or m.group(2)
        if num_str:
            refs.add(int(num_str.translate(_DIGITS)))
    return refs


def extract_content_words(text: str) -> set[str]:
    """Extract normalized content words (length >= 2, non-stopwords)."""
    words = re.findall(r"[\w\u0980-\u09ff]+", text.lower())
    return {w for w in words if len(w) >= 2 and w not in STOP_WORDS}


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
    """Extract Bangla and ASCII digits and spelled-out number words as integers."""
    result = {int(match.translate(_DIGITS)) for match in _NUMBER.findall(value)}
    words = re.findall(r"[\w\u0980-\u09ff]+", value.lower())
    for word in words:
        if word in BANGLA_WORD_NUMBERS:
            result.add(BANGLA_WORD_NUMBERS[word])
        elif word in ENGLISH_WORD_NUMBERS:
            result.add(ENGLISH_WORD_NUMBERS[word])
    return result


def check_numbers_supported(answer: str, citations: list[Citation], question: str = "") -> None:
    """Reject an answer that states a number found in neither its quotes nor cited titles.

    Numbers from the question only count if explicitly used in a question reference phrase,
    preventing user questions like 'Is the leave 90 days?' from bypassing factual checks.
    """
    allowed = set()
    for citation in citations:
        allowed |= numbers_in(citation.quote) | numbers_in(citation.title)

    # Permit question numbers only when explicitly referencing the question number itself
    q_nums_in_question = numbers_in(question)
    q_nums_in_answer = question_reference_numbers(answer)
    allowed |= (q_nums_in_question & q_nums_in_answer)

    unsupported = numbers_in(answer) - allowed
    if unsupported:
        raise ValueError(f"Answer states numbers absent from its citations: {sorted(unsupported)}")


def check_claim_grounding(answer: str, citations: list[Citation]) -> None:
    """Ensure that the answer's statements and claims are covered by the cited quotes.

    Rejects hallucinations that contradict citations or invent key facts while only
    citing an unrelated snippet.
    """
    if not citations:
        raise ValueError("No evidence cited.")

    combined_quotes = " ".join(normalize_quote(c.quote) for c in citations)
    quote_words = extract_content_words(combined_quotes)
    combined_lower = combined_quotes.lower()

    # 1. Sentence-level check
    sentences = [s.strip() for s in re.split(r"[।\n.!?]+", answer) if s.strip()]
    for sentence in sentences:
        sentence_words = extract_content_words(sentence)
        if len(sentence_words) < 3:
            continue

        # Check for ungrounded negative or absolute modifiers
        for word in re.findall(r"[\w\u0980-\u09ff]+", sentence.lower()):
            if word in UNGROUNDED_NEGATIONS and word not in combined_lower:
                raise ValueError(
                    f"Answer claim contains unsupported modifier '{word}' absent from citations."
                )

        # Check overlap
        overlap = len(sentence_words & quote_words) / len(sentence_words)
        if overlap < 0.20:
            raise ValueError(
                "Answer makes claims not sufficiently grounded in the cited quotes "
                f"({len(sentence_words & quote_words)}/{len(sentence_words)} terms matched)."
            )

    # 2. Global content word recall across the entire answer
    all_answer_words = extract_content_words(answer)
    if len(all_answer_words) >= 4:
        global_overlap = len(all_answer_words & quote_words) / len(all_answer_words)
        if global_overlap < 0.20:
            raise ValueError(
                "Answer text diverges significantly from cited evidence "
                f"({int(global_overlap * 100)}% content overlap)."
            )
