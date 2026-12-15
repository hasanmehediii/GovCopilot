import base64
import json

from sqlalchemy.engine import make_url

from services.common.config import get_settings
from services.ops.hosted_demo import (
    initialize_anchor,
    migration_environment,
    service_environment,
)


def test_migrations_use_direct_neon_url_without_losing_tls(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://demo:p%40ss@ep-demo-pooler.us-east-2.aws.neon.tech/db"
        "?sslmode=require&channel_binding=require",
    )
    get_settings.cache_clear()
    url = make_url(migration_environment({})["DATABASE_URL"])
    assert url.host == "ep-demo.us-east-2.aws.neon.tech"
    assert url.password == "p@ss" and url.query["sslmode"] == "require"
    assert url.query["channel_binding"] == "require"


def test_explicit_migration_url_is_used():
    value = "postgresql://demo:fake@direct.example/db?sslmode=require"
    assert migration_environment({"DIRECT_DATABASE_URL": value})["DATABASE_URL"] == value


def test_render_host_is_allowed_and_mcp_stays_private(monkeypatch):
    monkeypatch.setenv("RENDER_EXTERNAL_HOSTNAME", "govcopilot-api.onrender.com")
    monkeypatch.setenv("MCP_HOST", "0.0.0.0")
    env = service_environment()
    assert "govcopilot-api.onrender.com" in json.loads(env["API_ALLOWED_HOSTS"])
    assert env["MCP_HOST"] == "127.0.0.1"
    assert env["MCP_URL"] == "http://127.0.0.1:3001/mcp"
    assert env["ENABLE_ACQUISITION_JOBS"] == "false"


def test_first_deployment_preserves_known_anchor_and_never_overwrites_it():
    original = json.dumps({"database": {"id": 3, "hash": "a" * 64}}).encode()
    env = {"AUDIT_ANCHOR_SEED": base64.b64encode(original).decode()}
    initialize_anchor(env)
    path = get_settings().audit_anchor_file
    assert path.read_bytes() == original
    env["AUDIT_ANCHOR_SEED"] = "invalid seed ignored because the disk anchor already exists"
    initialize_anchor(env)
    assert path.read_bytes() == original
