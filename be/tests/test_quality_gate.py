from copy import deepcopy

import pytest
from sqlalchemy import select

from app.commands.renormalize import renormalize
from app.core.config import get_settings
from app.models.block import Block
from app.models.document import Document
from app.models.document_job import DocumentJob
from app.models.ocr_output import OCROutput
from app.models.page import Page
from app.services.document_processing import DocumentProcessingService
from app.services.engine_orchestrator import EngineBinding, EngineOrchestrator, EngineRegistry, EngineSpec
from app.services.ocr_engines.base import OCRAdapter
from app.services.quality_gate import evaluate_quality
from tests.pdf_fixtures import write_pdf


def normalized(engine="paddleocr", text="Học tập", confidence=0.9, bbox=True):
    return {"source": engine, "status": "completed", "pages": [{"page_number": 1, "raw_text": text}],
            "blocks": [{"page_number": 1, "reading_order": 0, "block_type": "paragraph", "text": text,
                        "confidence": confidence, "bbox": [0.1, 0.1, 0.9, 0.9] if bbox else None,
                        "coordinate_system": "normalized_0_1" if bbox else None, "source_engine": engine,
                        "raw_json": {"original": True}, "spans": []}]}


@pytest.fixture(autouse=True)
def fixed_thresholds(monkeypatch):
    monkeypatch.setattr(get_settings(), "ocr_paddle_min_confidence", 0.5)
    monkeypatch.setattr(get_settings(), "ocr_paddle_max_low_confidence_ratio", 0.5)


def test_gate_uses_paddle_confidence_without_fabricated_quality():
    result = normalized(confidence=0.2)
    report = evaluate_quality(result, {})
    assert report["decision"] == "reject"
    block = result["blocks"][0]
    assert block["needs_review"] and "quality_score" not in block
    assert block["raw_json"]["original"]
    assert block["raw_json"]["_scanofy_quality"]["review_reasons"] == ["low_recognition_confidence"]


def test_minority_low_confidence_is_published_for_review_and_boundary_is_inclusive():
    result = normalized(confidence=0.2)
    for order in (1, 2):
        result["blocks"].append({**deepcopy(result["blocks"][0]), "reading_order": order, "confidence": 0.5})
    report = evaluate_quality(result, {})
    assert report["decision"] == "review"
    assert report["counts"] == {"confidence_blocks": 3, "low_confidence_blocks": 1}
    assert len(report["block_reviews"]) == 1


def test_threshold_can_disable_confidence_rejection(monkeypatch):
    monkeypatch.setattr(get_settings(), "ocr_paddle_min_confidence", 0)
    assert evaluate_quality(normalized(confidence=0), {})["decision"] == "accept"


def test_unknown_confidence_and_geometry_are_not_failure():
    result = normalized("vintern", confidence=None, bbox=False)
    report = evaluate_quality(result, {})
    assert report["decision"] == "review"
    assert report["counts"]["confidence_blocks"] == 0
    assert result["blocks"][0]["confidence"] is None
    assert result["blocks"][0]["bbox"] is None


@pytest.mark.parametrize("profile", [
    {"page_count": 2},
    {"pages": [{"page_number": 1, "has_useful_text": True}]},
    {"text_char_count": 40},
])
def test_gate_rejects_missing_pages_or_known_source_text(profile):
    result = normalized(text="")
    result["blocks"] = []
    assert evaluate_quality(result, profile)["decision"] == "reject"


def test_gate_catches_wrong_page_identity_with_equal_count():
    result = normalized()
    result["pages"][0]["page_number"] = 2
    result["blocks"][0]["page_number"] = 2
    assert evaluate_quality(result, {"page_count": 1})["decision"] == "reject"
    assert evaluate_quality(result, {"file_type": "png"})["decision"] == "reject"


def test_blank_page_and_unmeasured_image_are_not_rejected():
    result = normalized(text="")
    result["blocks"] = []
    assert evaluate_quality(result, {"pages": [{"page_number": 1, "text_char_count": 0, "image_count": 0}]})["decision"] == "accept"
    assert evaluate_quality(result, {"file_type": "png"})["decision"] == "review"


def test_disagreement_is_review_not_an_accuracy_score():
    result = normalized("vintern", confidence=None)
    report = evaluate_quality(result, {}, normalized(text="Học tạp"))
    assert report["decision"] == "review"
    assert result["blocks"][0]["needs_review"]
    assert "engine_text_disagreement" in report["block_reviews"][0]["reasons"]
    assert evaluate_quality(normalized(), {}, normalized(text="Học   tập"))["decision"] == "accept"


class QualityAdapter(OCRAdapter):
    def __init__(self, name, result, fail):
        self.engine_name, self.result, self.fail = name, result, fail

    async def parse(self, path):
        if self.fail:
            raise RuntimeError("Fixture failure")
        return {"engine": self.engine_name, "status": "completed", "raw_output": {"normalized": self.result}}


def pipeline_fixture(db, tmp_path, fallback=True, second_fail=False, second_low=False):
    source = tmp_path / "input.pdf"
    write_pdf(source)
    registry = EngineRegistry()
    for engine, result, fail in (
        ("paddleocr", normalized(confidence=0.2), False),
        ("vintern", normalized("vintern", text="Học tạp", confidence=None), second_fail),
    ):
        if second_low and engine == "vintern":
            result["pages"][0]["raw_text"] = ""
            result["blocks"] = []
        registry.register(EngineBinding(EngineSpec(engine, "ocr", ("pdf",)), QualityAdapter(engine, result, fail),
                                       lambda raw: None, lambda envelope: deepcopy(envelope["raw_output"]["normalized"])))
    document = Document(filename=source.name, file_type="pdf", storage_url=str(source), status="parsed")
    db.add(document)
    db.flush()
    old = OCROutput(document_id=document.id, engine="vintern", raw_output={"old": True})
    db.add(old)
    db.flush()
    document.router_decision = {"published_output_id": old.id, "quality_gate": {"decision": "review"}}
    db.add(Page(document_id=document.id, page_number=1, raw_text="old snapshot"))
    options = {"engine": "paddleocr", **({"fallback_engine": "vintern"} if fallback else {})}
    job = DocumentJob(document_id=document.id, status="queued", options=options)
    db.add(job)
    db.commit()
    service = DocumentProcessingService(db, EngineOrchestrator(registry))
    service.run_pipeline(document.id, job.id, source)
    return document, job, old


def test_quality_rejection_triggers_bounded_fallback_and_persists_audit(db_session, tmp_path):
    document, job, old = pipeline_fixture(db_session, tmp_path)
    assert document.status == "parsed"
    assert [a["status"] for a in job.attempts] == ["failed", "completed"]
    assert job.attempts[0]["quality_gate"]["decision"] == "reject"
    assert job.attempts[1]["quality_gate"]["compared_output_id"] == job.attempts[0]["output_id"]
    block = db_session.scalars(select(Block)).one()
    assert block.needs_review and block.quality_score is None
    assert "engine_text_disagreement" in block.raw_json["_scanofy_quality"]["review_reasons"]
    assert document.router_decision["published_output_id"] != old.id
    output = db_session.get(OCROutput, job.attempts[0]["output_id"])
    assert output.raw_output["_scanofy"]["quality_gate"]["decision"] == "reject"


@pytest.mark.parametrize("fallback,second_fail,second_low", [(False, False, False), (True, True, False), (True, False, True)])
def test_rejection_or_failed_fallback_preserves_published_snapshot(db_session, tmp_path, fallback, second_fail, second_low):
    document, job, old = pipeline_fixture(db_session, tmp_path, fallback, second_fail, second_low)
    assert document.status == job.status == "failed"
    assert document.router_decision["published_output_id"] == old.id
    assert document.router_decision["quality_gate"]["decision"] == "review"
    assert db_session.scalars(select(Page)).one().raw_text == "old snapshot"
    assert len(job.attempts) <= 2


def test_renormalize_cannot_publish_previously_rejected_output(db_session):
    document = Document(filename="test.pdf", file_type="pdf", storage_url="unused", status="failed")
    db_session.add(document)
    db_session.flush()
    raw = {"pages": [{"page_idx": 0, "blocks": []}], "_scanofy": {"quality_gate": {
        "version": "quality-v1", "decision": "reject", "block_reviews": [], "issues": []}}}
    db_session.add(OCROutput(document_id=document.id, engine="mineru", raw_output=raw))
    db_session.commit()
    with pytest.raises(ValueError, match="rejected"):
        renormalize(db_session, document.id, apply=True)
    assert document.status == "failed"
    assert not db_session.scalars(select(Page)).all()


@pytest.mark.anyio
async def test_published_review_survives_preview_threshold_changes_and_renormalize(client, db_session, tmp_path, monkeypatch):
    from app.services.engine_orchestrator import default_orchestrator
    from tests.test_paddleocr import raw_output
    source = tmp_path / "source.pdf"
    write_pdf(source)
    document = Document(filename=source.name, file_type="pdf", storage_url=str(source), status="uploaded")
    db_session.add(document)
    db_session.flush()
    job = DocumentJob(document_id=document.id, status="queued", options={"engine": "paddleocr", "fallback_engine": "vintern"})
    db_session.add(job)
    db_session.commit()
    monkeypatch.setattr("app.services.engine_readiness.unavailable_reason", lambda name: None)
    orchestrator = default_orchestrator()
    raw = raw_output()
    result = raw["pages"][0]["result"]
    result["rec_texts"] *= 3
    result["rec_polys"] *= 3
    result["rec_scores"] = [0.1, 0.95, 0.95]
    async def parse(path):
        return {"engine": "paddleocr", "status": "completed", "raw_output": raw}
    monkeypatch.setattr(orchestrator.registry.require("paddleocr").adapter, "parse", parse)
    # Run the sync background pipeline in a worker thread, as FastAPI does.
    import anyio
    service = DocumentProcessingService(db_session, orchestrator)
    await anyio.to_thread.run_sync(service.run_pipeline, document.id, job.id, source)
    assert document.status == "parsed" and len(job.attempts) == 1
    assert document.router_decision["quality_gate"]["decision"] == "review"
    monkeypatch.setattr(get_settings(), "ocr_paddle_min_confidence", 0)
    response = await client.get(f"/documents/{document.id}/preview")
    assert response.status_code == 200
    blocks = response.json()["blocks"]
    assert blocks[0]["needs_review"]
    assert blocks[0]["review_reasons"] == ["low_recognition_confidence"]
    assert not blocks[1]["needs_review"] and blocks[1]["review_reasons"] == []
    summary = renormalize(db_session, document.id, apply=True)
    assert summary["quality_gate"]["thresholds"]["paddle_min_confidence"] == 0.5
    persisted = (await client.get(f"/documents/{document.id}/blocks")).json()
    assert persisted[0]["needs_review"]
    assert persisted[0]["raw_json"]["_scanofy_quality"]["review_reasons"] == ["low_recognition_confidence"]
    history = (await client.get(f"/documents/{document.id}/jobs")).json()
    assert history[0]["attempts"][0]["quality_gate"]["decision"] == "review"
