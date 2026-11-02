# AIBC 2026 readiness: fit, scoring gaps and plan to the preliminary

Updated: 2026-11-02 (Asia/Dhaka). Status: **proposed** team plan, for discussion.
Source: AIBC Participants Guide (local PDF, not committed); section and page numbers
refer to that guide. Score bands below are our own estimates, not judge scores.

## Summary

- Keep the idea. "GovCopilot" is a named challenge area in the guide, so the fit is exact.
- The main risk is not the idea but the evidence: no approved source is indexed yet,
  so `/ask` answers every question with "not found", and there are no KPI numbers.
- The team preliminary deadline is **20 November 2026**. Until then, make the demo
  work on real documents and write the business/impact story. No new features.

## Challenge fit

| Item | Value |
| --- | --- |
| Competition | 1 — Team-Built Product (§9) |
| Domain | 7. CivicSphere AI — Government, Public Services & Digital Nations (§6, p. 13) |
| Challenge area | **GovCopilot** |
| What to build (guide) | Decision support and workflow automation for public servants |
| AI capabilities (guide) | Document RAG + agentic workflows |
| Winning signal (guide) | Faster, auditable service delivery |

- Each team selects **one** domain and **one** challenge area (§6). Declare
  CivicSphere → GovCopilot. JusticeSphere briefs (Legal Copilot's
  "hallucination-free citation", ComplianceOS's "Regulatory Diff") can inspire
  features but are not a second domain.
- CivicSphere is under "heightened caution" for privacy, accuracy and public safety
  (§15). Local models, PII redaction, audit chain and cite-or-stay-silent answer this.
- Risk: a plain "chat with PDFs" lands in the 0–5 band, "incremental, common" (§11.2),
  and matches mistake #1, "a chatbot with no real intelligence" (§13.4).
  Differentiators to show explicitly:
  - Bengali OCR on real official PDFs (Cabinet Division, MoPA).
  - Exact-quote citation validation; abstain when evidence is missing.
  - Sovereign deployment: models run locally, no data leaves the machine.
  - MCP tool boundary and a tamper-evident audit chain.

## Key dates (§3)

| Date (BST) | Milestone |
| --- | --- |
| 20 November 2026 | Team preliminary submission last date |
| 25 November 2026 | Team preliminary selection announcement |
| 26 December 2026 | Congress Day: 3-minute pitch + 1 minute scoring per team (§9.3) |

## Preliminary requirements (§9.2)

| Requirement | Status |
| --- | --- |
| 3-minute structured video pitch | Pending |
| Clear problem and user definition | Done in the system design; needs a 30-second version |
| AI-native approach (LLM / RAG / Graph / ML) | Done: RAG + local LLM |
| Basic system flow (input → AI → output) | Done: [architecture](../architecture.md) |
| Initial demo, prototype or workflow | **Blocked**: code works on synthetic fixtures, but [source_register.csv](../../data/source_register.csv) has no approved rows, so nothing is indexed |
| Consideration for Bangla / localization | Done and a strength: Bengali OCR, Bangla UI font, bilingual answers |
| Defined potential impact (KPIs or expected outcomes) | **Missing**: [golden_qa.jsonl](../../eval/golden_qa.jsonl) is empty |

§15 forbids misleading or fabricated demos, so the demo must run on real, reviewed
documents. An early-stage demo is acceptable.

## Scoring (§11.1: 5 components × 20 points)

| Component | Judges evaluate | Our strengths | Gaps | Estimate: now → after plan |
| --- | --- | --- | --- | --- |
| Innovation & AI-Native Design | Originality, non-obvious use of AI | Bengali OCR, verified citations, MCP | May look like a PDF chatbot; the agent is only a proposal | 6–10 → 11–15 |
| Technical Excellence & Architecture | Architecture, AI integration depth, robustness, explainability | MCP, LangGraph, guardrails, audit chain, tests | Not run on real data; no evaluation numbers | 6–10 → 11–15 |
| Business Value & Commercial Viability | Measurable value, path to a sustainable business | — | No buyer, pricing or KPI written | 0–5 → 6–10 |
| Global Scalability & Real-World Impact | Scale to millions, international markets, societal benefit | Containerized; any country's gazettes could be indexed | Local demo only (mistake #8); no impact numbers | 6–10 → 11–15 |
| Responsible AI, Data Sovereignty & Presentation | Fairness, explainability, privacy, governance, clarity | Local models, PII preview, audit chain, abstention | No bias check or documented safeguards; pitch not prepared | 6–10 → 11–15 or higher |

Frame "local only" as **sovereign on-prem deployment**: the same containers can run
in a government data centre or a cloud. This helps both Scalability and Sovereignty.
The reference architecture (§7) names hosted LLMs, but the rubric does not require them.

## Other gaps against the winning formula (§13.5, §14)

- **Personalization** (mistake #5): missing. A role-based view (RTI officer, legal
  cell) is enough.
- **Graph reasoning**: missing. Optional; see the differentiator below.
- **Working demo with measurable impact**: blocked on the corpus and evaluation.
- **Real-user validation** (Phase 3): no officer has used the system yet.

## Non-code requirements (§13.2–13.3)

- Mandatory: assign each of the five roles to a named member and declare it in the
  submission: Team Leader, Business Analyst / Data Scientist, UI/UX / Frontend,
  Backend / Data Engineer, Presentation / Communication Lead.
- Bonus points: at least one female participant.
- Qualitative advantage: an NRB or international expert with a defined role (§8).

## Optional differentiator (validate first)

**"Which rule is in force now?"** Government circulars often amend or replace earlier
ones. Link documents with `amends` / `supersedes` relations (Act → Rule → Circular)
and rank the latest provision first in answers. This adds graph reasoning and a
non-obvious use of AI on the same corpus and code. Start only after the demo works,
and only if 2–3 officers confirm it is a real problem.

## Plan to the preliminary deadline

| Dates | Work | Done when |
| --- | --- | --- |
| 3–7 Nov | Native Ollama; review and approve at least 6 PDFs; ingest | One Bangla question returns a `grounded` answer with a verified citation |
| 6–10 Nov | Bilingual evaluation: 20 answerable + 10 unanswerable questions | Grounded rate, correct-abstention rate and latency recorded in [eval-report.md](../eval-report.md) |
| 7–12 Nov | Talk to 2–3 real officers | Baseline time to find a provision; feedback notes |
| 10–14 Nov | Business one-pager | Buyer (ministry / district office), model (on-prem licence + support), KPIs |
| 14–19 Nov | Record the video in the guide's order | Problem (0:30) → Solution (1:00) → Demo (2:00) → AI approach (2:30) → Impact (3:00) |
| 19 Nov | Submit, one day early | Submission confirmed |

Rule: no new features until the demo works (mistake #7, overbuilding).
Track implementation tasks in the [backlog](roadmap.md).

## Local model shortlist for evaluation

Constraints: zero paid APIs, local Ollama only, Apple M4 with 16 GB shared with the
OS, API and embeddings. Realistic size is 4B–12B at Q4. Sizes are from
ollama.com on 2026-11-02.

| Model | Ollama tag | Size (Q4) | Role |
| --- | --- | --- | --- |
| Qwen2.5 3B | `qwen2.5:3b` | — | Current default; baseline only, weak Bangla |
| Qwen3.5 4B | `qwen3.5:4b` | 3.3 GB | Light planner candidate |
| Qwen3.5 9B | `qwen3.5:9b` | 6.6 GB | Answer model candidate |
| Gemma 4 E4B | `gemma4:e4b` | 6.6 GB | Answer model candidate |
| Gemma 4 12B | `gemma4:12b` | 8.0 GB | Answer model candidate; tight on 16 GB |

- Do not fit with the stack: `gemma4:26b`, `gemma4:31b`, `qwen3.5:27b` (16–20 GB).
- Bangla-only models (TigerLLM-9B, TituLLM 1B/3B) have no official Ollama build and
  untested English and JSON output; experiment only.
- Neither Ollama page names Bengali explicitly; measure it ourselves.
- Run Ollama natively on macOS, not in Docker, which has no Metal GPU access there.
- Measure per model: `grounded` vs `invalid_citations` rate (exact Bangla quote
  copying), valid JSON rate, latency, and `prompt_eval_count` for the same Bangla passage.
- Keep `bge-m3` embeddings (1024 dimensions). Changing them requires a full reindex.
- A Bengali safety benchmark found high attack success for Qwen3-8B; keep guardrails
  regardless of the model chosen.

## Not required for this competition

The public URL, `/demo-user` and `/demo-admin` requirements (§10.7–10.8) apply only
to Competition 2, the Single Prompt challenge.

## References

- [Ollama: qwen3.5](https://ollama.com/library/qwen3.5/tags)
- [Ollama: gemma4](https://ollama.com/library/gemma4/tags)
- [Register Shifts Break LLM Safety: A Bengali Benchmark (arXiv 2608.22335)](https://arxiv.org/pdf/2608.22335)
- [TituLLMs (arXiv 2502.11187)](https://huggingface.co/papers/2502.11187)
