import json
from copy import deepcopy

import httpx
import pytest
from sqlalchemy import select, event

from app.core.config import get_settings
from app.models.block import Block
from app.models.generated_feature import GeneratedFeature
from app.services import text_generation
from app.services.cpu_slots import try_task_lock
from app.services.node_chunks import digest
from tests.test_node_chunks import built, request


def configure(monkeypatch, handler=None):
    settings = get_settings()
    from pydantic import SecretStr
    for key, value in dict(summary_enabled=True, summary_model="fixture-text", summary_api_key=SecretStr("private-secret"),
                           summary_base_url="https://text.example/v1",
                           summary_min_source_chars=1, summary_ipv4_only=False).items():
        monkeypatch.setattr(settings, key, value)
    if handler:
        real = httpx.Client
        monkeypatch.setattr(text_generation.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    return settings


def response(draft, **changes):
    body = dict(id="response-fixture", model="fixture-pinned", status="completed", output=[{
        "type":"message", "role":"assistant", "status":"completed", "content":[{"type":"output_text", "text":json.dumps(draft)}]}],
        usage={"input_tokens":80,"output_tokens":40})
    body.update(changes)
    return httpx.Response(200, json=body)


def handler(calls, mode=None):
    def respond(req):
        body = json.loads(req.content)
        calls.append(body)
        assert req.url.path == "/v1/responses" and req.headers["Authorization"] == "Bearer private-secret"
        assert body["store"] is False and body["text"]["format"]["strict"] is True
        assert body["text"]["format"]["schema"]["additionalProperties"] is False
        source = json.loads(body["input"])["sources"][-1]
        evidence = dict(chunk_id=source["chunk_id"], block_id=source["block_id"], quote=source["text"][:100])
        draft = {"points":[{"text":"Nội dung chính của mục.","evidence":[evidence]}]}
        if mode == "unknown": evidence["block_id"] = "foreign-block"
        if mode == "quote": evidence["quote"] = "Câu này không nằm trong nguồn"
        if mode == "no_citation": draft["points"][0]["evidence"] = []
        if mode == "blank": draft["points"][0]["text"] = "   "
        if mode == "http": return httpx.Response(429, text="private-secret")
        if mode == "redirect": return httpx.Response(302, headers={"location":"https://elsewhere.example"})
        if mode == "timeout": raise httpx.ReadTimeout("private-secret")
        if mode == "large": return httpx.Response(200, content=b"s"*300000)
        if mode == "incomplete": return response(draft, status="incomplete")
        if mode == "refusal": return response(draft, output=[{"type":"message","status":"completed","role":"assistant",
                                                             "content":[{"type":"refusal","refusal":"no"}]}])
        if mode == "json": return httpx.Response(200, text="private-secret invalid json")
        return response(draft)
    return respond


async def prepared(client, db):
    doc, tree = await built(client, db)
    node = tree["nodes"][2]
    base = f"/documents/{doc.id}/tree/nodes/{node['id']}"
    chunks = (await client.post(base+"/chunks/build", json=request(tree))).json()
    payload = dict(**request(tree), expected_chunk_set_id=chunks["set_id"])
    return doc, tree, node, base, chunks, payload


@pytest.mark.anyio
async def test_summary_full_roundtrip_citations_and_idempotent_cache(client, db_session, monkeypatch):
    calls = []
    configure(monkeypatch, handler(calls))
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    assert (await client.get(base+"/summaries")).json()["status"] == "not_built"
    result = await client.post(base+"/summaries/build", json=payload)
    assert result.status_code == 200, result.text
    data = result.json()
    assert data["is_current"] and data["node_title"] == node["title"]
    assert data["requested_model"] == "fixture-text" and data["response_model"] == "fixture-pinned"
    assert data["source_chunk_ids"] == [c["id"] for c in chunks["chunks"]]
    citation = data["points"][0]["citations"][0]
    assert citation["quote"] == "Nội dung" and citation["quote_block_start"] == 0
    assert citation["block_id"] == tree["nodes"][-1]["block_ids"][0]
    assert (await client.post(base+"/summaries/build", json=payload)).json() == data
    assert len(calls) == 1
    assert (await client.get(base+"/summaries")).json()["summaries"] == [data]
    assert (await client.get(f"/documents/{doc.id}/summaries/{data['id']}")).json() == data
    assert "private-secret" not in json.dumps(data)


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["unknown","quote","no_citation","blank","http","redirect","timeout","large","incomplete","refusal","json"])
async def test_invalid_provider_results_never_saved_or_leak_secrets(client, db_session, monkeypatch, mode):
    calls = []
    configure(monkeypatch, handler(calls, mode))
    *_, base, chunks, payload = await prepared(client, db_session)
    result = await client.post(base+"/summaries/build", json=payload)
    assert result.status_code in {409,502}, result.text
    if mode == "http":
        assert "HTTP 429" in result.text
    assert "private-secret" not in result.text
    assert len(calls) == 1 and db_session.scalars(select(GeneratedFeature)).all() == []


@pytest.mark.anyio
async def test_missing_configuration_budget_and_stale_requests_do_not_call_provider(client, db_session, monkeypatch):
    calls = []
    settings = configure(monkeypatch, handler(calls))
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    for field in ("expected_source_fingerprint", "expected_tree_fingerprint", "expected_chunk_set_id"):
        bad = {**payload, field:"0"*64}
        assert (await client.post(base+"/summaries/build", json=bad)).status_code == 409
    monkeypatch.setattr(settings, "summary_enabled", False)
    assert not (await client.get(base+"/summaries")).json()["configured"]
    assert (await client.post(base+"/summaries/build", json=payload)).status_code == 503
    monkeypatch.setattr(settings, "summary_enabled", True)
    monkeypatch.setattr(settings, "summary_max_input_chars", 4)
    assert (await client.post(base+"/summaries/build", json=payload)).status_code == 409
    assert not calls


@pytest.mark.anyio
async def test_summary_history_survives_edit_rebuild_and_document_delete(client, db_session, monkeypatch):
    configure(monkeypatch, handler([]))
    db_session.connection().exec_driver_sql("PRAGMA foreign_keys=ON")
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    saved = (await client.post(base+"/summaries/build", json=payload)).json()
    original = deepcopy(db_session.get(GeneratedFeature, saved["id"]).content)
    updated = await client.patch(base, json={"title":"Tên mới", "parent_id":node["parent_id"],
        **{key:payload[key] for key in ("expected_source_fingerprint","expected_tree_fingerprint")}})
    assert updated.status_code == 200, updated.text
    history = (await client.get(base+"/summaries")).json()
    assert history["status"] == "stale" and not history["summaries"][0]["is_current"]
    block = db_session.get(Block, node["block_ids"][0])
    block.text = "1.1 Văn bản mới"
    db_session.commit()
    rebuild = await client.post(f"/documents/{doc.id}/tree/build", json={"discard_manual_edits":True})
    assert rebuild.status_code == 200, rebuild.text
    row = db_session.get(GeneratedFeature, saved["id"])
    assert row.node_id is None and row.content == original
    history = await client.get(f"/documents/{doc.id}/summaries/{saved['id']}")
    assert history.status_code == 200 and not history.json()["is_current"]
    assert history.json()["points"] == saved["points"]
    assert (await client.delete(f"/documents/{doc.id}")).status_code == 204
    assert db_session.scalars(select(GeneratedFeature)).all() == []


@pytest.mark.anyio
async def test_source_changes_during_generation_rejected_after_api_call(client, db_session, monkeypatch):
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    normal = handler([])
    def mutate(req):
        result = normal(req)
        block = db_session.get(Block, node["block_ids"][0])
        block.text = "1.1 Đổi nguồn trong lúc chờ"
        db_session.commit()
        return result
    configure(monkeypatch, mutate)
    result = await client.post(base+"/summaries/build", json=payload)
    assert result.status_code == 409
    assert db_session.scalars(select(GeneratedFeature)).all() == []


@pytest.mark.anyio
async def test_scope_corrupt_history_and_rollback(client, db_session, monkeypatch):
    configure(monkeypatch, handler([]))
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    def fail(_db, *_):
        if any(isinstance(row, GeneratedFeature) for row in _db.new): raise RuntimeError("Interrupted summary save")
    event.listen(db_session, "before_flush", fail)
    try:
        with pytest.raises(RuntimeError, match="Interrupted"):
            await client.post(base+"/summaries/build", json=payload)
    finally:
        event.remove(db_session, "before_flush", fail)
    assert db_session.scalars(select(GeneratedFeature)).all() == []
    saved = (await client.post(base+"/summaries/build", json=payload)).json()
    other, _ = await built(client, db_session)
    assert (await client.get(f"/documents/{other.id}/summaries/{saved['id']}")).status_code == 404
    row = db_session.get(GeneratedFeature, saved["id"])
    broken = deepcopy(row.content)
    broken["points"][0]["citations"][0]["quote"] = "Không nằm trong nguồn"
    row.content = broken
    db_session.commit()
    assert (await client.get(base+"/summaries")).status_code == 409
    assert (await client.get(f"/documents/{doc.id}/summaries/{saved['id']}")).status_code == 409
    result = await client.patch(base, json={"title":"Tên khác", "parent_id":node["parent_id"],
        **{key:payload[key] for key in ("expected_source_fingerprint","expected_tree_fingerprint")}})
    assert result.status_code == 409


@pytest.mark.anyio
async def test_same_node_admission_lock_rejects_duplicate_without_paid_call(client, db_session, monkeypatch):
    calls = []
    settings = configure(monkeypatch, handler(calls))
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    key = digest(doc.id+":"+node["id"]+":"+chunks["set_id"])
    with try_task_lock(settings._resolve_workspace_path(settings.worker_lock_dir) / "summaries", key) as acquired:
        assert acquired
        result = await client.post(base+"/summaries/build", json=payload)
        assert result.status_code == 409 and "đang được tóm tắt" in result.text
        assert not calls
    assert (await client.post(base+"/summaries/build", json=payload)).status_code == 200
    assert len(calls) == 1


@pytest.mark.anyio
async def test_missing_chunks_empty_node_and_foreign_node_do_not_call_provider(client, db_session, monkeypatch):
    calls = []
    configure(monkeypatch, handler(calls))
    doc, tree = await built(client, db_session)
    base = f"/documents/{doc.id}/tree/nodes/{tree['root_id']}"
    response = await client.post(base+"/summaries/build", json={**request(tree), "expected_chunk_set_id":"not-prepared"})
    assert response.status_code == 409
    other, _ = await built(client, db_session)
    response = await client.post(f"/documents/{other.id}/tree/nodes/{tree['root_id']}/summaries/build",
        json={**request(tree), "expected_chunk_set_id":"foreign"})
    assert response.status_code == 404
    for block in db_session.scalars(select(Block).where(Block.document_id == doc.id)).all():
        block.text = ""
    db_session.commit()
    tree = (await client.post(f"/documents/{doc.id}/tree/build", json={})).json()
    base = f"/documents/{doc.id}/tree/nodes/{tree['root_id']}"
    chunks = (await client.get(base+"/chunks")).json()
    response = await client.post(base+"/summaries/build", json={**request(tree), "expected_chunk_set_id":chunks["set_id"]})
    assert response.status_code == 409
    assert (await client.get(base+"/summaries")).json()["status"] == "empty"
    assert not calls


@pytest.mark.anyio
async def test_tree_changes_during_generation_do_not_publish_result(client, db_session, monkeypatch):
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    normal = handler([])
    def mutate(req):
        result = normal(req)
        from app.models.document_tree_node import DocumentTreeNode
        root = db_session.get(DocumentTreeNode, tree["root_id"])
        root.edit_revision += 1
        db_session.commit()
        return result
    configure(monkeypatch, mutate)
    assert (await client.post(base+"/summaries/build", json=payload)).status_code == 409
    assert db_session.scalars(select(GeneratedFeature)).all() == []


@pytest.mark.anyio
@pytest.mark.parametrize("field,value", [("expected_chunk_set_id",None), ("max_chars",True), ("unknown",True)])
async def test_invalid_summary_requests_are_rejected(client, db_session, monkeypatch, field, value):
    calls = []
    configure(monkeypatch, handler(calls))
    *_, base, chunks, payload = await prepared(client, db_session)
    if value is None: payload.pop(field)
    else: payload[field] = value
    assert (await client.post(base+"/summaries/build", json=payload)).status_code == 422
    assert not calls


def test_api_configuration_rejects_plaintext_and_embedded_credentials(monkeypatch):
    settings = configure(monkeypatch)
    for url in ("http://api.example/v1", "https://user:pass@api.example/v1", "https://api.example/v1?key=secret"):
        monkeypatch.setattr(settings, "summary_base_url", url)
        assert not text_generation.configured(settings)


def test_task_lock_releases_after_failure(tmp_path):
    key = "a"*64
    with pytest.raises(RuntimeError):
        with try_task_lock(tmp_path, key) as acquired:
            assert acquired
            raise RuntimeError("interrupted")
    with try_task_lock(tmp_path, key) as acquired:
        assert acquired


def test_openai_key_fallback_only_goes_to_official_endpoint(monkeypatch):
    from pydantic import SecretStr
    settings = configure(monkeypatch)
    monkeypatch.setattr(settings, "summary_api_key", None)
    monkeypatch.setattr(settings, "openai_api_key", SecretStr("general-openai-test-secret"))
    assert settings.summary_credential is None and not text_generation.configured(settings)
    monkeypatch.setattr(settings, "summary_base_url", "https://api.openai.com/v1")
    assert text_generation.configured(settings)
    assert settings.summary_credential.get_secret_value() == "general-openai-test-secret"
    monkeypatch.setattr(settings, "summary_api_key", SecretStr("summary-test-secret"))
    assert settings.summary_credential.get_secret_value() == "summary-test-secret"


def test_quote_location_tolerates_formatting_but_keeps_source_text():
    from app.services.node_summary import locate_quote
    source = "Mô hình  “KG-RAG” – được\nđề xuất cho lịch sử."
    start, end = locate_quote(source, 'mô hình "KG-RAG" - được đề xuất')
    assert source[start:end] == "Mô hình  “KG-RAG” – được\nđề xuất"
    start, end = locate_quote(source, "cho lịch sử...")
    assert source[start:end] == "cho lịch sử"
    assert locate_quote(source, "được đề xuất cho văn học") is None
    assert locate_quote(source, "...") is None


@pytest.mark.anyio
async def test_summary_of_too_little_text_is_refused_before_any_paid_call(client, db_session, monkeypatch):
    calls = []
    settings = configure(monkeypatch, handler(calls))
    monkeypatch.setattr(settings, "summary_min_source_chars", 10_000)
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    result = await client.post(base+"/summaries/build", json=payload)
    assert result.status_code == 409 and "không xem được hình" in result.json()["detail"]
    assert calls == []
