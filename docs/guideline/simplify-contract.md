# Simplify contract (v1, draft for agreement)

Owner: Sojib. Status: **draft v1, 12 Dec 2026; backend implemented**. Akram and Rabbani need to agree it before the web app depends on it.
Consumers: Rabbani ("Explain this section" in the Ask workspace and source viewer), Akram (access, MCP scope, audit), Nafisha (review of the explanations).
Allocation: `WORK_ALLOCATION.md`, Sojib item 3.

Simplify explains one numbered section of one document version in plain Bangla or English. Each statement quotes the section verbatim and gives its page. When the model is slow, unavailable or produces output that fails a check, the response still contains the section's own text, so the officer can keep reading.

## 1. Request

`POST /api/simplify`. Roles: `officer`, `reviewer`, `source_admin`. It needs the same session cookie as the other reads.

```json
{
  "document_id": "MOPA-002",
  "version": "970ee6012527…",
  "section": "৭.২ উচ্চশিক্ষার ক্ষেত্রে (পরিশিষ্ট-খ)",
  "page": 7,
  "language": "bn"
}
```

| Field | Where the web app gets it |
| --- | --- |
| `document_id` | `Evidence.document_id` |
| `version` | `Evidence.pdf_sha256`: the 64-character PDF SHA-256 |
| `section` | `Evidence.section`. A bare number such as `7.2` or `৭.২` also works. Only the number is used. |
| `page` | `Evidence.page`. The section is the nearest one with that number at or before this page, looking back at most 6 pages. |
| `language` | `bn` or `en` |

Show "Explain this section" only when the evidence has a valid document ID, a lowercase 64-character hexadecimal `pdf_sha256`, a numbered `section`, and an integer cited `page` (1–1000). Hide the action when any required field is absent or malformed; never substitute the latest version. Appendix headings (`পরিশিষ্ট-খ`) and items with letters only (`(ক)`) are not numbered sections. The frontend integration follows this implemented request shape; staging acceptance is still required.

## 2. Response

All responses are listed in [the fixtures](../../apps/api/tests/fixtures/simplify/README.md). The fields the UI needs are:

| Field | Meaning |
| --- | --- |
| `status` | `reviewed`: a reviewer approved these statements for this exact source text. `generated`: a draft that passed the checks below but has not been reviewed. `model_unavailable` or `invalid_output`: there are no statements, so show `source_pages`. |
| `source_pages[]` | `{page, text}`: the section's own text in reading order. Always present. |
| `statements[]` | `{text, kind, quote, page, chunk_id}`. `kind` is one of `rule`, `condition`, `exception`, `deadline`, `amount`. `quote` is a verbatim span of `source_pages[].text` on `page`. `chunk_id` is the stored passage containing the quote, or `null` if it spans two passages. |
| `explanation` | `{id, revision, review_status, reviewed_by, reviewed_at}` for a stored explanation, otherwise `null`. |
| `applicability`, `editions[]` | The same values and rules as search: an approved amendment gives `superseded`, `amended` or `amending`. An unreviewed one gives `unresolved`, and `warnings` contains `edition_unresolved`. |
| `truncated` | The section was cut after 4 pages or 6,000 characters. `warnings` contains `section_truncated`. |
| `diagnostic_codes` | For example `explanation_cached`, `model_timeout`, `generation_disabled`, `egress_not_allowed`, `missed_exception`, `unsupported_number`, `citation_quote_invalid`. |

The UI should:
- show a `generated` explanation as a draft and a `reviewed` one as reviewed. These are different labels.
- put each statement next to its quote and make its `page` link open the viewer.
- for a section with `applicability` other than `no_mapping`, show the edition from `editions[]` next to the explanation. Simplify explains only the section requested. To explain the amending item, make a separate request for that document.

## 3. Errors

| Status | `error.code` | When |
| --- | --- | --- |
| 404 | `document_not_found` | The document is outside the user's scope, or it does not exist. These two cases look the same. |
| 404 | `section_not_found` | No heading with that number on the page or the 6 pages before it |
| 409 | `version_not_indexed` | `version` is an older edition. Its PDF still opens through `GET /api/documents/{id}/pdf?version=…`. |
| 422 | `section_invalid` or validation | `section` contains no number, or a field is malformed |
| 429 | | Too many model requests in progress. This limit is shared with `/ask`. |

## 4. Checks before a statement is returned

1. The quote must occur in the section. Line breaks and Unicode normalization are ignored. Quotation marks around the quote may be trimmed.
2. Every number in the statement must appear in its quote. This uses the same number checks as Ask.
3. For a Bangla explanation, each statement must share enough words with its quote. This is the Ask claim check. It is skipped for English, because it compares words.
4. **Exceptions:** every sentence in the section that starts with `তবে`, `শর্ত থাকে`, `provided`, `however`, `except` or `unless`, or that contains `ব্যতীত`, `ব্যতিরেকে`, `except` or `unless`, must overlap at least one statement's quote. If any is missing, the output fails with `missed_exception`.

If a check fails, the response is `invalid_output`. When `ANSWER_REPAIR_ENABLED=true`, the model gets one retry first.

## 5. Access and model use

- The API calls `scope_for` and then `require_document`, and reads the section through the MCP tool `get_section` with the signed scope. A document outside the scope gets the same 404 as one that does not exist.
- An amendment partner outside the scope is not linked. `diagnostic_codes` then contains `edition_partner_restricted`, as in search.
- A hosted model (`ANSWER_PROVIDER=groq`) receives the section only when the document is classified `public`. Otherwise the response is `model_unavailable` with `egress_not_allowed`. The section text is the only input, so there is no user question to classify.
- `ENABLE_ANSWER_GENERATION=false` returns the section text with `generation_disabled`.

## 6. Cache and review

Explanations are stored in `section_explanations` (migration `0009`). The key is document, version, section number and language. Each new draft gets the next `revision`.

- A request first serves the newest **reviewed** row whose `source_sha256` matches the section text as it is read now. If there is none, it serves a draft made by the same prompt and model (`generator_sha256`). Otherwise it generates a new draft and stores it.
- **Invalidation:** a new published version changes `version`. Re-extracted text changes `source_sha256`. A changed prompt or model changes `generator_sha256`. A stored row is also skipped if any of its quotes no longer occurs in the section.
- **Review:** `POST /api/simplify/explanations/{id}/review` with `{"decision": "approve" | "reject"}`. Only the `reviewer` role can use it. Only a draft can be approved. Approving or rejecting writes the audit event `explanation_review` in the same transaction. The event holds IDs, version, section, language, revision and decision, and no text.
- A rejected row is never served. The next request generates a new draft.

### Frontend review handling (13 December 2026)

The review route returns `ExplanationInfo` only: `id`, `revision`, `review_status`, `reviewed_by`, `reviewed_at`. It does not return a replacement Simplify response. A `generated` response with `explanation.review_status=draft` is one UI state: draft, awaiting review. A reviewed explanation is distinct from a policy/case decision. Only reviewers see approve/reject controls; API authorization remains authoritative.

| HTTP status | Review error code | UI recovery |
| --- | --- | --- |
| 404 | `explanation_not_found` | Keep the original section and request a fresh explanation |
| 409 | `explanation_not_draft` | Stop repeated review attempts; refresh the explanation |
| 403 | `forbidden` | Show a permission error; do not claim review succeeded |

These review errors are implemented in the API. This clarification does not change backend policy or claim team/staging acceptance of the draft contract.

## 7. Not yet done

- Measured quality and timing on real models: local Ollama versus Groq, warm and cold. This is Sojib item 4.
- A screen where a reviewer edits statements before approving. Today a reviewer can only approve or reject the model's draft.
- Pre-generated reviewed explanations for the pilot sections, using Nafisha's [approved examples](../status/simplify_side_by_side_examples.md).
