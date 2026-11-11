import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import ts from "typescript";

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
