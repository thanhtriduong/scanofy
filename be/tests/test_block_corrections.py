from copy import deepcopy

import pytest
from sqlalchemy import select, create_engine, inspect

from app.models.block import Block
from app.models.block_correction import BlockCorrection
from app.models.document import Document
from app.models.ocr_output import OCROutput
from tests.test_paddleocr import raw_output


def seed(db, tmp_path):
    source = tmp_path / "source.png"
    source.write_bytes(b"source")
    document = Document(filename="source.png", file_type="png", storage_url=str(source), status="parsed")
    db.add(document)
    db.flush()
    output = OCROutput(document_id=document.id, engine="paddleocr", raw_output=raw_output())
    db.add(output)
    db.flush()
    document.router_decision = {"published_output_id": output.id}
    db.commit()
    return document, output


async def request_body(client, document_id):
    preview = (await client.get(f"/documents/{document_id}/preview")).json()
    block = preview["blocks"][0]
    return {"block_id": block["id"], "parse_run_id": preview["parse_run_id"],
        "source_fingerprint": block["source_fingerprint"], "expected_revision": block["correction_revision"],
        "corrected_text": "Nội dung đã sửa\nCó dấu tiếng Việt", "corrected_block_type": "heading"}


@pytest.mark.anyio
async def test_correction_persists_without_mutating_raw_and_can_restore(client, db_session, tmp_path):
    doc, output = seed(db_session, tmp_path)
    raw = deepcopy(output.raw_output)
    body = await request_body(client, doc.id)
    url = f"/documents/{doc.id}/block-corrections"
    response = await client.patch(url, json=body)
    assert response.status_code == 200
    block = response.json()["blocks"][0]
    assert block["text"] == "Tài liệu tiếng Việt" and block["block_type"] == "paragraph"
    assert block["corrected_text"] == body["corrected_text"] and block["corrected_block_type"] == "heading"
    assert block["correction_revision"] == 1 and block["bbox"] == [0.1, 0.1, 0.9, 0.3]
    assert (await client.get(f"/documents/{doc.id}/preview")).json()["blocks"][0] == block
    assert output.raw_output == raw
    assert (await client.get(f"/documents/{doc.id}/ocr-output")).json()[0]["raw_output"] == raw
    assert len(db_session.scalars(select(BlockCorrection)).all()) == 1
    # Empty correction differs from null (restore original).
    body.update(expected_revision=1, corrected_text="", corrected_block_type=None)
    assert (await client.patch(url, json=body)).json()["blocks"][0]["corrected_text"] == ""
    body.update(expected_revision=2, corrected_text=None)
    restored = (await client.patch(url, json=body)).json()["blocks"][0]
    assert restored["corrected_text"] is None and restored["correction_revision"] == 3


@pytest.mark.anyio
async def test_stale_edits_and_new_outputs_do_not_overwrite_corrections(client, db_session, tmp_path):
    doc, old = seed(db_session, tmp_path)
    body = await request_body(client, doc.id)
    url = f"/documents/{doc.id}/block-corrections"
    assert (await client.patch(url, json=body)).status_code == 200
    assert (await client.patch(url, json={**body, "corrected_text": "stale"})).status_code == 409
    assert (await client.patch(url, json={**body, "source_fingerprint": "0" * 64})).status_code == 409
    assert (await client.patch(url, json={**body, "block_id": "other-document-block"})).status_code == 409
    doc.status = "processing"
    db_session.commit()
    assert (await client.patch(url, json={**body, "expected_revision": 1})).status_code == 409
    doc.status = "parsed"
    new = OCROutput(document_id=doc.id, engine="paddleocr", raw_output=raw_output())
    db_session.add(new)
    db_session.flush()
    # A failed/unpublished attempt does not hide edits of the published snapshot.
    assert (await client.get(f"/documents/{doc.id}/preview")).json()["blocks"][0]["correction_revision"] == 1
    doc.router_decision = {"published_output_id": new.id}
    db_session.commit()
    assert (await client.patch(url, json={**body, "expected_revision": 1})).status_code == 409
    latest = (await client.get(f"/documents/{doc.id}/preview")).json()["blocks"][0]
    assert latest["corrected_text"] is None and latest["correction_revision"] == 0
    assert old.raw_output == raw_output()
    assert (await client.delete(f"/documents/{doc.id}")).status_code == 204
    assert db_session.scalars(select(BlockCorrection)).all() == []


@pytest.mark.anyio
async def test_legacy_block_and_validation(client, db_session, tmp_path):
    doc = Document(filename="legacy.png", file_type="png", storage_url=str(tmp_path / "unused"), status="parsed")
    db_session.add(doc)
    db_session.flush()
    block = Block(document_id=doc.id, page_number=1, reading_order=0, block_type="paragraph", text="Legacy")
    db_session.add(block)
    db_session.commit()
    body = await request_body(client, doc.id)
    url = f"/documents/{doc.id}/block-corrections"
    for invalid in ({"corrected_block_type": "made-up"}, {"expected_revision": -1}, {"unexpected": True}):
        assert (await client.patch(url, json={**body, **invalid})).status_code == 422
    assert (await client.patch(url, json=body)).status_code == 200
    assert block.text == "Legacy" and block.corrected_text is None
    # Re-normalization changing a legacy source invalidates the old fingerprint.
    block.text = "Changed source"
    db_session.commit()
    refreshed = (await client.get(f"/documents/{doc.id}/preview")).json()["blocks"][0]
    assert refreshed["corrected_text"] is None
    assert (await client.patch(url, json={**body, "expected_revision": 1})).status_code == 409


def test_correction_migration_roundtrip(tmp_path, monkeypatch):
    from alembic import command
    from alembic.config import Config
    from app.core.config import get_settings
    database_url = f"sqlite:///{(tmp_path / 'migration.db').as_posix()}"
    monkeypatch.setattr(get_settings(), "database_url", database_url)
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    engine = create_engine(database_url)
    assert "block_corrections" in inspect(engine).get_table_names()
    command.downgrade(config, "202611300001")
    assert "block_corrections" not in inspect(engine).get_table_names()
    assert "ocr_outputs" in inspect(engine).get_table_names()
    command.upgrade(config, "head")
    engine.dispose()


def test_browser_backend_import_never_initializes_database(monkeypatch):
    import importlib
    import os
    from app.db.session import Base
    def forbid_create(*_args, **_kwargs):
        raise AssertionError("Test helper must not initialize a database on import")
    monkeypatch.setattr(Base.metadata, "create_all", forbid_create)
    monkeypatch.setenv("DATABASE_URL", "must-remain-unchanged")
    module = importlib.import_module("tests.serve_viewer_backend")
    importlib.reload(module)
    assert os.environ["DATABASE_URL"] == "must-remain-unchanged"
