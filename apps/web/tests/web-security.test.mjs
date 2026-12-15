import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import ts from "typescript";

const source = fs.readFileSync(new URL("../lib/web-security.ts", import.meta.url), "utf8");
const { outputText } = ts.transpileModule(source, { compilerOptions: {
  module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020,
} });
const exports = {};
new Function("exports", outputText)(exports);
const { isAllowedWebHost, contentSecurityPolicy, deploymentWebHosts, isWebUiOnly } = exports;

test("Host allowlist accepts only loopback names with valid optional ports", () => {
  for (const host of ["localhost", "LOCALHOST:3000", "127.0.0.1:65535", "[::1]", "[::1]:3000"]) {
    assert.equal(isAllowedWebHost(host), true, host);
  }
  for (const host of [null, "", "attacker.example", "localhost.attacker.example", "127.0.0.1.attacker.example",
    "localhost@attacker.example", "localhost,attacker.example", "localhost:0", "localhost:65536",
    " localhost", "localhost\n", "localhost.", "0.0.0.0", "192.168.1.2", "[::1]:abc", "http://localhost"]) {
    assert.equal(isAllowedWebHost(host), false, String(host));
  }
});

test("deployment hosts accept only this Vercel project's domains and explicit custom names", () => {
  const env = { VERCEL: "1", VERCEL_URL: "govcopilot-build.vercel.app",
    VERCEL_BRANCH_URL: "govcopilot-git-dev.vercel.app", VERCEL_PROJECT_PRODUCTION_URL: "govcopilot.vercel.app",
    WEB_ALLOWED_HOSTS: " dhara.example.org, www.dhara.example.org " };
  const allowed = deploymentWebHosts(env);
  for (const host of [...allowed, "GOVCOPILOT.VERCEL.APP:443"]) {
    assert.equal(isAllowedWebHost(host, allowed), true, host);
  }
  for (const host of ["other-project.vercel.app", "govcopilot.vercel.app.attacker.example",
    "govcopilot.vercel.app@attacker.example", "govcopilot.vercel.app\n", "govcopilot.vercel.app:0"]) {
    assert.equal(isAllowedWebHost(host, allowed), false, host);
  }
  assert.deepEqual(deploymentWebHosts({ VERCEL_URL: "untrusted.vercel.app" }), []);
  assert.equal(isAllowedWebHost("other.vercel.app", ["*.vercel.app"]), false);
});

test("Vercel without an API and explicit UI-only deployments disable backend access", () => {
  assert.equal(isWebUiOnly({}), false, "Local development keeps its localhost API default");
  assert.equal(isWebUiOnly({ VERCEL: "1" }), true);
  assert.equal(isWebUiOnly({ VERCEL: "1", API_URL: "  " }), true);
  assert.equal(isWebUiOnly({ VERCEL: "1", API_URL: "https://api.example.org" }), false);
  assert.equal(isWebUiOnly({ WEB_UI_ONLY: "true", API_URL: "https://api.example.org" }), true);
});

test("UI-only builds omit API rewrites; connected builds use the configured API base", async () => {
  const configSource = fs.readFileSync(new URL("../next.config.ts", import.meta.url), "utf8");
  const { outputText: configCode } = ts.transpileModule(configSource, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020,
  } });
  async function rewrites(env) {
    const configExports = {};
    new Function("exports", "require", "process", configCode)(configExports, (name) => {
      assert.equal(name, "./lib/web-security");
      return exports;
    }, { env });
    return configExports.default.rewrites();
  }
  assert.deepEqual(await rewrites({ VERCEL: "1" }), []);
  assert.deepEqual(await rewrites({ WEB_UI_ONLY: "true", API_URL: "https://api.example.org" }), []);
  assert.deepEqual(await rewrites({ VERCEL: "1", API_URL: "https://api.example.org/" }), [
    { source: "/api/:path*", destination: "https://api.example.org/api/:path*" },
  ]);
  assert.deepEqual(await rewrites({}), [
    { source: "/api/:path*", destination: "http://127.0.0.1:8000/api/:path*" },
  ]);
});

test("production CSP permits nonced hydration and blob PDFs without inline/eval scripts", () => {
  const policy = contentSecurityPolicy("test-nonce", false);
  assert.match(policy, /script-src 'self' 'nonce-test-nonce' 'strict-dynamic'/);
  assert.match(policy, /frame-ancestors 'none'/);
  assert.match(policy, /frame-src 'self' blob:/);
  assert.match(policy, /form-action 'self'/);
  assert.ok(!policy.includes("'unsafe-inline'") && !policy.includes("'unsafe-eval'"));
});

test("development-only CSP exceptions support Next debugging and HMR", () => {
  const policy = contentSecurityPolicy("test-nonce", true);
  assert.match(policy, /'unsafe-eval'/);
  assert.match(policy, /style-src 'self' 'unsafe-inline'/);
  assert.match(policy, /ws:\/\/127.0.0.1:\*/);
});

test("host-side startup is loopback-only while Docker explicitly overrides the bind", () => {
  const pkg = JSON.parse(fs.readFileSync(new URL("../package.json", import.meta.url), "utf8"));
  assert.equal(pkg.scripts.start, "next start --hostname 127.0.0.1");
  const docker = fs.readFileSync(new URL("../Dockerfile", import.meta.url), "utf8");
  const bases = [...docker.matchAll(/^FROM (\S+)/gm)].map((match) => match[1]);
  assert.equal(bases.length, 2, "Check both build and runtime stages");
  assert.match(bases[0], /^node:22-alpine@sha256:[a-f0-9]{64}$/);
  assert.equal(bases[1], bases[0], "Both stages must use the same immutable Node image");
  const cmd = JSON.parse(docker.split("\n").find((line) => line.startsWith("CMD ")).slice(4));
  assert.deepEqual(cmd, ["npm", "run", "start", "--workspace", "@govcopilot/web", "--", "--hostname", "0.0.0.0"]);
});

test("Docker runs as node with root-owned application files and no group or other writes", () => {
  const docker = fs.readFileSync(new URL("../Dockerfile", import.meta.url), "utf8");
  const runtime = docker.split(/^FROM /m).at(-1);
  assert.match(runtime, /^COPY --from=build --chown=root:root \/app \/app\r?\nRUN chmod -R go-w \/app\r?\nUSER node$/m);
});
