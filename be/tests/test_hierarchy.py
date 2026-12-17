from datetime import datetime, timezone
import json
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event, inspect, select

from app.models.block import Block
from app.models.chunk import Chunk
from app.models.document import Document
from app.models.document_tree_node import DocumentTreeNode
from app.models.generated_feature import GeneratedFeature
from app.models.ocr_output import OCROutput
from app.schemas.document import DocumentPreviewBlock, DocumentPreviewResponse, DocumentRead
from app.services.hierarchy import build_nodes, heading, source_fingerprint, tree_response


def block(id, text, kind="paragraph", page=1, order=0, level=None, **changes):
    return DocumentPreviewBlock(id=id, text=text, block_type=kind, page_number=page, reading_order=order,
        heading_level=level, bbox=None, confidence=None, source_engine="fixture", coordinate_system=None, **changes)


def preview(blocks):
    now = datetime.now(timezone.utc)
    doc = DocumentRead(id="doc", filename="Giáo trình.pdf", user_id=None, file_type="pdf", storage_url="fixture.pdf",
        status="parsed", profile=None, router_decision=None, created_at=now, updated_at=now)
    return DocumentPreviewResponse(document=doc, pages=[], blocks=blocks, source_engine="fixture", parse_run_id="output-1")


def test_chapters_sections_source_coverage_ranges_and_deterministic_ids():
    p = preview([
        block("preface", "Lời mở đầu", order=0),
        block("chapter1", "CHƯƠNG I. GIỚI THIỆU", order=1),
        block("section", "1.1 Khái niệm", order=2),
        block("body", "Nội dung có dấu", order=3),
        block("sub", "1.1.1 Định nghĩa", page=2, order=0),
        block("formula", "x+y", kind="equation", page=2, order=1),
        block("chapter2", "Chương II: Vận dụng", page=3, order=0),
        block("body2", "Ví dụ", page=3, order=1)])
    nodes = build_nodes(p)
    root, preface, ch1, section, body, sub, formula, ch2, body2 = nodes
    assert preface.parent_id == ch1.parent_id == ch2.parent_id == root.id
    assert section.parent_id == ch1.id and body.parent_id == section.id
    assert sub.parent_id == section.id and formula.parent_id == sub.id
    assert body2.parent_id == ch2.id
    assert (ch1.page_start, ch1.page_end) == (1, 2)
    assert (root.page_start, root.page_end) == (1, 3)
    assert section.heading_level == 3 and section.level == 2  # No invented level-2 heading.
    assert [bid for n in nodes for bid in n.block_ids] == [b.id for b in p.blocks]
    assert [n.id for n in nodes] == [n.id for n in build_nodes(p)]
    assert tree_response(p, nodes).status == "ready"


def test_explicit_heading_levels_siblings_and_skipped_levels():
    p = preview([block("a", "Tiêu đề", "heading", order=0, level=2),
        block("b", "Chi tiết", "heading", order=1, level=5),
        block("c", "Mục kế", "heading", order=2, level=2)])
    root, a, b, c = build_nodes(p)
    assert a.parent_id == c.parent_id == root.id and b.parent_id == a.id
    assert b.heading_level == 5 and b.level == 2
    assert not tree_response(p, [root, a, b, c]).warnings


@pytest.mark.parametrize("kind,text", [("table", "Chương I"), ("caption", "1.1 Hình vẽ"),
    ("header", "Bài 1"), ("footer", "Chương 2"), ("paragraph", "1. Đáp án A"),
    ("paragraph", "3.14 là số pi"), ("paragraph", "ĐÂY LÀ CHỮ HOA")])
def test_conservative_heading_detection_does_not_promote_body_or_nontext_blocks(kind, text):
    assert heading(block("x", text, kind), False) is None


def test_corrections_and_empty_headings_are_respected_without_mutating_source():
    p = preview([block("a", "Chương 1", "heading", level=1, corrected_block_type="paragraph"),
        block("b", "Heading", "heading", order=1, corrected_text=""),
        block("c", "raw", order=2, corrected_text="1. Nội dung", corrected_block_type="heading")])
    before = p.model_dump()
    nodes = build_nodes(p)
    assert [n.node_type for n in nodes[1:]] == ["block", "block", "section"]
    assert nodes[2].content == "" and nodes[3].title == "1. Nội dung"
    assert p.model_dump() == before


def test_order_and_staleness_include_source_version_and_corrections():
    p = preview([block("b", "Body", page=2), block("a", "Heading", "heading", level=1)])
    nodes = build_nodes(p)
    assert [bid for n in nodes for bid in n.block_ids] == ["a", "b"]
    original = source_fingerprint(p)
    p.parse_run_id = "output-2"
    assert source_fingerprint(p) != original and tree_response(p, nodes).status == "stale"
    assert tree_response(p, nodes).nodes == []
    p.parse_run_id = "output-1"
    p.blocks[0].corrected_text = "Sửa nội dung"
    assert tree_response(p, nodes).status == "stale"
    with pytest.raises(ValueError, match="Duplicate"):
        build_nodes(preview([block("same", "a"), block("same", "b")]))


def seed(db):
    doc = Document(filename="Bài học.pdf", file_type="pdf", storage_url="fixture.pdf", status="parsed")
    db.add(doc)
    db.flush()
    for index, (kind, text) in enumerate((("heading", "Chương I. Mở đầu"), ("heading", "1.1 Khái niệm"), ("paragraph", "Nội dung"))):
        db.add(Block(document_id=doc.id, page_number=1, reading_order=index, block_type=kind, text=text))
    db.commit()
    return doc


@pytest.mark.anyio
async def test_api_build_read_node_sources_and_idempotent_persistence(client, db_session):
    doc = seed(db_session)
    base = f"/documents/{doc.id}/tree"
    before = (await client.get(base)).json()
    assert before["status"] == "not_built" and before["nodes"] == []
    assert db_session.scalars(select(DocumentTreeNode)).all() == []
    response = await client.post(base+"/build", json={"expected_source_fingerprint":before["source_fingerprint"]})
    assert response.status_code == 200
    tree = response.json()
    assert tree["status"] == "ready" and tree["heading_count"] == 2 and len(tree["nodes"]) == 4
    assert (await client.get(base)).json() == tree
    assert (await client.post(base+"/build", json={})).json() == tree
    assert len(db_session.scalars(select(DocumentTreeNode)).all()) == 4
    root_detail = (await client.get(base+"/nodes/"+tree["root_id"])).json()
    source = (await client.get(f"/documents/{doc.id}/preview")).json()
    assert root_detail["source_block_ids"] == [b["id"] for b in source["blocks"]]
    assert [b["text"] for b in root_detail["source_blocks"]] == [b["text"] for b in source["blocks"]]
    section = tree["nodes"][2]
    detail = (await client.get(base+"/nodes/"+section["id"])).json()
    assert len(detail["source_blocks"]) == 2


@pytest.mark.anyio
async def test_api_correction_invalidates_tree_and_rebuild_uses_corrected_source(client, db_session):
    doc = seed(db_session)
    base = f"/documents/{doc.id}/tree"
    tree = (await client.post(base+"/build", json={})).json()
    p = (await client.get(f"/documents/{doc.id}/preview")).json()
    b = p["blocks"][1]
    correction = dict(block_id=b["id"], parse_run_id=p["parse_run_id"], source_fingerprint=b["source_fingerprint"],
        expected_revision=0, corrected_text="Mục đã sửa", corrected_block_type="paragraph")
    assert (await client.patch(f"/documents/{doc.id}/block-corrections", json=correction)).status_code == 200
    assert (await client.get(base)).json()["status"] == "stale"
    assert (await client.get(base+"/nodes/"+tree["root_id"])).status_code == 409
    assert (await client.post(base+"/build", json={"expected_source_fingerprint":tree["source_fingerprint"]})).status_code == 409
    fresh = (await client.post(base+"/build", json={})).json()
    assert fresh["status"] == "ready" and fresh["heading_count"] == 1
    assert fresh["nodes"][2]["content"] == "Mục đã sửa"
    assert db_session.get(Block, b["id"]).text == "1.1 Khái niệm"


@pytest.mark.anyio
@pytest.mark.parametrize("dependency", ["chunk", "feature"])
async def test_api_blocks_destructive_rebuild_with_dependent_work(client, db_session, dependency):
    doc = seed(db_session)
    base = f"/documents/{doc.id}/tree"
    tree = (await client.post(base+"/build", json={})).json()
    work = Chunk(document_id=doc.id, node_id=tree["root_id"], text="Existing work") if dependency == "chunk" else GeneratedFeature(
        document_id=doc.id, node_id=tree["root_id"], feature_type="summary", content={"text":"Existing work"})
    db_session.add(work)
    db_session.commit()
    assert (await client.post(base+"/build", json={})).status_code == 200  # Same snapshot is safe.
    b = db_session.scalars(select(Block).where(Block.document_id == doc.id).order_by(Block.reading_order)).first()
    b.text = "Chương II. Đã thay đổi"
    db_session.commit()
    response = await client.post(base+"/build", json={})
    assert response.status_code == 409 and "dependent" in response.json()["detail"]
    assert db_session.get(DocumentTreeNode, tree["root_id"]) is not None
    assert db_session.get(type(work), work.id) is not None


@pytest.mark.anyio
async def test_rebuild_with_immediate_foreign_keys_and_failed_flush_rolls_back(client, db_session):
    db_session.connection().exec_driver_sql("PRAGMA foreign_keys=ON")
    doc = seed(db_session)
    base = f"/documents/{doc.id}/tree"
    old = (await client.post(base+"/build", json={})).json()
    assert old["status"] == "ready"
    b = db_session.scalars(select(Block).where(Block.document_id == doc.id).order_by(Block.reading_order)).first()
    b.text = "Chương II. Thay đổi"
    db_session.commit()
    def fail_children(session, *_args):
        if any(isinstance(row, DocumentTreeNode) and row.parent_id is not None for row in session.new):
            raise RuntimeError("Synthetic interrupted rebuild")
    event.listen(db_session, "before_flush", fail_children)
    try:
        with pytest.raises(RuntimeError, match="interrupted"):
            await client.post(base+"/build", json={})
    finally:
        event.remove(db_session, "before_flush", fail_children)
    assert {n.id for n in db_session.scalars(select(DocumentTreeNode)).all()} == {n["id"] for n in old["nodes"]}
    fresh = await client.post(base+"/build", json={})
    assert fresh.status_code == 200 and fresh.json()["root_id"] != old["root_id"]
    assert len(db_session.scalars(select(DocumentTreeNode)).all()) == 4
    assert (await client.delete(f"/documents/{doc.id}")).status_code == 204
    assert db_session.scalars(select(DocumentTreeNode)).all() == []


@pytest.mark.anyio
async def test_api_scope_busy_empty_and_invalid_requests(client, db_session):
    doc = seed(db_session)
    other = seed(db_session)
    base = f"/documents/{doc.id}/tree"
    tree = (await client.post(base+"/build", json={})).json()
    await client.post(f"/documents/{other.id}/tree/build", json={})
    assert (await client.get(f"/documents/{other.id}/tree/nodes/{tree['root_id']}")).status_code == 404
    assert (await client.get("/documents/missing/tree")).status_code == 404
    assert (await client.post("/documents/missing/tree/build", json={})).status_code == 404
    assert (await client.post(base+"/build", json={"expected_source_fingerprint":"bad"})).status_code == 422
    assert (await client.post(base+"/build", json={"force":True})).status_code == 422
    doc.status = "processing"
    db_session.commit()
    assert (await client.post(base+"/build", json={})).status_code == 409
    empty = Document(filename="empty.pdf", file_type="pdf", storage_url="empty.pdf", status="parsed")
    db_session.add(empty)
    db_session.commit()
    assert (await client.post(f"/documents/{empty.id}/tree/build", json={})).status_code == 409


@pytest.mark.anyio
async def test_published_output_controls_tree_instead_of_latest_failed_attempt(client, db_session, tmp_path):
    from tests.test_block_corrections import seed as seed_output
    from tests.test_paddleocr import raw_output
    doc, original = seed_output(db_session, tmp_path)
    base = f"/documents/{doc.id}/tree"
    tree = (await client.post(base+"/build", json={})).json()
    assert tree["source_output_id"] == original.id
    later = OCROutput(document_id=doc.id, engine="paddleocr", raw_output=raw_output())
    db_session.add(later)
    db_session.commit()
    assert (await client.get(base)).json()["status"] == "ready"
    doc.router_decision = {"published_output_id":later.id}
    db_session.commit()
    assert (await client.get(base)).json()["status"] == "stale"
    fresh = (await client.post(base+"/build", json={})).json()
    assert fresh["source_output_id"] == later.id
    detail = (await client.get(base+"/nodes/"+fresh["root_id"])).json()
    assert all(b["id"].startswith(later.id+":") for b in detail["source_blocks"])


def test_real_mineru_contract_fixture_has_source_bound_heading(db_session):
    from app.services.normalizer import Normalizer
    from app.schemas.document import DocumentPreviewBlock
    raw = json.loads((Path(__file__).parent/"fixtures/mineru_contract.json").read_text(encoding="utf-8"))
    normalized = Normalizer().normalize(raw)
    blocks = [DocumentPreviewBlock(id=f"source:{i}", **{k:v for k,v in b.items() if k not in {"raw_json", "corrected_text"}})
              for i, b in enumerate(normalized["blocks"])]
    p = preview(blocks)
    root, title, body = build_nodes(p)
    assert title.heading_level == 2 and title.heading_basis == "engine_level"
    assert body.parent_id == title.id
    assert body.block_ids == ["source:1"] and root.page_start == root.page_end == 1


def test_hierarchy_migration_preserves_nodes_and_roundtrips(tmp_path, monkeypatch):
    from alembic import command
    from alembic.config import Config
    from app.core.config import get_settings
    database_url = f"sqlite:///{(tmp_path/'hierarchy.db').as_posix()}"
    monkeypatch.setattr(get_settings(), "database_url", database_url)
    config = Config("alembic.ini")
    command.upgrade(config, "202612070001")
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.exec_driver_sql("INSERT INTO documents (id,filename,file_type,storage_url,status) VALUES ('doc','a.pdf','pdf','a.pdf','parsed')")
        connection.exec_driver_sql("INSERT INTO document_tree_nodes (id,document_id,node_type,title,level,order_index) VALUES ('node','doc','document','Old',0,0)")
    command.upgrade(config, "head")
    assert "source_fingerprint" in {c["name"] for c in inspect(engine).get_columns("document_tree_nodes")}
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT title,source_fingerprint FROM document_tree_nodes").one() == ("Old", None)
    command.downgrade(config, "202612070001")
    assert "source_fingerprint" not in {c["name"] for c in inspect(engine).get_columns("document_tree_nodes")}
    command.upgrade(config, "head")
    engine.dispose()


def age_tree(db, document_id, edit_revision=0):
    """Make the stored tree look like an older builder made it."""
    for node in db.scalars(select(DocumentTreeNode).where(DocumentTreeNode.document_id == document_id)).all():
        node.builder_version = "hierarchy-v2"
        if node.parent_id is None:
            node.edit_revision = edit_revision
    db.commit()


@pytest.mark.anyio
async def test_reading_a_tree_from_an_older_builder_rebuilds_it_over_the_same_source(client, db_session):
    from app.services.hierarchy import VERSION
    doc = seed(db_session)
    base = f"/documents/{doc.id}/tree"
    old = (await client.post(base+"/build", json={})).json()
    age_tree(db_session, doc.id)
    tree = (await client.get(base)).json()
    assert tree["status"] == "ready" and tree["builder_version"] == VERSION
    assert tree["source_fingerprint"] == old["source_fingerprint"] and tree["heading_count"] == old["heading_count"]
    assert {n.builder_version for n in db_session.scalars(select(DocumentTreeNode)).all()} == {VERSION}
    assert (await client.get(base+"/nodes/"+tree["root_id"])).status_code == 200
    assert (await client.get(base)).json() == tree


@pytest.mark.anyio
@pytest.mark.parametrize("change", ["manual_edit", "source", "processing", "unversioned_work"])
async def test_older_tree_is_left_stale_when_a_rebuild_would_lose_something(client, db_session, change):
    doc = seed(db_session)
    base = f"/documents/{doc.id}/tree"
    old = (await client.post(base+"/build", json={})).json()
    age_tree(db_session, doc.id, edit_revision=1 if change == "manual_edit" else 0)
    if change == "source":
        db_session.scalars(select(Block).where(Block.document_id == doc.id)).first().text = "Chương II. Đã thay đổi"
    elif change == "processing":
        doc.status = "processing"
    elif change == "unversioned_work":
        db_session.add(Chunk(document_id=doc.id, node_id=old["root_id"], text="Existing work"))
    db_session.commit()
    response = await client.get(base)
    assert response.status_code == 200 and response.json()["status"] == "stale"
    assert {n.id for n in db_session.scalars(select(DocumentTreeNode)).all()} == {n["id"] for n in old["nodes"]}
