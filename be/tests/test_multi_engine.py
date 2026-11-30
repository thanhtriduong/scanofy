import json
from pathlib import Path

import httpx
from PIL import Image
import pytest
from sqlalchemy import select

from app.commands import vision_worker
from app.core.config import get_settings
from app.models.document import Document
from app.models.document_job import DocumentJob
from app.models.ocr_output import OCROutput
from app.models.page import Page
from app.services.document_processing import DocumentProcessingService
from app.services.engine_orchestrator import EngineBinding, EngineOrchestrator, EngineRegistry, EngineSpec
from app.services.ocr_engines.base import OCRAdapter
from app.services.vision_normalizer import validate_vision_output, normalize_vision_output
from tests.pdf_fixtures import write_pdf


def vision_raw(engine="chandra"):
    return {"schema": "scanofy.vision.v1", "engine": engine, "metadata": {"model": "test-model"},
            "pages": [{"page_number": 1, "width": 200, "height": 100, "chunks": [
                {"text": "Thông báo", "type": "section_header", "heading_level": 1, "bbox": [0.1, 0.1, 0.9, 0.3]},
            ]}]}


def test_chandra_layout_parsing_keeps_unicode_geometry_and_heading():
    text = '<div data-label="Section-Header" data-bbox="100 100 900 300"><h1>Thông báo</h1></div><div data-label="Text" data-bbox="100 400 900 600"><p>Học tập</p></div>'
    chunks = vision_worker.parse_vision_text("chandra", text)
    raw = vision_raw()
    raw["pages"][0]["chunks"] = chunks
    normalized = normalize_vision_output({"engine": "chandra", "raw_output": raw})
    assert normalized["blocks"][0]["heading_level"] == 1
    assert normalized["blocks"][0]["block_type"] == "heading"
    assert normalized["blocks"][0]["bbox"] == [0.1, 0.1, 0.9, 0.3]
    assert normalized["blocks"][1]["text"] == "Học tập"
    assert "confidence" not in normalized["blocks"][0]


def test_vintern_text_has_no_fabricated_geometry_or_confidence():
    raw = vision_raw("vintern")
    result = normalize_vision_output({"engine": "vintern", "raw_output": raw})
    block = result["blocks"][0]
    assert block["bbox"] is None and block["needs_review"]
    chunks = vision_worker.parse_vision_text("vintern", "# Tiêu đề\n\nĐoạn tiếng Việt.")
    assert chunks[0]["type"] == "heading" and chunks[0]["heading_level"] == 1
    assert chunks[1]["text"] == "Đoạn tiếng Việt."


@pytest.mark.parametrize("finish,content", [("length", "partial"), ("stop", ""), ("content_filter", "blocked")])
def test_vision_worker_rejects_truncation_empty_and_filtered_output(tmp_path, monkeypatch, finish, content):
    image = tmp_path / "input.png"
    Image.new("RGB", (200, 100), "white").save(image)
    monkeypatch.setattr(get_settings(), "vintern_base_url", "http://fixture/v1")
    real_client = httpx.Client
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={
        "choices": [{"finish_reason": finish, "message": {"content": content}}],
    }))
    monkeypatch.setattr(vision_worker.httpx, "Client", lambda **kwargs: real_client(transport=transport, **kwargs))
    with pytest.raises(RuntimeError):
        vision_worker.run("vintern", image, tmp_path)


def test_vision_worker_protocol_writes_raw_and_artifacts(tmp_path, monkeypatch):
    image = tmp_path / "input.png"
    Image.new("RGB", (200, 100), "white").save(image)
    monkeypatch.setattr(get_settings(), "chandra_base_url", "http://fixture/v1")
    def respond(request):
        payload = json.loads(request.content)
        assert request.url.path == "/v1/chat/completions"
        assert payload["messages"][0]["content"][0]["image_url"]["url"].startswith("data:image/png;base64,")
        return httpx.Response(200, json={"model": "fixture", "choices": [{"finish_reason": "stop", "message": {
            "content": '<div data-label="Text" data-bbox="100 100 900 300">Tiếng Việt</div>'}}]})
    real_client = httpx.Client
    monkeypatch.setattr(vision_worker.httpx, "Client", lambda **kwargs: real_client(transport=httpx.MockTransport(respond), **kwargs))
    vision_worker.run("chandra", image, tmp_path)
    raw = json.loads((tmp_path / "vision.json").read_text(encoding="utf-8"))
    validate_vision_output(raw)
    assert raw["pages"][0]["chunks"][0]["text"] == "Tiếng Việt"
    assert (tmp_path / "page-0001.png").exists()


class FixtureAdapter(OCRAdapter):
    def __init__(self, name, fail=False):
        self.engine_name, self.fail = name, fail

    async def parse(self, file_path):
        if self.fail:
            raise RuntimeError("Fixture inference failed")
        return {"engine": self.engine_name, "status": "completed", "raw_output": vision_raw(self.engine_name)}


def fixture_orchestrator(primary_fail=True, normalize_fail=False):
    registry = EngineRegistry()
    for name, fail in (("chandra", primary_fail), ("vintern", False)):
        def normalize(result):
            if normalize_fail and result["engine"] == "chandra":
                raise ValueError("Fixture normalization failed")
            return normalize_vision_output(result)
        registry.register(EngineBinding(EngineSpec(name, "ocr", ("pdf",)), FixtureAdapter(name, fail), validate_vision_output, normalize))
    return EngineOrchestrator(registry)


@pytest.mark.parametrize("raw_saved", [False, True])
def test_bounded_fallback_records_attempts_and_publishes_only_success(db_session, tmp_path, raw_saved):
    source = tmp_path / "lesson.pdf"
    write_pdf(source)
    document = Document(filename=source.name, file_type="pdf", storage_url=str(source), status="uploaded")
    db_session.add(document)
    db_session.flush()
    job = DocumentJob(document_id=document.id, status="queued", options={"engine": "chandra", "fallback_engine": "vintern"})
    db_session.add(job)
    db_session.commit()
    service = DocumentProcessingService(db_session, fixture_orchestrator(primary_fail=not raw_saved, normalize_fail=raw_saved))
    service.run_pipeline(document.id, job.id, source)
    assert document.status == "parsed" and document.router_decision["engine"] == "vintern"
    assert [a["status"] for a in job.attempts] == ["failed", "completed"]
    assert len(job.attempts) == 2 and job.error_message is None
    outputs = db_session.scalars(select(OCROutput)).all()
    assert len(outputs) == (2 if raw_saved else 1)
    assert document.router_decision["published_output_id"] == job.attempts[-1]["output_id"]


@pytest.mark.anyio
async def test_manual_upload_validation_and_history(client, db_session, monkeypatch):
    monkeypatch.setattr("app.services.engine_readiness.find_spec", lambda _name: object())
    monkeypatch.setattr(get_settings(), "vintern_enabled", False)
    catalog = (await client.get("/documents/engines")).json()
    assert {e["name"] for e in catalog} == {"mineru", "paddleocr", "chandra", "vintern"}
    unavailable = await client.post("/documents/upload", data={"engine": "vintern"}, files={"file": ("test.png", b"image", "image/png")})
    assert unavailable.status_code == 409
    invalid = await client.post("/documents/upload", data={"engine": "wrong"}, files={"file": ("test.pdf", b"pdf", "application/pdf")})
    assert invalid.status_code == 422
    response = await client.post("/documents/upload", data={"engine": "paddleocr"}, files={"file": ("test.pdf", b"pdf", "application/pdf")})
    assert response.status_code == 201
    document_id = response.json()["document"]["id"]
    assert response.json()["job"]["options"]["engine"] == "paddleocr"
    history = (await client.get(f"/documents/{document_id}/jobs")).json()
    assert history[0]["options"]["engine"] == "paddleocr"
    assert (await client.post(f"/documents/{document_id}/reprocess", json={"engine": "auto"})).status_code == 409


@pytest.mark.anyio
async def test_reprocess_preserves_published_preview_and_ignores_failed_raw(client, db_session, tmp_path):
    source = tmp_path / "lesson.pdf"
    write_pdf(source)
    document = Document(filename=source.name, file_type="pdf", storage_url=str(source), status="parsed")
    db_session.add(document)
    db_session.flush()
    old = OCROutput(document_id=document.id, engine="chandra", raw_output=vision_raw())
    db_session.add(old)
    db_session.commit()
    response = await client.post(f"/documents/{document.id}/reprocess", json={"engine": "auto"})
    assert response.status_code == 200
    assert document.router_decision["published_output_id"] == old.id
    bad = OCROutput(document_id=document.id, engine="vintern", raw_output={"invalid": True})
    db_session.add(bad)
    db_session.commit()
    preview = await client.get(f"/documents/{document.id}/preview")
    assert preview.status_code == 200 and preview.json()["source_engine"] == "chandra"
    assert preview.json()["parse_run_id"] == old.id


def test_all_fail_preserves_old_published_rows(db_session, tmp_path):
    source = tmp_path / "lesson.pdf"
    write_pdf(source)
    document = Document(filename=source.name, file_type="pdf", storage_url=str(source), status="parsed")
    db_session.add(document)
    db_session.flush()
    old = OCROutput(document_id=document.id, engine="chandra", raw_output=vision_raw())
    db_session.add(old)
    db_session.flush()
    document.router_decision = {"published_output_id": old.id}
    db_session.add(Page(document_id=document.id, page_number=1, raw_text="previous snapshot"))
    job = DocumentJob(document_id=document.id, status="queued", options={"engine": "chandra"})
    db_session.add(job)
    db_session.commit()
    DocumentProcessingService(db_session, fixture_orchestrator()).run_pipeline(document.id, job.id, source)
    assert document.status == "failed" and job.status == "failed"
    assert document.router_decision["published_output_id"] == old.id
    assert db_session.scalars(select(Page)).one().raw_text == "previous snapshot"
    assert len(job.attempts) == 1 and job.attempts[0]["error_message"]
