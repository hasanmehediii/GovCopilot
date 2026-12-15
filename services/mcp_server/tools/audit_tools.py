from services.mcp_server.audit import verify_chain
from services.mcp_server.scope_guard import OPERATOR, check


def verify_audit_chain(scope: str | None = None) -> dict:
    """Verify the development hash chain; not an externally anchored audit proof."""
    check(scope, OPERATOR)
    return verify_chain()
