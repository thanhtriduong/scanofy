"""Immutable text chunks with exact source ranges; no model/tokenizer calls."""
import hashlib
import json
import re
import unicodedata
from uuid import NAMESPACE_URL, uuid5

from pydantic import ValidationError
from sqlalchemy import select

from app.models.chunk import Chunk
from app.schemas.node_chunks import ChunkMetadata, ChunkReference, NodeChunkRead, NodeChunkSetRead
from app.schemas.normalized import Geometry
from app.services.hierarchy import effective_text, is_mark, node_source_blocks

VERSION = "node-chunks-v1"


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def split_text(text, limit):
    """Prefer paragraph/sentence/space boundaries while retaining every codepoint."""
    start = 0
    while start < len(text):
        end = min(start + limit, len(text))
        if end < len(text):
            lower = start + limit // 2
            newline = text.rfind("\n", lower, end)
            if newline >= lower:
                end = newline + 1
            else:
                matches = list(re.finditer(r"[.!?…]\s+", text[lower:end]))
                spaces = list(re.finditer(r"\s+", text[lower:end])) if not matches else []
                if matches:
                    end = lower + matches[-1].end()
                elif spaces:
                    end = lower + spaces[-1].end()
            boundary = end
            while boundary > start and unicodedata.combining(text[boundary]):
                boundary -= 1
            if boundary > start:
                end = boundary
        yield start, end, text[start:end]
        start = end


def chunk_parts(blocks, max_chars, group_ids=None):
    if type(max_chars) is not int or not 256 <= max_chars <= 8000:
        raise ValueError("Chunk max_chars must be an integer between 256 and 8000.")
    result, text, references = [], "", []
    previous_group = None
    def flush():
        nonlocal text, references
        if references:
            result.append((text, references))
            text, references = "", []
    for block in blocks:
        value = effective_text(block)
        if not value.strip() or is_mark(block):
            continue
        group = group_ids.get(block.id) if group_ids else None
        if group != previous_group:
            flush()
        previous_group = group
        try:
            geometry = Geometry(bbox=block.bbox, coordinate_system=block.coordinate_system)
        except ValidationError:
            geometry = Geometry()
        common = dict(block_id=block.id, page_number=block.page_number,
            block_type=block.corrected_block_type or block.block_type, source_text_sha256=digest(value),
            source_fingerprint=block.source_fingerprint, correction_revision=block.correction_revision,
            bbox=geometry.bbox, coordinate_system=geometry.coordinate_system)
        if len(value) > max_chars:
            flush()
            for start, end, segment in split_text(value, max_chars):
                result.append((segment, [ChunkReference(**common, block_start=start, block_end=end, chunk_start=0, chunk_end=len(segment))]))
        else:
            if references and len(text) + 2 + len(value) > max_chars:
                flush()
            offset = len(text) + (2 if references else 0)
            text += ("\n\n" if references else "") + value
            references.append(ChunkReference(**common, block_start=0, block_end=len(value), chunk_start=offset, chunk_end=offset+len(value)))
    flush()
    return result


def metadata(row):
    data = ChunkMetadata.model_validate(row.meta_data)
    if (data.document_id != row.document_id or (row.node_id is not None and row.node_id != data.node_id)
        or data.text_sha256 != digest(row.text) or not 0 < len(row.text) <= data.max_chars
        or data.ordinal >= data.set_size or data.included_block_count + data.empty_block_count != data.input_block_count):
        raise ValueError("Chunk metadata differs from stored text/source identity.")
    ids = list(dict.fromkeys(ref.block_id for ref in data.references))
    pages = [ref.page_number for ref in data.references]
    if row.block_ids != ids or row.page_start != min(pages) or row.page_end != max(pages):
        raise ValueError("Chunk source membership/page range differs from metadata.")
    previous = 0
    for ref in data.references:
        if not (0 <= ref.chunk_start < ref.chunk_end <= len(row.text) and 0 <= ref.block_start < ref.block_end
                and ref.chunk_end - ref.chunk_start == ref.block_end - ref.block_start and ref.chunk_start >= previous):
            raise ValueError("Invalid chunk citation range.")
        gap = row.text[previous:ref.chunk_start]
        if gap != ("" if previous == 0 else "\n\n"):
            raise ValueError("Chunk contains unattributed content.")
        Geometry(bbox=ref.bbox, coordinate_system=ref.coordinate_system)
        previous = ref.chunk_end
    if previous != len(row.text):
        raise ValueError("Chunk has an unattributed suffix.")
    return data


def is_managed_chunk(row):
    try:
        metadata(row)
        return True
    except (ValueError, TypeError):
        return False


def chunk_read(row, tree):
    data = metadata(row)
    current = (tree.status == "ready" and data.source_fingerprint == tree.source_fingerprint
               and data.tree_fingerprint == tree.tree_fingerprint and row.node_id == data.node_id
               and any(node.id == data.node_id for node in tree.nodes))
    return NodeChunkRead(id=row.id, document_id=row.document_id, node_id=data.node_id, current_node_id=row.node_id,
        node_title=data.node_title, section_id=data.section_id, section_title=data.section_title,
        set_id=data.set_id, ordinal=data.ordinal, text=row.text, char_count=len(row.text),
        page_start=row.page_start, page_end=row.page_end, block_ids=row.block_ids,
        source_output_id=data.source_output_id, source_fingerprint=data.source_fingerprint, tree_fingerprint=data.tree_fingerprint,
        chunker_version=VERSION, max_chars=data.max_chars, offset_unit=data.offset_unit, references=data.references, is_current=current)


def chunk_context(preview, tree, node_id, max_chars):
    node = next((node for node in tree.nodes if node.id == node_id), None)
    if node is None:
        raise KeyError(node_id)
    blocks = node_source_blocks(preview, tree.nodes, node_id)
    included = sum(bool(effective_text(block).strip()) and not is_mark(block) for block in blocks)
    key = json.dumps([VERSION, preview.document.id, node_id, tree.source_fingerprint, tree.tree_fingerprint, max_chars])
    return node, blocks, NodeChunkSetRead(document_id=preview.document.id, node_id=node_id,
        source_output_id=preview.parse_run_id, source_fingerprint=tree.source_fingerprint, tree_fingerprint=tree.tree_fingerprint,
        chunker_version=VERSION, max_chars=max_chars, set_id=str(uuid5(NAMESPACE_URL, key)),
        status="not_built" if included else "empty", input_block_count=len(blocks), included_block_count=included,
        empty_block_count=len(blocks)-included, chunks=[])


def read_set(db, preview, tree, node_id, max_chars):
    _, blocks, response = chunk_context(preview, tree, node_id, max_chars)
    rows = db.scalars(select(Chunk).where(Chunk.document_id == preview.document.id, Chunk.node_id == node_id)).all()
    matching = [row for row in rows if isinstance(row.meta_data, dict) and row.meta_data.get("set_id") == response.set_id]
    if matching:
        parsed = [(metadata(row), row) for row in matching]
        parsed.sort(key=lambda pair:pair[0].ordinal)
        if any(data.set_size != len(parsed) or data.ordinal != index for index, (data, _) in enumerate(parsed)):
            raise ValueError("Chunk snapshot is incomplete; preserve it for inspection.")
        source = {block.id:(block, effective_text(block), digest(effective_text(block))) for block in blocks}
        coverage = {block.id:0 for block in blocks if effective_text(block).strip() and not is_mark(block)}
        positions = {block.id:index for index, block in enumerate(blocks)}
        previous_position = -1
        for data, row in parsed:
            if (data.source_fingerprint != response.source_fingerprint or data.tree_fingerprint != response.tree_fingerprint
                or data.node_id != node_id or data.max_chars != max_chars
                or (data.input_block_count, data.included_block_count, data.empty_block_count) !=
                   (response.input_block_count, response.included_block_count, response.empty_block_count)):
                raise ValueError("Chunk snapshot metadata differs from the current scope.")
            for ref in data.references:
                item = source.get(ref.block_id)
                if (item is None or ref.block_id not in coverage or ref.source_text_sha256 != item[2] or ref.block_end > len(item[1])
                    or ref.page_number != item[0].page_number or ref.block_type != (item[0].corrected_block_type or item[0].block_type)
                    or ref.block_start != coverage[ref.block_id] or positions[ref.block_id] < previous_position
                    or row.text[ref.chunk_start:ref.chunk_end] != item[1][ref.block_start:ref.block_end]):
                    raise ValueError("Chunk citation text differs from the current source.")
                coverage[ref.block_id] = ref.block_end
                previous_position = positions[ref.block_id]
        if any(coverage[bid] != len(source[bid][1]) for bid in coverage):
            raise ValueError("Chunk snapshot does not cover all included source text.")
        response.status = "ready"
        response.chunks = [chunk_read(row, tree) for _, row in parsed]
    elif response.status != "empty" and any(is_managed_chunk(row) and metadata(row).max_chars == max_chars for row in rows):
        response.status = "stale"
    return response


def persist_chunks(db, preview, tree, node_id, max_chars):
    cached = read_set(db, preview, tree, node_id, max_chars)
    if cached.status in {"ready", "empty"}:
        return cached
    node, blocks, response = chunk_context(preview, tree, node_id, max_chars)
    indexed = {item.id:item for item in tree.nodes}
    owners = {bid:(item.id if item.node_type != "block" else item.parent_id) for item in tree.nodes for bid in item.block_ids}
    parts = chunk_parts(blocks, max_chars, owners)
    rows = []
    for ordinal, (text, references) in enumerate(parts):
        section = indexed[owners[references[0].block_id]]
        data = ChunkMetadata(version=VERSION, document_id=preview.document.id, node_id=node_id, node_title=node.title,
            section_id=section.id, section_title=section.title,
            source_output_id=preview.parse_run_id, source_fingerprint=tree.source_fingerprint, tree_fingerprint=tree.tree_fingerprint,
            max_chars=max_chars, offset_unit="unicode_codepoints", set_id=response.set_id, ordinal=ordinal, set_size=len(parts),
            input_block_count=response.input_block_count, included_block_count=response.included_block_count,
            empty_block_count=response.empty_block_count, text_sha256=digest(text), references=references)
        row = Chunk(id=str(uuid5(NAMESPACE_URL, f"{response.set_id}:{ordinal}")), document_id=preview.document.id, node_id=node_id,
            text=text, page_start=min(ref.page_number for ref in references), page_end=max(ref.page_number for ref in references),
            block_ids=list(dict.fromkeys(ref.block_id for ref in references)), meta_data=data.model_dump())
        metadata(row)
        rows.append(row)
    db.add_all(rows)
    db.flush()
    response.status = "ready"
    response.chunks = [chunk_read(row, tree) for row in rows]
    return response
