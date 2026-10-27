from services.mcp_server.audit import verify_chain


def verify_audit_chain() -> dict:
    """Verify the development hash chain; not an externally anchored audit proof."""
    return verify_chain()
