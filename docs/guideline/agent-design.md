# Proposal: bounded agentic RAG for cited Q&A

Status: **Proposed, for team review**. Date: 2026-11-02. Author: Clear20-22.
Nothing in this document is implemented yet. Numbers marked "target" are proposals
to agree on, not measurements.

## Summary

Today the Q&A path is a fixed two-step pipeline: code always calls the MCP tool
`search_laws` with the user's question, then asks the local model to answer from the
results. The model never chooses a tool. This proposal adds a small, bounded agent
on top of that pipeline: after the same first search, Qwen may rewrite the query
(including into Bengali), read a passage it has already seen, answer, or abstain,
for at most three planning steps. Code validates every decision and runs every tool.
If the agent fails, it falls back to today's pipeline, so it is never worse than the
baseline. We call it **bounded agentic RAG**, not an autonomous agent.

## Context

- Current graph: `apps/api/app/agents/compliance_graph.py` (`retrieve_via_mcp`, then
  `answer_with_citations`).
- Generation: `services/rag/generator.py` calls Ollama `/api/chat` with a JSON schema
  in `format` and temperature 0; `services/rag/guardrails.py` rejects quotes that are
  not in the retrieved chunks.
- MCP tools (`services/mcp_server/server.py`): 13 tools, each assigned to one access
  group in `apps/api/app/agents/tool_policy.py` (see
  [backend contract](backend-contract.md#mcp-tool-access)). Q&A uses only `search_laws`,
  through `call_qa_tool`.
- `app/services/mcp_client.py` opens a new MCP session for every tool call.
- Versions: LangGraph 1.2.18, MCP SDK 2.3.0. Development machine: Apple M4, 16 GB.
- The corpus is mostly Bengali; nearly all candidate PDFs need reviewed OCR text.
- The AIBC guide lists "MCP-based agent orchestration" and "Agentic RAG" as preferred
  capabilities and prohibits misrepresenting technical capabilities.

## Goals

1. Answer more questions correctly than the fixed pipeline, especially English
   questions over Bengali documents and questions whose wording differs from the text.
2. Keep "cite or stay silent": every answer still passes citation validation, and the
   system abstains when evidence is missing.
3. Make the agent's behaviour explainable (a step trace) and auditable (metadata only).
4. Stay within local hardware and the Next.js `/api` proxy timeout.

## Non-goals

- Model training or fine-tuning.
- Write, PII or audit tools for the model; RTI, PolicyDiff or ActionDesk agents.
- Open-ended multi-agent orchestration or internet access.
- Replacing the pipeline before evaluation shows the agent is at least as good.

## Proposed flow

```text
question
  │
  ▼
[1] first search (code)        search_laws(question)            ← same as today
  │
  ▼
[2] plan (Qwen, JSON)          sees a compact evidence list, returns one decision:
  │                            answer | search(query) | read_passage(E#) | abstain
  ▼
[3] validate and act (code)    allowed action? valid arguments? budget left?
  │                            yes → run the MCP tool, add evidence, back to [2]
  │                            invalid JSON → one repair attempt, then fall back
  ▼
[4] answer (Qwen, JSON)        answer + exact quotes from selected evidence  ← today's generator
  │
  ▼
[5] validate citations (code)  reject quotes absent from the evidence       ← today's guardrail
  │
  ▼
answer + citations + step trace
```

The first search stays deterministic: it saves a model call and keeps the
pipeline's behaviour as the floor.

## Decision format

Decisions use Ollama structured output (`format` with a JSON schema) and are
validated with Pydantic in code. Native tool calling is kept only as an evaluation
variant, because small models are less reliable with it.

Proposed flat schema (one object; required fields checked per action in code, which
avoids relying on `oneOf` support in constrained decoding):

```json
{
  "action": "answer | search | read_passage | abstain",
  "query": "string or null, required for search, 1-300 characters",
  "evidence_ref": "string or null, required for read_passage, e.g. \"E3\"",
  "reason": "string, at most 200 characters"
}
```

Example:

```json
{"action": "search", "query": "সরকারি ই-মেইল ব্যবহারের নিয়ম", "evidence_ref": null,
 "reason": "The question is in English; the policy text is Bengali."}
```

| Action | Executed by code | Limits |
|---|---|---|
| `search` | MCP `search_laws(query, top_k=5)` | at most 2 extra searches; exact repeat queries are rejected |
| `read_passage` | MCP `get_passage(chunk_id)` for the chunk behind `E#` | only IDs already in the evidence pool; at most 2 |
| `answer` | today's generator over selected evidence | then citation validation |
| `abstain` | no model call; `not_found` response | allowed at any step |

The planner sees evidence as short aliases (`E1`…`E8`) with title, page and a short
snippet. Code maps aliases to chunk IDs, so the model cannot invent or fish for IDs.

## Tool access and security

All controls live in code, not in the prompt.

- **Allowlist.** The action menu is written in code and maps only to `search_laws`,
  `get_passage` and `list_documents`. MCP tool descriptions are not passed to the
  model verbatim. PII and audit tools are never exposed to the agent.
- **Schema pin.** At startup, compare the MCP schemas of the allowlisted tools with
  an expected snapshot and refuse to enable the agent if they differ (tool poisoning
  and "rug pull" protection).
- **Untrusted evidence.** Passages stay delimited data. An instruction hidden in a
  document can at most cause an allowed, budgeted search or read.
- **Budgets.** At most 3 planner calls, 2 extra searches and 2 passage reads per
  question; a timeout per call and an overall time budget (target: below the proxy
  timeout, to be measured).
- **One MCP session per question** instead of one per tool call.
- **Fallback.** Invalid JSON after one repair, budget exhaustion or a planner error
  falls back to today's pipeline over the evidence already collected.

## Context budget

Bengali text uses many tokens per character. Five 1,600-character chunks may exceed
Ollama's default context window, and excess input is truncated without an error; this
may already affect the current generator. Proposal:

- Set `options.num_ctx` explicitly for planner and answer calls.
- Give the planner only the compact evidence list; give the answer step capped full
  text of the selected evidence.
- After Ollama is installed, record `prompt_eval_count` for real questions and size the
  caps from those measurements.

## Models

- Separate settings for the planner model and the answer model.
- Candidates: `qwen2.5:3b` and `qwen2.5:7b` (both fit in 16 GB with the rest of the
  stack). Practitioner reports say 7B is noticeably more reliable at tool-style
  decisions; we have no measurement. The evaluation decides; model families are not
  switched on blog opinion alone.

## Configuration (proposed)

| Setting | Default | Meaning |
|---|---|---|
| `ASK_MODE` | `pipeline` | `pipeline` or `agent` |
| `PLANNER_MODEL` | `qwen2.5:3b` | model for decisions |
| `ANSWER_MODEL` | value of `OLLAMA_MODEL` | model for the final answer |
| `AGENT_MAX_STEPS` | `3` | planner calls per question |
| `AGENT_MAX_SEARCHES` | `2` | searches after the first one |
| `OLLAMA_NUM_CTX` | to be measured | context window for both calls |

## API, UI and audit

- `AskResponse` gains `trace`: one entry per step with action, result count and
  milliseconds (and the rewritten query, shown only to the person who asked).
- The UI shows the trace as "how this answer was found".
- Every tool call is audited as metadata only (action, counts, durations). Raw or
  rewritten query text never enters `audit_events`. `get_passage` and
  `list_documents` currently write no audit event; they should.

## Evaluation plan

Run the golden set (20 answerable and 10 unanswerable questions with page labels,
written from reviewed text) in both modes and record:

- Recall@5 of the labelled page
- abstention accuracy on unanswerable questions
- citation validity rate
- planner JSON validity rate
- steps per question, p50/p95 latency

Proposed acceptance before `ASK_MODE=agent` becomes the demo default: no metric worse
than the pipeline, Recall@5 or citation validity better, and p95 latency below the
proxy timeout. The team should agree on these thresholds before the run.

## Test plan

With a fake Ollama (`httpx.MockTransport`) and a real local MCP server:

1. Answer on the first retrieval.
2. Rewrite, search again, then answer.
3. Abstain.
4. Malformed JSON → one repair → fallback to the pipeline.
5. A disallowed action (for example `redact_text`) is rejected.
6. An instruction injected in a passage triggers at most allowlisted actions.
7. Budget exhaustion ends in fallback.
8. A repeated query is rejected.
9. An unseen evidence alias or chunk ID is rejected.
10. A changed MCP tool schema disables the agent.

## Dependencies and order

1. `fix/citation-matching`: whitespace/NFC normalisation, drop only invalid citations,
   chunk overlap at word boundaries. Without it, OCR text fails citation validation.
2. PostgreSQL keyword search fix (`plainto_tsquery` requires every word; the GIN index
   is not used).
3. Native Ollama on the development machine with `qwen2.5:3b`, `qwen2.5:7b`, `bge-m3`.
4. `feat/bounded-agent` behind `ASK_MODE`.
5. Evaluation run and decision on the default mode.

## Risks

| Risk | Mitigation |
|---|---|
| 3B planner makes poor decisions | constrained JSON, few steps, fallback, eval may select 7B |
| Added latency exceeds the proxy timeout | step and time budgets; measure p95; adjust proxy timeout if needed |
| Silent context truncation | explicit `num_ctx`; measure `prompt_eval_count` |
| Prompt injection through documents | code-side allowlist, budgets, unchanged citation validation |
| Overclaiming in the pitch | describe it as bounded agentic RAG; report measured numbers only |

## Alternatives considered

- **Native Ollama tool calling for decisions:** less reliable on small models; kept as
  an evaluation variant.
- **Prebuilt ReAct agent:** depends on chat-model wrappers and native tool calling.
- **Unbounded autonomous agent:** conflicts with "cite or stay silent" and the audit rules.
- **Fine-tuning:** no training data; RAG keeps citations and accepts new documents
  without retraining.

## Open questions for reviewers

1. Agree the acceptance thresholds before the evaluation run?
2. Show rewritten queries in the UI trace, or only counts and timings?
3. Planner budget: are 3 steps and 2 extra searches enough for the demo questions?
4. Evaluate a newer model family (for example Qwen3) in the same run, or after?
5. Who writes and reviews the golden questions, and by when?

## References

- [LangGraph agentic RAG (LangChain docs)](https://docs.langchain.com/oss/python/langgraph/agentic-rag)
- [Function calling with local LLMs (InsiderLLM)](https://insiderllm.com/guides/function-calling-local-llms/)
- [Ollama models tool-calling support (BetterClaw)](https://www.betterclaw.io/blog/ollama-models-tool-calling-support)
- [Qwen: run locally with Ollama](https://qwen.readthedocs.io/zh-cn/latest/run_locally/ollama.html)
- [MCP security best practices: tool poisoning and over-permissioned agents (DEV)](https://dev.to/kuldeep_paul/mcp-security-best-practices-tool-poisoning-prompt-injection-and-over-permissioned-agents-5aa5)
- [MCP security: preventing prompt injection and tool poisoning (Security Boulevard)](https://securityboulevard.com/2026/01/mcp-security-how-to-prevent-prompt-injection-and-tool-poisoning-attacks/)
