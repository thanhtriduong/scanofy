import json

import httpx
import pytest
from sqlalchemy import select

from app.models.generated_feature import GeneratedFeature
from tests.test_node_summary import configure, handler, prepared, response


@pytest.mark.anyio
async def test_answer_is_cited_from_the_section_and_never_stored(client, db_session, monkeypatch):
    calls = []
    configure(monkeypatch, handler(calls))
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    history = [{"question": "Câu trước?", "answer": "Trả lời trước."}]
    result = await client.post(base + "/ask", json={**payload, "question": "  Mục này nói gì?  ", "history": history})
    assert result.status_code == 200, result.text
    data = result.json()
    assert data["cited"] and data["question"] == "Mục này nói gì?" and data["node_title"] == node["title"]
    citation = data["points"][0]["citations"][0]
    assert citation["quote"] == "Nội dung" and citation["block_id"] == tree["nodes"][-1]["block_ids"][0]
    # Question, section title and earlier turns travel as data next to the sources.
    sent = json.loads(calls[0]["input"])
    assert sent["question"] == "Mục này nói gì?" and sent["section"] == node["title"] and sent["history"] == history
    assert calls[0]["text"]["format"]["name"] == "node_answer" and "kiến thức chung" in calls[0]["instructions"]
    assert db_session.scalars(select(GeneratedFeature)).all() == []
    assert "private-secret" not in result.text


@pytest.mark.anyio
async def test_general_knowledge_points_have_no_citation_and_bad_quotes_lose_theirs(client, db_session, monkeypatch):
    def provider(req):
        source = json.loads(json.loads(req.content)["input"])["sources"][-1]
        good = dict(chunk_id=source["chunk_id"], block_id=source["block_id"], quote=source["text"][:100])
        fake = dict(chunk_id=source["chunk_id"], block_id=source["block_id"], quote="Câu này không có trong nguồn")
        foreign = dict(chunk_id="nope", block_id="other-document", quote="Một câu bịa ra")
        return response({"points": [{"text": "Paris là thủ đô của Pháp.", "evidence": []},
                                     {"text": "Tài liệu nói về nội dung.", "evidence": [good, fake]},
                                     {"text": "Ý có nguồn giả.", "evidence": [foreign]}]})
    configure(monkeypatch, provider)
    *_, base, chunks, payload = await prepared(client, db_session)
    data = (await client.post(base + "/ask", json={**payload, "question": "Thủ đô của Pháp?"})).json()
    assert [len(p["citations"]) for p in data["points"]] == [0, 1, 0] and data["cited"]
    assert data["points"][0]["text"] == "Paris là thủ đô của Pháp."


@pytest.mark.anyio
@pytest.mark.parametrize("mode", ["blank", "http", "json"])
async def test_bad_answers_are_refused(client, db_session, monkeypatch, mode):
    calls = []
    configure(monkeypatch, handler(calls, mode))
    *_, base, chunks, payload = await prepared(client, db_session)
    result = await client.post(base + "/ask", json={**payload, "question": "Mục này nói gì?"})
    assert result.status_code in {409, 502} and "private-secret" not in result.text


@pytest.mark.anyio
async def test_stale_scope_and_blank_question_make_no_call(client, db_session, monkeypatch):
    calls = []
    configure(monkeypatch, handler(calls))
    *_, base, chunks, payload = await prepared(client, db_session)
    assert (await client.post(base + "/ask", json={**payload, "question": "   "})).status_code == 422
    assert (await client.post(base + "/ask", json={**payload, "expected_chunk_set_id": "0" * 64, "question": "Gì?"})).status_code == 409
    assert calls == []


@pytest.mark.anyio
async def test_review_cards_list_current_quizzes_and_flashcards_only(client, db_session, monkeypatch):
    from tests.test_node_learning import provider
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    current = {"kind": "multiple_choice"}
    configure(monkeypatch, lambda req: provider([], current["kind"])(req))
    for kind in ("multiple_choice", "flashcards", "essay"):
        current["kind"] = kind
        made = await client.post(base + "/learning/build", json={**payload, "kind": kind})
        assert made.status_code == 200, (kind, made.text)
    cards = (await client.get(f"/documents/{doc.id}/review-cards")).json()
    assert sorted(card["kind"] for card in cards) == ["flashcards", "multiple_choice"]
    assert all(card["is_current"] and card["items"] for card in cards)
    # A tree edit makes the sets stale: they leave the review deck instead of pointing at a changed source.
    edit = await client.patch(base, json=dict(title="Tên mới", parent_id=node["parent_id"],
        expected_source_fingerprint=tree["source_fingerprint"], expected_tree_fingerprint=tree["tree_fingerprint"]))
    assert edit.status_code == 200, edit.text
    assert (await client.get(f"/documents/{doc.id}/review-cards")).json() == []


@pytest.mark.anyio
async def test_little_text_section_reads_the_enclosing_section(client, db_session, monkeypatch):
    calls = []
    settings = configure(monkeypatch, handler(calls))
    doc, tree, node, base, chunks, payload = await prepared(client, db_session)
    own = sum(len(" ".join(c["text"].split())) for c in chunks["chunks"])
    monkeypatch.setattr(settings, "summary_min_source_chars", own + 1)
    result = await client.post(base + "/ask", json={**payload, "question": "Hình này nói gì?"})
    assert result.status_code == 200, result.text
    data = result.json()
    assert data["node_id"] == node["id"] and data["scope_node_id"] != node["id"]
    ancestors, parent = [], node["parent_id"]
    nodes = {n["id"]: n for n in tree["nodes"]}
    while parent:
        ancestors.append(parent); parent = nodes[parent]["parent_id"]
    assert data["scope_node_id"] in ancestors and data["scope_title"] == nodes[data["scope_node_id"]]["title"]
    sent = json.loads(calls[0]["input"])["sources"]
    assert sum(len(s["text"]) for s in sent) > own and data["points"][0]["citations"]
    # Nothing around has enough text: the section's own text is still sent and the tutor answers from it and general knowledge.
    monkeypatch.setattr(settings, "summary_min_source_chars", 10**6)
    again = await client.post(base + "/ask", json={**payload, "question": "Hình này nói gì?"})
    assert again.status_code == 200 and again.json()["scope_node_id"] == node["id"] and len(calls) == 2


@pytest.mark.anyio
@pytest.mark.parametrize("status,headers,message,expected", [
    (429, {"retry-after": "7"}, "Rate limit reached on tokens per minute (TPM): Limit 6000, Used 5200, Requested 1900. private-secret",
     "số token mỗi phút (HTTP 429, TPM) (hạn mức 6.000 token/phút, đã dùng 5.200, yêu cầu này cần 1.900). Thử lại sau khoảng 7 giây."),
    (429, {}, "Rate limit reached on tokens per day (TPD). Please try again in 12m30s. private-secret", "hết hạn mức trong ngày (HTTP 429, TPD). Thử lại sau khoảng 12 phút."),
    (413, {}, "Request too large for model on tokens per minute (TPM): Limit 6000, Requested 9500. private-secret",
     "lớn hơn hạn mức token mỗi phút của tài khoản AI (HTTP 413) (hạn mức 6.000 token/phút, yêu cầu này cần 9.500)."),
    (429, {}, "private-secret", "tần suất gọi (HTTP 429). Chờ một lát"),
])
async def test_rate_limits_say_which_limit_and_when(client, db_session, monkeypatch, status, headers, message, expected):
    configure(monkeypatch, lambda req: httpx.Response(status, headers=headers, json={"error": {"message": message}}))
    *_, base, chunks, payload = await prepared(client, db_session)
    result = await client.post(base + "/ask", json={**payload, "question": "Mục này nói gì?"})
    assert result.status_code == 502 and expected in result.json()["detail"], result.text
    assert "private-secret" not in result.text


@pytest.mark.anyio
async def test_chat_requests_stay_within_a_small_token_budget(client, db_session, monkeypatch):
    calls = []
    settings = configure(monkeypatch, handler(calls))
    *_, base, chunks, payload = await prepared(client, db_session)
    monkeypatch.setattr(settings, "answer_max_input_chars", 300)
    assert (await client.post(base + "/ask", json={**payload, "question": "Gì?"})).status_code == 200
    sent = json.loads(calls[0]["input"])["sources"]
    assert 0 < sum(len(s["text"]) for s in sent) <= 300
    assert calls[0]["max_output_tokens"] == settings.answer_max_output_tokens < settings.summary_max_output_tokens
    too_long = [{"question": "Câu?", "answer": "x" * 1001}]
    assert (await client.post(base + "/ask", json={**payload, "question": "Gì?", "history": too_long})).status_code == 422


@pytest.mark.anyio
@pytest.mark.parametrize("second", ["ok", "too_large"])
async def test_too_large_request_is_retried_once_with_a_reply_budget_that_fits(client, db_session, monkeypatch, second):
    calls = []
    ok = handler([])
    def provider(req):
        calls.append(json.loads(req.content)["max_output_tokens"])
        if len(calls) == 1 or second == "too_large":
            return httpx.Response(413, json={"error": {"message": "Request too large (TPM): Limit 6000, Requested 7000"}})
        return ok(req)
    settings = configure(monkeypatch, provider)
    monkeypatch.setattr(settings, "answer_max_output_tokens", 4000)
    *_, base, chunks, payload = await prepared(client, db_session)
    result = await client.post(base + "/ask", json={**payload, "question": "Mục này nói gì?"})
    # 7000 requested against 6000: the reply budget drops by the 1000 excess and a small margin, once.
    assert calls == [4000, 2744]
    assert result.status_code == (200 if second == "ok" else 502), result.text
    if second == "too_large":
        assert "hạn mức 6.000 token/phút" in result.json()["detail"]
