"""Durable source acquisition queue and request-idempotency aliases."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "acquisition_jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("active_key", sa.String(64), nullable=True, unique=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("site", sa.String(16), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("stage", sa.String(40), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.Float(), nullable=False),
        sa.Column("updated_at", sa.Float(), nullable=False),
        sa.Column("run_after", sa.Float(), nullable=False),
        sa.Column("started_at", sa.Float(), nullable=True),
        sa.Column("finished_at", sa.Float(), nullable=True),
        sa.Column("error_code", sa.String(40), nullable=True),
        sa.Column("result", sa.JSON(), nullable=True),
    )
    op.create_index("ix_acquisition_jobs_status", "acquisition_jobs", ["status"])
    op.create_index("ix_acquisition_jobs_run_after", "acquisition_jobs", ["run_after"])
    op.create_table(
        "acquisition_request_keys",
        sa.Column("key", sa.String(128), primary_key=True),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("job_id", sa.String(36), sa.ForeignKey("acquisition_jobs.id"), nullable=False),
    )
    op.create_index("ix_acquisition_request_keys_job_id", "acquisition_request_keys", ["job_id"])


def downgrade() -> None:
    op.drop_table("acquisition_request_keys")
    op.drop_table("acquisition_jobs")
