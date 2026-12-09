"""Bind hierarchy nodes to the published source snapshot.

Revision ID: 202612090001
Revises: 202612070001
"""
from alembic import op
import sqlalchemy as sa

revision = "202612090001"
down_revision = "202612070001"
branch_labels = None
depends_on = None


def upgrade():
    for name, kind in (("source_output_id", sa.String(36)), ("source_fingerprint", sa.String(64)),
                       ("builder_version", sa.String(64)), ("heading_level", sa.Integer()),
                       ("heading_basis", sa.String(64))):
        op.add_column("document_tree_nodes", sa.Column(name, kind, nullable=True))


def downgrade():
    for name in ("heading_basis", "heading_level", "builder_version", "source_fingerprint", "source_output_id"):
        op.drop_column("document_tree_nodes", name)
