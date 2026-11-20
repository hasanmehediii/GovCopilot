"""Neon connection URLs use the installed driver without losing TLS options."""

import pytest
from sqlalchemy import create_engine

from services.common.config import ROOT, Settings


@pytest.mark.parametrize("scheme", ["postgresql", "postgres", "postgresql+psycopg"])
def test_neon_url_selects_psycopg_and_preserves_connection_options(scheme):
    suffix = "demo:p%40ss@ep-demo-pooler.example/neondb?sslmode=require&channel_binding=require"
    settings = Settings(_env_file=None, database_url=f"{scheme}://{suffix}")
    assert settings.database_url == f"postgresql+psycopg://{suffix}"
    engine = create_engine(settings.database_url)
    try:
        assert engine.dialect.driver == "psycopg"
        _, options = engine.dialect.create_connect_args(engine.url)
        assert options["password"] == "p@ss"
        assert options["sslmode"] == "require"
        assert options["channel_binding"] == "require"
    finally:
        engine.dispose()


def test_sqlite_development_urls_still_work():
    settings = Settings(_env_file=None, database_url="sqlite:///data/local/test.db")
    assert settings.database_url == "sqlite:///" + (ROOT / "data/local/test.db").as_posix()
    assert Settings(_env_file=None, database_url="sqlite:///:memory:").database_url == (
        "sqlite:///:memory:"
    )
