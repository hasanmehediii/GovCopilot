import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { readFileSync } from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";

// Build and exercise real Next routing against an isolated,
// synthetic upstream; no API, model, worker, database or official PDFs are used.
const web = fileURLToPath(new URL("..", import.meta.url));
const next = path.resolve(web, "../../node_modules/next/dist/bin/next");
const delayMs = Number(process.env.WEB_TEST_DELAY_MS ?? 35_000);
const mode = process.env.WEB_TEST_MODE ?? "production";
assert.ok(["production", "development"].includes(mode), "Unsupported WEB_TEST_MODE");
const development = mode === "development";
assert.ok(Number.isFinite(delayMs) && delayMs >= 31_000 && delayMs <= 150_000,
  "WEB_TEST_DELAY_MS must exceed the old cutoff and stay within the bounded test budget");
const answer = { status: "not_found", answer: "", citations: [], evidence: [],
  language: "bn", warnings: [], trace: [], trace_id: "synthetic-slow-answer" };

function request(port, route, { host = `127.0.0.1:${port}`, method = "GET", body, headers = {} } = {}) {
  return new Promise((resolve, reject) => {
    const req = http.request({ hostname: "127.0.0.1", port, path: route, method,
      headers: { Host: host, ...headers } }, (res) => {
      let text = "";
      res.setEncoding("utf8");
      res.on("data", (chunk) => { text += chunk; });
      res.on("end", () => resolve({ status: res.statusCode, headers: res.headers, text }));
    });
    req.setTimeout(delayMs + 30_000, () => req.destroy(new Error("Test request timed out")));
    req.on("error", reject);
    req.end(body);
  });
}

test(`${mode} web boundary`, { timeout: delayMs + 90_000 }, async (t) => {
  let upstreamCalls = 0;
  let upstreamUnavailable = false;
  const upstream = http.createServer(async (req, res) => {
    upstreamCalls++;
    if (upstreamUnavailable) {
      res.writeHead(503, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ error: { message: "Synthetic API offline" } }));
      return;
    }
    let body = "";
    for await (const chunk of req) body += chunk;
    const error = (status, code) => {
      res.writeHead(status, { "Content-Type": "application/json", "X-Trace-Id": "synthetic-auth" });
      res.end(JSON.stringify({ error: { code, message: code, trace_id: "synthetic-auth" } }));
    };
    const role = /gc_session=fixture-(officer|operator)/.exec(req.headers.cookie ?? "")?.[1];
    if (req.url === "/api/auth/login") {
      const credentials = JSON.parse(body);
      if (!["officer", "operator"].includes(credentials.username) || credentials.password !== "fixture-only") return error(401, "invalid_credentials");
      res.writeHead(200, { "Content-Type": "application/json", "Set-Cookie": `gc_session=fixture-${credentials.username}; HttpOnly; SameSite=Strict; Path=/` });
      res.end(JSON.stringify({ user: { id: "fixture", display_name: "Synthetic", office_id: "A", roles: [credentials.username] }, session: { expires_at: "2099-01-01T00:00:00Z", idle_timeout_seconds: 1800 } }));
      return;
    }
    if (req.url === "/api/auth/logout") {
      res.writeHead(204, { "Set-Cookie": "gc_session=; Max-Age=0; HttpOnly; SameSite=Strict; Path=/" }); res.end(); return;
    }
    if (req.url === "/api/auth/me" || req.url === "/api/audit/verify") {
      if (req.headers["x-synthetic-expired"]) return error(401, "session_expired");
      if (!role) return error(401, "unauthenticated");
      if (req.url === "/api/audit/verify" && role !== "operator") return error(403, "forbidden");
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify(req.url === "/api/auth/me"
        ? { user: { id: "fixture", display_name: "Synthetic", office_id: "A", roles: [role] }, auth_mode: "required" }
        : { valid: true, checked: 0, anchored: false }));
      return;
    }
    if (req.url === "/api/ask") {
      const parsed = JSON.parse(body);
      assert.equal(parsed.question, "বাংলা পরীক্ষার প্রশ্ন");
      const timer = setTimeout(() => {
        res.writeHead(200, { "Content-Type": "application/json", "X-Trace-Id": answer.trace_id });
        res.end(JSON.stringify(answer));
      }, delayMs);
      res.on("close", () => clearTimeout(timer));
    } else {
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ documents: [] }));
    }
  });
  upstream.listen(0, "127.0.0.1");
  await once(upstream, "listening");
  t.after(async () => {
    upstream.closeAllConnections();
    await new Promise((resolve) => upstream.close(resolve));
  });
  // Next rewrites bake API_URL into the build, so a runtime-only override would
  // test the wrong upstream. Build with the same isolated URL used at startup.
  const env = { ...process.env, API_URL: `http://127.0.0.1:${upstream.address().port}`,
    WEB_UI_ONLY: "false", VERCEL: "1", VERCEL_URL: "govcopilot-test.vercel.app",
    VERCEL_PROJECT_PRODUCTION_URL: "govcopilot.vercel.app" };
  if (!development) {
    const build = spawn(process.execPath, [next, "build"], { cwd: web, env, stdio: ["ignore", "pipe", "pipe"] });
    let buildLog = "";
    build.stdout.on("data", (data) => { buildLog += data; });
    build.stderr.on("data", (data) => { buildLog += data; });
    const [buildCode] = await once(build, "exit");
    assert.equal(buildCode, 0, buildLog);
  }
  const reservation = http.createServer();
  reservation.listen(0, "127.0.0.1");
  await once(reservation, "listening");
  const port = reservation.address().port;
  await new Promise((resolve) => reservation.close(resolve));
  let logs = "";
  const scripts = JSON.parse(readFileSync(path.join(web, "package.json"), "utf8")).scripts;
  const start = scripts[development ? "dev" : "start"].split(" ").slice(1);
  const server = spawn(process.execPath, [next, ...start, "--port", String(port)], {
    cwd: web, env,
    stdio: ["ignore", "pipe", "pipe"],
  });
  server.stdout.on("data", (data) => { logs += data; });
  server.stderr.on("data", (data) => { logs += data; });
  t.after(async () => {
    if (server.exitCode === null) {
      const stopped = once(server, "exit");
      server.kill();
      await stopped;
    }
  });
  for (let attempt = 0; ; attempt++) {
    try { await request(port, "/api/documents"); break; } catch {
      assert.ok(attempt < 100 && server.exitCode === null, logs);
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
  }

  await t.test("auth cookies, stable errors and officer/operator denials survive the actual web proxy (synthetic upstream)", async () => {
    assert.equal((await request(port, "/api/auth/me")).status, 401);
    const invalid = await request(port, "/api/auth/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ username: "officer", password: "wrong" }) });
    assert.equal(invalid.status, 401);
    assert.equal(JSON.parse(invalid.text).error.code, "invalid_credentials");
    for (const role of ["officer", "operator"]) {
      const login = await request(port, "/api/auth/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ username: role, password: "fixture-only" }) });
      assert.equal(login.status, 200);
      const cookie = login.headers["set-cookie"][0];
      assert.match(cookie, /HttpOnly/i); assert.match(cookie, /SameSite=Strict/i);
      const headers = { Cookie: cookie.split(";")[0] };
      const me = await request(port, "/api/auth/me", { headers });
      assert.deepEqual(JSON.parse(me.text).user.roles, [role]);
      assert.equal((await request(port, "/api/audit/verify", { headers })).status, role === "operator" ? 200 : 403);
      const expired = await request(port, "/api/auth/me", { headers: { ...headers, "X-Synthetic-Expired": "1" } });
      assert.equal(JSON.parse(expired.text).error.code, "session_expired");
      const logout = await request(port, "/api/auth/logout", { method: "POST", headers });
      assert.equal(logout.status, 204); assert.equal(logout.text, "");
      assert.match(logout.headers["set-cookie"][0], /Max-Age=0/i);
    }
  });

  await t.test("#23: a silent upstream can answer after the old 30-second cutoff", async () => {
    const started = Date.now();
    const result = await request(port, "/api/ask", { method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: "বাংলা পরীক্ষার প্রশ্ন", language: "bn", top_k: 5, document_id: "MOPA-003" }) });
    assert.equal(result.status, 200, result.text);
    assert.deepEqual(JSON.parse(result.text), answer);
    assert.equal(result.headers["x-trace-id"], answer.trace_id);
    assert.ok(Date.now() - started >= delayMs);
  });

  await t.test("project docs stay on the web origin in both languages when the API is unavailable", async () => {
    upstreamUnavailable = true;
    try {
      assert.equal((await request(port, "/api/health")).status, 503);
      const before = upstreamCalls;
      for (const [locale, title, section] of [
        ["en", "Project documentation", "Runtime components"],
        ["bn", "প্রকল্পের ডকুমেন্টেশন", "চলমান সিস্টেমের অংশ"],
      ]) {
        const result = await request(port, "/docs", { headers: { Cookie: `govcopilot-locale=${locale}` } });
        assert.equal(result.status, 200);
        assert.match(result.headers["content-type"], /text\/html/);
        assert.ok(result.text.includes(`<title>${title}`));
        for (const id of ["features", "architecture", "system-design", "resources"]) {
          assert.ok(result.text.includes(`id="${id}"`), `Missing ${id} section for ${locale}`);
        }
        assert.ok(result.text.includes(`<caption>${section}</caption>`));
        assert.ok(result.text.includes("services.mcp_server.server"));
        const header = /<header\b[^>]*>([\s\S]*?)<\/header>/.exec(result.text)?.[1];
        assert.ok(header?.includes('href="/docs"'), "Header documentation link must stay on the web origin");
        assert.ok(!header.includes("8000/docs"), "Swagger belongs in the developer reference section");
      }
      assert.equal(upstreamCalls, before, "Rendering project documentation must not require the API");
    } finally {
      upstreamUnavailable = false;
    }
  });

  await t.test("the saved sidebar width is rendered on the server", async () => {
    for (const [cookie, state] of [["", "expanded"], ["govcopilot-sidebar=collapsed", "collapsed"],
      ["govcopilot-sidebar=unexpected", "expanded"]]) {
      const result = await request(port, "/docs", { headers: cookie ? { Cookie: cookie } : {} });
      assert.equal(result.status, 200);
      assert.ok(result.text.includes(`data-sidebar="${state}"`), `Expected a ${state} sidebar for "${cookie}"`);
      assert.ok(result.text.includes(`aria-expanded="${state === "expanded"}"`));
    }
  });

  await t.test("#34: unknown Host cannot render pages or reach the upstream", async () => {
    const before = upstreamCalls;
    for (const route of ["/ask", "/sources", "/api/documents", "/api/ask", "/_next/static/test.js"]) {
      const result = await request(port, route, { host: "attacker.example:3000",
        headers: { "X-Forwarded-Host": "localhost:3000" } });
      assert.equal(result.status, 400, route);
    }
    assert.equal(upstreamCalls, before, "Rejected hosts must never reach the API");
    for (const host of ["localhost", `127.0.0.1:${port}`, "[::1]:3000", "govcopilot-test.vercel.app", "govcopilot.vercel.app"]) {
      assert.equal((await request(port, "/api/documents", { host })).status, 200, host);
    }
  });

  await t.test("UI-only deployment renders pages and refuses API calls before reaching upstream", {
    skip: development ? "Two dev servers cannot share Next's development build lock; verified in production mode" : false,
  }, async () => {
    const reservation = http.createServer();
    reservation.listen(0, "127.0.0.1");
    await once(reservation, "listening");
    const uiPort = reservation.address().port;
    await new Promise((resolve) => reservation.close(resolve));
    const ui = spawn(process.execPath, [next, ...start, "--port", String(uiPort)], {
      cwd: web, env: { ...env, WEB_UI_ONLY: "true" }, stdio: ["ignore", "pipe", "pipe"],
    });
    let uiLogs = "";
    ui.stdout.on("data", (data) => { uiLogs += data; });
    ui.stderr.on("data", (data) => { uiLogs += data; });
    try {
      for (let attempt = 0; ; attempt++) {
        try { await request(uiPort, "/api/health"); break; } catch {
          assert.ok(attempt < 100 && ui.exitCode === null, uiLogs);
          await new Promise((resolve) => setTimeout(resolve, 100));
        }
      }
      const before = upstreamCalls;
      for (const route of ["/dashboard", "/docs", "/ask"]) {
        const page = await request(uiPort, route, { host: "govcopilot.vercel.app" });
        assert.equal(page.status, 200, page.text);
        assert.match(page.headers["content-security-policy"], /script-src 'self' 'nonce-/);
      }
      for (const route of ["/api/health", "/api/documents", "/api/ask"]) {
        const response = await request(uiPort, route, { host: "govcopilot.vercel.app", method: "POST" });
        assert.equal(response.status, 503, route);
        assert.match(JSON.parse(response.text).error.message, /backend is not connected/);
        assert.equal(response.headers["cache-control"], "no-store");
      }
      assert.equal(upstreamCalls, before);
      assert.equal((await request(uiPort, "/docs", { host: "other-project.vercel.app" })).status, 400);
    } finally {
      if (ui.exitCode === null) {
        const stopped = once(ui, "exit");
        ui.kill();
        await stopped;
      }
    }
  });

  await t.test("#34: pages have nonce CSP, security headers and hydratable scripts", async () => {
    let previousNonce;
    for (const route of ["/ask", "/sources", "/ask"]) {
      const result = await request(port, route, { headers: { "x-nonce": "untrusted-client-nonce" } });
      assert.equal(result.status, 200);
      assert.equal(result.headers["x-frame-options"], "DENY");
      assert.equal(result.headers["referrer-policy"], "no-referrer");
      assert.equal(result.headers["x-content-type-options"], "nosniff");
      const csp = result.headers["content-security-policy"] ?? "";
      assert.match(csp, /frame-ancestors 'none'/);
      assert.match(csp, /frame-src 'self' blob:/);
      assert.match(csp, /object-src 'none'/);
      assert.equal(csp.includes("'unsafe-inline'"), development);
      assert.equal(csp.includes("'unsafe-eval'"), development);
      const nonce = /'nonce-([^']+)'/.exec(csp)?.[1];
      assert.ok(nonce && nonce !== previousNonce && nonce !== "untrusted-client-nonce");
      const scripts = [...result.text.matchAll(/<script\b[^>]*>/g)];
      assert.ok(scripts.length > 0);
      for (const [script] of scripts) assert.ok(script.includes(`nonce="${nonce}"`), script);
      previousNonce = nonce;
    }
  });
});
