"""Track manual tree edits on the root.

Revision ID: 202612090002
Revises: 202612090001
"""
from alembic import op
import sqlalchemy as sa

revision = "202612090002"
down_revision = "202612090001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("document_tree_nodes", sa.Column("edit_revision", sa.Integer(), nullable=False, server_default="0"))


def downgrade():
    op.drop_column("document_tree_nodes", "edit_revision")
