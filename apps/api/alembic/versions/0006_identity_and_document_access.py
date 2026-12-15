"""Users, sessions, document classification and grants (access contract v1).

Additive only. Existing documents are published government policy and become `public`;
a document without a document_access row is visible to nobody when auth is required.
"""

import time

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "offices",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("username", sa.String(128), nullable=False, unique=True),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("office_id", sa.String(64), sa.ForeignKey("offices.id"), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("disabled_at", sa.Float(), nullable=True),
    )
    op.create_index("ix_users_office_id", "users", ["office_id"])
    op.create_table(
        "user_roles",
        sa.Column(
            "user_id", sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("role", sa.String(32), primary_key=True),
    )
    op.create_table(
        "sessions",
        sa.Column("token_sha256", sa.String(64), primary_key=True),
        sa.Column(
            "user_id", sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("last_seen_at", sa.Float(), nullable=False),
        sa.Column("expires_at", sa.Float(), nullable=False),
        sa.Column("revoked_at", sa.Float(), nullable=True),
    )
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"])
    access = op.create_table(
        "document_access",
        sa.Column(
            "document_id", sa.String(128), sa.ForeignKey("documents.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("classification", sa.String(16), nullable=False),
        sa.Column("updated_by", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.Float(), nullable=False),
    )
    op.create_table(
        "document_grants",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "document_id", sa.String(128), sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("office_id", sa.String(64), sa.ForeignKey("offices.id"), nullable=True),
        sa.Column(
            "user_id", sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("granted_by", sa.String(64), nullable=False),
        sa.Column("granted_at", sa.Float(), nullable=False),
        sa.Column("revoked_at", sa.Float(), nullable=True),
        sa.CheckConstraint(
            "(office_id IS NULL) <> (user_id IS NULL)", name="ck_document_grants_one_target"
        ),
    )
    op.create_index("ix_document_grants_document_id", "document_grants", ["document_id"])
    op.create_table(
        "login_attempts",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("username_sha256", sa.String(64), nullable=False),
        sa.Column("attempted_at", sa.Float(), nullable=False),
    )
    op.create_index("ix_login_attempts_username_sha256", "login_attempts", ["username_sha256"])
    op.create_index("ix_login_attempts_attempted_at", "login_attempts", ["attempted_at"])

    documents = op.get_bind().execute(sa.text("SELECT id FROM documents")).scalars().all()
    if documents:
        now = time.time()
        op.bulk_insert(
            access,
            [
                {
                    "document_id": document_id, "classification": "public",
                    "updated_by": "migration-0006", "updated_at": now,
                }
                for document_id in documents
            ],
        )


def downgrade() -> None:
    for table in (
        "login_attempts", "document_grants", "document_access", "sessions", "user_roles",
        "users", "offices",
    ):
        op.drop_table(table)
