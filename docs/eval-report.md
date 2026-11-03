# Evaluation report

No evaluation against an approved real government corpus has been run.
`eval/golden_qa.jsonl` remains empty; no official benchmark answers or accuracy
numbers are invented.

The version-pinned evaluator is implemented. See the
[verified Q&A runbook](guideline/verified-qa.md) for the golden schema, snapshot and
retrieval/answer commands. Engineering tests exercise the actual API/MCP boundary
with isolated synthetic sources and a fake answer model; their success is not a
measurement of real model correctness.

TODO: Record corpus versions, model configuration, retrieval/citation metrics,
PII precision/recall, workflow results, and limitations from actual runs.
