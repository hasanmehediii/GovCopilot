import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import ts from "typescript";

function load(relative) {
  const filename = new URL(`../lib/${relative}`, import.meta.url);
  const { outputText } = ts.transpileModule(fs.readFileSync(filename, "utf8"), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
  });
  const exports = {};
  new Function("exports", outputText)(exports);
  return exports;
}
const { safeNext, loginHref, canSee, isPublicPage, AUTH_REQUIRED_EVENT } = load("auth.ts");
const { api, ApiError, requestError } = load("api.ts");
const { messages } = load("i18n.ts");

test("public project documentation is not redirected by a missing session", () => {
  for (const path of ["/", "/login", "/docs", "/docs/architecture"]) assert.equal(isPublicPage(path), true);
  for (const path of ["/ask", "/sources", "/audit", "/simplify", "/docs-private", "/login-other"]) assert.equal(isPublicPage(path), false);
});

test("login only returns to same-site paths", () => {
  assert.equal(safeNext("/sources?tab=jobs"), "/sources?tab=jobs");
  for (const value of [null, "", "https://evil.test", "//evil.test", String.raw`/\evil.test`, "/login", "/login?next=/x"]) {
    assert.equal(safeNext(value), "/dashboard", String(value));
  }
  assert.equal(loginHref("/audit", "session_expired"), "/login?next=%2Faudit&reason=expired");
  assert.equal(loginHref("https://evil.test"), "/login?next=%2Fdashboard");
});

test("navigation follows roles only when login is required", () => {
  const me = (roles, mode = "required") => ({ auth_mode: mode, user: { id: "u", display_name: "U", office_id: "o", roles } });
  assert.equal(canSee("/audit", null), true);
  assert.equal(canSee("/audit", me(["officer"], "off")), true);
  assert.equal(canSee("/audit", me(["officer"])), false);
  assert.equal(canSee("/audit", me(["operator"])), true);
  assert.equal(canSee("/sources", me(["officer"])), false);
  assert.equal(canSee("/ask", me(["operator"])), false);
  assert.equal(canSee("/dashboard", me(["operator"])), true);
});

test("an expired session raises the auth event with its code; login answers do not", async (t) => {
  const events = [];
  globalThis.window = { dispatchEvent: (event) => events.push(event.detail.code) };
  t.after(() => { delete globalThis.window; });
  t.mock.method(globalThis, "fetch", async () => Response.json(
    { error: { message: "Your session has expired.", code: "session_expired", trace_id: "t1" } }, { status: 401 }));
  await assert.rejects(api("/documents"), (error) => error instanceof ApiError && error.code === "session_expired");
  await assert.rejects(api("/auth/me"));
  assert.deepEqual(events, ["session_expired"]);
  assert.equal(AUTH_REQUIRED_EVENT, "govcopilot:auth-required");
});

test("401 is explained as sign-in in both languages", () => {
  for (const { errors } of Object.values(messages)) {
    assert.equal(requestError(new ApiError("x", 401, "t2", [], "unauthenticated"), errors), `${errors.signIn} ${errors.trace}: t2`);
  }
});
