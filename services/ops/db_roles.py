"""Grant and check the staging runtime role's PostgreSQL privileges (#102).

Staging runs migrations as an owner role and the API, MCP and worker as a non-owner
runtime role. Tables that later migrations create are invisible to the runtime role
unless it holds grants, so:

* ``grant`` runs as the migration role right after ``alembic upgrade``. It grants the
  runtime role access to every current table and sequence in the schema, and sets
  default privileges so tables the migration role creates later are covered too.
* ``check`` runs as the runtime role and exits non-zero, naming every table or sequence
  it cannot use, so a missing grant fails at startup instead of on the first request.

Both commands do nothing on SQLite and when no separate runtime role is configured.
"""

import argparse
import re
import sys

from sqlalchemy import text
from sqlalchemy.engine import Connection

from services.common.database import get_engine

ROLE_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
READ_ONLY_TABLES = {"alembic_version"}
TABLE_RIGHTS = "SELECT, INSERT, UPDATE, DELETE"


def _schema(connection: Connection) -> str:
    return connection.execute(text("SELECT current_schema()")).scalar_one()


def _quote(connection: Connection, name: str) -> str:
    return connection.execute(text("SELECT quote_ident(:name)"), {"name": name}).scalar_one()


def grant_statements(role: str, schema: str, tables: list[str]) -> list[str]:
    """SQL that gives ``role`` data access in ``schema`` without DDL or ownership."""
    if not ROLE_NAME.fullmatch(role):
        raise ValueError(f"runtime role name {role!r} is not a plain PostgreSQL identifier")
    if not ROLE_NAME.fullmatch(schema):
        raise ValueError(f"schema name {schema!r} is not a plain PostgreSQL identifier")
    statements = [
        f"GRANT USAGE ON SCHEMA {schema} TO {role}",
        f"GRANT {TABLE_RIGHTS} ON ALL TABLES IN SCHEMA {schema} TO {role}",
        f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA {schema} TO {role}",
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA {schema} GRANT {TABLE_RIGHTS} ON TABLES TO {role}",
        f"ALTER DEFAULT PRIVILEGES IN SCHEMA {schema} GRANT USAGE, SELECT ON SEQUENCES TO {role}",
    ]
    statements += [
        f"REVOKE INSERT, UPDATE, DELETE ON {schema}.{table} FROM {role}"
        for table in sorted(READ_ONLY_TABLES & set(tables))
    ]
    return statements


def grant(role: str) -> list[str]:
    engine = get_engine()
    if engine.dialect.name != "postgresql":
        return []
    with engine.begin() as connection:
        schema = _schema(connection)
        tables = list(
            connection.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname = :schema"),
                {"schema": schema},
            ).scalars()
        )
        statements = grant_statements(role, schema, tables)
        for statement in statements:
            connection.execute(text(statement))
    return statements


def missing_privileges() -> list[str]:
    """Tables and sequences in the current schema the connected role cannot fully use."""
    engine = get_engine()
    if engine.dialect.name != "postgresql":
        return []
    missing: list[str] = []
    with engine.connect() as connection:
        schema = _schema(connection)
        prefix = _quote(connection, schema) + "."
        for table in connection.execute(
            text("SELECT tablename FROM pg_tables WHERE schemaname = :s ORDER BY 1"),
            {"s": schema},
        ).scalars():
            rights = "SELECT" if table in READ_ONLY_TABLES else "SELECT,INSERT,UPDATE"
            name = prefix + _quote(connection, table)
            allowed = connection.execute(
                text("SELECT has_table_privilege(:name, :rights)"),
                {"name": name, "rights": rights},
            ).scalar_one()
            if not allowed:
                missing.append(f"table {table}: needs {rights}")
        for sequence in connection.execute(
            text("SELECT sequencename FROM pg_sequences WHERE schemaname = :s ORDER BY 1"),
            {"s": schema},
        ).scalars():
            name = prefix + _quote(connection, sequence)
            allowed = connection.execute(
                text("SELECT has_sequence_privilege(:name, 'USAGE')"), {"name": name}
            ).scalar_one()
            if not allowed:
                missing.append(f"sequence {sequence}: needs USAGE")
    return missing


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    grant_parser = commands.add_parser("grant", help="run as the migration role")
    grant_parser.add_argument("--role", default="", help="runtime role; empty skips the grant")
    commands.add_parser("check", help="run as the runtime role")
    args = parser.parse_args(argv)

    if args.command == "grant":
        if not args.role:
            print("No separate runtime role configured; skipping grants.")
            return 0
        statements = grant(args.role)
        print(f"Applied {len(statements)} grant statements for {args.role}.")
        return 0

    missing = missing_privileges()
    if missing:
        print("Runtime database role is missing privileges:", file=sys.stderr)
        for line in missing:
            print(f"  - {line}", file=sys.stderr)
        print("Run `python -m services.ops.db_roles grant --role <runtime role>` as the "
              "migration role (docs/guideline/mopa-pilot-operations.md).", file=sys.stderr)
        return 1
    print("Runtime database role can use every table and sequence.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
