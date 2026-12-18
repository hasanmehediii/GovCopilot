import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import ts from "typescript";
import { createRequire } from "node:module";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

// These modules have only erased type imports. Compile with the project's existing
// TypeScript dependency so Node's test runner needs no extra framework or loader.
function load(relative) {
  const filename = new URL(`../lib/${relative}`, import.meta.url);
  const { outputText } = ts.transpileModule(fs.readFileSync(filename, "utf8"), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
  });
  const exports = {};
  new Function("exports", outputText)(exports);
  return exports;
}
const { api, ApiError, requestError } = load("api.ts");
const { messages } = load("i18n.ts");
const { docsContent } = load("docs-content.ts");
const { quoteSegments, normalizeQuote } = load("citations.ts");
const { canSee: canOpen, safeNext: safeReturnPath, loginHref } = load("auth.ts");
const { sourceBody, collectionSources, auditSubjects, versionPath, selectedVersion } = load("workspace.ts");
const { workspaceMessages } = load("workspace-messages.ts");
const workspaceFixtures = JSON.parse(fs.readFileSync(new URL("./fixtures/workspace.json", import.meta.url), "utf8"));
const { sectionRequest, explanationState } = load("simplify.ts");
const { simplifyMessages } = load("simplify-messages.ts");
const simplifyFixture = (name) => JSON.parse(fs.readFileSync(new URL(`../../api/tests/fixtures/simplify/${name}.json`, import.meta.url), "utf8"));

test("edition inspection preserves an explicit selection and fails closed instead of substituting latest", () => {
  const versions = [{ version: "b".repeat(64) }, { version: "a".repeat(64) }];
  assert.equal(selectedVersion(versions, "a".repeat(64)), versions[1]);
  assert.equal(selectedVersion(versions, "c".repeat(64)), null);
  assert.equal(selectedVersion(versions), versions[0]);
  assert.equal(selectedVersion([], "a".repeat(64)), null);
});

test("Simplify requires complete pinned numbered evidence, including Bengali section headings", () => {
  const item = { document_id: "ORIG", pdf_sha256: "a".repeat(64), section: "৭.১ পেশাগত প্রশিক্ষণের ক্ষেত্রে", page: 1 };
  assert.deepEqual(sectionRequest(item, "en"), { document_id: "ORIG", version: item.pdf_sha256, section: item.section, page: 1, language: "en" });
  for (const change of [{ pdf_sha256: "" }, { pdf_sha256: "g".repeat(64) }, { pdf_sha256: "a".repeat(63) }, { document_id: undefined }, { document_id: null }, { document_id: "../ORIG" }, { section: null }, { section: 7 }, { section: "পরিশিষ্ট-খ" }, { section: "(ক)" }, { section: "Appendix B" }, { page: 0 }, { page: 1.5 }, { page: 1001 }]) {
    assert.equal(sectionRequest({ ...item, ...change }, "bn"), null, JSON.stringify(change));
  }
  for (const section of ["7.2", "৭.১(ক)", "০৭। প্রশিক্ষণ"]) assert.ok(sectionRequest({ ...item, section }, "bn"));
});

test("Simplify maps real generated/draft, reviewed, unavailable and invalid fixtures without claiming approval", () => {
  for (const [name, state] of [["supported-clause", "draft"], ["amended-clause", "draft"], ["reviewed", "reviewed"], ["model-unavailable", "model_unavailable"], ["invalid-output", "invalid_output"]]) {
    const result = simplifyFixture(name).body;
    assert.equal(explanationState(result), state);
    assert.ok(result.source_pages.length, "The original section must remain readable");
  }
  const draft = simplifyFixture("supported-clause").body;
  assert.equal(explanationState({ ...draft, status: "reviewed" }), "draft", "Do not promote an inconsistent draft");
  assert.equal(explanationState({ ...draft, explanation: { ...draft.explanation, review_status: "rejected" } }), "rejected");
});

test("Simplify sends the exact evidence version/page/language and preserves each actual API fixture", async (t) => {
  const item = { document_id: "ORIG", pdf_sha256: "a".repeat(64), section: "৭.১", page: 1 };
  for (const name of ["supported-clause", "amended-clause", "reviewed", "model-unavailable", "invalid-output", "section-not-found", "version-not-indexed", "out-of-scope"]) {
    const fixture = simplifyFixture(name);
    t.mock.method(globalThis, "fetch", async (url, options) => {
      assert.equal(url, "/api/simplify"); assert.equal(options.method, "POST");
      assert.deepEqual(JSON.parse(options.body), { document_id: "ORIG", version: item.pdf_sha256, section: "৭.১", page: 1, language: "en" });
      return Response.json(fixture.body, { status: fixture.status });
    });
    const call = api("/simplify", { method: "POST", body: JSON.stringify(sectionRequest(item, "en")) });
    if (fixture.status === 200) assert.deepEqual(await call, fixture.body);
    else await assert.rejects(call, (error) => error.code === fixture.body.error.code && error.status === fixture.status);
  }
});

test("Simplify reviews consume ExplanationInfo, not a replacement response; review failures keep localized guidance", async (t) => {
  const fixture = simplifyFixture("review-approved");
  t.mock.method(globalThis, "fetch", async (url, options) => {
    assert.equal(url, "/api/simplify/explanations/1/review"); assert.deepEqual(JSON.parse(options.body), { decision: "approve" });
    return Response.json(fixture.body, { status: fixture.status });
  });
  const info = await api("/simplify/explanations/1/review", { method: "POST", body: JSON.stringify({ decision: "approve" }) });
  assert.equal(info.review_status, "reviewed"); assert.equal(info.source_pages, undefined);
  for (const locale of ["en", "bn"]) for (const [status, code] of [[404, "explanation_not_found"], [409, "explanation_not_draft"], [403, "forbidden"]]) {
    const result = requestError(new ApiError("internal details", status, "review-trace", [], code), messages[locale].errors, simplifyMessages[locale].errors);
    assert.equal(result, `${simplifyMessages[locale].errors[code]} ${messages[locale].errors.trace}: review-trace`);
  }
});

test("Simplify dictionaries match and distinguish draft, review, rejection, invalid output and unavailable model", () => {
  function keys(value) { return Object.entries(value).flatMap(([key, item]) => typeof item === "object" ? keys(item).map((nested) => `${key}.${nested}`) : [key]).sort(); }
  assert.deepEqual(keys(simplifyMessages.en), keys(simplifyMessages.bn));
  for (const t of Object.values(simplifyMessages)) assert.equal(new Set([t.draft, t.reviewed, t.rejected, t.invalid_output, t.model_unavailable]).size, 5);
});

test("cited-page navigation remounts the PDF frame, preserves its verified blob and keeps the original Simplify request", () => {
  // Render the viewer with controlled hook state. This protects the frame lifecycle;
  // Chrome's actual page-selector behavior is checked separately in the browser.
  const source = { documentId: "ORIG", pdfSha256: "a".repeat(64), section: "7.1", page: 1, title: "Synthetic", exactVersion: true };
  const filename = new URL("../components/source-viewer.tsx", import.meta.url);
  const { outputText } = ts.transpileModule(fs.readFileSync(filename, "utf8"), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, jsx: ts.JsxEmit.ReactJSX },
  });
  function render(page, explain = false) {
    source.explain = explain;
    let hook = 0;
    const require = createRequire(import.meta.url);
    const exports = {};
    const states = [page === 1 ? null : { source, page, excerpt: "Second page" }, 0, null, { id: `ORIG:${source.pdfSha256}`, url: "blob:synthetic-verified" }];
    new Function("require", "exports", outputText)((name) => {
      if (name === "react") return { ...require("react"), useEffect: () => {}, useRef: () => ({ current: null }), useState: () => [states[hook++], () => {}] };
      if (name === "@/components/locale-provider") return { useMessages: () => ({ locale: "en", t: messages.en }) };
      if (name === "@/components/section-explanation") return { SectionExplanation: "section-explanation" };
      if (name.startsWith("@/lib/")) return load(`${name.slice(6)}.ts`);
      return require(name);
    }, exports);
    const elements = [];
    function walk(item) { if (Array.isArray(item)) item.forEach(walk); else if (item && typeof item === "object" && item.props) { elements.push(item); walk(item.props.children); } }
    walk(exports.SourceViewer({ source, onClose: () => {} }));
    return { frame: elements.find((item) => item.type === "iframe"), link: elements.find((item) => item.props.href?.startsWith("blob:")), explanation: elements.find((item) => item.type === "section-explanation") };
  }
  const first = render(1), second = render(2);
  assert.equal(first.frame.props.src, "blob:synthetic-verified#page=1");
  assert.equal(second.frame.props.src, "blob:synthetic-verified#page=2");
  assert.notEqual(first.frame.key, second.frame.key, "Changing only the fragment leaves Chrome's PDF viewer on the old page");
  assert.equal(second.link.props.href, second.frame.props.src);
  assert.equal(second.explanation.props.request.page, 1, "PDF navigation must not silently request a different section");
  assert.equal(second.explanation.props.request.version, source.pdfSha256);
  const explaining = render(1, true);
  assert.notEqual(first.explanation.key, explaining.explanation.key, "View-only then Explain must mount the auto-start request");
  assert.equal(explaining.explanation.props.autoStart, true);
});

test("an amendment opened inside the viewer returns focus to the original evidence action", () => {
  const require = createRequire(import.meta.url);
  const { outputText } = ts.transpileModule(fs.readFileSync(new URL("../components/ask-workspace.tsx", import.meta.url), "utf8"), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, jsx: ts.JsxEmit.ReactJSX },
  });
  const original = { focused: 0, focus() { this.focused++; } };
  const inner = { focused: 0, focus() { this.focused++; } };
  const partner = { document_id: "AMND", pdf_sha256: "b".repeat(64), page: 2, title: "Amendment", chunk_id: "partner", text: "Synthetic amendment", agency: "Synthetic", retrieval_methods: [], editions: [] };
  let hook = 0, ref = 0, selection;
  const states = ["", "", null, "", [], null, false, 0, null, { evidence: [partner], warnings: [] }, false, { documentId: "ORIG", page: 1, title: "Original", pdfSha256: "a".repeat(64), section: "7.1" }, false, null];
  const exports = {};
  new Function("require", "exports", outputText)((name) => {
    if (name === "react") return { ...require("react"), useEffect: () => {}, useRef: () => ({ current: ref++ === 0 ? original : null }), useState: () => {
      const index = hook++; return [states[index], (value) => { if (index === 11) selection = value; }];
    } };
    if (name === "@/components/locale-provider") return { useMessages: () => ({ locale: "en", t: messages.en }) };
    if (name === "@/components/source-viewer") return { SourceViewer: "source-viewer" };
    if (name === "@/components/evidence-details") return { EvidenceDetails: "evidence-details" };
    if (name === "@/components/ui/button") return { Button: "button" };
    if (name === "@/lib/utils") return { cn: (...values) => values.filter(Boolean).join(" ") };
    if (name.startsWith("@/lib/")) return load(`${name.slice(6)}.ts`);
    return require(name);
  }, exports);
  let viewer;
  function walk(item) { if (Array.isArray(item)) item.forEach(walk); else if (item && typeof item === "object" && item.props) { if (item.type === "source-viewer") viewer = item; walk(item.props.children); } }
  walk(exports.AskWorkspace());
  viewer.props.openEdition({ ...partner, section: "7.2" }, inner);
  assert.equal(selection.documentId, "AMND");
  assert.equal(selection.pdfSha256, partner.pdf_sha256);
  assert.equal(selection.page, 2);
  viewer.props.onClose();
  assert.equal(original.focused, 1);
  assert.equal(inner.focused, 0, "Do not focus a trigger removed with the old explanation");
});

test("real access fixtures are consumed unchanged and distinguish denied states", async (t) => {
  for (const name of ["login-success", "me", "documents", "page-success", "login-invalid", "session-expired", "out-of-scope", "forbidden", "unauthenticated"]) {
    const fixture = JSON.parse(fs.readFileSync(new URL(`../../api/tests/fixtures/access/${name}.json`, import.meta.url), "utf8"));
    t.mock.method(globalThis, "fetch", async () => Response.json(fixture.body, { status: fixture.status }));
    if (fixture.status === 200) assert.deepEqual(await api("/auth/me"), fixture.body);
    else await assert.rejects(api("/auth/me"), (error) => {
      assert.equal(error.status, fixture.status); assert.equal(error.code, fixture.body.error.code);
      for (const locale of ["en", "bn"]) {
        const text = requestError(error, messages[locale].errors, { ...workspaceMessages[locale].errors, ...messages[locale].auth.errors });
        assert.ok(text.includes(fixture.body.error.trace_id));
        assert.ok(!text.includes("Check the inputs"));
      }
      return true;
    });
  }
});

test("registered sources preserve collection boundaries and omit server-maintained fields on save", () => {
  const records = structuredClone(workspaceFixtures.sources);
  assert.equal(collectionSources(records, "discover")[0].id, "fixture-ministry");
  assert.equal(collectionSources(records, "download").length, 1);
  records[1].status = "active";
  assert.equal(collectionSources(records, "download").length, 2);
  assert.equal(collectionSources(records, "discover").length, 1);
  records[0].method = "operator_submitted";
  assert.equal(collectionSources(records, "discover").length, 0);
  const body = sourceBody(workspaceFixtures.sources[0]);
  for (const key of ["status", "updated_at", "updated_by"]) assert.ok(!Object.hasOwn(body, key));
  assert.deepEqual(body.attachment_rules, workspaceFixtures.sources[0].attachment_rules);
  assert.equal(body.relevance, workspaceFixtures.sources[0].relevance);
  assert.equal(canOpen("/sources", { auth_mode: "required", user: { roles: ["operator"] } }), true);
});

test("history displays identifier allowlist only, never case/document text or nested payloads", () => {
  assert.deepEqual(auditSubjects({ user_id: "u", document_id: "D", version: "a".repeat(64), case_text: "NEVER DISPLAY", question: "NEVER DISPLAY", password: "NEVER DISPLAY", source: { nested: "NEVER DISPLAY" }, code: "x".repeat(201) }), [["user_id", "u"], ["document_id", "D"], ["version", "a".repeat(64)]]);
  assert.equal(workspaceFixtures.auditFirst.next_before, 41);
  assert.ok(workspaceFixtures.auditNext.events[0].id < 41);
});

test("exact PDF paths pin the supplied SHA instead of opening latest PDF", () => {
  const item = workspaceFixtures.versions[1];
  assert.equal(`${versionPath(item.document_id, item.version)}/pdf`, `/documents/SYN-DOC/versions/${"b".repeat(64)}/pdf`);
  assert.equal(versionPath("id/escape", "a?"), "/documents/id%2Fescape/versions/a%3F");
});

test("new workspace dictionaries have identical keys and distinct version states in both locales", () => {
  for (const group of Object.keys(workspaceMessages.en)) assert.deepEqual(Object.keys(workspaceMessages.en[group]).sort(), Object.keys(workspaceMessages.bn[group]).sort());
  for (const locale of ["en", "bn"]) {
    const t = workspaceMessages[locale].versions;
    assert.equal(new Set([t.pending, t.published, t.rejected, t.superseded]).size, 4);
    assert.ok(t.indexing.length > 20);
  }
});

for (const locale of ["bn", "en"]) {
  test(`edition component preserves provenance and pending-versus-approved meaning (${locale})`, () => {
    const filename = new URL("../components/evidence-details.tsx", import.meta.url);
    const { outputText } = ts.transpileModule(fs.readFileSync(filename, "utf8"), {
      compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, jsx: ts.JsxEmit.ReactJSX },
    });
    const exports = {};
    const require = createRequire(import.meta.url);
    new Function("require", "exports", outputText)((name) => {
      if (name === "@/components/locale-provider") return { useMessages: () => ({ locale, t: messages[locale] }) };
      if (name === "@/lib/i18n") return load("i18n.ts");
      return require(name);
    }, exports);
    const edition = { relation: "amended_by", document_id: "SYN-AMENDMENT", title: "Synthetic amendment", section: "ii", page: 2, change: "replaced", review_status: "pending", effective_on: null };
    const evidence = { section: "18.1", pdf_sha256: "a".repeat(64), applicability: "unresolved", editions: [edition] };
    const render = () => renderToStaticMarkup(createElement(exports.EvidenceDetails, { evidence, openEdition: () => {} }));
    const pending = render();
    const t = messages[locale].evidenceDetails;
    for (const text of ["SYN-AMENDMENT", "18.1", "ii", "a".repeat(64), t.pending, t.uncertainty, t.amendedBy, t.replaced]) assert.ok(pending.includes(text), text);
    assert.ok(!pending.includes(t.approved));
    edition.review_status = "approved";
    assert.ok(render().includes(t.approved));
    evidence.pdf_sha256 = "";
    assert.ok(render().includes(t.missingVersion));
  });
}

test("logout accepts the contracted 204 response and requests use same-origin cookies", async (t) => {
  t.mock.method(globalThis, "fetch", async (url, options) => {
    assert.equal(url, "/api/auth/logout");
    assert.equal(options.credentials, "same-origin");
    assert.equal(options.method, "POST");
    return new Response(null, { status: 204 });
  });
  assert.equal(await api("/auth/logout", { method: "POST" }), undefined);
});

test("authentication errors preserve stable codes and localized trace guidance", async (t) => {
  for (const [status, code] of [[401, "invalid_credentials"], [401, "session_expired"], [429, "too_many_attempts"], [403, "forbidden"]]) {
    t.mock.method(globalThis, "fetch", async () => Response.json({ error: { code, message: "Do not expose provider details", trace_id: "auth-fixture" } }, { status }));
    await assert.rejects(api("/auth/login", { method: "POST" }), (error) => {
      assert.equal(error.code, code);
      for (const locale of ["bn", "en"]) {
        const text = requestError(error, messages[locale].errors, messages[locale].auth.errors);
        assert.ok(text.includes("auth-fixture"));
        assert.ok(!text.includes("provider details"));
        assert.ok(!text.includes("Check the inputs"));
      }
      return true;
    });
  }
});

test("only protected 401s notify session recovery; login failures and 403s do not", async (t) => {
  const previous = globalThis.window;
  const events = [];
  globalThis.window = { dispatchEvent: (event) => { events.push(event.detail.code); return true; } };
  t.after(() => { if (previous === undefined) delete globalThis.window; else globalThis.window = previous; });
  for (const [route, status, code] of [["/documents", 401, "session_expired"], ["/auth/login", 401, "invalid_credentials"], ["/auth/me", 401, "unauthenticated"], ["/audit/verify", 403, "forbidden"]]) {
    t.mock.method(globalThis, "fetch", async () => Response.json({ error: { code, message: code } }, { status }));
    await assert.rejects(api(route));
  }
  assert.deepEqual(events, ["session_expired"]);
});

test("UI role affordances follow the API matrix and auth-off retains development access", () => {
  const identity = (roles, auth_mode = "required") => ({ auth_mode, user: { id: "test", display_name: "Synthetic", office_id: "A", roles } });
  assert.equal(canOpen("/ask", identity(["officer"])), true);
  assert.equal(canOpen("/audit", identity(["officer"])), false);
  assert.equal(canOpen("/ask", identity(["operator"])), false);
  assert.equal(canOpen("/audit", identity(["operator"])), true);
  assert.equal(canOpen("/sources", identity(["source_admin"])), true);
  assert.equal(canOpen("/sources", identity(["officer"])), false);
  assert.equal(canOpen("/rti", identity(["source_admin"])), false);
  assert.equal(canOpen("/audit", identity([], "off")), true);
});

test("post-login returns allow internal workspaces and reject external, encoded and login loops", () => {
  assert.equal(safeReturnPath("/ask?document=MOPA-002#evidence-1"), "/ask?document=MOPA-002#evidence-1");
  assert.equal(loginHref("/audit", "session_expired"), "/login?next=%2Faudit&reason=expired");
  for (const path of ["//evil.example", "https://evil.example", "javascript:alert(1)", "/\\evil.example", "/login?next=/login", "/api/auth/logout", "/%2f%2fevil.example", "/ask\n", "/ask/../login"]) {
    assert.equal(safeReturnPath(path), "/dashboard", path);
  }
});

test("API preserves request fields and returns the backend payload unchanged", async (t) => {
  const payload = { question: "বাংলা প্রশ্ন", language: "bn", document_id: "SOURCE-1" };
  const result = { status: "not_found", evidence: [], citations: [] };
  t.mock.method(globalThis, "fetch", async (url, options) => {
    assert.equal(url, "/api/ask");
    assert.deepEqual(JSON.parse(options.body), payload);
    assert.equal(options.cache, "no-store");
    return Response.json(result);
  });
  assert.deepEqual(await api("/ask", { method: "POST", body: JSON.stringify(payload) }), result);
});

test("HTML proxy failure becomes a localized service error with trace ID", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response("<html>Bad gateway</html>", {
    status: 502, headers: { "X-Trace-Id": "synthetic-proxy-trace" },
  }));
  await assert.rejects(api("/documents"), (error) => {
    assert.ok(error instanceof ApiError);
    assert.equal(error.status, 502);
    assert.equal(requestError(error, messages.bn.errors), `${messages.bn.errors.unavailable} ${messages.bn.errors.trace}: synthetic-proxy-trace`);
    return true;
  });
});

test("JSON error retains machine code for acquisition mapping without showing raw server details", async (t) => {
  t.mock.method(globalThis, "fetch", async () => Response.json({ error: {
    message: "queue_full", trace_id: "synthetic-trace",
  } }, { status: 429 }));
  await assert.rejects(api("/acquisition/jobs"), (error) => {
    assert.equal(error.message, "queue_full");
    assert.equal(messages.en.sources.errors[error.message], "The queue is full. Try again after some jobs finish.");
    assert.ok(!requestError(error, messages.bn.errors).includes("queue_full"));
    return true;
  });
});

test("network failure is distinguished from a server outage", async (t) => {
  t.mock.method(globalThis, "fetch", async () => { throw new TypeError("Failed to fetch"); });
  await assert.rejects(api("/documents"), (error) => {
    assert.equal(requestError(error, messages.en.errors), messages.en.errors.network);
    return true;
  });
});

test("cancellation preserves the abort error instead of presenting an outage", async (t) => {
  const controller = new AbortController();
  controller.abort();
  const aborted = new DOMException("Aborted", "AbortError");
  t.mock.method(globalThis, "fetch", async () => { throw aborted; });
  await assert.rejects(api("/documents", { signal: controller.signal }), (error) => error === aborted);
});

test("malformed successful response becomes a localized unreadable-response error", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response("not JSON", { status: 200 }));
  await assert.rejects(api("/documents"), (error) => requestError(error, messages.en.errors) === messages.en.errors.invalidResponse);
});

test("acquisition conflict is not described as a changed PDF", () => {
  assert.equal(requestError(new ApiError("idempotency_conflict", 409), messages.en.errors), messages.en.errors.request);
});

test("busy, oversized and blocked requests have distinct localized guidance", () => {
  for (const { errors } of Object.values(messages)) {
    for (const [status, key] of [[429, "busy"], [413, "tooLarge"], [403, "forbidden"]]) {
      const result = requestError(new ApiError("internal detail", status, "trace-1"), errors);
      assert.equal(result, `${errors[key]} ${errors.trace}: trace-1`);
      assert.notEqual(errors[key], errors.request);
    }
  }
});

test("422 exposes valid field messages and retains the request ID", async (t) => {
  const message = "Publisher page is outside the selected official source.";
  t.mock.method(globalThis, "fetch", async () => Response.json({
    error: { message: "Invalid request.", trace_id: "trace-422", fields: [{ message }, null, { message: 42 }] },
  }, { status: 422 }));
  await assert.rejects(api("/acquisition/jobs"), (error) =>
    requestError(error, messages.en.errors) === `${message} Request ID: trace-422`);
});

test("acquisition daily limit preserves localized guidance and trace", () => {
  for (const { errors, sources } of Object.values(messages)) {
    assert.ok(sources.errors.daily_limit);
    const result = requestError(new ApiError("daily_limit", 429, "limit-trace"), errors, sources.errors);
    assert.equal(result, `${sources.errors.daily_limit} ${errors.trace}: limit-trace`);
  }
});

test("Bangla and English dictionaries have matching keys and value types", () => {
  function compare(left, right, at = "messages") {
    assert.equal(typeof left, typeof right, at);
    if (left && typeof left === "object") {
      assert.deepEqual(Object.keys(left).sort(), Object.keys(right).sort(), at);
      for (const key of Object.keys(left)) compare(left[key], right[key], `${at}.${key}`);
    }
  }
  compare(messages.en, messages.bn);
  compare(docsContent.en, docsContent.bn, "docsContent");
});

test("citation highlight preserves the source text across Bengali normalization and whitespace", () => {
  const text = "উৎস: কে\u09beথায়\nআছে তথ্য";
  const quote = "কোথায় আছে";
  assert.equal(normalizeQuote(text).includes(normalizeQuote(quote)), true);
  const segments = quoteSegments(text, [quote]);
  assert.equal(segments.map((segment) => segment.text).join(""), text);
  assert.ok(segments.some((segment) => segment.quoted));
});

test("overlapping citations highlight one span and missing quotes do not invent highlights", () => {
  assert.deepEqual(quoteSegments("abcdef", ["abcd", "cdef"]), [{ text: "abcdef", quoted: true }]);
  assert.deepEqual(quoteSegments("উৎসের লেখা", ["অনুপস্থিত"]), [{ text: "উৎসের লেখা", quoted: false }]);
});
