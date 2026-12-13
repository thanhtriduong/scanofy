import json

import httpx
import pytest
from sqlalchemy import select

from app.models.block import Block
from app.models.document import Document
from app.models.generated_feature import GeneratedFeature
from tests.test_node_summary import configure, response

LONG = ("Quang hợp là quá trình thực vật sử dụng năng lượng ánh sáng để tổng hợp chất hữu cơ "
        "từ carbon dioxide và nước, diễn ra chủ yếu ở lục lạp.")
SECOND = "Pha sáng diễn ra ở màng thylakoid và tạo ATP, NADPH cho pha tối."


def seed(db):
    doc = Document(filename="Quang hợp.pdf", file_type="pdf", storage_url="fixture.pdf", status="parsed")
    db.add(doc)
    db.flush()
    rows = [("heading", "1. Khái niệm"), ("paragraph", LONG), ("image", ""), ("paragraph", SECOND)]
    for index, (kind, text) in enumerate(rows):
        db.add(Block(document_id=doc.id, page_number=1, reading_order=index, block_type=kind, text=text))
    db.commit()
    return doc


def provider(calls, kind, mode=None):
    """`kind` may be a one-item list so a test can switch tasks without patching the client twice."""
    def respond(req):
        task = kind[0] if isinstance(kind, list) else kind
        body = json.loads(req.content)
        calls.append(body)
        sources = json.loads(body["input"])["sources"]
        evidence = lambda s: dict(chunk_id=s["chunk_id"], block_id=s["block_id"], quote=s["text"][:60])
        if mode == "foreign":
            sources = [{**sources[0], "text": "Câu này không nằm trong nguồn đã chọn"}]
        if task == "summary":
            return response({"points": [{"text": "Ý chính của đoạn.", "evidence": [evidence(s)]} for s in sources]})
        if task == "explanation":
            return response({"items": [dict(prompt="Khái niệm quang hợp", source_explanation="Quang hợp tạo chất hữu cơ.",
                formula_and_symbols="Nguồn không cung cấp công thức.", source_limits=["no_formula"],
                evidence=[evidence(sources[0])])]})
        return response({"items": [dict(prompt=f"Phần {i+1}", answer="Translated text.", options=[], correct_option=None,
            evidence=[evidence(s)]) for i, s in enumerate(sources)]})
    return respond


async def prepared(client, db):
    doc = seed(db)
    blocks = (await client.get(f"/documents/{doc.id}/preview")).json()["blocks"]
    listing = (await client.get(f"/documents/{doc.id}/selection-ai")).json()
    ids = {b["block_type"]: b["id"] for b in blocks}
    paragraphs = [b["id"] for b in blocks if b["block_type"] == "paragraph"]
    return doc, ids, paragraphs, listing["source_fingerprint"]


def body(ids, kind, fingerprint, **extra):
    return dict(block_ids=ids, kind=kind, expected_source_fingerprint=fingerprint, **extra)


@pytest.mark.anyio
async def test_summary_uses_only_the_selected_blocks_and_reopens_without_a_call(client, db_session, monkeypatch):
    calls = []
    configure(monkeypatch, provider(calls, "summary"))
    doc, ids, paragraphs, fp = await prepared(client, db_session)
    url = f"/documents/{doc.id}/selection-ai/build"
    first = await client.post(url, json=body(list(reversed(paragraphs)), "summary", fp))
    assert first.status_code == 200, first.text
    data = first.json()
    sent = json.loads(calls[0]["input"])["sources"]
    assert [s["block_id"] for s in sent] == paragraphs  # reading order, heading and image excluded
    assert data["block_ids"] == paragraphs and not data["cached"] and data["is_current"]
    assert {c["block_id"] for p in data["points"] for c in p["citations"]} == set(paragraphs)
    again = (await client.post(url, json=body(paragraphs, "summary", fp))).json()
    assert again["cached"] and again["id"] == data["id"] and len(calls) == 1
    listing = (await client.get(f"/documents/{doc.id}/selection-ai")).json()
    assert [r["id"] for r in listing["results"]] == [data["id"]] and listing["results"][0]["is_current"]
    row = db_session.get(GeneratedFeature, data["id"])
    assert row.node_id is None and row.feature_type == "selection_ai"


@pytest.mark.anyio
async def test_explanation_titles_from_source_and_translation_covers_every_block(client, db_session, monkeypatch):
    calls, task = [], ["explanation"]
    configure(monkeypatch, provider(calls, task))
    doc, ids, paragraphs, fp = await prepared(client, db_session)
    url = f"/documents/{doc.id}/selection-ai/build"
    data = (await client.post(url, json=body([paragraphs[0]], "explanation", fp))).json()
    assert data["title"] == "Khái niệm quang hợp" and data["points"][0]["text"].startswith("Theo nguồn:")
    task[0] = "translation"
    translated = await client.post(url, json=body(paragraphs, "translation", fp, target_language="en"))
    assert translated.status_code == 200, translated.text
    assert translated.json()["title"] == "Dịch sang tiếng Anh" and len(translated.json()["points"]) == 2


@pytest.mark.anyio
async def test_text_less_and_too_short_selections_are_refused_before_any_call(client, db_session, monkeypatch):
    calls = []
    configure(monkeypatch, provider(calls, "translation"))
    doc, ids, paragraphs, fp = await prepared(client, db_session)
    url = f"/documents/{doc.id}/selection-ai/build"
    image = await client.post(url, json=body([ids["image"]], "explanation", fp))
    assert image.status_code == 409 and "chưa xem được hình" in image.json()["detail"]
    heading = await client.post(url, json=body([ids["heading"]], "explanation", fp))
    assert heading.status_code == 409 and "chưa đủ" in heading.json()["detail"]
    assert calls == []
    # Translating a short heading is still useful.
    assert (await client.post(url, json=body([ids["heading"]], "translation", fp))).status_code == 200
    assert len(calls) == 1


@pytest.mark.anyio
async def test_stale_unknown_and_unverifiable_selections_save_nothing(client, db_session, monkeypatch):
    calls = []
    configure(monkeypatch, provider(calls, "summary", "foreign"))
    doc, ids, paragraphs, fp = await prepared(client, db_session)
    url = f"/documents/{doc.id}/selection-ai/build"
    assert (await client.post(url, json=body(paragraphs, "summary", "0" * 64))).status_code == 409
    assert (await client.post(url, json=body(["not-a-block"], "summary", fp))).status_code == 404
    bad = await client.post(url, json=body(paragraphs, "summary", fp))
    assert bad.status_code == 409 and "Trích dẫn" in bad.json()["detail"]
    assert db_session.scalars(select(GeneratedFeature).where(GeneratedFeature.document_id == doc.id)).all() == []


@pytest.mark.anyio
async def test_provider_failure_is_reported_and_not_saved(client, db_session, monkeypatch):
    calls = []
    configure(monkeypatch, lambda req: calls.append(1) or httpx.Response(429, text="private-secret"))
    doc, ids, paragraphs, fp = await prepared(client, db_session)
    failed = await client.post(f"/documents/{doc.id}/selection-ai/build", json=body(paragraphs, "summary", fp))
    assert failed.status_code == 502 and "private-secret" not in failed.text
    assert (await client.get(f"/documents/{doc.id}/selection-ai")).json()["results"] == []
