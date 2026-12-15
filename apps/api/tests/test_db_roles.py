"""Staging runtime-role grants (#102)."""

import os
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text

from services.common.config import get_settings
from services.common.database import get_engine
from services.ops import db_roles


def test_grant_statements_cover_future_tables_and_keep_alembic_version_read_only():
    sql = db_roles.grant_statements("gc_runtime", "public", ["documents", "alembic_version"])
    assert "GRANT USAGE ON SCHEMA public TO gc_runtime" in sql
    assert any("DEFAULT PRIVILEGES" in s and "ON TABLES" in s for s in sql)
    assert any("DEFAULT PRIVILEGES" in s and "ON SEQUENCES" in s for s in sql)
    assert "REVOKE INSERT, UPDATE, DELETE ON public.alembic_version FROM gc_runtime" in sql
    assert not any("CREATE" in s or "OWNER" in s for s in sql)


@pytest.mark.parametrize("role", ["", "Runtime", "x; DROP TABLE documents", 'a"b'])
def test_grant_rejects_role_names_that_are_not_plain_identifiers(role):
    with pytest.raises(ValueError):
        db_roles.grant_statements(role, "public", [])


def test_empty_role_skips_grants_and_sqlite_is_a_no_op(capsys, tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path.as_posix()}/roles.db")
    get_settings.cache_clear()
    get_engine.cache_clear()
    assert db_roles.main(["grant", "--role", ""]) == 0
    assert "skipping" in capsys.readouterr().out
    assert db_roles.missing_privileges() == []  # the test suite runs on SQLite
    assert db_roles.main(["check"]) == 0
    get_engine().dispose()
    get_engine.cache_clear()
    get_settings.cache_clear()


@pytest.fixture
def two_roles(monkeypatch):
    url = os.environ.get("TEST_POSTGRES_URL")
    if not url:
        pytest.skip("Set TEST_POSTGRES_URL (a superuser DSN) to check grants on PostgreSQL.")
    suffix = uuid4().hex[:10]
    owner, runtime = f"gc_owner_{suffix}", f"gc_runtime_{suffix}"
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f"CREATE ROLE {owner}"))
        c.execute(text(f"CREATE ROLE {runtime}"))
        c.execute(text(f"CREATE SCHEMA s_{suffix} AUTHORIZATION {owner}"))
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    get_engine.cache_clear()
    try:
        yield admin, owner, runtime, f"s_{suffix}"
    finally:
        get_engine().dispose()
        get_engine.cache_clear()
        get_settings.cache_clear()
        with admin.connect() as c:
            c.execute(text(f"DROP SCHEMA s_{suffix} CASCADE"))
            c.execute(text(f"DROP OWNED BY {runtime}, {owner}"))
            c.execute(text(f"DROP ROLE {runtime}"))
            c.execute(text(f"DROP ROLE {owner}"))


def test_runtime_role_reaches_a_table_created_after_the_grant(two_roles):
    admin, owner, runtime, schema = two_roles
    with admin.connect() as c:
        c.execute(text(f"SET ROLE {owner}"))
        c.execute(text(f"SET search_path TO {schema}"))
        c.execute(text("CREATE TABLE early (id serial PRIMARY KEY)"))
        c.execute(text("CREATE TABLE alembic_version (version_num varchar(32))"))
        tables = ["early", "alembic_version"]
        for statement in db_roles.grant_statements(runtime, schema, tables):
            c.execute(text(statement))
        c.execute(text("CREATE TABLE later (id serial PRIMARY KEY)"))  # a later migration
        c.execute(text(f"SET ROLE {runtime}"))
        allowed = c.execute(text(
            f"SELECT has_table_privilege('{schema}.later', 'SELECT,INSERT,UPDATE'),"
            f" has_sequence_privilege('{schema}.later_id_seq', 'USAGE'),"
            f" has_table_privilege('{schema}.alembic_version', 'UPDATE')"
        )).one()
        c.execute(text("RESET ROLE"))
    assert allowed == (True, True, False)
