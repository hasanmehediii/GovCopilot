"""Find complete citable statements in numbered Bengali policy sections."""

import math
import re
from collections import Counter

from services.rag.retriever import bengali_terms

HEADING = re.compile(r"(?m)^([০-৯0-9]+[।.]\s+[^\n]{2,120})\n")
STATEMENT = re.compile(r"(?:^|(?<=[।;]))\s*(?:\([ক-হivx]+\)\s*)?([^।;]+[।;])")
# Units, question words and auxiliary verbs do not identify the policy subject.
NON_TOPIC_WORDS = bengali_terms(
    "দিন মাস বছর বৎসর টাকা ঘণ্টা মিনিট শতকরা জন কত কী কবে কতদিন "
    "আছে রয়েছে থাকে হতে পারে পারেন পারবে পাবেন একজন সংক্রান্ত"
)


def section_statements(body):
    """Keep adjacent list conditions about the same subject together."""
    previous_start = previous_end = None
    previous_terms = set()
    for match in STATEMENT.finditer(body):
        quote = match[1].rsplit(":\n", 1)[-1].strip()
        start, end = match.end(1) - len(quote), match.end(1)
        terms = {t for t in bengali_terms(quote) if len(t) >= 4} - {"হইবে", "করিবে", "করিতে"}
        if previous_start is not None:
            if (
                body[previous_end - 1] == ";"
                and len(terms & previous_terms) >= 2
                and end - previous_start <= 450
            ):
                previous_end = end
                previous_terms = terms
                continue
            yield body[previous_start:previous_end]
        previous_start, previous_end, previous_terms = start, end, terms
    if previous_start is not None:
        yield body[previous_start:previous_end]


def policy_clauses(question, evidence):
    query = bengali_terms(question)
    sections = []
    for item in evidence:
        headings = list(HEADING.finditer(item.text))
        for i, heading in enumerate(headings):
            end = headings[i + 1].start() if i + 1 < len(headings) else len(item.text)
            body = item.text[heading.end() : end].strip()
            header = bengali_terms(heading[1]) & query
            content = bengali_terms(body) & query
            sections.append((item, heading[1], body, header, content))
    counts = Counter(t for *_, header, content in sections for t in header | content)
    weights = {t: math.log1p(len(sections) / n) for t, n in counts.items()}
    ranked = []
    for item, heading, body, header, content in sections:
        if header and len(header | content) >= 2:
            score = math.fsum(weights[t] for t in content) + 2 * math.fsum(
                weights[t] for t in header
            )
            ranked.append((score, item, heading, body))
    clauses = {}
    choices = []
    seen = set()
    for _, item, heading, body in sorted(ranked, key=lambda entry: -entry[0])[:3]:
        statements = []
        topics = query - bengali_terms(item.title) - NON_TOPIC_WORDS
        for quote in section_statements(body):
            if not 12 <= len(quote) <= 450 or quote in seen:
                continue
            seen.add(quote)
            key = len(clauses) + 1
            # A document title and a unit (e.g. a policy name and "months") can
            # match an entirely different entitlement in the same document.
            clauses[key] = (item.chunk_id, quote, bool(topics & bengali_terms(quote)))
            statements.append([key, quote])
            if len(statements) >= 6:
                break
        if statements:
            choices.append({"title": item.title, "section": heading, "statements": statements})
    return choices, clauses
