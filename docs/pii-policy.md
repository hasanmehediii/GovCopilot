# PII policy

The baseline MCP preview masks emails, BD mobile numbers, and numeric NID
candidates in Bangla/English text. It does not validate NIDs or detect all names,
addresses, bank details, or other sensitive information. Only synthetic text
should be used to exercise this development preview.

Raw text is processed in memory; audit rows contain input length and span count,
not raw text or extracted PII. The API error envelope excludes submitted values.
Offline inference uses local Ollama. Authentication, RBAC, officer redaction
review, a secure vault, and PDF redaction remain to implement.

See sections 11-12 of [the system design](GovCopilot_System_Design.md) for target
controls. The preview is not the completed vault described there.
