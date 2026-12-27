# Future directions

GovCopilot’s first pilot focuses on a specific task. An administration or training officer needs to find an eligibility rule, check its exceptions and locate the controlling page of a government publication.

## Validate the pilot

Use the six reviewed publications in the source register to test questions in Bangla and English. Include questions with missing evidence, overlapping editions, exceptions and tables. Ask at least two officers to complete the same tasks with their current workflow and with PolicyLens. Record elapsed time, source selection, missed conditions and whether the cited page supports each claim.

Keep a separate set of unseen questions for the final comparison. Group translations and amendments together so related examples stay in the same split. Have a domain reviewer assess the answers independently. The [evaluation report](eval-report.md) provides the initial retrieval and abstention measurements.

## Improve retrieval and explanations

- Compare lexical search, hybrid retrieval and reranking against the same corpus lock. Measure expected-page recall, latency and unsupported claims in each language.
- Test Bangla OCR on scanned tables, old fonts and mixed scripts. Review reading order, numbers, dates and exceptions against the PDF.
- Extend single-section explanations to summaries spanning multiple sections. Preserve page references and distinguish rules from exceptions.
- Compare editions in **PolicyDiff**. Show the old and new text side by side and link each change to both original pages.

## Prepare for shared use

Test the existing session and document permissions with distinct officer, reviewer and operator accounts. Check direct PDF links, search results and MCP calls for the same access decisions. Exercise backup and restore with the database, versioned PDF objects and audit checkpoint. Measure request latency and recovery time under concurrent use.

Add publisher adapters and scheduled refreshes. Route changed editions through review before making them searchable. Track which version supported each answer.

## Extend officer workflows

**ActionDesk** would turn verified passages into checklists and draft memos. Each draft would retain evidence, a named reviewer and a recorded decision.

A future **Right to Information** workflow would require protected storage, verified PDF redaction, sourced deadline rules and human approval. The current text masking preview supports only synthetic examples.
