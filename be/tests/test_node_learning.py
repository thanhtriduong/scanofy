import json

import httpx
import pytest
from sqlalchemy import select

from app.models.generated_feature import GeneratedFeature
from tests.test_node_summary import configure, prepared, response


KINDS = ["translation", "multiple_choice", "essay", "explanation", "flashcards"]


def provider(calls, kind, mode=None):
    def respond(req):
        payload = json.loads(req.content)
        calls.append(payload)
        sources = json.loads(payload["input"])["sources"]
        refs = sources if kind == "translation" else [sources[-1]] * (1 if kind == "explanation" else 3)
        items = []
        for i, source in enumerate(refs):
            answer = "Nội dung được giải thích từ nguồn."
            item = dict(prompt=f"Câu hỏi {i+1}", answer=answer,
                options=["Một", "Hai", "Ba", "Bốn"] if kind == "multiple_choice" else [],
                correct_option=1 if kind == "multiple_choice" else None,
                evidence=[dict(chunk_id=source["chunk_id"], block_id=source["block_id"], quote=source["text"][:100])])
            if kind == "essay":
                item = dict(prompt=item['prompt'],suggested_answer='Nội dung được giải thích từ nguồn.',
                    grading_criteria=['Nêu đúng nội dung nguồn.'],source_limits=['scope_only'],evidence=item['evidence'])
            elif kind == "explanation":
                item = dict(prompt=item['prompt'],source_explanation='Nội dung được giải thích từ nguồn.',
                    formula_and_symbols='Nguồn chưa nêu công thức.',source_limits=['no_formula'],evidence=item['evidence'])
            items.append(item)
        if mode == "quote": items[0]["evidence"][0]["quote"] = "Nguồn bịa không tồn tại"
        if mode == "foreign": items[0]["evidence"][0]["block_id"] = "other-document"
        if mode == "blank": items[0]["answer"] = "   "
        if mode == "unsourced" and kind == "explanation": items[0]["source_explanation"] = "Nguồn chưa nêu"
        if mode == "duplicate": items[0]["options"] = ["Một"] * 4
        if mode == "count": items.pop()
        if mode == "coverage": items = []
        if mode == "http": return httpx.Response(429, text="private-secret")
        return response({"items": items})
    return respond


@pytest.mark.anyio
@pytest.mark.parametrize("kind", KINDS)
async def test_learning_roundtrip_cache_citations_export_and_scope(client, db_session, monkeypatch, kind):
    calls = []
    configure(monkeypatch, provider(calls, kind))
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    assert (await client.get(base + "/learning")).json()["features"] == []
    result = await client.post(base + "/learning/build", json={**payload, "kind": kind})
    assert result.status_code == 200, result.text
    data = result.json()
    assert data["kind"] == kind and data["is_current"]
    assert data["points"][0]["citations"][0]["quote"]
    assert (await client.post(base + "/learning/build", json={**payload, "kind": kind})).json() == data
    if kind != "translation":
        assert (await client.post(base + "/learning/build", json={**payload, "kind":kind, "target_language":"vi"})).json() == data
    assert len(calls) == 1 and calls[0]["store"] is False
    if kind in {"multiple_choice", "essay", "flashcards"}:
        item_schema = calls[0]["text"]["format"]["schema"]["properties"]["items"]
        assert item_schema["minItems"] == item_schema["maxItems"] == 3
    assert (await client.get(base + "/learning")).json()["features"] == [data]
    assert (await client.get(f"/documents/{doc.id}/learning/{data['id']}")).json() == data
    exported = await client.get(f"/documents/{doc.id}/learning/{data['id']}/export")
    assert exported.status_code == 200 and "Trang" in exported.text and "Block" in exported.text
    assert "attachment" in exported.headers["content-disposition"]
    assert (await client.get(f"/documents/{doc.id}/learning/{data['id']}/export?format=json")).json() == data
    assert "private-secret" not in json.dumps(data)
    assert (await client.get(f"/documents/missing/learning/{data['id']}")).status_code == 404


@pytest.mark.anyio
@pytest.mark.parametrize("kind,mode", [("essay", "quote"), ("explanation", "foreign"), ("flashcards", "blank"),
    ("multiple_choice", "duplicate"), ("essay", "count"), ("translation", "coverage"), ("essay", "http")])
async def test_bad_learning_outputs_not_published(client, db_session, monkeypatch, kind, mode):
    configure(monkeypatch, provider([], kind, mode))
    *_, base, chunks, payload = await prepared(client, db_session)
    result = await client.post(base + "/learning/build", json={**payload, "kind": kind})
    assert result.status_code in {409, 502}, result.text
    assert "private-secret" not in result.text
    assert not db_session.scalars(select(GeneratedFeature)).all()


@pytest.mark.anyio
async def test_learning_stale_tokens_and_unconfigured_never_call_provider(client, db_session, monkeypatch):
    calls = []
    settings = configure(monkeypatch, provider(calls, "essay"))
    *_, base, chunks, payload = await prepared(client, db_session)
    for field in ["expected_source_fingerprint", "expected_tree_fingerprint", "expected_chunk_set_id"]:
        result = await client.post(base + "/learning/build", json={**payload, field: "0"*64, "kind": "essay"})
        assert result.status_code == 409
    monkeypatch.setattr(settings, "summary_enabled", False)
    assert (await client.post(base + "/learning/build", json={**payload, "kind": "essay"})).status_code == 503
    assert not calls


@pytest.mark.anyio
async def test_learning_history_survives_tree_edit_and_rebuild(client, db_session, monkeypatch):
    configure(monkeypatch, provider([], "essay"))
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    data = (await client.post(base + "/learning/build", json={**payload, "kind": "essay"})).json()
    edit = await client.patch(base, json=dict(title="Tên mới", parent_id=node["parent_id"],
        expected_source_fingerprint=tree["source_fingerprint"], expected_tree_fingerprint=tree["tree_fingerprint"]))
    assert edit.status_code == 200, edit.text
    history = (await client.get(f"/documents/{doc.id}/learning/{data['id']}")).json()
    assert not history["is_current"] and history["items"] == data["items"]
    from app.models.block import Block
    block = db_session.scalars(select(Block).where(Block.document_id == doc.id)).first()
    block.text += " nguồn thay đổi"
    db_session.commit()
    fresh = (await client.get(f"/documents/{doc.id}/tree")).json()
    rebuilt = await client.post(f"/documents/{doc.id}/tree/build", json={"expected_source_fingerprint": fresh["source_fingerprint"], "discard_manual_edits": True})
    assert rebuilt.status_code == 200, rebuilt.text
    assert not (await client.get(f"/documents/{doc.id}/learning/{data['id']}")).json()["is_current"]
    exported = await client.get(f"/documents/{doc.id}/learning/{data['id']}/export")
    assert "Phiên bản nguồn/cây cũ" in exported.text


@pytest.mark.anyio
async def test_selected_node_export_is_source_bound(client, db_session):
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    params = dict(expected_source_fingerprint=tree["source_fingerprint"], expected_tree_fingerprint=tree["tree_fingerprint"])
    data = (await client.get(base + "/export", params={**params, "format": "json"})).json()
    detail = (await client.get(base)).json()
    assert [b["block_id"] for b in data["blocks"]] == detail["source_block_ids"]
    assert all(b["page_number"] for b in data["blocks"])
    assert (await client.get(base + "/export", params={**params, "expected_tree_fingerprint": "0"*64})).status_code == 409


@pytest.mark.anyio
async def test_changed_source_during_remote_learning_call_never_publishes(client, db_session, monkeypatch):
    from app.models.block import Block
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    calls = []
    fake = provider(calls, "explanation")
    def race(req):
        block = db_session.scalars(select(Block).where(Block.document_id == doc.id)).first()
        block.text += " thay đổi trong lúc chờ"
        db_session.commit()
        return fake(req)
    configure(monkeypatch, race)
    result = await client.post(base + "/learning/build", json={**payload, "kind": "explanation"})
    assert result.status_code == 409 and len(calls) == 1
    assert not db_session.scalars(select(GeneratedFeature)).all()


@pytest.mark.anyio
async def test_corrupt_learning_cache_blocks_read_and_tree_edit(client, db_session, monkeypatch):
    configure(monkeypatch, provider([], "essay"))
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    data = (await client.post(base + "/learning/build", json={**payload, "kind": "essay"})).json()
    row = db_session.get(GeneratedFeature, data["id"])
    content = json.loads(json.dumps(row.content)); content["points"][0]["citations"][0]["quote"] = "Không có trong nguồn"
    row.content = content; db_session.commit()
    assert (await client.get(base + "/learning")).status_code == 409
    result = await client.patch(base, json=dict(title="Không được ghi", parent_id=node["parent_id"],
        expected_source_fingerprint=tree["source_fingerprint"], expected_tree_fingerprint=tree["tree_fingerprint"]))
    assert result.status_code == 409


@pytest.mark.anyio
async def test_summary_export_preserves_citations_and_serializes_datetime(client, db_session, monkeypatch):
    from tests.test_node_summary import handler
    configure(monkeypatch, handler([]))
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    data = (await client.post(base + "/summaries/build", json=payload)).json()
    endpoint = f"/documents/{doc.id}/summaries/{data['id']}/export"
    assert (await client.get(endpoint, params={"format":"json"})).json() == data
    markdown = await client.get(endpoint)
    assert markdown.status_code == 200 and data["points"][0]["citations"][0]["block_id"] in markdown.text


@pytest.mark.anyio
async def test_translation_retains_single_symbol_source_and_rejects_partial_coverage(client, db_session, monkeypatch):
    from app.models.block import Block
    from tests.test_hierarchy import seed
    from tests.test_node_chunks import request
    doc = seed(db_session)
    block = db_session.scalars(select(Block).where(Block.document_id == doc.id, Block.block_type == "paragraph")).one()
    block.text = "x"; db_session.commit()
    tree = (await client.post(f"/documents/{doc.id}/tree/build", json={})).json()
    base = f"/documents/{doc.id}/tree/nodes/{tree['root_id']}"
    chunks = (await client.post(base + "/chunks/build", json=request(tree))).json()
    payload = {**request(tree), "expected_chunk_set_id":chunks["set_id"], "kind":"translation"}
    calls = []
    real_client = httpx.Client
    fake = provider(calls, "translation")
    def partial(req):
        result = fake(req)
        body = result.json(); draft = json.loads(body["output"][0]["content"][0]["text"])
        draft["items"].pop()
        return response(draft)
    configure(monkeypatch, partial)
    assert (await client.post(base + "/learning/build", json=payload)).status_code == 409
    assert not db_session.scalars(select(GeneratedFeature)).all()
    # Restore the actual HTTP client before installing another MockTransport.
    from app.services import text_generation
    monkeypatch.setattr(text_generation.httpx, "Client", real_client)
    configure(monkeypatch, provider([], "translation"))
    data = await client.post(base + "/learning/build", json=payload)
    assert data.status_code == 200, data.text
    assert any(cite["quote"] == "x" for point in data.json()["points"] for cite in point["citations"])


@pytest.mark.anyio
@pytest.mark.parametrize("kind,field,value", [
    ("essay", "grading_criteria", None),
    ("essay", "grading_criteria", []),
    ("essay", "grading_criteria", ["   "]),
    ("essay", "suggested_answer", "   "),
    ("explanation", "source_explanation", "   "),
    ("explanation", "source_limits", "   "),
    ("explanation", "source_limits", ["ví dụ công thức từ kiến thức ngoài nguồn"]),
    ("explanation", "formula_and_symbols", None),
])
async def test_missing_rubric_or_limits_is_not_published(client, db_session, monkeypatch, kind, field, value):
    calls = []
    fake = provider(calls, kind)
    def invalid(request):
        body = fake(request).json()
        draft = json.loads(body["output"][0]["content"][0]["text"])
        if kind == 'explanation':
            draft['items'] = draft['items'][:1]
        for item in draft["items"]:
            if value is None:
                item.pop(field)
            else:
                item[field] = value
        return response(draft)
    configure(monkeypatch, invalid)
    *_, base, chunks, payload = await prepared(client, db_session)
    result = await client.post(base+"/learning/build", json={**payload,"kind":kind})
    assert result.status_code == 502 and "Chưa lưu" in result.text
    assert len(calls) == 1  # No automatic paid retry.
    assert not db_session.scalars(select(GeneratedFeature)).all()


@pytest.mark.parametrize("kind", KINDS)
def test_prompt_revision_changes_only_essay_explanation_cache(monkeypatch, kind):
    from app.schemas.node_learning import LearningBuildRequest
    from app.services.node_chunks import digest
    from app.services import node_learning
    settings = configure(monkeypatch)
    request = LearningBuildRequest(kind=kind, expected_source_fingerprint="a"*64,
        expected_tree_fingerprint="b"*64, expected_chunk_set_id="c")
    legacy = digest(json.dumps(["node-learning-v1",kind,request.target_language,request.item_count,
        settings.summary_base_url.rstrip('/'),settings.summary_model,8000]))  # results saved under the old 8000-token cap
    current = node_learning.policy(settings, request)
    assert (current != legacy) == (kind in {"essay","explanation"})
    # The output cap only bounds reply length: lowering it to fit a provider's minute budget keeps saved results current.
    monkeypatch.setattr(settings, "summary_max_output_tokens", 1000)
    assert node_learning.policy(settings, request) == current


@pytest.mark.anyio
@pytest.mark.parametrize("kind", ["essay", "explanation"])
async def test_legacy_policy_preserves_history_and_source_but_does_not_reuse_old_cache(client, db_session, monkeypatch, kind):
    from uuid import uuid5, NAMESPACE_URL
    from app.schemas.node_learning import LearningBuildRequest
    from app.services.node_chunks import digest
    calls = []
    settings = configure(monkeypatch, provider(calls, kind))
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    request = {**payload,"kind":kind}
    old = (await client.post(base+'/learning/build',json=request)).json()
    row = db_session.get(GeneratedFeature,old['id'])
    options = LearningBuildRequest(**request)
    legacy = digest(json.dumps(["node-learning-v1",kind,options.target_language,options.item_count,
        settings.summary_base_url.rstrip('/'),settings.summary_model,settings.summary_max_output_tokens]))
    content = json.loads(json.dumps(row.content))
    content['policy_fingerprint'] = legacy
    for item,point in zip(content['items'],content['points']):
        item['answer'] = point['text'] = 'Kết quả cũ vẫn được đọc và xuất.'
    row.id = str(uuid5(NAMESPACE_URL,chunks['set_id']+legacy)); old_id = row.id
    row.content = content; db_session.commit()
    legacy_read = await client.get(f'/documents/{doc.id}/learning/{old_id}')
    assert legacy_read.status_code == 200
    assert legacy_read.json()['is_current'] and not legacy_read.json()['is_policy_current']
    assert legacy_read.json()['items'][0]['answer'] == content['items'][0]['answer']
    assert (await client.get(f'/documents/{doc.id}/learning/{old_id}/export')).status_code == 200
    current = await client.post(base+'/learning/build',json=request)
    assert current.status_code == 200 and current.json()['id'] != old_id
    assert current.json()['is_current'] and current.json()['is_policy_current']
    assert len(calls) == 2
    assert (await client.post(base+'/learning/build',json=request)).json() == current.json()
    assert len(calls) == 2
    history = (await client.get(base+'/learning')).json()['features']
    assert len(history) == 2 and len(db_session.scalars(select(GeneratedFeature)).all()) == 2


@pytest.mark.anyio
@pytest.mark.parametrize("kind", ["explanation", "multiple_choice"])
async def test_too_little_source_text_is_refused_before_any_paid_call(client, db_session, monkeypatch, kind):
    calls = []
    settings = configure(monkeypatch, provider(calls, kind))
    monkeypatch.setattr(settings, "summary_min_source_chars", 10_000)
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    result = await client.post(base+'/learning/build', json={**payload, "kind": kind})
    assert result.status_code == 409 and "chưa đủ" in result.json()["detail"]
    assert calls == []


@pytest.mark.anyio
async def test_translation_of_a_short_passage_is_still_allowed(client, db_session, monkeypatch):
    calls = []
    settings = configure(monkeypatch, provider(calls, "translation"))
    monkeypatch.setattr(settings, "summary_min_source_chars", 10_000)
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    result = await client.post(base+'/learning/build', json={**payload, "kind": "translation"})
    assert result.status_code == 200, result.text
    assert len(calls) == 1


@pytest.mark.anyio
async def test_explanation_that_finds_nothing_in_the_source_is_not_saved(client, db_session, monkeypatch):
    calls = []
    configure(monkeypatch, provider(calls, "explanation", "unsourced"))
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    result = await client.post(base+'/learning/build', json={**payload, "kind": "explanation"})
    assert result.status_code == 409 and "không có nội dung để giải thích" in result.json()["detail"]
    assert (await client.get(base+'/learning')).json()["features"] == []
