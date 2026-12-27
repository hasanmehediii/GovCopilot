# PolicyLens question workflow

The LangGraph workflow has two stages. The gateway passes an authorized document scope, the question, the language and the retrieval limit into the graph.

## Retrieve evidence

The retrieval stage calls the MCP server through the read-only Q&A allowlist. The [backend contract](backend-contract.md) lists the tools and response fields. The server applies the document scope to search and passage access. Retrieved records carry the edition, page and chunk identifier.

An empty result ends the workflow with `not_found`. An unavailable retrieval service produces an HTTP 503 response. Each step records timing and status in the trace.

## Generate and check citations

The answer stage uses the selected passages as evidence. The model returns structured text with citations. The gateway checks each chunk identifier and quote against retrieval results and applies grounding checks. When answer repair is enabled, the workflow can make one additional attempt within the original deadline.

The response distinguishes `grounded`, `not_found`, `invalid_citations` and `model_unavailable`. The interface can display retrieved evidence even when generation fails. The officer can follow a citation to the original page.

## Review a section

The section explanation action uses a separate [API contract](simplify-contract.md). It pins the document, PDF version, section and page, and provides the source text for inspection. Only an authorized reviewer can record a review decision.

[System design](../GovCopilot_System_Design.md) · [API design](../api.md) · [Retrieval configuration](phase1-runbook.md)
