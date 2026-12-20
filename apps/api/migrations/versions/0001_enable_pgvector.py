"""enable pgvector

Revision ID: 0001_enable_pgvector
Revises:
Create Date: 2026-12-20 00:00:00
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "0001_enable_pgvector"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")


def downgrade() -> None:
    # Extensions are shared infrastructure; do not drop automatically.
    pass
