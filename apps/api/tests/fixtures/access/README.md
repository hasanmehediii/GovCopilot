# Access fixtures for the web app

These are real API responses with `AUTH_MODE=required`, from `apps/api/tests/test_auth.py`.
- Trace IDs, tokens and times are replaced by placeholders. Everything else is exactly what the API returns.
- CI checks them against the API, so they cannot drift silently.
- If the contract changes on purpose, regenerate them with
  `UPDATE_ACCESS_FIXTURES=1 pytest apps/api/tests/test_auth.py -k fixtures`.

| File | Case |
| --- | --- |
| `login-success.json` | Login; the cookie flags are in `set_cookie` |
| `login-invalid.json` | Wrong password (an unknown user gets the same answer) |
| `me.json` | Current user and `auth_mode` |
| `documents.json` | Document list, already scoped to the user |
| `page-success.json` | A permitted page read |
| `out-of-scope.json` | A document outside the user's scope; same as a nonexistent one |
| `forbidden.json` | Signed in, but the role cannot use the route |
| `unauthenticated.json` | No session cookie |
| `session-expired.json` | Idle timeout; send the user to login and return to the same page afterwards |

The rules are in the [access contract](../../../../../docs/guideline/access-contract.md).
