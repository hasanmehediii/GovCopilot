from alembic import context
from sqlalchemy import text

from services.common.database import get_engine
from services.common.models import Base


def run_migrations() -> None:
    with get_engine().connect() as connection:
        if connection.dialect.name == "postgresql":
            connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            connection.commit()
        schema = connection.scalar(text("SELECT current_schema()")) if (
            connection.dialect.name == "postgresql"
        ) else None
        connection.commit()
        context.configure(connection=connection, target_metadata=Base.metadata,
                          version_table_schema=schema)
        with context.begin_transaction():
            context.run_migrations()


run_migrations()
