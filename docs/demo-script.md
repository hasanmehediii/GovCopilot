# Demo script

The development baseline can be demonstrated as follows:

1. Start infrastructure/models if needed, then run `npm run dev` at the root.
2. Open the dashboard and inspect actual dependency status.
3. Ask a question with an empty collection; observe an explicit "not found".
4. Ingest manually verified public PDFs, then repeat with a document-supported
   question. Open the original source at the cited page.
5. Use synthetic text in the RTI PII preview; review the regex limitations.
6. Verify the audit chain and inspect the event count.

Full RTI approval, legal compliance verdicts, and summarization are future work.
Section 18 of [the system design](GovCopilot_System_Design.md) describes the target
demo after those features are implemented.
