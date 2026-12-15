from functools import lru_cache
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from services.common.config import ROOT, get_settings


@lru_cache
def get_engine() -> Engine:
    url = get_settings().database_url
    if url.startswith("sqlite"):
        if url != "sqlite:///:memory:":
            Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
        # hide_parameters: SQL errors are logged with tracebacks; never include user query text.
        engine = create_engine(
            url, hide_parameters=True, connect_args={"check_same_thread": False, "timeout": 30}
        )

        @event.listens_for(engine, "connect")
        def sqlite_pragmas(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("PRAGMA journal_mode=WAL")

        return engine
    return create_engine(
        url,
        hide_parameters=True,
        pool_pre_ping=True,
        connect_args={"connect_timeout": get_settings().database_connect_timeout_seconds},
    )


@lru_cache
def expected_revision() -> str:
    """Alembic head this code needs (read from the migration scripts, not hard-coded)."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    config = Config(str(ROOT / "apps/api/alembic.ini"))
    return ScriptDirectory.from_config(config).get_current_head()


def schema_revision(connection) -> str | None:
    """Revision recorded in the database; None when never migrated."""
    try:
        return connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
    except SQLAlchemyError:
        return None


def schema_status() -> dict:
    """Accept the current head and the explicitly rehearsed additive Phase 1 schema."""
    with get_engine().connect() as connection:
        revision = schema_revision(connection)
    expected = expected_revision()
    compatible = ["0004", "0005"] if expected == "0004" else [expected]
    if revision in compatible:
        return {
            "status": "ready", "revision": revision,
            **({"compatible_revisions": compatible} if expected == "0004" else {}),
        }
    return {
        "status": "migration_required",
        "revision": revision,
        "expected": expected,
        "detail": "Database schema is not at the latest migration. Run npm run db:migrate.",
    }
