"""Section explanations: cached and reviewed Simplify results (additive)."""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "section_explanations",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("document_id", sa.String(128), nullable=False),
        sa.Column("version_sha256", sa.String(64), nullable=False),
        sa.Column("section_key", sa.String(64), nullable=False),
        sa.Column("language", sa.String(8), nullable=False),
        sa.Column("source_sha256", sa.String(64), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("statements", sa.JSON(), nullable=False),
        sa.Column("generator_sha256", sa.String(64), nullable=False),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("reviewed_by", sa.String(64), nullable=True),
        sa.Column("reviewed_at", sa.Float(), nullable=True),
        sa.UniqueConstraint(
            "document_id", "version_sha256", "section_key", "language", "revision",
            name="uq_section_explanations_revision",
        ),
    )
    op.create_index(
        "ix_section_explanations_key",
        "section_explanations",
        ["document_id", "version_sha256", "section_key", "language"],
    )


def downgrade() -> None:
    op.drop_table("section_explanations")
