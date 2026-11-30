"""Persist per-job engine options and bounded attempt history."""
from alembic import op
import sqlalchemy as sa

revision = "202611300001"
down_revision = "202611260002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("document_jobs", sa.Column("options", sa.JSON(), nullable=True))
    op.add_column("document_jobs", sa.Column("attempts", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("document_jobs", "attempts")
    op.drop_column("document_jobs", "options")
