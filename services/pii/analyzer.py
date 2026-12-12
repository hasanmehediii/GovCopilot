import re
import unicodedata

from services.pii.recognizers_bd import PATTERNS


def detect(text: str) -> list[dict]:
    if len(text) > 20000:
        raise ValueError("Text exceeds the development limit of 20,000 characters.")
    # Compatibility normalization can expand one character into several. Keep original
    # code-point offsets, including invisible characters inside a detected value.
    characters, offsets = [], []
    for index, char in enumerate(text):
        for value in unicodedata.normalize("NFKC", char):
            if unicodedata.category(value) == "Cf" or "\ufe00" <= value <= "\ufe0f":
                continue
            if value.isdecimal():
                value = str(unicodedata.decimal(value))
            characters.append(value)
            offsets.append(index)
    normalized = "".join(characters)
    spans = []
    for entity, pattern in PATTERNS.items():
        for match in re.finditer(pattern, normalized):
            # Do not recognize the suffix of a longer separated numeric sequence.
            if (
                entity.endswith("_CANDIDATE")
                and normalized[: match.start()].rstrip(" \t-")[-1:].isdigit()
            ):
                continue
            start, end = offsets[match.start()], offsets[match.end() - 1] + 1
            if any(start < item["end"] and end > item["start"] for item in spans):
                continue
            spans.append({"start": start, "end": end, "entity": entity})
    return sorted(spans, key=lambda span: span["start"])


def has_personal_data(text: str) -> bool:
    """Regex PII candidates (phone, NID, TIN, email...). Too long to scan counts as personal.

    The egress check for hosted models (access contract §6) uses this on the question.
    """
    try:
        return bool(detect(text))
    except ValueError:
        return True
