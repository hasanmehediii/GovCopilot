#!/usr/bin/env python3
"""Start the whole GovCopilot stack with one command.

    python scripts/run.py              # setup if needed, database, Ollama, API, MCP, web, worker
    python scripts/run.py --help       # options

What it does, in order:
  1. Checks Node.js/npm, uv and (optionally) Docker.
  2. First run: npm ci and npm run setup (.venv, .env, passwords, migrations).
  3. Database: SQLite by default; if DATABASE_URL is PostgreSQL, starts the Docker "db"
     service. Then applies migrations (npm run db:migrate).
  4. Ollama: uses a running Ollama, else a native install, else the Docker "ollama"
     service (starting Docker Desktop if needed), and pulls the answer model if missing.
  5. Starts API (8000), MCP (3001) and web (3000) with npm run dev, plus the acquisition
     worker when ENABLE_ACQUISITION_JOBS=true.
  6. Waits until everything answers and prints the URLs and status.
Ctrl+C stops everything it started (Ollama is left running; use --stop-ollama to stop it).

Only the Python standard library is used, so this works before .venv exists.
"""

import argparse
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = platform.system() == "Windows"
PORTS = {"web": 3000, "mcp": 3001, "api": 8000}
DOCKER_PATHS = [
    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/DockerDesktop/resources/bin",
    Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Docker/Docker/resources/bin",
]
DOCKER_DESKTOP = [
    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/DockerDesktop/Docker Desktop.exe",
    Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Docker/Docker/Docker Desktop.exe",
]
children: list[subprocess.Popen] = []


# ---------------------------------------------------------------- output helpers
def say(message: str) -> None:
    print(f"[run] {message}", flush=True)


def fail(message: str) -> None:
    print(f"[run] ERROR: {message}", file=sys.stderr, flush=True)
    stop_children()
    sys.exit(1)


def env_file() -> dict:
    values = {}
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.lstrip().startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip()
    return values


def child_env() -> dict:
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", FORCE_COLOR="1")
    extra = [str(p) for p in DOCKER_PATHS if p.exists()]
    if extra:
        env["PATH"] = os.pathsep.join(extra + [env.get("PATH", "")])
    return env


def run(command: list[str], what: str, check: bool = True, capture: bool = False):
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=child_env(),
        text=True,
        capture_output=capture,
        encoding="utf-8",
        errors="replace",
    )
    if check and result.returncode != 0:
        if capture:
            print((result.stdout or "") + (result.stderr or ""), file=sys.stderr)
        fail(f"{what} failed (exit {result.returncode}).")
    return result


def http_json(url: str, timeout: float = 3.0):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError):
        return None


def http_ok(url: str, timeout: float = 3.0) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.status < 500
    except urllib.error.HTTPError as error:
        return error.code < 500
    except (urllib.error.URLError, OSError):
        return False


def wait_for(check, what: str, seconds: int) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(2)
    say(f"{what} did not become ready within {seconds} s.")
    return False


def which(name: str) -> str | None:
    # On Windows prefer the real launchers: a bare "npm" on PATH is a POSIX shell script.
    names = [f"{name}.cmd", f"{name}.exe", name] if WINDOWS else [name]
    for candidate in names:
        found = shutil.which(candidate)
        if found:
            return found
    for folder in DOCKER_PATHS:
        for candidate in (folder / f"{name}.exe", folder / name):
            if candidate.exists():
                return str(candidate)
    return None


# ---------------------------------------------------------------- steps
def check_tools(args) -> dict:
    tools = {"npm": which("npm"), "node": which("node"), "docker": which("docker")}
    if not tools["node"] or not tools["npm"]:
        fail("Node.js 20.9+ with npm is required: https://nodejs.org")
    if not which("uv"):
        say("uv not found; installing it with pip (needed by npm run setup).")
        run([sys.executable, "-m", "pip", "install", "--user", "uv"], "pip install uv")
        if not which("uv"):
            scripts = Path(sys.executable).parent / ("Scripts" if WINDOWS else "bin")
            os.environ["PATH"] = os.pathsep.join([str(scripts), os.environ.get("PATH", "")])
    if not tools["docker"] and not args.no_ollama:
        say(
            "Docker not found: Ollama/PostgreSQL in Docker are unavailable "
            "(install Docker Desktop)."
        )
    return tools


def setup(tools: dict, args) -> None:
    npm = tools["npm"]
    if not (ROOT / "node_modules").exists():
        say("First run: installing Node packages (npm ci)...")
        run([npm, "ci"], "npm ci")
    venv_python = ROOT / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")
    if args.setup or not venv_python.exists() or not (ROOT / ".env").exists():
        say("Running setup (Python environment, .env, passwords, migrations)...")
        run([npm, "run", "setup"], "npm run setup")


def docker_ready(docker: str) -> bool:
    return (
        subprocess.run([docker, "info"], cwd=ROOT, env=child_env(), capture_output=True).returncode
        == 0
    )


def ensure_docker(tools: dict) -> bool:
    docker = tools["docker"]
    if not docker:
        return False
    if docker_ready(docker):
        return True
    desktop = next((p for p in DOCKER_DESKTOP if p.exists()), None)
    if WINDOWS and desktop:
        say("Starting Docker Desktop...")
        subprocess.Popen([str(desktop)], cwd=ROOT)
    else:
        say("Docker engine is not running; start Docker and run again.")
        return False
    return wait_for(lambda: docker_ready(docker), "Docker engine", 180)


def database(tools: dict, args) -> None:
    url = env_file().get("DATABASE_URL", "sqlite:///data/local/govcopilot.db")
    if url.startswith("postgresql"):
        if not ensure_docker(tools):
            fail("DATABASE_URL is PostgreSQL but Docker is not available.")
        say("Starting PostgreSQL (Docker service 'db')...")
        run([tools["docker"], "compose", "up", "-d", "db"], "docker compose up db")
        ok = wait_for(
            lambda: (
                run(
                    [
                        tools["docker"],
                        "compose",
                        "exec",
                        "-T",
                        "db",
                        "pg_isready",
                        "-U",
                        "govcopilot",
                        "-d",
                        "govcopilot",
                    ],
                    "pg_isready",
                    check=False,
                    capture=True,
                ).returncode
                == 0
            ),
            "PostgreSQL",
            90,
        )
        if not ok:
            fail("PostgreSQL did not start (check POSTGRES_PASSWORD in .env).")
    else:
        say("Database: SQLite (data/local/govcopilot.db).")
    say("Applying database migrations...")
    run([tools["npm"], "run", "-s", "db:migrate"], "npm run db:migrate")


def ollama(tools: dict, args) -> None:
    if args.no_ollama:
        say("Skipping Ollama (--no-ollama): answers will show 'model unavailable'.")
        return
    settings = env_file()
    base = settings.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    model = settings.get("OLLAMA_MODEL", "qwen2.5:3b")
    tags = lambda: http_json(base + "/api/tags")  # noqa: E731
    pull = None
    if tags() is not None:
        say(f"Ollama already running at {base}.")
        native = which("ollama")
        pull = [native, "pull", model] if native else None
    elif which("ollama"):
        say("Starting native Ollama (ollama serve)...")
        start_child([which("ollama"), "serve"], "OLLAMA", quiet=True)
        pull = [which("ollama"), "pull", model]
    elif ensure_docker(tools):
        say("Starting Ollama in Docker...")
        run([tools["docker"], "compose", "up", "-d", "ollama"], "docker compose up ollama")
        pull = [tools["docker"], "compose", "exec", "-T", "ollama", "ollama", "pull", model]
    else:
        say("Ollama is not available; the app runs, but answers will show 'model unavailable'.")
        return
    if not wait_for(lambda: tags() is not None, "Ollama", 120):
        return
    names = [item.get("name", "") for item in (tags() or {}).get("models", [])]
    if model not in names and f"{model}:latest" not in names:
        if pull is None:
            say(f"Model {model} is missing; pull it in your Ollama: ollama pull {model}")
            return
        say(f"Downloading model {model} (one time, about 2 GB)...")
        run(pull, f"pull {model}", check=False)
    else:
        say(f"Model {model} is available.")


def busy_ports() -> list[int]:
    import socket

    busy = []
    for port in PORTS.values():
        with socket.socket() as sock:
            sock.settimeout(0.3)
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                busy.append(port)
    return busy


def free_ports(args) -> None:
    busy = busy_ports()
    if not busy:
        return
    if WINDOWS and args.restart:
        say(f"Ports {busy} are in use; stopping old GovCopilot processes (--restart)...")
        script = (
            "$ids=(Get-NetTCPConnection -State Listen -LocalPort "
            + ",".join(map(str, busy))
            + " -ErrorAction SilentlyContinue).OwningProcess | Sort-Object -Unique;"
            "Get-CimInstance Win32_Process | Where-Object { ($ids -contains $_.ProcessId -or "
            "$ids -contains $_.ParentProcessId) -and $_.CommandLine -like '*GovCopilot*' } | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True)
        time.sleep(2)
        busy = busy_ports()
    if busy:
        owners = port_owners(busy)
        if owners and not any("GovCopilot" in owner for owner in owners):
            fail(
                f"Ports {busy} are used by another program: {'; '.join(owners)}. "
                "Stop it first; --restart only stops GovCopilot processes."
            )
        hint = "run again with --restart" if WINDOWS else "stop the process using it"
        fail(
            f"Ports {busy} are already in use (is GovCopilot already running?). Close it or {hint}."
        )


def port_owners(ports: list[int]) -> list[str]:
    """Windows: 'port: name (command line)' for each listener, to tell GovCopilot from others."""
    if not WINDOWS:
        return []
    script = (
        "Get-NetTCPConnection -State Listen -LocalPort "
        + ",".join(map(str, ports))
        + " -ErrorAction SilentlyContinue | Sort-Object LocalPort,OwningProcess -Unique | "
        "ForEach-Object { "
        '$p = Get-CimInstance Win32_Process -Filter "ProcessId=$($_.OwningProcess)"; '
        '"$($_.LocalPort): $($p.Name) pid $($_.OwningProcess) ($($p.CommandLine))" }'
    )
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    owners = []
    for line in result.stdout.splitlines():
        line = line.strip()
        if line:
            owners.append(line if len(line) <= 160 else line[:157] + "...")
    return owners


def pump(stream, prefix: str) -> None:
    for line in iter(stream.readline, ""):
        try:
            print(f"{prefix}{line}" if prefix else line, end="", flush=True)
        except (OSError, ValueError):  # console closed; keep draining so the child never blocks
            pass


def start_child(command: list[str], name: str, quiet: bool = False) -> subprocess.Popen:
    kwargs = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
        if WINDOWS
        else {"start_new_session": True}
    )
    process = subprocess.Popen(
        command,
        cwd=ROOT,
        env=child_env(),
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        **kwargs,
    )
    children.append(process)
    if not quiet:
        threading.Thread(
            target=pump, args=(process.stdout, f"[{name}] " if name != "DEV" else ""), daemon=True
        ).start()
    else:
        threading.Thread(
            target=lambda: [None for _ in iter(process.stdout.readline, "")], daemon=True
        ).start()
    return process


def stop_children() -> None:
    for process in reversed(children):
        if process.poll() is not None:
            continue
        if WINDOWS:
            # /T kills the whole tree (npm → concurrently → uvicorn and its reload child).
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True)
        else:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
    children.clear()


def summary(args) -> None:
    health = http_json("http://127.0.0.1:8000/api/health", timeout=10) or {}
    deps = health.get("dependencies", {})
    status = lambda name: (deps.get(name) or {}).get("status", "unknown")  # noqa: E731
    mcp = deps.get("mcp") or {}
    print("\n" + "=" * 62)
    print("  GovCopilot is running")
    print("=" * 62)
    print("  Web app     http://127.0.0.1:3000")
    print("  API         http://127.0.0.1:8000   (docs: /docs)")
    print("  MCP         http://127.0.0.1:3001/mcp")
    print(
        f"  Database    {status('database')}   MCP {status('mcp')}   Ollama {status('ollama')}"
        f"   Redis {status('redis')} (optional)"
    )
    if "documents" in mcp:
        print(f"  Documents   {mcp.get('documents')} indexed, {mcp.get('chunks')} chunks")
        if not mcp.get("documents"):
            print("              (empty index: add approved PDFs, then npm run ingest)")
    worker = "running" if worker_wanted(args) else "off (ENABLE_ACQUISITION_JOBS=false)"
    print(f"  Worker      {worker}")
    print("=" * 62)
    print("  Press Ctrl+C to stop everything.\n", flush=True)


def worker_wanted(args) -> bool:
    return (
        not args.no_worker and env_file().get("ENABLE_ACQUISITION_JOBS", "false").lower() == "true"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Start the whole GovCopilot stack.")
    parser.add_argument(
        "--setup", action="store_true", help="run npm run setup even if already set up"
    )
    parser.add_argument("--no-ollama", action="store_true", help="do not start or check Ollama")
    parser.add_argument(
        "--no-worker", action="store_true", help="do not start the acquisition worker"
    )
    parser.add_argument(
        "--restart",
        action="store_true",
        help="(Windows) stop old GovCopilot processes holding ports 3000/3001/8000",
    )
    parser.add_argument(
        "--stop-ollama", action="store_true", help="also stop the Docker Ollama on exit"
    )
    parser.add_argument(
        "--open", action="store_true", help="open the web app in the browser when ready"
    )
    args = parser.parse_args()
    os.chdir(ROOT)
    # Servers print Bangla text; never crash on a console or pipe that can't encode it.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")

    def interrupt(*_):
        raise KeyboardInterrupt

    # Ctrl+Break (Windows) and SIGTERM (Linux/macOS, e.g. docker stop) stop like Ctrl+C.
    signal.signal(signal.SIGBREAK if WINDOWS else signal.SIGTERM, interrupt)

    tools = check_tools(args)
    setup(tools, args)
    free_ports(args)
    database(tools, args)
    ollama(tools, args)

    say("Starting API, MCP and web (npm run dev)...")
    dev = start_child([tools["npm"], "run", "dev"], "DEV")
    if worker_wanted(args):
        say("Starting the acquisition worker...")
        start_child([tools["npm"], "run", "-s", "acquisition:worker"], "WORKER")

    ready = wait_for(
        lambda: (
            dev.poll() is not None
            or (http_ok("http://127.0.0.1:8000/health") and http_ok("http://127.0.0.1:3000/"))
        ),
        "API and web",
        240,
    )
    if dev.poll() is not None:
        fail("npm run dev stopped; see the output above.")
    if ready:
        summary(args)
        if args.open:
            webbrowser.open("http://127.0.0.1:3000")
    try:
        while dev.poll() is None:
            time.sleep(1)
        say("npm run dev stopped.")
    except KeyboardInterrupt:
        say("Stopping...")
    finally:
        stop_children()
        if args.stop_ollama and tools.get("docker"):
            subprocess.run(
                [tools["docker"], "compose", "stop", "ollama"],
                cwd=ROOT,
                env=child_env(),
                capture_output=True,
            )
        say("Stopped.")


if __name__ == "__main__":
    main()
