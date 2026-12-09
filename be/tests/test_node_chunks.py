from copy import deepcopy

import pytest
from sqlalchemy import event, select

from app.models.block import Block
from app.models.chunk import Chunk
from app.models.document_tree_node import DocumentTreeNode
from app.services.hierarchy import build_nodes, tree_response
from app.services.node_chunks import chunk_parts, digest, is_managed_chunk
from tests.test_hierarchy import block, preview, seed


def test_literal_unicode_ranges_and_long_blocks_have_no_lost_or_duplicated_text():
    value = "  Tiếng Việt 🌱.\n"*90 + "K"*700
    sources = [block("one", value), block("two", "Nội dung tiếp theo", page=2), block("empty", " \n\t")]
    before = [b.model_dump() for b in sources]
    parts = chunk_parts(sources, 256)
    assert len(parts) > 2
    recovered = {b.id:[] for b in sources}
    for text, refs in parts:
        assert 0 < len(text) <= 256
        for ref in refs:
            original = next(b.text for b in sources if b.id == ref.block_id)
            assert text[ref.chunk_start:ref.chunk_end] == original[ref.block_start:ref.block_end]
            assert ref.source_text_sha256 == digest(original)
            recovered[ref.block_id].append((ref.block_start, ref.block_end, text[ref.chunk_start:ref.chunk_end]))
    for b in sources[:2]:
        ranges = recovered[b.id]
        assert ranges[0][0] == 0 and ranges[-1][1] == len(b.text)
        assert all(left[1] == right[0] for left, right in zip(ranges, ranges[1:]))
        assert "".join(segment for _, _, segment in ranges) == b.text
    assert recovered["empty"] == [] and [b.model_dump() for b in sources] == before


def test_section_boundaries_geometry_and_corrected_empty_text_are_explicit():
    a = block("a", "raw", corrected_text="Tên đã sửa", corrected_block_type="heading")
    b = block("b", "Cùng mục")
    c = block("c", "Khác mục")
    c.bbox, c.coordinate_system = [0.8,0.1,0.2,0.4], "normalized_0_1"
    d = block("d", "raw hidden", corrected_text="")
    parts = chunk_parts([a,b,c,d], 256, {"a":"section1", "b":"section1", "c":"section2", "d":"section2"})
    assert [text for text, _ in parts] == ["Tên đã sửa\n\nCùng mục", "Khác mục"]
    assert parts[0][1][0].block_type == "heading"
    assert parts[1][1][0].bbox is None and parts[1][1][0].coordinate_system is None


async def built(client, db, long=False):
    doc = seed(db)
    if long:
        b = db.scalars(select(Block).where(Block.document_id == doc.id, Block.block_type == "paragraph")).one()
        b.text = "Văn bản dài có dấu. "*100
        db.commit()
    tree = (await client.post(f"/documents/{doc.id}/tree/build", json={})).json()
    return doc, tree


def request(tree, max_chars=2400):
    return dict(expected_source_fingerprint=tree["source_fingerprint"], expected_tree_fingerprint=tree["tree_fingerprint"], max_chars=max_chars)


@pytest.mark.anyio
async def test_api_node_scope_cache_idempotency_and_exact_references(client, db_session):
    doc, tree = await built(client, db_session)
    root, chapter, section, content = tree["nodes"]
    url = f"/documents/{doc.id}/tree/nodes/{section['id']}/chunks"
    assert (await client.get(url)).json()["status"] == "not_built"
    assert db_session.scalars(select(Chunk)).all() == []
    first = await client.post(url+"/build", json=request(tree))
    assert first.status_code == 200
    data = first.json()
    assert data["status"] == "ready" and data["input_block_count"] == data["included_block_count"] == 2
    assert data["empty_block_count"] == 0 and len(data["chunks"]) == 1
    chunk = data["chunks"][0]
    assert chunk["text"] == "1.1 Khái niệm\n\nNội dung"
    assert chunk["block_ids"] == section["block_ids"]+content["block_ids"]
    assert chunk["section_id"] == section["id"] and chunk["is_current"]
    assert chunk["offset_unit"] == "unicode_codepoints"
    assert (await client.get(url)).json() == data
    assert (await client.post(url+"/build", json=request(tree))).json() == data
    assert len(db_session.scalars(select(Chunk)).all()) == 1
    root_data = (await client.post(f"/documents/{doc.id}/tree/nodes/{root['id']}/chunks/build", json=request(tree))).json()
    assert len(root_data["chunks"]) == 2  # Chapter and section do not get packed together.
    assert {c["section_id"] for c in root_data["chunks"]} == {chapter["id"], section["id"]}


@pytest.mark.anyio
async def test_history_survives_tree_edit_and_source_rebuild_with_immediate_fks(client, db_session):
    db_session.connection().exec_driver_sql("PRAGMA foreign_keys=ON")
    doc, tree = await built(client, db_session)
    section = tree["nodes"][2]
    url = f"/documents/{doc.id}/tree/nodes/{section['id']}/chunks"
    original = (await client.post(url+"/build", json=request(tree))).json()["chunks"][0]
    row = db_session.get(Chunk, original["id"])
    snapshot = deepcopy(row.meta_data)
    edited = (await client.patch(f"/documents/{doc.id}/tree/nodes/{section['id']}", json={
        "title":"Tên cây mới", "parent_id":section["parent_id"],
        "expected_source_fingerprint":tree["source_fingerprint"], "expected_tree_fingerprint":tree["tree_fingerprint"]})).json()
    assert edited["status"] == "ready"  # Managed chunks do not lock the tree.
    cached = (await client.get(url)).json()
    assert cached["status"] == "stale" and cached["chunks"] == []
    history_url = f"/documents/{doc.id}/chunks/{original['id']}"
    history = (await client.get(history_url)).json()
    assert not history["is_current"] and history["node_title"] == "1.1 Khái niệm"
    assert history["text"] == original["text"] and row.meta_data == snapshot
    assert (await client.post(url+"/build", json=request(tree))).status_code == 409
    fresh = (await client.post(url+"/build", json=request(edited))).json()["chunks"][0]
    assert fresh["id"] != original["id"] and fresh["node_title"] == "Tên cây mới"
    b = db_session.get(Block, section["block_ids"][0])
    b.text = "1.1 Nguồn đã thay đổi"
    db_session.commit()
    assert (await client.get(url)).status_code == 409
    rebuilt = await client.post(f"/documents/{doc.id}/tree/build", json={"discard_manual_edits":True})
    assert rebuilt.status_code == 200
    assert db_session.get(DocumentTreeNode, section["id"]) is None
    assert db_session.get(Chunk, original["id"]).node_id is None
    assert db_session.get(Chunk, original["id"]).meta_data == snapshot
    history = (await client.get(history_url)).json()
    assert history["current_node_id"] is None and not history["is_current"]
    assert history["references"] == original["references"]
    assert (await client.get(url)).status_code == 404
    new_tree = rebuilt.json()
    assert (await client.post(f"/documents/{doc.id}/tree/nodes/{new_tree['root_id']}/chunks/build", json=request(new_tree))).status_code == 200
    assert (await client.delete(f"/documents/{doc.id}")).status_code == 204
    assert db_session.scalars(select(Chunk)).all() == []


@pytest.mark.anyio
async def test_empty_text_scope_has_no_fake_chunk(client, db_session):
    doc, tree = await built(client, db_session)
    target = db_session.get(Block, tree["nodes"][-1]["block_ids"][0])
    target.text = " \n\t"
    db_session.commit()
    tree = (await client.post(f"/documents/{doc.id}/tree/build", json={})).json()
    leaf = tree["nodes"][-1]
    url = f"/documents/{doc.id}/tree/nodes/{leaf['id']}/chunks"
    data = (await client.post(url+"/build", json=request(tree))).json()
    assert data["status"] == "empty" and data["empty_block_count"] == 1 and data["chunks"] == []
    assert db_session.scalars(select(Chunk)).all() == []


@pytest.mark.anyio
@pytest.mark.parametrize("change", ["source", "tree", "low", "high", "string", "extra", "missing"])
async def test_invalid_or_stale_build_never_creates_rows(client, db_session, change):
    doc, tree = await built(client, db_session)
    data = request(tree)
    if change == "source": data["expected_source_fingerprint"] = "0"*64
    elif change == "tree": data["expected_tree_fingerprint"] = "0"*64
    elif change == "low": data["max_chars"] = 255
    elif change == "high": data["max_chars"] = 8001
    elif change == "string": data["max_chars"] = "2400"
    elif change == "extra": data["force"] = True
    else: data.pop("expected_tree_fingerprint")
    response = await client.post(f"/documents/{doc.id}/tree/nodes/{tree['root_id']}/chunks/build", json=data)
    assert response.status_code in (409,422)
    assert db_session.scalars(select(Chunk)).all() == []


@pytest.mark.anyio
async def test_cross_document_history_scope_and_policy_variants(client, db_session):
    doc, tree = await built(client, db_session, long=True)
    other, other_tree = await built(client, db_session)
    url = f"/documents/{doc.id}/tree/nodes/{tree['root_id']}/chunks"
    a = (await client.post(url+"/build", json=request(tree, 256))).json()
    b = (await client.post(url+"/build", json=request(tree, 512))).json()
    assert a["set_id"] != b["set_id"] and all(c["char_count"] <= 256 for c in a["chunks"])
    assert (await client.get(url+"?max_chars=256")).json() == a
    assert (await client.get(f"/documents/{other.id}/chunks/{a['chunks'][0]['id']}")).status_code == 404
    assert (await client.get(f"/documents/{other.id}/tree/nodes/{tree['root_id']}/chunks")).status_code == 404
    assert (await client.post(f"/documents/{other.id}/tree/nodes/{tree['root_id']}/chunks/build", json=request(other_tree))).status_code == 404


@pytest.mark.anyio
async def test_partial_snapshot_is_not_silently_scored_or_overwritten(client, db_session):
    doc, tree = await built(client, db_session, long=True)
    url = f"/documents/{doc.id}/tree/nodes/{tree['root_id']}/chunks"
    data = (await client.post(url+"/build", json=request(tree, 256))).json()
    count = len(data["chunks"])
    assert count > 2
    db_session.delete(db_session.get(Chunk, data["chunks"][1]["id"]))
    db_session.commit()
    assert (await client.get(url+"?max_chars=256")).status_code == 409
    assert (await client.post(url+"/build", json=request(tree, 256))).status_code == 409
    assert len(db_session.scalars(select(Chunk)).all()) == count-1


@pytest.mark.anyio
async def test_chunk_transaction_rollback_and_corrupt_metadata_remain_blocking(client, db_session):
    doc, tree = await built(client, db_session)
    url = f"/documents/{doc.id}/tree/nodes/{tree['root_id']}/chunks"
    def fail(*_args): raise RuntimeError("Interrupted chunk write")
    event.listen(db_session, "before_flush", fail)
    try:
        with pytest.raises(RuntimeError, match="Interrupted"):
            await client.post(url+"/build", json=request(tree))
    finally: event.remove(db_session, "before_flush", fail)
    assert db_session.scalars(select(Chunk)).all() == []
    data = (await client.post(url+"/build", json=request(tree))).json()
    row = db_session.get(Chunk, data["chunks"][0]["id"])
    row.text = "Changed without metadata"
    db_session.commit()
    assert not is_managed_chunk(row)
    assert (await client.get(f"/documents/{doc.id}/chunks/{row.id}")).status_code == 409
    assert (await client.get(url)).status_code == 409
