"""Registered sources replace the hard-coded two-site selector (additive).

Seeds the two existing IDs so queued jobs keep resolving. Later definitions come from
data/source_registry.json (`npm run sources:sync`) or the source_admin API.
"""

import time

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

STORAGE = "objectstorage.ap-dcc-gazipur-1.oraclecloud15.com"
SEED = [
    {
        "id": "mopa",
        "publisher": "Ministry of Public Administration",
        "method": "discovery",
        "host": "mopa.gov.bd",
        "entry_pages": ["/pages/policies"],
        "attachment_rules": [
            {"host": STORAGE, "path_prefix": "/n/axvjbnqprylg/b/V2Ministry/o/office-mopa/"}
        ],
        "document_types": ["policy"],
        "relevance": "The pilot ministry's own policy listing.",
    },
    {
        "id": "cabinet",
        "publisher": "Cabinet Division",
        "method": "discovery",
        "host": "cabinet.gov.bd",
        "entry_pages": ["/pages/policies/"],
        "attachment_rules": [
            {"host": STORAGE, "path_prefix": "/n/axvjbnqprylg/b/V2Ministry/o/office-cabinet/"}
        ],
        "document_types": ["policy"],
        "relevance": "Government-wide policies that MoPA policies cite.",
    },
]


def upgrade() -> None:
    table = op.create_table(
        "registered_sources",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("publisher", sa.Text(), nullable=False),
        sa.Column("method", sa.String(24), nullable=False),
        sa.Column("host", sa.String(255), nullable=True),
        sa.Column("entry_pages", sa.JSON(), nullable=False),
        sa.Column("attachment_rules", sa.JSON(), nullable=False),
        sa.Column("document_types", sa.JSON(), nullable=False),
        sa.Column("relevance", sa.Text(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("updated_by", sa.String(64), nullable=False),
        sa.Column("updated_at", sa.Float(), nullable=False),
    )
    now = time.time()
    op.bulk_insert(
        table,
        [{**item, "status": "active", "updated_by": "migration-0007", "updated_at": now}
         for item in SEED],
    )


def downgrade() -> None:
    op.drop_table("registered_sources")
