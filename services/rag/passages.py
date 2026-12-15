"""Locate the clause heading and the exact quotation inside a retrieved passage.

Every span returned here indexes into the passage text it was given, so a quote
is always a verbatim substring an officer can find on the cited page.
"""

import math
import re
import unicodedata
from collections import Counter

from services.rag.guardrails import STOP_WORDS
from services.rag.retriever import bengali_terms, tokens

BENGALI_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
# "০৭। প্রশিক্ষণের প্রকারভেদ ..." or "৭.২ উচ্চশিক্ষার ক্ষেত্রে ..." alone on a line.
HEADING = re.compile(
    r"(?m)^[ \t]*(?P<number>[০-৯0-9]{1,3}(?:।|\.[০-৯0-9]{1,3}))[ \t]+(?P<title>[^\n]{2,118})$"
)
# "পরিশিষ্ট-খ" or "Appendix B" alone on a line opens an appendix.
APPENDIX = re.compile(
    r"(?m)^[ \t]*(?P<number>পরিশিষ্ট[ \t]*[-‐–][ \t]*[ক-হ]|(?:Appendix|Annex|Schedule)[ -][A-Z0-9]+)"
    r"[ \t]*$"
)
# "(ক) ...", "ক) ...", "ii) ...", "i. ..." at the start of a line, optionally inside quotes.
ITEM = re.compile(
    r"(?m)^[ \t]*[\"“”']?(?:\((?P<a>[ক-হ]|[ivxl]{1,5})\)|(?P<b>[ক-হ]|[ivxl]{1,5})[).])[ \t]"
)
# ";" joins a condition to its qualifier inside one clause, so it does not end a statement.
SENTENCE_END = re.compile(r"[।?!]|\.(?=\s)")
# "পি.এইচ.ডি" and "পিএইচডি" are the same word; digits ("৭.২") keep their dot.
BENGALI_LETTER = r"[\u0980-\u09e5\u09f0-\u09ff]"
ABBREVIATION_DOT = re.compile(rf"(?<={BENGALI_LETTER})\.(?={BENGALI_LETTER})")
HEADING_CONTEXT = 0.5
# A statement opening with one of these qualifies the statement before it.
EXCEPTION = re.compile(
    # No \b: a Bengali vowel sign is not a word character, so "তবে," has no boundary.
    r"[\s\"“”']*(?:\(?[ক-হ]\)\s*)?(?:তবে|শর্ত\s*থাকে|provided|however|except|unless)"
    r"(?![\w\u0980-\u09ff])",
    re.IGNORECASE,
)
MIN_STATEMENT = 12
MAX_QUOTE = 900


def _heading_lines(text: str) -> list[tuple[int, int, str]]:
    """(start, end, label) of each heading line, in text order."""
    lines = [
        (match.start("number"), match.end(), f"{match['number']} {match['title'].rstrip()}")
        for match in HEADING.finditer(text)
        # A line ending "।"/";" is a numbered sentence (e.g. a distribution list).
        if not match["title"].rstrip().endswith(("।", ";"))
    ]
    lines += [
        (match.start("number"), match.end(), match["number"]) for match in APPENDIX.finditer(text)
    ]
    return sorted(lines)


def headings(text: str) -> list[tuple[int, str]]:
    """Numbered and appendix headings as (offset, label)."""
    return [(start, label) for start, _, label in _heading_lines(text)]


def section_number(label: str) -> tuple[int, ...]:
    """'০৭। প্রশিক্ষণ' -> (7,); '৭.২ উচ্চশিক্ষা' -> (7, 2); '৭.১(ক)' -> (7, 1)."""
    number = re.match(r"[০-৯0-9.]+", label.strip())
    digits = number[0].translate(BENGALI_DIGITS).strip(".") if number else ""
    return tuple(int(part) for part in digits.split(".") if part)


def order_chunks(texts: list[str], probe: int = 60) -> list[int]:
    """Indexes of one page's chunks in reading order; the store does not keep it.

    Chunks of a page overlap: each one begins with text from the second half of
    the chunk before it. Chunks whose order cannot be inferred keep their position.
    """
    successor: dict[int, int] = {}
    for later, text in enumerate(texts):
        head = text[:probe]
        for earlier, other in enumerate(texts):
            if earlier != later and earlier not in successor and head in other[len(other) // 2 :]:
                successor[earlier] = later
                break
    following = set(successor.values())
    ordered: list[int] = []
    for start in [index for index in range(len(texts)) if index not in following]:
        index = start
        while index is not None and index not in ordered:
            ordered.append(index)
            index = successor.get(index)
    return ordered + [index for index in range(len(texts)) if index not in ordered]


def last_heading(texts: list[str]) -> str | None:
    """The last heading in reading order among one page's chunks."""
    for index in reversed(order_chunks(texts)):
        found = headings(texts[index])
        if found:
            return found[-1][1]
    return None


def heading_before(text: str, offset: int) -> tuple[int, str] | None:
    previous = None
    for start, label in headings(text):
        if start > offset:
            break
        previous = (start, label)
    return previous


def _statements(text: str) -> list[tuple[int, int]]:
    """Sentence and list-item spans; each heading line is a span of its own."""
    lines = [(start, end) for start, end, _ in _heading_lines(text)]
    cuts = {0, len(text)}
    cuts.update(match.end() for match in SENTENCE_END.finditer(text))
    cuts.update(match.start() for match in ITEM.finditer(text))
    # The "।" in "০৭। শিরোনাম" belongs to the heading number, not to a sentence.
    cuts = {cut for cut in cuts if not any(start < cut < end for start, end in lines)}
    cuts.update(point for line in lines for point in line)
    points = sorted(cuts)
    spans = []
    for start, end in zip(points, points[1:]):
        while start < end and text[start].isspace():
            start += 1
        while end > start and text[end - 1].isspace():
            end -= 1
        if end > start:
            spans.append((start, end))
    return spans


def _normalize(text: str) -> str:
    return ABBREVIATION_DOT.sub("", unicodedata.normalize("NFC", text).lower())


def query_terms(question: str) -> set[str]:
    """Stemmed Bengali words plus identifiers, numbers and English words."""
    question = _normalize(question)
    other = {
        word
        for word in tokens(question)
        if len(word) >= 2 and word not in STOP_WORDS and not re.fullmatch(r"[\u0980-\u09ff]+", word)
    }
    return bengali_terms(question) | other


def _matched(terms: set[str], statement: str) -> set[str]:
    normalized = _normalize(statement)
    words = set(tokens(normalized))
    # Bengali stems are substrings of their inflected and compound forms.
    return {term for term in terms if (term in normalized if len(term) >= 3 else term in words)}


def quote_span(question: str, text: str) -> tuple[int, int] | None:
    """The best-matching statement, kept together with the exception that qualifies it."""
    terms = query_terms(question)
    if not terms:
        return None
    found = headings(text)
    heading_starts = {start for start, _ in found}
    context = {start: _matched(terms, label) for start, label in found}
    spans = _statements(text)
    candidates = []
    for index, (start, end) in enumerate(spans):
        if start in heading_starts or end - start < MIN_STATEMENT:
            continue
        # A clause inherits part of its meaning from the heading it sits under.
        heading = heading_before(text, start)
        candidates.append(
            (index, _matched(terms, text[start:end]), context[heading[0]] if heading else set())
        )
    counts = Counter(term for _, matched, _ in candidates for term in matched)
    weights = {term: math.log1p(len(candidates) / count) for term, count in counts.items()}
    best, best_score = None, 0.0
    for index, matched, under in candidates:
        if not matched:
            continue
        score = math.fsum(weights[term] for term in matched) + HEADING_CONTEXT * math.fsum(
            weights.get(term, 1.0) for term in under - matched
        )
        if score > best_score:
            best, best_score = index, score
    if best is None:
        return None
    start, end = spans[best]
    if EXCEPTION.match(text, start) and best > 0:
        previous_start, previous_end = spans[best - 1]
        if previous_start not in heading_starts and text[previous_end - 1] in "।;:":
            start = previous_start
    for next_start, next_end in spans[best + 1 :]:
        if not EXCEPTION.match(text, next_start) or next_end - start > MAX_QUOTE:
            break
        end = next_end
    return start, end


def loose_find(text: str, needle: str, min_words: int = 6) -> tuple[int, int] | None:
    """Find `needle` ignoring line breaks; fall back to its longest leading part.

    A clause can straddle two overlapping chunks, so the longest prefix of at least
    `min_words` words that occurs in `text` is accepted.
    """
    words = needle.split()

    def search(count: int):
        return re.search(r"\s+".join(map(re.escape, words[:count])), text)

    low = min(min_words, len(words))
    if not words or not search(low):
        return None
    # A longer prefix occurs only where a shorter one does, so search the length.
    high = len(words)
    while low < high:
        middle = (low + high + 1) // 2
        if search(middle):
            low = middle
        else:
            high = middle - 1
    return search(low).span()
