import re
import unicodedata

from pydantic import BaseModel, Field

from services.common.contracts import Citation, Evidence

MIN_QUOTE_LENGTH = 5

# Quotation marks and punctuation a model may add or swap at the very start or end of a
# copied span. Trimming them only shortens the quote; the rest must still match verbatim.
EDGE_MARKS = "\"'`“”‘’„«»‹›()[]{}।॥;:,.!?…-–—*"

_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_NUMBER = re.compile(r"\d+")

# Spelled-out number words in Bengali and English (excluding ambiguous words like 'নয়' / 'বার')
BANGLA_WORD_NUMBERS = {
    "শূন্য": 0, "এক": 1, "দুই": 2, "তিন": 3, "চার": 4, "পাঁচ": 5,
    "ছয়": 6, "ছয়": 6, "সাত": 7, "আট": 8, "দশ": 10,
    "এগারো": 11, "এগার": 11, "বারো": 12, "তেরো": 13, "তের": 13,
    "চৌদ্দ": 14, "পনেরো": 15, "পনের": 15, "ষোলো": 16, "ষোল": 16,
    "সতেরো": 17, "সতের": 17, "আঠারো": 18, "আঠার": 18, "উনিশ": 19,
    "বিশ": 20, "কুড়ি": 20, "কুড়ি": 20, "একুশ": 21, "বাইশ": 22,
    "তেইশ": 23, "চব্বিশ": 24, "পঁচিশ": 25, "ছাব্বিশ": 26, "সাতাশ": 27,
    "আঠাশ": 28, "উনত্রিশ": 29, "তিরিশ": 30, "ত্রিশ": 30,
    "চল্লিশ": 40, "পঞ্চাশ": 50, "ষাট": 60, "সত্তর": 70, "আশি": 80,
    "নব্বই": 90, "শত": 100, "একশত": 100, "হাজার": 1000,
    "লাখ": 100000, "লক্ষ": 100000, "কোটি": 10000000,
    # Ordinals and multipliers
    "প্রথম": 1, "দ্বিতীয়": 2, "দ্বিতীয়": 2, "তৃতীয়": 3, "তৃতীয়": 3,
    "চতুর্থ": 4, "পঞ্চম": 5, "ষষ্ঠ": 6, "সপ্তম": 7, "অষ্টম": 8,
    "নবম": 9, "দশম": 10, "দ্বিগুণ": 2, "তিনগুণ": 3,
}

ENGLISH_WORD_NUMBERS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90, "hundred": 100, "thousand": 1000,
    "million": 1000000, "billion": 1000000000,
    # Ordinals and multipliers
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5,
    "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10,
    "double": 2, "doubled": 2, "twice": 2, "triple": 3, "tripled": 3,
}

QUESTION_REF_RE = re.compile(
    r"\b(?:প্রশ্ন\s*(?:নং|নম্বর)?\s*|(?:question|q)\s*#?\s*)([0-9০-৯]+)\b|"
    r"\b([0-9০-৯]+)\s*(?:নং\s*প্রশ্ন|নম্বর\s*প্রশ্ন)\b",
    re.IGNORECASE,
)

ABSOLUTE_MODIFIERS = {
    "without", "unlimited",
    "অননুমোদিত", "অনুমোদনহীন", "অনুমতিহীন", "ছাড়া", "ছাড়াই", "বিনা", "ব্যতীত",
}

DIRECT_NEGATIONS = {
    "not", "no", "never", "neither", "nor", "none",
    "না", "নয়", "নয়", "নহে", "নেই", "নাই", "নি",
}

UNGROUNDED_NEGATIONS = ABSOLUTE_MODIFIERS | DIRECT_NEGATIONS

STOP_WORDS = {
    # English
    "a", "an", "the", "in", "on", "at", "to", "for", "of", "with", "by", "from",
    "as", "is", "are", "was", "were", "be", "been", "being", "have", "has", "had",
    "do", "does", "did", "and", "or", "but", "if", "then", "else", "when", "up",
    "down", "out", "over", "under", "again", "further", "once", "here", "there",
    "all", "any", "both", "each", "few", "more", "most", "other", "some", "such",
    "than", "too", "very", "can", "will", "just", "should", "now", "it", "its",
    # Bengali (excluding negations like না, নি)
    "এই", "সেই", "একটি", "এবং", "ও", "বা", "কিন্তু", "হবে", "হইতে", "হলো", "হল",
    "করা", "করে", "হলে", "জন্য", "এর", "দেওয়া", "দেয়া", "থাকে", "থাকবে",
    "কি", "কী", "হয়", "হয়ে", "টি", "টা", "কে", "তে", "রে", "থেকে", "চেয়ে",
    "পর্যন্ত",
}


def normalize_unicode_digits(text: str) -> str:
    """Normalize any Unicode Nd decimal digit (e.g. Arabic-Indic, fullwidth) to ASCII 0-9."""
    res = []
    for ch in text:
        if unicodedata.category(ch) == "Nd":
            res.append(str(unicodedata.decimal(ch)))
        else:
            res.append(ch)
    return "".join(res)


def strip_question_references(text: str) -> str:
    """Remove explicit question reference phrases from text."""
    return QUESTION_REF_RE.sub(" ", text)


def question_reference_numbers(text: str) -> set[int]:
    """Find numbers explicitly tied to question references, e.g. '৫ নম্বর প্রশ্ন' or 'Question 5'."""
    refs = set()
    for m in QUESTION_REF_RE.finditer(text):
        num_str = m.group(1) or m.group(2)
        if num_str:
            num_norm = normalize_unicode_digits(num_str)
            refs.add(int(num_norm))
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
    """Extract digits (Unicode Nd) and spelled-out number words as integers."""
    # Strip citation markers like [E1], E3 before number extraction
    cleaned = re.sub(r"\[?[Ee]\d+\]?", "", value)
    normalized = normalize_unicode_digits(cleaned)
    result = {int(match) for match in _NUMBER.findall(normalized)}
    words = re.findall(r"[\w\u0980-\u09ff]+", normalized.lower())
    for word in words:
        if word in BANGLA_WORD_NUMBERS:
            result.add(BANGLA_WORD_NUMBERS[word])
        elif word in ENGLISH_WORD_NUMBERS:
            result.add(ENGLISH_WORD_NUMBERS[word])
    return result


def check_number_associations(answer: str, citations: list[Citation]) -> None:
    """Verify that numbers in the answer are not swapped between entities or units.

    For example, rejecting 'Section 10 allows 3 days' when the quote says
    'Section 3 allows 10 days'.
    """
    all_word_nums = set(BANGLA_WORD_NUMBERS.keys()) | set(ENGLISH_WORD_NUMBERS.keys())

    # A single supported number must not acquire a different unit in the answer.
    # Canonical units also allow Bangla/English rendering of the same duration.
    units = {
        word: canonical
        for canonical, words in {
            "day": ("day", "days", "দিন", "দিনের"),
            "week": ("week", "weeks", "সপ্তাহ", "সপ্তাহের"),
            "month": ("month", "months", "মাস", "মাসের"),
            "year": ("year", "years", "বছর", "বছরের", "বৎসর"),
            "hour": ("hour", "hours", "ঘণ্টা", "ঘন্টা"),
            "minute": ("minute", "minutes", "মিনিট"),
            "taka": ("taka", "bdt", "টাকা"),
        }.items()
        for word in words
    }

    def quantity_units(text: str) -> dict[int, set[str]]:
        tokens = re.findall(r"[\w\u0980-\u09ff]+", normalize_unicode_digits(text).lower())
        found: dict[int, set[str]] = {}
        for index, token in enumerate(tokens[:-1]):
            number = (
                int(token)
                if token.isdigit()
                else (BANGLA_WORD_NUMBERS.get(token, ENGLISH_WORD_NUMBERS.get(token)))
            )
            following = index + 1
            # Sources often write ৩ (তিন) মাস / 3 (three) months.
            while following < len(tokens) and (
                tokens[following].isdigit() or tokens[following] in all_word_nums
            ):
                following += 1
            if number is not None and following < len(tokens) and tokens[following] in units:
                found.setdefault(number, set()).add(units[tokens[following]])
        return found

    cited_units: dict[int, set[str]] = {}
    for citation in citations:
        for number, values in quantity_units(citation.quote).items():
            cited_units.setdefault(number, set()).update(values)
    for number, values in quantity_units(strip_question_references(answer)).items():
        if number in cited_units and not values.issubset(cited_units[number]):
            raise ValueError(f"Number {number} changes its cited units.")

    def extract_directed_bigrams(text: str) -> dict[int, set[tuple[str, str]]]:
        clean = re.sub(r"\[?[Ee]\d+\]?", "", text)
        clean = normalize_unicode_digits(clean)
        tokens = re.findall(r"[\w\u0980-\u09ff]+", clean.lower())
        bigrams: dict[int, set[tuple[str, str]]] = {}
        for i, tok in enumerate(tokens):
            if tok.isdigit():
                num = int(tok)
            elif tok in BANGLA_WORD_NUMBERS:
                num = BANGLA_WORD_NUMBERS[tok]
            elif tok in ENGLISH_WORD_NUMBERS:
                num = ENGLISH_WORD_NUMBERS[tok]
            else:
                continue

            bgs = set()
            p = i - 1
            while p >= 0 and (tokens[p] in all_word_nums or tokens[p].isdigit()):
                p -= 1
            if p >= 0 and len(tokens[p]) >= 2:
                bgs.add(("prev", tokens[p]))

            n = i + 1
            while n < len(tokens) and (tokens[n] in all_word_nums or tokens[n].isdigit()):
                n += 1
            if n < len(tokens) and len(tokens[n]) >= 2:
                bgs.add(("next", tokens[n]))

            if num not in bigrams:
                bigrams[num] = set()
            bigrams[num].update(bgs)
        return bigrams

    answer_clean = strip_question_references(answer)
    ans_bigrams = extract_directed_bigrams(answer_clean)
    if len(ans_bigrams) < 2:
        return

    # Collect quote bigrams across all citations
    quote_bigrams: dict[int, set[tuple[str, str]]] = {}
    for citation in citations:
        q_bgs = extract_directed_bigrams(citation.quote)
        for num, bgs in q_bgs.items():
            if num not in quote_bigrams:
                quote_bigrams[num] = set()
            quote_bigrams[num].update(bgs)

    # Check if multiple numbers are also present in citations with associations
    for num, ans_bgs in ans_bigrams.items():
        if num in quote_bigrams and ans_bgs and quote_bigrams[num]:
            overlap = ans_bgs & quote_bigrams[num]
            if not overlap:
                raise ValueError(
                    f"Number {num} in answer is not associated with its cited context/units."
                )


def check_numbers_supported(answer: str, citations: list[Citation], question: str = "") -> None:
    """Reject an answer that states a number found in neither its quotes nor cited titles.

    Numbers from the question only count within explicit question references in the answer,
    preventing user questions like 'Is the leave 90 days?' from bypassing factual checks.
    """
    allowed = set()
    for citation in citations:
        allowed |= numbers_in(citation.quote) | numbers_in(citation.title)

    # Strip question reference markers (e.g. '৫ নম্বর প্রশ্ন') from the answer before
    # validating factual claims
    answer_factual = strip_question_references(answer)
    unsupported = numbers_in(answer_factual) - allowed
    if unsupported:
        raise ValueError(f"Answer states numbers absent from its citations: {sorted(unsupported)}")

    # Check for number swapping between entities/units when multiple numbers exist
    check_number_associations(answer, citations)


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
        if not sentence_words:
            continue

        # Check for ungrounded negative or absolute modifiers and negation reversals
        sentence_tokens = re.findall(r"[\w\u0980-\u09ff]+", sentence.lower())
        for i, tok in enumerate(sentence_tokens):
            if tok in ABSOLUTE_MODIFIERS and tok not in combined_lower:
                raise ValueError(
                    f"Answer claim contains unsupported modifier '{tok}' absent from citations."
                )
            if tok in DIRECT_NEGATIONS and tok not in combined_lower:
                prev_tok = sentence_tokens[i - 1] if i > 0 else None
                next_tok = sentence_tokens[i + 1] if i + 1 < len(sentence_tokens) else None
                if (prev_tok and prev_tok in quote_words) or (next_tok and next_tok in quote_words):
                    raise ValueError(
                        f"Answer reverses meaning with ungrounded negation '{tok}' "
                        "adjacent to cited terms."
                    )

        # For sentences with fewer than 3 content words (short sentences):
        # They must have at least one content word in quote_words (cannot be 100% hallucinated)
        if len(sentence_words) < 3:
            if not (sentence_words & quote_words):
                raise ValueError(
                    f"Short answer sentence {sentence!r} is not grounded in cited quotes."
                )
            continue

        # Check overlap for longer sentences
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
