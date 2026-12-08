from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.models.mixins import TimestampMixin


class BlockCorrection(TimestampMixin, Base):
    __tablename__ = "block_corrections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    output_id: Mapped[str | None] = mapped_column(ForeignKey("ocr_outputs.id", ondelete="CASCADE"), nullable=True)
    block_ref: Mapped[str] = mapped_column(String(256))
    source_fingerprint: Mapped[str] = mapped_column(String(64))
    corrected_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    corrected_block_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    revision: Mapped[int] = mapped_column(Integer, default=0)
    document = relationship("Document", back_populates="block_corrections")
