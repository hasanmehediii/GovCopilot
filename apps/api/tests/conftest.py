import os
import socket
import subprocess
import sys
import time

import pytest
from alembic import command
from alembic.config import Config

from services.common.config import ROOT, get_settings
from services.common.database import get_engine


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    # Never call the developer's live hosted model during a test run.
    monkeypatch.setenv("ANSWER_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_MODEL_REVISION", "")
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("ANSWER_REPAIR_ENABLED", "false")
    monkeypatch.setenv("ENABLE_RERANKER", "false")
    monkeypatch.setenv("EMBEDDING_MODEL_REVISION", "legacy")
    # Never write the audit anchor into the real data/local; allow TestClient's host.
    monkeypatch.setenv("AUDIT_ANCHOR_FILE", str(tmp_path / "audit-anchor.json"))
    # Document version objects never go into the real data/objects either.
    monkeypatch.setenv("OBJECT_STORE_DIR", str(tmp_path / "objects"))
    monkeypatch.setenv("API_ALLOWED_HOSTS", '["testserver", "test", "127.0.0.1", "localhost"]')
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def database(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + (tmp_path / "test.db").as_posix())
    monkeypatch.setenv("ENABLE_EMBEDDINGS", "false")
    get_settings.cache_clear()
    get_engine.cache_clear()
    config = Config(str(ROOT / "apps/api/alembic.ini"))
    command.upgrade(config, "head")
    yield get_engine()
    get_engine().dispose()
    get_engine.cache_clear()
    get_settings.cache_clear()


@pytest.fixture
def mcp_http(database, monkeypatch):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    monkeypatch.setenv("MCP_PORT", str(port))
    monkeypatch.setenv("MCP_URL", f"http://127.0.0.1:{port}/mcp")
    get_settings.cache_clear()
    process = subprocess.Popen(
        [sys.executable, "-m", "services.mcp_server.server"],
        cwd=ROOT,
        env=os.environ.copy(),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            if process.poll() is not None:
                pytest.fail("MCP server exited before startup.")
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                    pass
                break
            except OSError:
                time.sleep(0.1)
        else:
            pytest.fail("MCP server failed to start.")
        yield process
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
