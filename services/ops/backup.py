"""Back up and restore the GovCopilot database together with its audit anchor.

SQLite (native default): an online copy through the SQLite backup API.
PostgreSQL (Docker): `pg_dump`/`pg_restore` inside the Compose `db` container.

The audit anchor (data/local/audit-anchor.json) pins the newest audit event. Restoring an
older database without its anchor looks exactly like deleted events, so a backup stores the
anchor entries of its chain and a restore writes them back, as a deliberate, logged rollback.
PDFs and reviewed text are not included: they are pinned by data/source_register.csv and
restored with `npm run corpus:restore`.
"""

import argparse
import hashlib
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from services.common.config import ROOT, get_settings
from services.common.database import get_engine, schema_status
from services.common.models import AcquisitionJob, AuditEvent, Chunk, Document
from services.mcp_server import audit

DEFAULT_DIR = ROOT / "data/backups"
SERVICE_PORTS = {"api": 8000, "mcp": 3001}
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "db"}
PG_DUMP = [
    "docker",
    "compose",
    "exec",
    "-T",
    "db",
    "pg_dump",
    "-U",
    "govcopilot",
    "-d",
    "govcopilot",
]


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def database_kind() -> str:
    url = make_url(get_settings().database_url)
    if url.get_backend_name() == "sqlite":
        if not url.database or url.database == ":memory:":
            raise ValueError("An in-memory database cannot be backed up.")
        return "sqlite"
    if url.get_backend_name() == "postgresql":
        if url.host not in LOCAL_HOSTS:
            raise ValueError(
                "Only the local Docker `db` service is supported; use pg_dump directly."
            )
        return "postgresql"
    raise ValueError(f"Unsupported database: {url.get_backend_name()}")


def sqlite_path() -> Path:
    return Path(make_url(get_settings().database_url).database)


def counts() -> dict:
    with Session(get_engine()) as session:
        return {
            name: session.scalar(select(func.count()).select_from(model))
            for name, model in (
                ("documents", Document),
                ("chunks", Chunk),
                ("audit_events", AuditEvent),
                ("acquisition_jobs", AcquisitionJob),
            )
        }


def chain_anchors() -> tuple[str | None, dict]:
    """Genesis of this database's audit chain and every anchor entry that belongs to it."""
    with Session(get_engine()) as session:
        genesis = audit._genesis(session)
    try:
        anchors = audit.read_anchors()
    except audit.AnchorUnreadable:
        anchors = {}
    own = {
        key: entry for key, entry in anchors.items() if genesis and entry.get("genesis") == genesis
    }
    return genesis, own


def services_running() -> list[str]:
    running = []
    for name, port in SERVICE_PORTS.items():
        with socket.socket() as probe:
            probe.settimeout(0.5)
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                running.append(f"{name}:{port}")
    return running


def dump(kind: str, target: Path) -> None:
    if kind == "sqlite":
        source = sqlite3.connect(sqlite_path())
        destination = sqlite3.connect(target)
        try:
            source.backup(destination)  # consistent even while API/MCP are running
        finally:
            destination.close()
            source.close()
    else:
        with target.open("wb") as stream:
            result = subprocess.run(
                [*PG_DUMP, "-Fc"], cwd=ROOT, stdout=stream, stderr=subprocess.PIPE
            )
        if result.returncode:
            target.unlink(missing_ok=True)
            raise RuntimeError(f"pg_dump failed: {result.stderr.decode(errors='replace')[-500:]}")


def backup(output: Path = DEFAULT_DIR, label: str = "") -> dict:
    kind = database_kind()
    status = schema_status()
    if status["status"] != "ready":
        raise ValueError(f"Database is not ready ({status['status']}); migrate before backing up.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = output / (stamp + (f"-{label}" if label else ""))
    folder.mkdir(parents=True, exist_ok=False)
    data = folder / ("govcopilot.db" if kind == "sqlite" else "govcopilot.pgdump")
    dump(kind, data)
    genesis, anchors = chain_anchors()
    register = ROOT / "data/source_register.csv"
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "database": kind,
        "file": data.name,
        "sha256": sha256(data),
        "bytes": data.stat().st_size,
        "revision": status["revision"],
        "counts": counts(),
        "audit": {"genesis": genesis, "anchors": anchors},
        "source_register_sha256": sha256(register) if register.exists() else None,
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {"backup": str(folder), **manifest}


def restore_anchors(saved: dict) -> None:
    """Write back the backup's anchor for every key of that chain (host and container URLs)."""
    genesis = saved.get("genesis")
    entries = sorted(saved.get("anchors", {}).values(), key=lambda entry: -entry["id"])
    path = get_settings().audit_anchor_file
    with audit._file_lock(path):
        try:
            anchors = audit.read_anchors()
        except audit.AnchorUnreadable:
            anchors = {}
        keys = {key for key, entry in anchors.items() if entry.get("genesis") == genesis}
        keys |= set(saved.get("anchors", {})) | {audit.database_key()}
        for key in keys:
            if entries:
                anchors[key] = entries[0]
            else:
                anchors.pop(key, None)  # empty chain in the backup
        audit._save_anchors(anchors)


def restore(folder: Path, force: bool = False) -> dict:
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    data = folder / Path(manifest["file"]).name
    if sha256(data) != manifest["sha256"]:
        raise ValueError("Backup file checksum differs from its manifest; refusing to restore.")
    kind = database_kind()
    if kind != manifest["database"]:
        raise ValueError(f"Backup is {manifest['database']}, DATABASE_URL is {kind}.")
    running = services_running()
    if running and not force:
        raise RuntimeError(
            f"Stop the services first: something answers on {', '.join(running)}. If it is "
            "another app and GovCopilot's API/MCP/worker are stopped, re-run with --force."
        )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    safety = folder.parent / f"pre-restore-{stamp}"
    safety.mkdir(parents=True)
    get_engine().dispose()
    if kind == "sqlite":
        target = sqlite_path()
        if target.exists():
            dump("sqlite", safety / "govcopilot.db")
        staged = target.with_name(target.name + ".restore")
        shutil.copyfile(data, staged)
        for suffix in ("-wal", "-shm"):
            Path(str(target) + suffix).unlink(missing_ok=True)
        os.replace(staged, target)
    else:
        dump("postgresql", safety / "govcopilot.pgdump")
        with data.open("rb") as stream:
            result = subprocess.run(
                [
                    "docker",
                    "compose",
                    "exec",
                    "-T",
                    "db",
                    "pg_restore",
                    "-U",
                    "govcopilot",
                    "-d",
                    "govcopilot",
                    "--clean",
                    "--if-exists",
                    "--no-owner",
                    "--single-transaction",
                ],
                cwd=ROOT,
                stdin=stream,
                capture_output=True,
            )
        if result.returncode:
            raise RuntimeError(
                f"pg_restore failed: {result.stderr.decode(errors='replace')[-500:]}"
            )
    get_engine().dispose()
    get_engine.cache_clear()
    restore_anchors(manifest["audit"])
    restored = counts()
    return {
        "restored_from": str(folder),
        "safety_copy": str(safety),
        "schema": schema_status(),
        "counts": restored,
        "counts_match": restored == manifest["counts"],
        "audit": audit.verify_chain(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("backup")
    make.add_argument("--output", type=Path, default=DEFAULT_DIR)
    make.add_argument("--label", default="", help="Short name added to the folder.")
    back = commands.add_parser("restore")
    back.add_argument("folder", type=Path)
    back.add_argument("--force", action="store_true", help="Restore although services answer.")
    args = parser.parse_args()
    if args.command == "backup" and args.label and not args.label.replace("-", "").isalnum():
        parser.exit(1, "Label: letters, digits and hyphens only.\n")
    try:
        result = (
            backup(args.output, args.label)
            if args.command == "backup"
            else restore(args.folder, args.force)
        )
    except (OSError, ValueError, RuntimeError, KeyError) as error:
        parser.exit(1, f"{args.command} failed: {error}\n")
    print(json.dumps(result, indent=2))
    if args.command == "restore":
        ok = (
            result["schema"]["status"] == "ready"
            and result["counts_match"]
            and result["audit"]["valid"]
        )
        if result["schema"]["status"] != "ready":
            print("Restored an older schema: run `npm run db:migrate`.", file=sys.stderr)
        return 0 if ok else 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
