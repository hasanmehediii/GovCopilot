"""Development regex recognizers. These are not a complete production PII detector."""

PATTERNS = {
    "EMAIL": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
    "BD_PHONE": r"(?<!\d)(?:\+?88)?01[3-9]\d{8}(?!\d)",
    "BD_NID_CANDIDATE": r"(?<!\d)(?:\d{17}|\d{13}|\d{10})(?!\d)",
}
