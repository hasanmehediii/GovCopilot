"""Development regex recognizers. These are not a complete production PII detector."""

# Only horizontal separators are allowed: never join numbers across document lines.
SEPARATOR = r"[ \t-]*"


def digits(count: int) -> str:
    return rf"[0-9](?:{SEPARATOR}[0-9]){{{count - 1}}}"


END_NUMBER = rf"(?!{SEPARATOR}[0-9])"
PHONE_SEP = r"[ \t./\-\u2010-\u2014]*"
COUNTRY = rf"\+?8{PHONE_SEP}8"
OPERATOR = rf"0{PHONE_SEP}1{PHONE_SEP}[3-9]"
EMAIL_AT = r"(?:@|[ \t]*\[(?i:at)\][ \t]*)"
EMAIL_DOT = r"(?:\.|[ \t]*\[(?i:dot)\][ \t]*)"


def bracketed(pattern: str) -> str:
    return rf"(?:\({pattern}\)|\[{pattern}\])"


SUBSCRIBER = rf"(?:{PHONE_SEP}[0-9])"
LOCAL_PHONE = (
    rf"(?:(?:{bracketed(OPERATOR)}|{OPERATOR}){SUBSCRIBER}{{8}}|"
    rf"{bracketed(OPERATOR + SUBSCRIBER + '{2}')}{SUBSCRIBER}{{6}})"
)
PATTERNS = {
    "EMAIL": (
        rf"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+{EMAIL_AT}"
        rf"(?:[A-Za-z0-9-]+{EMAIL_DOT})+[A-Za-z]{{2,}}"
    ),
    "BD_PHONE": (
        rf"(?<![0-9])(?:(?:(?:{bracketed(COUNTRY)}|{COUNTRY}){PHONE_SEP})?{LOCAL_PHONE}|"
        rf"{bracketed(COUNTRY + PHONE_SEP + '0')}{PHONE_SEP}1{PHONE_SEP}[3-9]{SUBSCRIBER}{{8}})"
        rf"(?![0-9])"
    ),
    "BD_PASSPORT_CANDIDATE": rf"(?<!\w)[A-Za-z]{{1,2}}{SEPARATOR}{digits(7)}{END_NUMBER}(?!\w)",
    "BD_TIN_CANDIDATE": rf"(?<![0-9]){digits(12)}{END_NUMBER}",
    "BD_NID_CANDIDATE": rf"(?<![0-9])(?:{digits(17)}|{digits(13)}|{digits(10)}){END_NUMBER}",
}
