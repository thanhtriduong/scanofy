"""Deterministic, source-bound document hierarchy. No model calls or source edits."""
import hashlib
import json
import re
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.chunk import Chunk
from app.models.document import Document
from app.models.document_tree_node import DocumentTreeNode
from app.models.generated_feature import GeneratedFeature
from app.schemas.document import DocumentPreviewResponse
from app.schemas.hierarchy import DocumentTreeRead, TreeNodeRead

VERSION = "hierarchy-v1"
CHAPTER = re.compile(r"^(chương|phần|bài)\s+(?:\d{1,3}|[ivxlcdm]+)(?=[\s.:\-]|$)", re.I)
NUMBERING = re.compile(r"^(\d{1,3}(?:\.\d{1,3}){0,5})[.)]?\s+(.+)$")
ELIGIBLE = {"heading", "paragraph", "unknown"}


def ordered_blocks(preview):
    return [block for _, block in sorted(enumerate(preview.blocks), key=lambda item: (
        item[1].page_number, item[1].reading_order if item[1].reading_order is not None else float("inf"), item[0]))]


def source_fingerprint(preview: DocumentPreviewResponse):
    data = dict(document_id=preview.document.id, filename=preview.document.filename, output_id=preview.parse_run_id,
        blocks=[b.model_dump(include={"id", "page_number", "reading_order", "text", "block_type", "heading_level",
            "corrected_text", "corrected_block_type", "correction_revision", "source_fingerprint"}) for b in ordered_blocks(preview)])
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def effective_text(block):
    return block.corrected_text if block.corrected_text is not None else block.text or ""


def heading(block, chapter_context):
    kind = block.corrected_block_type or block.block_type
    text = " ".join(effective_text(block).split())
    if kind not in ELIGIBLE or not text:
        return None
    # Corrections to a non-heading type override the original heading metadata.
    if block.corrected_block_type is not None and kind != "heading":
        return None
    if len(text) <= 200 and CHAPTER.match(text):
        return 1, "chapter_prefix", "chapter"
    level = block.heading_level
    if kind == "heading" and block.block_type == "heading" and type(level) is int and 1 <= level <= 6:
        return level, "engine_level", "section"
    numbered = NUMBERING.match(text) if len(text) <= 200 else None
    if numbered:
        parts, rest = numbered.groups()
        if kind == "heading" or ("." in parts and rest[0].isalpha() and rest[0].isupper()):
            return min(6, parts.count(".") + 1 + int(chapter_context)), "numbered_prefix", "section"
    if kind == "heading":
        return 1, "heading_without_level", "section"
    return None


def build_nodes(preview: DocumentPreviewResponse):
    fingerprint = source_fingerprint(preview)
    blocks = ordered_blocks(preview)
    if len({b.id for b in blocks}) != len(blocks):
        raise ValueError("Duplicate source block IDs.")
    def node(key, **fields):
        return DocumentTreeNode(id=str(uuid5(NAMESPACE_URL, json.dumps([VERSION, preview.document.id, fingerprint, key]))),
            document_id=preview.document.id, source_output_id=preview.parse_run_id,
            source_fingerprint=fingerprint, builder_version=VERSION, **fields)
    root = node("root", parent_id=None, node_type="document", title=preview.document.filename[:512],
                content=None, page_start=None, page_end=None, block_ids=[], level=0, order_index=0)
    nodes, stack = [root], [(0, root)]
    chapter_context = any((heading(b, False) or (None, None, None))[2] == "chapter" for b in blocks)
    labels = {"image":"Hình ảnh", "table":"Bảng", "equation":"Công thức", "header":"Đầu trang", "footer":"Chân trang"}
    for index, block in enumerate(blocks, 1):
        info = heading(block, chapter_context)
        if info:
            rank, basis, kind = info
            while len(stack) > 1 and stack[-1][0] >= rank:
                stack.pop()
            parent = stack[-1][1]
        else:
            rank, basis, kind = None, None, "block"
            parent = stack[-1][1]
        text = effective_text(block)
        title = " ".join(text.split())
        if not info:
            title = title[:80] or labels.get(block.corrected_block_type or block.block_type, "Khối nội dung")
        current = node(block.id, parent_id=parent.id, node_type=kind, title=title[:512], content=text,
            page_start=block.page_number, page_end=block.page_number, block_ids=[block.id], level=parent.level+1,
            order_index=index, heading_level=rank, heading_basis=basis)
        nodes.append(current)
        if info:
            stack.append((rank, current))
    indexed = {n.id:n for n in nodes}
    for current in reversed(nodes[1:]):
        parent = indexed[current.parent_id]
        parent.page_start = min(parent.page_start, current.page_start) if parent.page_start is not None else current.page_start
        parent.page_end = max(parent.page_end, current.page_end) if parent.page_end is not None else current.page_end
    return nodes


def stored_nodes(db: Session, document_id):
    return list(db.scalars(select(DocumentTreeNode).where(DocumentTreeNode.document_id == document_id)
                           .order_by(DocumentTreeNode.order_index, DocumentTreeNode.id)).all())


def tree_response(preview, nodes):
    fingerprint = source_fingerprint(preview)
    roots = [n for n in nodes if n.parent_id is None and n.node_type == "document"]
    root = roots[0] if len(roots) == 1 else None
    ready = bool(root and root.source_fingerprint == fingerprint and root.builder_version == VERSION
                 and all(n.source_fingerprint == fingerprint and n.builder_version == VERSION for n in nodes))
    warnings = []
    if ready and not any(n.heading_basis for n in nodes):
        warnings.append("no_headings_detected")
    if ready and any(n.heading_basis and n.heading_basis != "engine_level" for n in nodes):
        warnings.append("heuristic_heading_levels_need_review")
    return DocumentTreeRead(document_id=preview.document.id, status="ready" if ready else "stale" if nodes else "not_built",
        builder_version=VERSION, source_output_id=preview.parse_run_id, source_fingerprint=fingerprint,
        built_source_fingerprint=root.source_fingerprint if root else None, root_id=root.id if ready else None,
        block_count=len(preview.blocks), heading_count=sum(bool(n.heading_basis) for n in nodes) if ready else 0,
        nodes=[TreeNodeRead.model_validate(n) for n in nodes] if ready else [], warnings=warnings)


def persist_tree(db: Session, preview):
    old = stored_nodes(db, preview.document.id)
    if tree_response(preview, old).status == "ready":
        return old
    # Do not silently destroy the source links of future chunks/generated work.
    for model in (Chunk, GeneratedFeature):
        linked = db.scalars(select(model.id).join(DocumentTreeNode, model.node_id == DocumentTreeNode.id)
            .where(DocumentTreeNode.document_id == preview.document.id).limit(1)).first()
        if linked is not None:
            raise ValueError("Tree has dependent chunks or generated features; rebuilding requires explicit version handling.")
    nodes = build_nodes(preview)
    db.execute(delete(DocumentTreeNode).where(DocumentTreeNode.document_id == preview.document.id))
    # Parent-first flush works with immediate FK checks on PostgreSQL and SQLite.
    for depth in sorted({row.level for row in nodes}):
        db.add_all([row for row in nodes if row.level == depth])
        db.flush()
    document = db.get(Document, preview.document.id)
    if document is not None:
        db.expire(document, ["tree_nodes"])
    return nodes
