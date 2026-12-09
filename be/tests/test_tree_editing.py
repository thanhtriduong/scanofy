import pytest
from sqlalchemy import create_engine, inspect, select, event

from app.models.block import Block
from app.models.chunk import Chunk
from app.models.document_tree_node import DocumentTreeNode
from tests.test_hierarchy import seed


async def built(client, db):
    doc = seed(db)
    db.add(Block(document_id=doc.id, page_number=3, reading_order=0, block_type="heading", heading_level=1, text="Chương II. Vận dụng"))
    db.commit()
    tree = (await client.post(f"/documents/{doc.id}/tree/build", json={})).json()
    return doc, tree


def body(tree, node, **changes):
    return dict(expected_source_fingerprint=tree["source_fingerprint"], expected_tree_fingerprint=tree["tree_fingerprint"],
                title=node["title"], parent_id=node["parent_id"], **changes)


def payload(tree, node, **changes):
    result = body(tree, node)
    result.update(changes)
    return result


@pytest.mark.anyio
async def test_rename_keeps_raw_source_and_catches_concurrent_edits_and_noop(client, db_session):
    doc, tree = await built(client, db_session)
    node = tree["nodes"][2]
    url = f"/documents/{doc.id}/tree/nodes/{node['id']}"
    response = await client.patch(url, json=payload(tree, node, title="  Nhãn  mới  "))
    assert response.status_code == 200
    updated = response.json()
    renamed = next(n for n in updated["nodes"] if n["id"] == node["id"])
    assert renamed["title"] == "Nhãn mới" and renamed["content"] == node["content"]
    assert updated["source_fingerprint"] == tree["source_fingerprint"]
    assert updated["tree_fingerprint"] != tree["tree_fingerprint"] and updated["tree_revision"] == 1
    assert updated["has_manual_edits"]
    assert db_session.get(Block, node["block_ids"][0]).text == "1.1 Khái niệm"
    assert (await client.patch(url, json=payload(tree, node, title="Old tab"))).status_code == 409
    same = await client.patch(url, json=payload(updated, renamed))
    assert same.json() == updated  # No-op has no extra revision.
    assert (await client.post(f"/documents/{doc.id}/tree/build", json={})).json() == updated
    restored = (await client.patch(url, json=payload(updated, renamed, title=node["title"]))).json()
    assert restored["tree_revision"] == 2 and restored["tree_fingerprint"] != tree["tree_fingerprint"]
    assert (await client.patch(url, json=payload(tree, node, title="Old tab after restore"))).status_code == 409


@pytest.mark.anyio
async def test_move_branch_to_later_parent_reorders_tree_and_recomputes_source_ranges(client, db_session):
    db_session.connection().exec_driver_sql("PRAGMA foreign_keys=ON")
    doc, tree = await built(client, db_session)
    root, chapter1, section, content, chapter2 = tree["nodes"]
    response = await client.patch(f"/documents/{doc.id}/tree/nodes/{section['id']}",
        json=payload(tree, section, parent_id=chapter2["id"]))
    assert response.status_code == 200
    moved = response.json()
    nodes = {n["id"]:n for n in moved["nodes"]}
    assert nodes[section["id"]]["parent_id"] == chapter2["id"]
    assert nodes[content["id"]]["parent_id"] == section["id"]
    assert [n["id"] for n in moved["nodes"]] == [root["id"], chapter1["id"], chapter2["id"], section["id"], content["id"]]
    assert (nodes[chapter2["id"]]["page_start"], nodes[chapter2["id"]]["page_end"]) == (1, 3)
    detail = (await client.get(f"/documents/{doc.id}/tree/nodes/{chapter2['id']}")).json()
    assert detail["source_block_ids"] == section["block_ids"]+content["block_ids"]+chapter2["block_ids"]
    assert detail["node"]["block_ids"] == chapter2["block_ids"]
    assert detail["tree_fingerprint"] == moved["tree_fingerprint"]
    # Move up changes depth throughout the subtree, preserving IDs and direct block memberships.
    up = await client.patch(f"/documents/{doc.id}/tree/nodes/{section['id']}",
        json=payload(moved, nodes[section["id"]], parent_id=root["id"]))
    latest = {n["id"]:n for n in up.json()["nodes"]}
    assert latest[section["id"]]["level"] == latest[section["id"]]["heading_level"] == 1
    assert latest[content["id"]]["level"] == 2
    assert latest[section["id"]]["block_ids"] == section["block_ids"]


@pytest.mark.anyio
@pytest.mark.parametrize("change", ["self", "descendant", "block_parent", "foreign_parent", "second_root", "move_root", "blank_title", "too_long", "missing_token", "source_token", "extra_field"])
async def test_invalid_tree_edit_is_rejected_without_mutation(client, db_session, change):
    doc, tree = await built(client, db_session)
    root, chapter, section, content, _ = tree["nodes"]
    target = chapter
    update = payload(tree, target)
    if change == "self": update["parent_id"] = target["id"]
    elif change == "descendant": update["parent_id"] = section["id"]
    elif change == "block_parent": update["parent_id"] = content["id"]
    elif change == "foreign_parent":
        _, other = await built(client, db_session)
        update["parent_id"] = other["root_id"]
    elif change == "second_root": update["parent_id"] = None
    elif change == "move_root":
        target = root
        update = payload(tree, root, parent_id=chapter["id"])
    elif change == "blank_title": update["title"] = " \n "
    elif change == "too_long": update["title"] = "x"*513
    elif change == "missing_token": update.pop("expected_tree_fingerprint")
    elif change == "source_token": update["expected_source_fingerprint"] = "0"*64
    else: update["block_ids"] = []
    response = await client.patch(f"/documents/{doc.id}/tree/nodes/{target['id']}", json=update)
    assert response.status_code in (409, 422)
    assert (await client.get(f"/documents/{doc.id}/tree")).json() == tree


@pytest.mark.anyio
async def test_cross_document_node_not_found_and_maximum_depth(client, db_session):
    doc, tree = await built(client, db_session)
    other, _ = await built(client, db_session)
    assert (await client.patch(f"/documents/{other.id}/tree/nodes/{tree['root_id']}", json=payload(tree, tree["nodes"][0]))).status_code == 409
    # Correct tokens for another document still cannot address a foreign node.
    other_tree = (await client.get(f"/documents/{other.id}/tree")).json()
    assert (await client.patch(f"/documents/{other.id}/tree/nodes/{tree['root_id']}", json=payload(other_tree, other_tree["nodes"][0]))).status_code == 404
    for level in range(2, 7):
        db_session.add(Block(document_id=doc.id, page_number=1, reading_order=level+1, block_type="heading", heading_level=level, text=f"Tiêu đề cấp {level}"))
    db_session.commit()
    deep = (await client.post(f"/documents/{doc.id}/tree/build", json={})).json()
    heading1 = deep["nodes"][1]
    last = next(n for n in deep["nodes"] if n["title"] == "Chương II. Vận dụng")
    response = await client.patch(f"/documents/{doc.id}/tree/nodes/{heading1['id']}", json=payload(deep, heading1, parent_id=last["id"]))
    assert response.status_code == 422 and "six" in response.json()["detail"]


@pytest.mark.anyio
async def test_manual_edits_require_explicit_discard_after_source_change(client, db_session):
    doc, tree = await built(client, db_session)
    root = tree["nodes"][0]
    edited = (await client.patch(f"/documents/{doc.id}/tree/nodes/{root['id']}", json=payload(tree, root, title="Tên cây riêng"))).json()
    raw = db_session.get(Block, tree["nodes"][1]["block_ids"][0])
    raw.text = "Chương I. Nguồn đổi"
    db_session.commit()
    status = (await client.get(f"/documents/{doc.id}/tree")).json()
    assert status["status"] == "stale" and status["has_manual_edits"]
    assert (await client.post(f"/documents/{doc.id}/tree/build", json={})).status_code == 409
    assert db_session.get(DocumentTreeNode, root["id"]).title == "Tên cây riêng"
    assert (await client.patch(f"/documents/{doc.id}/tree/nodes/{root['id']}", json=payload(edited, edited["nodes"][0], title="Stale"))).status_code == 409
    fresh = (await client.post(f"/documents/{doc.id}/tree/build", json={"discard_manual_edits":True,
        "expected_source_fingerprint":status["source_fingerprint"]})).json()
    assert fresh["status"] == "ready" and not fresh["has_manual_edits"] and fresh["tree_revision"] == 0


@pytest.mark.anyio
async def test_edit_dependent_tree_is_blocked_and_failed_flush_restores_revision(client, db_session):
    doc, tree = await built(client, db_session)
    root = tree["nodes"][0]
    url = f"/documents/{doc.id}/tree/nodes/{root['id']}"
    chunk = Chunk(document_id=doc.id, node_id=root["id"], text="Existing work")
    db_session.add(chunk)
    db_session.commit()
    assert (await client.patch(url, json=payload(tree, root, title="New"))).status_code == 409
    db_session.delete(chunk)
    db_session.commit()
    def fail(*_args): raise RuntimeError("Interrupted edit")
    event.listen(db_session, "before_flush", fail)
    try:
        with pytest.raises(RuntimeError, match="Interrupted"):
            await client.patch(url, json=payload(tree, root, title="New"))
    finally:
        event.remove(db_session, "before_flush", fail)
    assert (await client.get(f"/documents/{doc.id}/tree")).json() == tree


def test_edit_revision_migration_preserves_existing_trees(tmp_path, monkeypatch):
    from alembic import command
    from alembic.config import Config
    from app.core.config import get_settings
    url = f"sqlite:///{(tmp_path/'edits.db').as_posix()}"
    monkeypatch.setattr(get_settings(), "database_url", url)
    config = Config("alembic.ini")
    command.upgrade(config, "202612090001")
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.exec_driver_sql("INSERT INTO documents (id,filename,file_type,storage_url,status) VALUES ('d','a.pdf','pdf','a.pdf','parsed')")
        connection.exec_driver_sql("INSERT INTO document_tree_nodes (id,document_id,title,node_type,level,order_index) VALUES ('n','d','Keep','document',0,0)")
    command.upgrade(config, "head")
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT title,edit_revision FROM document_tree_nodes").one() == ("Keep", 0)
    command.downgrade(config, "202612090001")
    assert "edit_revision" not in {c["name"] for c in inspect(engine).get_columns("document_tree_nodes")}
    command.upgrade(config, "head")
    engine.dispose()
