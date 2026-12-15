"""Run API and private MCP together on a single demo web service."""

import argparse
import base64
import json
import os
import signal
import subprocess
import sys
import time

from sqlalchemy.engine import make_url

from services.common.config import ROOT, get_settings
from services.common.database import expected_revision, schema_status


def service_environment() -> dict[str, str]:
    settings = get_settings()
    env = os.environ.copy()
    allowed = list(settings.api_allowed_hosts)
    if hostname := env.get("RENDER_EXTERNAL_HOSTNAME"):
        allowed.append(hostname)
    env.update(
        API_ALLOWED_HOSTS=json.dumps(allowed),
        MCP_HOST="127.0.0.1",
        MCP_PORT="3001",
        MCP_URL="http://127.0.0.1:3001/mcp",
        ENABLE_ACQUISITION_JOBS="false",
    )
    return env


def migration_environment(env: dict[str, str]) -> dict[str, str]:
    # Use a separate direct URL for Alembic. A Neon pooler hostname has the
    # same endpoint's direct counterpart with the '-pooler' suffix removed.
    value = env.get("DIRECT_DATABASE_URL") or get_settings().database_url
    url = make_url(value)
    if url.host and url.host.endswith(".neon.tech"):
        url = url.set(host=url.host.replace("-pooler.", "."))
    return {**env, "DATABASE_URL": url.render_as_string(hide_password=False)}


def prepare(env: dict[str, str]) -> None:
    # A rollback to this compatibility release must not ask its old Alembic
    # scripts to resolve the intentionally newer, rehearsed additive revision.
    schema = schema_status()
    compatible_rollback = (
        expected_revision() == "0004"
        and schema["status"] == "ready"
        and schema["revision"] == "0005"
    )
    steps = []
    if not compatible_rollback:
        steps.append(
            (
                ["alembic", "-c", "apps/api/alembic.ini", "upgrade", "head"],
                migration_environment(env),
            )
        )
    steps.extend([
        (["services.ops.corpus_restore", "--download"], env),
        (["services.ingestion.embed_and_index"], env),
    ])
    for args, step_env in steps:
        subprocess.run([sys.executable, "-m", *args], cwd=ROOT, env=step_env, check=True)


def initialize_anchor(env: dict[str, str]) -> None:
    """Transfer the known external anchor on first deployment; never reset it."""
    path = get_settings().audit_anchor_file
    seed = env.get("AUDIT_ANCHOR_SEED")
    if path.exists() or not seed:
        return
    content = base64.b64decode(seed, validate=True)
    anchors = json.loads(content)
    if not isinstance(anchors, dict) or not all(
        isinstance(entry, dict)
        and isinstance(entry.get("id"), int)
        and isinstance(entry.get("hash"), str)
        and len(entry["hash"]) == 64
        for entry in anchors.values()
    ):
        raise ValueError("AUDIT_ANCHOR_SEED is not a valid saved audit anchor.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as target:
        target.write(content)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--skip-prepare", action="store_true", help="Use an already prepared corpus."
    )
    args = parser.parse_args()
    env = service_environment()
    if not args.skip_prepare:
        prepare(env)
    initialize_anchor(env)
    port = int(env.get("PORT", "8000"))
    if not 1 <= port <= 65535:
        raise ValueError("PORT must be between 1 and 65535.")
    commands = [
        [sys.executable, "-m", "services.mcp_server.server"],
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            env.get("API_BIND_HOST", "0.0.0.0"),
            "--port",
            str(port),
            "--no-access-log",
        ],
    ]
    stopping = False

    def stop(_signum, _frame):
        nonlocal stopping
        stopping = True

    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, stop)
    children = []
    try:
        for command in commands:
            children.append(
                subprocess.Popen(
                    command,
                    cwd=ROOT,
                    env=env,
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                )
            )
        while not stopping:
            if any(child.poll() is not None for child in children):
                print(
                    "A backend service exited; stopping its sibling for a clean restart.",
                    flush=True,
                )
                return 1
            time.sleep(0.25)
        return 0
    finally:
        for child in children:
            if child.poll() is None:
                child.terminate()
        for child in children:
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
