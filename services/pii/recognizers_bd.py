"""Development regex recognizers. These are not a complete production PII detector."""

# Only horizontal separators are allowed: never join numbers across document lines.
SEPARATOR = r"[ \t-]*"


def digits(count: int) -> str:
    return rf"[0-9](?:{SEPARATOR}[0-9]){{{count - 1}}}"


END_NUMBER = rf"(?!{SEPARATOR}[0-9])"
PATTERNS = {
    "EMAIL": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
    "BD_PHONE": (
        rf"(?<![0-9])(?:\+?8{SEPARATOR}8{SEPARATOR})?"
        rf"0{SEPARATOR}1{SEPARATOR}[3-9](?:{SEPARATOR}[0-9]){{8}}{END_NUMBER}"
    ),
    "BD_PASSPORT_CANDIDATE": rf"(?<!\w)[A-Za-z]{{1,2}}{SEPARATOR}{digits(7)}{END_NUMBER}(?!\w)",
    "BD_TIN_CANDIDATE": rf"(?<![0-9]){digits(12)}{END_NUMBER}",
    "BD_NID_CANDIDATE": rf"(?<![0-9])(?:{digits(17)}|{digits(13)}|{digits(10)}){END_NUMBER}",
}
