import hashlib
import json
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.block_correction import BlockCorrection
from app.schemas.document import DocumentPreviewResponse


def correction_id(document_id: str, block_id: str, fingerprint: str) -> str:
    return str(uuid5(NAMESPACE_URL, json.dumps([document_id, block_id, fingerprint])))


def attach_corrections(preview: DocumentPreviewResponse, db: Session) -> DocumentPreviewResponse:
    stored = {row.id: row for row in db.scalars(select(BlockCorrection).where(
        BlockCorrection.document_id == preview.document.id)).all()}
    for block in preview.blocks:
        source = block.model_dump(include={"id", "parse_run_id", "page_number", "reading_order",
            "text", "block_type", "bbox", "coordinate_system", "spans"})
        fingerprint = hashlib.sha256(json.dumps(source, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        block.source_fingerprint = fingerprint
        row = stored.get(correction_id(preview.document.id, block.id, fingerprint))
        if row:
            block.corrected_text = row.corrected_text
            block.corrected_block_type = row.corrected_block_type
            block.correction_revision = row.revision
    return preview
