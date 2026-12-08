"""Versioned viewer corrections separate from immutable OCR source."""
from alembic import op
import sqlalchemy as sa

revision = "202612070001"
down_revision = "202611300001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("block_corrections",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("document_id", sa.String(), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("output_id", sa.String(), sa.ForeignKey("ocr_outputs.id", ondelete="CASCADE"), nullable=True),
        sa.Column("block_ref", sa.String(256), nullable=False),
        sa.Column("source_fingerprint", sa.String(64), nullable=False),
        sa.Column("corrected_text", sa.Text(), nullable=True),
        sa.Column("corrected_block_type", sa.String(32), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_block_corrections_document_id", "block_corrections", ["document_id"])


def downgrade():
    op.drop_index("ix_block_corrections_document_id", table_name="block_corrections")
    op.drop_table("block_corrections")
