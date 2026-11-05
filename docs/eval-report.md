# Evaluation report

The golden evaluation benchmark (`eval/golden_qa.jsonl`) is established with 30 human-curated questions (20 answerable with exact source/page labels across MOPA-001, MOPA-003, MOPA-004, MOPA-005 and CAB-008, plus 10 unanswerable test cases).

The version-pinned evaluator is implemented. See the
[verified Q&A runbook](guideline/verified-qa.md) for the golden schema, snapshot and
retrieval/answer commands.

Execution against a running local LLM and embedding service is pending model environment startup. Real benchmark numbers will be recorded here after running:

```powershell
python -m eval.run snapshot --output eval/results/corpus-lock.json
python -m eval.run evaluate --mode retrieval --output eval/results/retrieval-baseline.json
python -m eval.run evaluate --mode answers --output eval/results/answers-baseline.json
```
