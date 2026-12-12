# Evidence fixtures for the web app

Real `/api/search` and `/api/ask` responses from `apps/api/tests/test_evidence_handoff.py`, for
Rabbani's Ask workspace and source viewer.
- Trace IDs, durations and version digests are replaced by placeholders. Everything else is
  exactly what the API returns.
- CI checks them against the API, so they cannot drift silently. Regenerating is refused
  when `CI` is set.
- If the contract changes on purpose, regenerate them with
  `UPDATE_EVIDENCE_FIXTURES=1 pytest apps/api/tests/test_evidence_handoff.py -k fixtures`.

The document is synthetic and held back: it is in no development or evaluation set.

The fixtures are recorded with `AUTH_MODE` off, so the document is readable without a grant.
With `AUTH_MODE=required` only an officer with a grant sees it; anyone else gets the same 404
as for a missing document, and its passages never appear in `/api/ask` evidence
(`test_with_auth_only_a_granted_officer_reaches_the_page`).

| File | Case | What the screen shows |
| --- | --- | --- |
| `search-supported.json` | Passages for a supported question, best page first | Render passages at once; each opens its page |
| `search-missing-evidence.json` | No passage matches | "No source found" state; no answer is generated |
| `ask-missing-evidence.json` | `status: not_found`, `no_evidence` | Same as above, with the localized `answer` text |
| `ask-model-unavailable.json` | `status: model_unavailable`, evidence kept | Keep the passages and page links; say the explanation is unavailable |

In `ask-model-unavailable.json` the condition (৩০ দিন) and its exception (তবে, ১৫ দিন) arrive in
the same passage, so the officer sees both even without generation.

Note: the `model_unavailable` answer text is English for a Bengali question. Localize it in the
UI from `status` rather than showing `answer` directly.

Simplify responses are in `../simplify` (PR #97).
