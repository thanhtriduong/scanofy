"""Source-bound summary snapshots, independent of the live node FK."""
import json
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select

from app.models.chunk import Chunk
from app.models.generated_feature import GeneratedFeature
from app.schemas.node_summary import NodeSummaries, SavedPoint, SummaryCitation, SummaryRead, SummarySnapshot
from app.services.node_chunks import digest, metadata
from app.services.text_generation import configured

VERSION = "node-summary-v1"


def policy_fingerprint(settings):
    return digest(json.dumps([VERSION, settings.summary_base_url.rstrip("/"), settings.summary_model,
        settings.summary_max_output_tokens], ensure_ascii=False))


def summary_id(chunks, settings):
    return str(uuid5(NAMESPACE_URL, json.dumps([chunks.set_id, policy_fingerprint(settings)])))


def sources_for(chunks, limit):
    if chunks.status != "ready" or not chunks.chunks:
        raise ValueError("Hãy chuẩn bị nội dung AI của mục này trước khi tóm tắt.")
    sources = [dict(chunk_id=chunk.id, block_id=ref.block_id,
                    text=chunk.text[ref.chunk_start:ref.chunk_end])
               for chunk in chunks.chunks for ref in chunk.references]
    if sum(len(item["text"]) for item in sources) > limit:
        raise ValueError("Mục này quá dài cho một lượt tóm tắt. Hãy chọn mục con nhỏ hơn.")
    return sources


def resolve_points(draft, chunks, *, point_type=SavedPoint):
    indexed = {chunk.id:chunk for chunk in chunks.chunks}
    points = []
    for point in draft.points:
        citations = []
        for evidence in point.evidence:
            chunk = indexed.get(evidence.chunk_id)
            ref = next((ref for ref in chunk.references if ref.block_id == evidence.block_id), None) if chunk else None
            if ref is None or not evidence.quote.strip():
                raise ValueError("Trích dẫn không thuộc nội dung đã gửi. Chưa lưu kết quả.")
            start = chunk.text[ref.chunk_start:ref.chunk_end].find(evidence.quote)
            if start < 0:
                raise ValueError("Trích dẫn không khớp nguyên văn nguồn. Chưa lưu kết quả.")
            citations.append(SummaryCitation(**ref.model_dump(), chunk_id=chunk.id, quote=evidence.quote,
                quote_block_start=ref.block_start+start, quote_block_end=ref.block_start+start+len(evidence.quote)))
        points.append(point_type(text=point.text, citations=citations))
    return points


def snapshot(db, row, *, snapshot_type=SummarySnapshot, feature_type="summary"):
    data = snapshot_type.model_validate(row.content)
    if (row.feature_type != feature_type or data.document_id != row.document_id
        or row.node_id is not None and row.node_id != data.node_id or row.source_chunk_ids != data.source_chunk_ids
        or len(set(data.source_chunk_ids)) != len(data.source_chunk_ids)):
        raise ValueError("Summary snapshot identity is invalid.")
    chunks = db.scalars(select(Chunk).where(Chunk.document_id == row.document_id, Chunk.id.in_(data.source_chunk_ids))).all()
    indexed = {chunk.id:(chunk, metadata(chunk)) for chunk in chunks}
    if len(indexed) != len(data.source_chunk_ids):
        raise ValueError("Summary source snapshot is missing.")
    if (sorted(meta.ordinal for _, meta in indexed.values()) != list(range(len(indexed)))
        or any(meta.set_size != len(indexed) for _, meta in indexed.values())):
        raise ValueError("Summary source set is incomplete.")
    for chunk, meta in indexed.values():
        if (meta.node_id != data.node_id or meta.source_fingerprint != data.source_fingerprint
            or meta.tree_fingerprint != data.tree_fingerprint or meta.set_id != data.chunk_set_id or meta.max_chars != data.max_chars):
            raise ValueError("Summary source snapshot differs.")
    for point in data.points:
        if not point.text.strip():
            raise ValueError("Empty summary point.")
        for cite in point.citations:
            item = indexed.get(cite.chunk_id)
            ref = next((ref for ref in item[1].references if ref.block_id == cite.block_id), None) if item else None
            if (ref is None or any(getattr(ref, field) != getattr(cite, field) for field in type(ref).model_fields)
                or not cite.quote.strip() or not ref.block_start <= cite.quote_block_start < cite.quote_block_end <= ref.block_end
                or cite.quote_block_end-cite.quote_block_start != len(cite.quote)):
                raise ValueError("Summary citation metadata is invalid.")
            start = ref.chunk_start+cite.quote_block_start-ref.block_start
            if item[0].text[start:start+len(cite.quote)] != cite.quote:
                raise ValueError("Summary citation text is invalid.")
    return data


def is_managed_summary(db, row):
    try:
        snapshot(db, row)
        return True
    except (ValueError, TypeError):
        return False


def summary_read(db, row, tree):
    data = snapshot(db, row)
    current = (tree.status == "ready" and tree.source_fingerprint == data.source_fingerprint
               and tree.tree_fingerprint == data.tree_fingerprint and row.node_id == data.node_id
               and any(node.id == data.node_id for node in tree.nodes))
    return SummaryRead(**data.model_dump(), id=row.id, created_at=row.created_at, is_current=current)


def read_summaries(db, tree, node_id, settings, empty=False):
    rows = db.scalars(select(GeneratedFeature).where(GeneratedFeature.document_id == tree.document_id,
        GeneratedFeature.feature_type == "summary").order_by(GeneratedFeature.created_at.desc(), GeneratedFeature.id)).all()
    rows = [row for row in rows if row.node_id == node_id or isinstance(row.content, dict) and row.content.get("node_id") == node_id]
    summaries = [summary_read(db, row, tree) for row in rows]
    status = "ready" if any(item.is_current for item in summaries) else "stale" if summaries else "empty" if empty else "not_built"
    return NodeSummaries(document_id=tree.document_id, node_id=node_id, source_fingerprint=tree.source_fingerprint,
        tree_fingerprint=tree.tree_fingerprint, configured=configured(settings), status=status, summaries=summaries)


def save_summary(db, tree, chunks, settings, draft, provider):
    node = next(node for node in tree.nodes if node.id == chunks.node_id)
    data = SummarySnapshot(version=VERSION, document_id=tree.document_id, node_id=node.id, node_title=node.title,
        source_fingerprint=tree.source_fingerprint, tree_fingerprint=tree.tree_fingerprint, chunk_set_id=chunks.set_id,
        source_chunk_ids=[chunk.id for chunk in chunks.chunks], max_chars=chunks.max_chars,
        policy_fingerprint=policy_fingerprint(settings), requested_model=settings.summary_model,
        points=resolve_points(draft, chunks), **provider)
    row = GeneratedFeature(id=summary_id(chunks, settings), document_id=tree.document_id, node_id=node.id,
        feature_type="summary", content=data.model_dump(), source_chunk_ids=data.source_chunk_ids)
    db.add(row)
    db.flush()
    return row
