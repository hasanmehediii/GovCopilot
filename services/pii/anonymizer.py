from services.pii.analyzer import detect


def redact(text: str) -> dict:
    spans = detect(text)
    for span in reversed(spans):
        text = text[: span["start"]] + f"[{span['entity']}]" + text[span["end"] :]
    return {"text": text, "spans": spans, "warning": "Regex preview only; human review required."}
