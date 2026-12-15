"""Stage independent embedding spaces and activate one without replacing legacy vectors."""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "retrieval_indexes",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("revision", sa.Text(), nullable=False),
        sa.Column("backend", sa.String(32), nullable=False),
        sa.Column("parameters_sha256", sa.String(64), nullable=False),
        sa.Column("dimensions", sa.Integer(), nullable=False),
        sa.Column("corpus_sha256", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
    )
    op.create_table(
        "chunk_vectors",
        sa.Column(
            "index_id",
            sa.String(64),
            sa.ForeignKey("retrieval_indexes.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "chunk_id",
            sa.String(64),
            sa.ForeignKey("chunks.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("embedding", sa.JSON().with_variant(Vector(), "postgresql"), nullable=False),
    )
    op.create_table(
        "retrieval_selection",
        sa.Column("name", sa.String(32), primary_key=True),
        sa.Column("index_id", sa.String(64), sa.ForeignKey("retrieval_indexes.id")),
    )


def downgrade() -> None:
    op.drop_table("retrieval_selection")
    op.drop_table("chunk_vectors")
    op.drop_table("retrieval_indexes")
