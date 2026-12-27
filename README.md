<p align="center">
  <img src="docs/banner.png" alt="GovCopilot" width="100%">
</p>

# GovCopilot

**Ask a policy question in Bangla or English and check the answer against the original government PDF.**

DU_Prompt&Pray built GovCopilot for officers who need to find a rule, check its exceptions and cite the right edition of a publication. Its main workspace, **PolicyLens**, links answers to exact passages and page numbers. When the indexed sources lack evidence, the system can return `not_found`.

[Quick start](#quick-start) · [Features](#features) · [System design](docs/GovCopilot_System_Design.md) · [API design](docs/api.md) · [Evaluation](#evaluation) · [Future directions](docs/future-directions.md) · [Team](#team)

## Try a question

Open [Ask the Law](http://127.0.0.1:3000/ask) after indexing the source documents. Select the 2023 internship policy and ask:

> ইন্টার্নশিপ নীতিমালার আওতায় প্রার্থীর আবেদনের ন্যূনতম শিক্ষাগত যোগ্যতা কী?

Read the cited passage, open its PDF page and check the surrounding conditions. For a numbered section, use **Explain this section** to request a plain-language explanation in Bangla or English.

The [project guide](http://127.0.0.1:3000/docs) includes a bilingual walkthrough, interactive architecture diagrams, the evaluation results and the team. It works with the backend offline.

## Features

| Feature | What you can do |
| --- | --- |
| PolicyLens | Search across publications or limit a question to one document. Inspect quotations, page references, response timings and the original PDF. |
| Section explanations | Request an explanation tied to an edition, section and page. Reviewers can approve or reject a draft. |
| Source collection | Discover official publications and queue PDF downloads. Review the publisher, file and extracted text before indexing. |
| Bangla and English OCR | Extract page text from scans with Tesseract and inspect quality warnings. |
| Document versions | Track editions by SHA-256, review candidates and open a specific version of a PDF. |
| Access control | Enable sessions, roles and document grants with `AUTH_MODE=required`. Local setup defaults to `off`. |
| Audit | Inspect metadata-only events and verify the hash chain against a separate checkpoint. |
| PII preview | Try pattern-based masking on synthetic text in the RTI workspace. |

## Quick start

Install Git, Node.js 20.9 or later, [uv](https://docs.astral.sh/uv/) and Python 3.11. For local answer generation, install Ollama or use Docker Desktop. Run these commands from a terminal:

```sh
git clone https://github.com/hasanmehediii/GovCopilot.git
cd GovCopilot
python scripts/run.py --open
```

The launcher installs dependencies, prepares `.env`, applies migrations and starts the web app, API and MCP server. It uses an available Ollama instance or starts one and pulls the configured answer model. Use Ctrl+C to stop the stack. Run `python scripts/run.py --help` for options.

For a web-only preview, use `npm ci` and `npm run dev:web`, then visit [the project guide](http://127.0.0.1:3000/docs).

### Index the source documents

The repository includes the source register and reviewed text. Obtain the original PDFs from the official URLs in `data/source_register.csv`. Save them under `data/raw/` using each row’s `local_filename`. Ingestion checks the file and text hashes before indexing.

```sh
npm run ingest
npm run corpus:status
npm run demo:check
```

For a local copy of the approved PDFs, use `npm run corpus:restore -- --from <folder>` first. See the [source pipeline](docs/guideline/source-pipeline.md) and [corpus checks](docs/guideline/verified-qa.md).

| Local service | Address |
| --- | --- |
| Web app | [localhost:3000](http://127.0.0.1:3000) |
| Project guide | [localhost:3000/docs](http://127.0.0.1:3000/docs) |
| API and Swagger | [localhost:8000/docs](http://127.0.0.1:8000/docs) |
| Readiness | [localhost:8000/api/ready](http://127.0.0.1:8000/api/ready) |
| MCP Streamable HTTP | `http://127.0.0.1:3001/mcp` |

### Run with Docker Compose

Run `npm ci` and `npm run setup` once to prepare the environment. Stop the local stack before starting the containers.

```sh
docker compose --profile app up --build -d
docker compose exec ollama ollama pull qwen2.5:3b
```

Stop the containers when finished with `docker compose --profile app down`. See the [published image guide](docs/guideline/releases.md) for versioned releases and the [runtime guide](docs/guideline/runtime-runbook-bn.md) for backup and recovery.

## Architecture

```mermaid
flowchart LR
    Web[Next.js] --> API[FastAPI]
    API --> Graph[LangGraph]
    Graph --> MCP[MCP server]
    MCP --> DB[(SQLite or PostgreSQL)]
    Graph --> Model[Ollama or Groq]
    Graph --> Check[Citation checks]
    Check --> Web
    Worker[Source worker] --> Review[Human review]
    Review --> Index[Page indexing]
    Index --> DB
```

The gateway retrieves evidence through MCP before calling the answer model. SQLite supports local lexical search. PostgreSQL can combine full-text search with BGE-M3 vectors using reciprocal rank fusion. The API validates the returned citations and checks the PDF hash before serving the original file.

[System design](docs/GovCopilot_System_Design.md) · [Architecture](docs/architecture.md) · [API examples](docs/guideline/api-examples.md) · [Access control](docs/guideline/access-contract.md) · [Index configuration](docs/guideline/phase1-runbook.md)

## Evaluation

A recorded run on six documents, 84 pages and 30 Bangla questions retrieved the expected page in the top five for **19 of 20** answerable questions. The system abstained on **10 of 10** unanswerable questions. Of the 20 answerable cases, eight passed grounding checks, seven returned `not_found`, four had invalid citations and one encountered an unavailable model.

These results describe one corpus and model configuration. Officers still need to check meaning, exceptions and legal applicability. See the [evaluation report](docs/eval-report.md) for the setup and limitations.

```sh
npm test
npm run test --workspace @govcopilot/web
npm run lint
npm run typecheck
npm run test:server --workspace @govcopilot/web
node --test .github/ci/release.test.cjs
```

## Future directions

The next pilot will measure how reliably officers find the right page, how long the task takes and whether each answer preserves the conditions in the source. Planned extensions include edition comparison with **PolicyDiff**, cited checklists and review with **ActionDesk**, and a full Right to Information workflow.

[Future directions](docs/future-directions.md)

## Team

<p align="center">
  <img src="docs/team-logo.png" alt="DU_Prompt&amp;Pray logo" width="132">
</p>

**DU_Prompt&Pray** built GovCopilot during the hackathon.

<p align="center">
  <img src="docs/du_prompt&pray.jpg" width="680" alt="Jubayer Ahmed Sojib, Md Akram Khan, Nafisha Akhter Tuli, Mehedi Hasan, Farhan Bin Rabbani">
</p>

From left to right, each name links to the member’s portfolio.

| Team member | Contribution |
| --- | --- |
| [Jubayer Ahmed Sojib](https://portfolio-theta-weld-61.vercel.app) | Retrieval, local AI and evaluation |
| [Md Akram Khan](https://md-akram-khan.github.io/My-Portfolio/) | Backend, runtime and acquisition worker |
| [Nafisha Akhter Tuli](https://nafisha3588.github.io/) | Official corpus, OCR and source review |
| [Mehedi Hasan](https://hasanmehediii.github.io/) | Product, pilot scope and officer validation |
| [Farhan Bin Rabbani](https://robbunny.github.io/) | Frontend and evidence viewer |

## License

Copyright © 2026 DU_Prompt&Pray Team. All rights reserved. See the [team license](LICENSE).
