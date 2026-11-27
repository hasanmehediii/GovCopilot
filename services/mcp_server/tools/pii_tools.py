from services.mcp_server.audit import log_event
from services.mcp_server.scope_guard import CASE_WORKERS, check
from services.pii.analyzer import detect
from services.pii.anonymizer import redact


def detect_pii(text: str, scope: str | None = None) -> list[dict]:
    """Preview regex PII spans; does not detect every kind of personal information."""
    check(scope, CASE_WORKERS)
    spans = detect(text)
    log_event("detect_pii", {"input_length": len(text), "span_count": len(spans)})
    return spans


def redact_text(text: str, scope: str | None = None) -> dict:
    """Mask supported PII candidates without storing raw text in audit events."""
    check(scope, CASE_WORKERS)
    result = redact(text)
    log_event("redact_text", {"input_length": len(text), "span_count": len(result["spans"])})
    return result
