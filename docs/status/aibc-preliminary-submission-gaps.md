# GovCopilot preliminary submission rubric gaps

Recorded on 15 December 2026 from four screenshots of the preliminary AIBC submission. This is the baseline for reviewing the updated codebase before resubmission. An empty or unselected field describes the preliminary form. Current implementation status is pending review.

The screenshots show **47 rows below full credit**. Their point shortfalls add up to **115 across the visible rows**, including repeated criteria. The overall submission score and any rows cut off by the screenshots are outside this snapshot.

## Data lifecycle, acquisition, and processing

Source image `Screenshot 2026-12-15 132754.png`. 12 rows, 27 points below full credit.

| Rubric item | Preliminary score | Form status |
| --- | ---: | --- |
| Graph DB used (Neo4j, ArangoDB, etc.) | 0/5 | Not selected |
| Lakehouse / Warehouse (Delta, Iceberg, BigQuery) | 0/3 | Not selected |
| Multiple advanced scrapers / extractors (1 pt each) | 3/4 | 3 advanced methods, cap 4 |
| Advanced parsing (parsers / formatters / cleaning detailed) | 3/4 | 3 of 4 parsing dimensions documented |
| Data source types selected (1 pt each, cap 5) | 3/5 | 3 selected |
| Storage targets used (1 pt each, cap 4) | 3/4 | 3 selected |
| Visualization tools (1 pt each, cap 3) | 1/3 | 1 selected |
| ML / analytics methods (1 pt each, cap 4) | 1/4 | 1 selected |
| Privacy & compliance notes (≥80 chars) | 0/3 | Empty |
| Lineage / observability notes (≥80 chars) | 0/2 | Empty |
| Data quality measures (≥80 chars) | 0/2 | Empty |
| Data source details | 0/2 | Empty |

## Data stack and analytics details

Source image `Screenshot 2026-12-15 132811.png`. 12 rows, 21 points below full credit.

| Rubric item | Preliminary score | Form status |
| --- | ---: | --- |
| Schema validation | 1/2 | 8/30 chars shown |
| Storage details | 0/2 | Empty |
| Visualization details | 0/1 | Empty |
| Dashboards & reports | 0/2 | Empty |
| AI / ML details | 0/2 | Empty |
| Non-AI analytics | 0/2 | Empty |
| Insights delivery | 0/2 | Empty |
| Data quality | 0/2 | Empty |
| Privacy & compliance | 0/2 | Empty |
| Lineage & observability | 0/2 | Empty |
| Cost & performance | 0/2 | Empty |
| Other data stack notes | 0/1 | Empty |

## AI techniques, tools, and bonuses

Source image `Screenshot 2026-12-15 132841.png`. 14 rows, 39 points below full credit.

| Rubric item | Preliminary score | Form status |
| --- | ---: | --- |
| RAG techniques used (1 pt each, max 5) | 4/5 | 4 techniques |
| Contextual RAG (Anthropic-style) bonus | 0/5 | Not selected |
| Variable / Semantic chunking bonus | 0/3 | Not selected |
| Combo bonus — Contextual + Variable Chunking | 0/3 | Requires both techniques |
| Graph RAG / Knowledge Graph bonus | 0/5 | Not selected |
| Workflow automation tools (1 pt each, max 4) | 2/4 | 2 tools |
| n8n workflow automation bonus | 0/2 | n8n not selected |
| Local LLM runtimes (1 pt each, max 3) | 1/3 | 1 runtime |
| Local models run (Kimi/DeepSeek/GLM/etc.) (2 pt each, max 8) | 4/8 | 2 models, cap 4 |
| Agentic frameworks used (1 pt each, cap 5) | 2/5 | 2 selected |
| AI-DLC frameworks adopted (1 pt each, cap 3) | 2/3 | 2 selected |
| AI-DLC process notes (≥100 chars) | 0/3 | Empty |
| MCP servers we built (1 pt each, cap 3) | 1/3 | 1 item |
| MCP servers we used (1 pt each, cap 3) | 0/3 | 0 items |

## AI implementation and MCP details

Source image `Screenshot 2026-12-15 132854.png`. 9 rows, 28 points below full credit.

| Rubric item | Preliminary score | Form status |
| --- | ---: | --- |
| MCP servers built (count) | 2/10 | 1 item, cap 5 |
| MCP servers used (count) | 0/5 | 0 items, cap 5 |
| MCP clients / hosts | 0/2 | Empty |
| MCP reuse / architecture notes | 0/2 | Empty |
| Frontend AI / visual builder notes | 0/2 | Empty |
| Workflow automation notes | 0/2 | Empty |
| Local LLM hardware / quantization notes | 0/2 | Empty |
| Other AI notes | 0/1 | Empty |
| AI-DLC process notes | 0/4 | Empty |

## Review before resubmission

- Check the empty and short fields for evidence in the updated repository. Start with the [architecture](../architecture.md), [API documentation](../api.md), [PII policy](../pii-policy.md), and [evaluation report](../eval-report.md).
- For each criterion, record the current evidence, the commit or run it came from, and the proposed form entry. For counts and bonuses, check which tools, techniques, and runs meet the specific rubric wording.
- Recheck every appearance of a repeated criterion after updating the form. MCP server counts and AI-DLC process notes appear with different scoring weights, and data quality, privacy, and lineage each appear in two places.

Earlier competition planning context is available in the [AIBC readiness plan](aibc-readiness.md).

### Data Sources field

The resubmission form screenshot shows three selections: **Public Web (scraping)**, **Open Datasets (Kaggle, HF, gov)**, and **Synthetic / AI-generated Data**. The source details field is empty. The project uses synthetic data for testing, and its manifest-based ingestion also supports bulk import.

| Form option | Repository evidence |
| --- | --- |
| Public Web (scraping) | The collector discovers official publications and follows publisher-linked PDF attachments. See the [source pipeline](../guideline/source-pipeline.md) and [publisher configuration](../../data/source_registry.json). |
| Open Datasets (Kaggle, HF, gov) | The curated corpus uses publicly published policy PDFs from Bangladesh's Ministry of Public Administration and Cabinet Division. See the [source register](../../data/source_register.csv). |
| Synthetic / AI-generated Data | Synthetic PDFs and mocked publisher responses are used in [OCR tests](../../apps/api/tests/fixtures/ocr/README.md) and [acquisition tests](../../apps/api/tests/test_acquisition.py). |
| User Uploads / Bulk Import | The operator runs [manifest-based ingestion](../../services/ingestion/embed_and_index.py) to import approved local PDFs and page-level extraction files as a batch. This is the bulk-import portion of the option. |

**Paste-ready source details**

> GovCopilot collects publicly available policy PDFs from Bangladesh's Ministry of Public Administration (mopa.gov.bd) and Cabinet Division (cabinet.gov.bd). The corpus includes the Internship Policy 2023, Government Email Policy 2018, and the revised 2019 guidelines on social media use in government institutions. We record the publisher page, original PDF URL, and SHA-256 in our source register and batch-import approved documents with page-level extraction files. Synthetic PDFs and mocked publisher responses serve as test data for OCR and acquisition.
