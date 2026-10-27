import { spawnSync } from "node:child_process";
import { copyFileSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const root = fileURLToPath(new URL("../", import.meta.url));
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
run("uv", ["sync", "--locked", "--python", "3.11"]);
run(process.execPath, ["scripts/python.mjs", "-m", "alembic", "-c", "apps/api/alembic.ini", "upgrade", "head"]);
console.log("Setup complete. Run npm run dev. Optional infrastructure: npm run infra:up.");
