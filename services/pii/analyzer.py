import re

from services.pii.recognizers_bd import PATTERNS


def detect(text: str) -> list[dict]:
    if len(text) > 20000:
        raise ValueError("Text exceeds the development limit of 20,000 characters.")
    normalized = text.translate(str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789"))
    spans = []
    for entity, pattern in PATTERNS.items():
        for match in re.finditer(pattern, normalized):
            if any(match.start() < item["end"] and match.end() > item["start"] for item in spans):
                continue
            spans.append({"start": match.start(), "end": match.end(), "entity": entity})
    return sorted(spans, key=lambda span: span["start"])
