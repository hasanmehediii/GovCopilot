import argparse

from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from services.common.config import get_settings
from services.mcp_server.tools.acquisition_tools import (
    cancel_source_acquisition,
    get_source_acquisition,
    list_source_acquisitions,
    request_source_acquisition,
)
from services.mcp_server.tools.audit_tools import verify_audit_chain
from services.mcp_server.tools.law_tools import (
    get_document_metadata,
    get_document_page,
    get_passage,
    get_section,
    list_documents,
    search_laws,
    system_status,
)
from services.mcp_server.tools.pii_tools import detect_pii, redact_text

mcp = MCPServer("GovCopilot", instructions="Local development tools. Human review is required.")
for tool in [
    system_status,
    search_laws,
    get_passage,
    get_document_metadata,
    get_document_page,
    get_section,
    list_documents,
    detect_pii,
    redact_text,
    verify_audit_chain,
    request_source_acquisition,
    list_source_acquisitions,
    get_source_acquisition,
    cancel_source_acquisition,
]:
    mcp.tool()(tool)


@mcp.resource("passage://{chunk_id}")
def passage_resource(chunk_id: str) -> str:
    # A resource URI cannot carry a signed scope: refused when AUTH_MODE=required.
    return get_passage(chunk_id)["text"]


@mcp.prompt()
def legal_answer(question: str) -> str:
    return f"Retrieve evidence for this question, cite exact passages, or abstain: {question}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stdio", action="store_true")
    args = parser.parse_args()
    if args.stdio:
        mcp.run()
    else:
        settings = get_settings()
        mcp.run(
            transport="streamable-http",
            host=settings.mcp_host,
            port=settings.mcp_port,
            stateless_http=True,
            json_response=True,
            # Explicit, because the SDK disables Host checks when binding to 0.0.0.0 (Docker).
            # No browser origin is allowed: only the API gateway calls this server.
            transport_security=TransportSecuritySettings(
                allowed_hosts=settings.mcp_allowed_hosts, allowed_origins=[]
            ),
        )


if __name__ == "__main__":
    main()
