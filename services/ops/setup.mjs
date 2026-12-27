import { spawnSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { chmodSync, copyFileSync, existsSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const root = fileURLToPath(new URL("../../", import.meta.url));
process.chdir(root);
process.env.UV_CACHE_DIR ??= path.join(root, ".cache/uv");
process.env.UV_PYTHON_INSTALL_DIR ??= path.join(root, ".python");
function run(command, args) {
  const result = spawnSync(command, args, { stdio: "inherit", windowsHide: true });
  if (result.error || result.status !== 0) {
    console.error(result.error?.message ?? `${command} failed (${result.status}).`);
    process.exit(1);
  }
}
if (!existsSync(".env")) copyFileSync(".env.example", ".env");
// Docker database/Redis passwords and the API↔MCP scope key: generate any that are missing
// or empty; never overwrite.
let env = readFileSync(".env", "utf8");
const generated = [];
for (const name of ["POSTGRES_PASSWORD", "REDIS_PASSWORD", "MCP_SCOPE_KEY"]) {
  const line = new RegExp(`^${name}=(.*)$`, "m");
  if (line.exec(env)?.[1].trim()) continue;
  const value = `${name}=${randomBytes(32).toString("base64url")}`;
  env = line.test(env) ? env.replace(line, value) : `${env.replace(/\n?$/, "\n")}${value}\n`;
  generated.push(name);
}
if (generated.length) {
  writeFileSync(".env", env, { mode: 0o600 });
  console.log(`Generated ${generated.join(", ")} in .env.`);
  if (generated.includes("POSTGRES_PASSWORD")) {
    console.log(
      "An existing Docker database volume keeps its old password. Update it with the steps in " +
        "docs/guideline/backend-setup-checklist.md (Docker section).",
    );
  }
}
// .env holds the database and Redis passwords: owner-only on Linux/macOS (no effect on Windows).
chmodSync(".env", 0o600);
run("uv", ["sync", "--locked", "--python", "3.11"]);
run(process.execPath, ["services/ops/python.mjs", "-m", "alembic", "-c", "apps/api/alembic.ini", "upgrade", "head"]);
console.log("Setup complete. Run npm run dev. Optional infrastructure: npm run infra:up.");
