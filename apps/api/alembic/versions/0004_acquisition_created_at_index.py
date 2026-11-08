"""Index acquisition_jobs.created_at (daily admission limit and job list, #61)."""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_acquisition_jobs_created_at", "acquisition_jobs", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_acquisition_jobs_created_at", table_name="acquisition_jobs")
