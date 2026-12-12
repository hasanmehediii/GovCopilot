# Simplify fixtures for the web app

These are real API responses with `AUTH_MODE=required`, from `apps/api/tests/test_simplify.py`. The model output is fixed by the test, and the documents are small test documents (`ORIG`, amended by `AMND` item ii).
- Trace IDs, review times and build digests in `versions` are replaced by placeholders. Everything else is exactly what the API returns.
- CI checks them against the API, so they cannot drift silently.
- If the contract changes on purpose, regenerate them with
  `UPDATE_SIMPLIFY_FIXTURES=1 pytest apps/api/tests/test_simplify.py -k fixtures`.

| File | Case |
| --- | --- |
| `supported-clause.json` | A section with an exception and no amendment. The exception is a statement of its own. |
| `amended-clause.json` | A section an approved amendment replaced: `applicability: superseded` and the amending item in `editions` |
| `review-forbidden.json` | An officer tries to approve an explanation |
| `review-approved.json` | A reviewer approves the draft |
| `reviewed.json` | The same request after approval: `status: reviewed` |
| `invalid-output.json` | The model output fails validation. The section text is still in `source_pages`. |
| `model-unavailable.json` | Generation is off or timed out. The section text is still in `source_pages`. |
| `section-not-found.json` | No section with that number near the page |
| `version-not-indexed.json` | An older edition. Open its PDF instead. |
| `out-of-scope.json` | A document outside the user's scope. The response is the same as for one that does not exist. |

The rules are in the [Simplify contract](../../../../../docs/guideline/simplify-contract.md).
