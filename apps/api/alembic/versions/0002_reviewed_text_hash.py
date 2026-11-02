"""Record the reviewed text artifact each document was indexed from."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("text_sha256", sa.String(64), nullable=True))


def downgrade() -> None:
    # A plain DROP COLUMN (SQLite 3.35+). Batch mode would rebuild `documents`,
    # which fails while `chunks` rows reference it with foreign keys enabled.
    op.drop_column("documents", "text_sha256")
