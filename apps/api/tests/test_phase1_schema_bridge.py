import shutil

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from services.common import database as database_module
from services.common.config import ROOT
from services.common.database import expected_revision, schema_status
from services.common.models import Chunk, Document
from services.mcp_server.audit import log_event, verify_chain
from services.ops import hosted_demo
from services.rag.retriever import retrieve

pytestmark = pytest.mark.skipif(
    expected_revision() != "0004", reason="This rehearsal verifies the separate pre-Phase-1 runtime"
)


def rehearse_additive_upgrade(database, tmp_path):
    with Session(database) as session, session.begin():
        session.add(Document(id="BRIDGE", title="Synthetic", agency="Test",
                             official_url="https://example.test/a.pdf", sha256="a" * 64,
                             local_filename="a.pdf"))
        session.flush()
        session.add(Chunk(id="BRIDGE-C", document_id="BRIDGE", page=1, text="training rules"))
    log_event("bridge_rehearsal", {"synthetic": True})
    assert schema_status()["revision"] == "0004"

    scripts = tmp_path / "alembic"
    shutil.copytree(ROOT / "apps/api/alembic", scripts)
    shutil.copyfile(
        ROOT / "apps/api/tests/fixtures/phase1_0005.py",
        scripts / "versions/0005_versioned_retrieval_indexes.py",
    )
    config = Config(str(ROOT / "apps/api/alembic.ini"))
    config.set_main_option("script_location", str(scripts))
    command.upgrade(config, "head")
    assert "retrieval_indexes" in inspect(database).get_table_names()
    assert schema_status() == {
        "status": "ready", "revision": "0005", "compatible_revisions": ["0004", "0005"],
    }
    assert retrieve("training", 5, None, None)[0].chunk_id == "BRIDGE-C"
    assert verify_chain()["valid"]
    command.downgrade(config, "0004")
    assert "retrieval_indexes" not in inspect(database).get_table_names()
    assert schema_status()["status"] == "ready"
    assert retrieve("training", 5, None, None)[0].chunk_id == "BRIDGE-C"
    assert verify_chain()["valid"]


def test_old_runtime_survives_real_additive_upgrade_and_rollback(database, tmp_path):
    rehearse_additive_upgrade(database, tmp_path)


def test_unknown_future_schema_is_never_blanket_accepted(database):
    with database.begin() as connection:
        connection.execute(text("UPDATE alembic_version SET version_num='0006'"))
    assert schema_status()["status"] == "migration_required"


def test_phase1_code_still_requires_its_own_head(database, monkeypatch):
    monkeypatch.setattr(database_module, "expected_revision", lambda: "0005")
    assert schema_status()["status"] == "migration_required"


def test_rollback_startup_skips_old_alembic_on_verified_new_schema(monkeypatch):
    monkeypatch.setattr(
        hosted_demo, "schema_status", lambda: {"status": "ready", "revision": "0005"}
    )
    calls = []
    monkeypatch.setattr(hosted_demo.subprocess, "run", lambda args, **kw: calls.append(args))
    hosted_demo.prepare({})
    assert len(calls) == 2
    assert all("alembic" not in args for args in calls)
