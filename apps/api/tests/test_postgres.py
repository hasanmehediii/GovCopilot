"""Optional real PostgreSQL check in an isolated temporary schema."""

import os
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from services.common.config import ROOT, get_settings
from services.common.database import expected_revision, get_engine
from services.common.models import Chunk, Document
from services.mcp_server.audit import log_event, verify_chain
from services.rag.retriever import retrieve


@pytest.fixture
def postgres(monkeypatch):
    url = os.environ.get("TEST_POSTGRES_URL")
    if not url:
        pytest.skip("Set TEST_POSTGRES_URL to verify PostgreSQL in an isolated schema.")
    schema = "test_" + uuid4().hex
    admin = create_engine(url)
    with admin.begin() as connection:
        connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    scoped_url = make_url(url).update_query_dict({"options": f"-csearch_path={schema},public"})
    monkeypatch.setenv("DATABASE_URL", scoped_url.render_as_string(hide_password=False))
    get_settings.cache_clear()
    get_engine.cache_clear()
    try:
        command.upgrade(Config(str(ROOT / "apps/api/alembic.ini")), "head")
        assert inspect(get_engine()).has_table("documents", schema=schema)
        yield get_engine()
    finally:
        get_engine().dispose()
        get_engine.cache_clear()
        get_settings.cache_clear()
        with admin.begin() as connection:
            connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


def test_postgres_fulltext_vector_and_audit(postgres):
    vector = [1.0] + [0.0] * 1023
    with Session(postgres) as session, session.begin():
        session.add(
            Document(
                id="SYNTHETIC-PG",
                title="Synthetic test",
                agency="Test fixture",
                official_url="https://example.test/test.pdf",
                sha256="a" * 64,
                local_filename="test.pdf",
                embedding_model=get_settings().embedding_model,
            )
        )
        session.flush()
        session.add(
            Chunk(
                id="PG-C1",
                document_id="SYNTHETIC-PG",
                page=1,
                text="Synthetic checklist সেবা পরীক্ষা",
                embedding=vector,
            )
        )
    for query in ["checklist", "সেবা", "please find the checklist requirements"]:
        result = retrieve(query, 5, None, vector)
        assert result[0].chunk_id == "PG-C1"
        assert set(result[0].retrieval_methods) == {"lexical", "dense"}
    # Additional question words must not remove a matching keyword passage.
    assert retrieve("please find the checklist requirements", 5, None, None)[0].chunk_id == "PG-C1"
    assert retrieve("checklist", 5, "missing", None) == []
    log_event("synthetic_test", {"count": 1})
    assert verify_chain()["valid"]

    # Exercise the reviewed-text migration in both directions with existing rows.
    config = Config(str(ROOT / "apps/api/alembic.ini"))
    command.downgrade(config, "0001")
    assert "text_sha256" not in {
        column["name"] for column in inspect(postgres).get_columns("documents")
    }
    command.upgrade(config, "head")
    with Session(postgres) as session:
        assert session.get(Document, "SYNTHETIC-PG").text_sha256 is None
        assert session.get(Chunk, "PG-C1").page == 1
    assert verify_chain()["valid"]


def test_postgres_acquisition_queue_concurrent_idempotency(postgres, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    from services.ingestion import jobs
    from services.ingestion.job_contracts import AcquisitionRequest

    monkeypatch.setenv("ENABLE_ACQUISITION_JOBS", "true")
    get_settings.cache_clear()

    def submit(number):
        return jobs.enqueue(
            AcquisitionRequest(
                kind="discover",
                site="cabinet",
                idempotency_key=f"pg-request-{number}",
            )
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(submit, range(4)))
    assert sum(result["created"] for result in results) == 1
    assert len({result["job"]["id"] for result in results}) == 1
    identifier = results[0]["job"]["id"]
    assert jobs.cancel_job(identifier)["status"] == "cancelled"
    assert submit(3)["job"]["status"] == "cancelled"

    # Queue migration round-trip drops only queue state, not the document/audit schema.
    config = Config(str(ROOT / "apps/api/alembic.ini"))
    command.downgrade(config, "0002")
    with postgres.connect() as connection:
        schema = connection.scalar(text("SELECT current_schema()"))
    # public is on search_path for pgvector; do not mistake a live public table
    # for the temporary schema's table after the latter has been downgraded.
    assert not inspect(postgres).has_table("acquisition_jobs", schema=schema)
    assert inspect(postgres).has_table("documents", schema=schema)
    command.upgrade(config, "head")
    assert jobs.list_jobs()["jobs"] == []


def test_postgres_versioned_spaces_do_not_cast_other_dimensions(postgres):
    from services.common.models import ChunkVector, RetrievalIndex

    with Session(postgres) as session, session.begin():
        session.add(
            Document(
                id="SPACE-D",
                title="Synthetic space",
                agency="Test",
                official_url="https://example.test/a.pdf",
                sha256="a" * 64,
                local_filename="a.pdf",
            )
        )
        session.flush()
        session.add(Chunk(id="SPACE-C", document_id="SPACE-D", page=1, text="synthetic"))
        session.flush()
        for dimensions in (2, 3):
            identity = str(dimensions) * 64
            session.add(
                RetrievalIndex(
                    id=identity,
                    model="test",
                    revision=identity,
                    backend="ollama",
                    parameters_sha256="b" * 64,
                    dimensions=dimensions,
                    corpus_sha256="c" * 64,
                    status="ready",
                    created_at="2026-11-20T00:00:00+00:00",
                )
            )
            session.flush()
            session.add(
                ChunkVector(
                    index_id=identity,
                    chunk_id="SPACE-C",
                    embedding=[1.0] + [0.0] * (dimensions - 1),
                )
            )
    result = retrieve("???", 5, None, [1.0, 0.0], index_id="2" * 64, dimensions=2)
    assert len(result) == 1 and result[0].chunk_id == "SPACE-C"


@pytest.mark.skipif(expected_revision() != "0004", reason="Rehearsed on the separate 0004 bridge")
def test_postgres_phase1_compatibility_upgrade_and_rollback(postgres, tmp_path):
    from apps.api.tests.test_phase1_schema_bridge import rehearse_additive_upgrade

    rehearse_additive_upgrade(postgres, tmp_path)
