"""Which MCP tools the Q&A workflow may call.

DRAFT for agreement with the AI/retrieval owner; see docs/guideline/backend-contract.md.
Every MCP tool must appear in exactly one group so new tools are classified on purpose.
"""

from app.services.mcp_client import call_tool

# Read-only evidence tools. Matches the allowlist in docs/guideline/agent-design.md.
QA_TOOLS = frozenset({"search_laws", "get_passage", "list_documents"})

# Called by API routes on a user's direct request (document viewer, PII preview).
# Never chosen by the model.
GATEWAY_TOOLS = frozenset(
    {"get_document_metadata", "get_document_page", "get_section", "detect_pii", "redact_text"}
)

# Operator/health tools. They write jobs, verify the audit chain or report system state.
OPERATOR_TOOLS = frozenset(
    {
        "system_status",
        "verify_audit_chain",
        "request_source_acquisition",
        "list_source_acquisitions",
        "get_source_acquisition",
        "cancel_source_acquisition",
    }
)


class ToolNotAllowed(PermissionError):
    pass


async def call_qa_tool(name: str, arguments: dict | None = None):
    """Call an MCP tool from the Q&A workflow, refusing anything outside QA_TOOLS."""
    if name not in QA_TOOLS:
        raise ToolNotAllowed(f"Q&A workflow may not call MCP tool {name!r}.")
    return await call_tool(name, arguments)
