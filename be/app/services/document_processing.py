import asyncio
from uuid import uuid5, NAMESPACE_URL
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.document import Document
from app.models.document_job import DocumentJob
from app.models.ocr_output import OCROutput
from app.models.page import Page
from app.models.block import Block
from app.models.span import Span
from app.services.file_profiler import FileProfiler
from app.services.engine_orchestrator import EngineOrchestrator, default_orchestrator
from app.schemas.processing import ProcessingOptions
from app.core.config import get_settings
from app.services.cpu_slots import cpu_slot, try_task_lock
from app.services.job_recovery import job_lock_key, job_lock_root
from app.services.quality_gate import evaluate_quality


class DocumentProcessingService:
    def __init__(self, db: Session, orchestrator: EngineOrchestrator | None = None):
        self.db = db
        self.profiler = FileProfiler()
        self.orchestrator = orchestrator or default_orchestrator()

    def run_pipeline(self, document_id: str, job_id: str, file_path: Path) -> None:
        job = self.db.get(DocumentJob, job_id)
        document = self.db.get(Document, document_id)
        if job is None or document is None or job.document_id != document_id or job.status != "queued":
            return

        try:
            now = datetime.now(timezone.utc)
            job.status = "running"
            job.current_step = "profiling"
            job.started_at = now
            document.status = "processing"
            self.db.commit()

            profile = self.profiler.profile(file_path, document.file_type)
            document.profile = profile
            job.current_step = "routing"
            self.db.commit()

            options = ProcessingOptions.model_validate(job.options or {})
            plan = self.orchestrator.plan({**profile, "content_hint": options.content_hint},
                                          None if options.engine == "auto" else options.engine)
            previous_published = (document.router_decision or {}).get("published_output_id")
            previous_quality = (document.router_decision or {}).get("quality_gate")
            document.router_decision = {
                "engine": plan.engine, "reason": plan.reason, "fallback_engine": None,
                "plan": plan.to_dict(), "published_output_id": previous_published,
                "quality_gate": previous_quality,
            }
            job.attempts = []
            self.db.commit()

            candidates = [plan]
            previous_rejected = None
            if options.fallback_engine and options.fallback_engine != plan.engine:
                candidates.append(self.orchestrator.plan(profile, options.fallback_engine))
            for candidate in candidates:
                attempt = {"engine": candidate.engine, "plan": candidate.to_dict(),
                           "started_at": datetime.now(timezone.utc).isoformat(), "status": "running"}
                job.attempts = [*(job.attempts or []), attempt]
                job.current_step = f"{candidate.engine}_parsing"
                document.status = "processing"
                self.db.commit()
                if candidate.status != "ready":
                    self._finish_attempt(job, "unavailable", candidate.unavailable_reason or "Engine not registered.")
                    self.db.commit()
                    continue
                try:
                    ocr_result = self._run_async(self.orchestrator.execute(candidate, file_path))
                    raw = dict(ocr_result["raw_output"])
                    raw["_scanofy"] = {**raw.get("_scanofy", {}), "orchestration": {
                        "job_id": job.id, "attempt": len(job.attempts), "plan": candidate.to_dict()}}
                    ocr_result = {**ocr_result, "raw_output": raw}
                    ocr_output = OCROutput(document_id=document.id, engine=candidate.engine,
                        raw_output=raw, markdown_output=ocr_result.get("markdown_output"),
                        average_confidence=ocr_result.get("average_confidence"))
                    self.db.add(ocr_output)
                    self.db.flush()
                    job.attempts = [*job.attempts[:-1], {**job.attempts[-1], "output_id": ocr_output.id}]
                    job.current_step = "normalizing"
                    document.status = "normalizing"
                    self.db.commit()
                    normalized = self.orchestrator.normalize(ocr_result)
                    report = evaluate_quality(normalized, profile, previous_rejected)
                    if previous_rejected is not None:
                        report["compared_output_id"] = previous_rejected["output_id"]
                    ocr_output.raw_output = {**raw, "_scanofy": {**raw["_scanofy"], "quality_gate": report}}
                    job.attempts = [*job.attempts[:-1], {**job.attempts[-1], "quality_gate": report}]
                    self.db.commit()
                    if report["decision"] == "reject":
                        previous_rejected = {**normalized, "output_id": ocr_output.id}
                        codes = ", ".join(issue["code"] for issue in report["issues"] if issue["severity"] == "reject")
                        self._finish_attempt(job, "failed", f"Quality gate rejected output: {codes}.")
                        self.db.commit()
                        continue
                    measured_pages = {p["page_number"]: p for p in profile.get("pages", [])}
                    for page in normalized.get("pages", []):
                        if page["page_number"] in measured_pages:
                            page.update({key: measured_pages[page["page_number"]].get(key) for key in ("width", "height", "rotation")})
                    with self.db.begin_nested():
                        self._persist_normalized_output(document.id, normalized, ocr_output.id)
                    document.router_decision = {"engine": candidate.engine, "reason": candidate.reason,
                        "fallback_engine": options.fallback_engine, "plan": candidate.to_dict(),
                        "primary_engine": plan.engine, "published_output_id": ocr_output.id,
                        "quality_gate": report}
                    document.status = "parsed"
                    job.current_step = "parsed"
                    job.error_message = None
                    self._finish_attempt(job, "completed")
                    job.status = "completed"
                    job.finished_at = datetime.now(timezone.utc)
                    self.db.commit()
                    return
                except Exception as exc:
                    self.db.rollback()
                    self._finish_attempt(job, "failed", str(exc).strip() or type(exc).__name__)
                    self.db.commit()

            failures = [a for a in job.attempts or [] if a["status"] == "failed"]
            document.status = "failed" if failures else "awaiting_ocr"
            job.current_step = document.status
            job.error_message = (job.attempts or [{}])[-1].get("error_message")

            job.status = "failed" if failures else "completed"
            job.finished_at = datetime.now(timezone.utc)
            self.db.commit()

        except Exception as exc:
            self.db.rollback()
            job = self.db.get(DocumentJob, job_id)
            document = self.db.get(Document, document_id)
            if job is not None:
                job.status = "failed"
                job.error_message = str(exc).strip() or type(exc).__name__
                job.finished_at = datetime.now(timezone.utc)
            if document is not None:
                document.status = "failed"
            self.db.commit()

    @staticmethod
    def _finish_attempt(job, status, error=None):
        job.attempts = [*job.attempts[:-1], {**job.attempts[-1], "status": status,
            "finished_at": datetime.now(timezone.utc).isoformat(), "error_message": error[:2048] if error else None}]

    def _persist_normalized_output(self, document_id: str, normalized: dict, parse_run_id: str | None = None) -> None:
        # Replace the normalized snapshot in one transaction. Reuse source IDs
        # for unchanged page/order positions so repeat normalization is stable.
        existing_pages = {page.page_number: page for page in self.db.scalars(
            select(Page).where(Page.document_id == document_id)
        ).all()}
        existing_blocks = {(block.page_number, block.reading_order): block for block in self.db.scalars(
            select(Block).where(Block.document_id == document_id)
        ).all()}
        retained_pages = set()
        retained_blocks = set()
        for page_data in normalized.get("pages", []):
            page = existing_pages.get(page_data["page_number"]) or Page(
                document_id=document_id,
                page_number=page_data["page_number"],
                width=page_data.get("width"),
                height=page_data.get("height"),
                image_url=page_data.get("image_url"),
                raw_text=page_data.get("raw_text"),
            )
            for field in ("width", "height", "rotation", "image_url", "raw_text"):
                setattr(page, field, page_data.get(field))
            self.db.add(page)
            self.db.flush()
            retained_pages.add(page.page_number)

            for block_data in normalized.get("blocks", []):
                if block_data.get("page_number") != page.page_number:
                    continue
                key = (page.page_number, block_data.get("reading_order"))
                block = existing_blocks.get(key)
                if block is None:
                    block = Block(
                        document_id=document_id,
                        page_id=page.id,
                        page_number=block_data["page_number"],
                        block_type=block_data.get("block_type", "unknown"),
                        text=block_data.get("text"),
                        corrected_text=block_data.get("corrected_text"),
                        bbox=block_data.get("bbox"),
                        reading_order=block_data.get("reading_order"),
                        confidence=block_data.get("confidence"),
                        source_engine=block_data.get("source_engine"),
                        raw_json=block_data.get("raw_json"),
                    )
                else:
                    if block.text != block_data.get("text"):
                        block.corrected_text = None
                        block.correction_confidence = None
                    for field in ("block_type", "text", "bbox", "confidence", "source_engine", "raw_json"):
                        setattr(block, field, block_data.get(field))
                self.db.add(block)
                for field in ("is_handwritten", "quality_score", "coordinate_system", "heading_level"):
                    setattr(block, field, block_data.get(field))
                block.needs_review = block_data.get("needs_review", False)
                self.db.flush()
                previous = {span.reading_order: span for span in block.spans}
                retained_spans = []
                for index, span_data in enumerate(block_data.get("spans", [])):
                    span = previous.get(index) or Span(
                        id=str(uuid5(NAMESPACE_URL, f"scanofy:{block.id}:span:{index}")),
                        document_id=document_id, block_id=block.id,
                        page_number=block.page_number, reading_order=index,
                    )
                    span.parse_run_id = parse_run_id
                    for field in ("span_type", "text", "bbox", "coordinate_system", "confidence", "raw_json"):
                        setattr(span, field, span_data.get(field))
                    retained_spans.append(span)
                block.spans = retained_spans
                retained_blocks.add(key)
        for key, block in existing_blocks.items():
            if key not in retained_blocks:
                self.db.delete(block)
        self.db.flush()
        for number, page in existing_pages.items():
            if number not in retained_pages:
                self.db.delete(page)
        self.db.flush()

    def _run_async(self, coroutine):
        return asyncio.run(coroutine)


def run_document_processing(document_id: str, job_id: str, file_path: str) -> None:
    settings = get_settings()
    root = settings._resolve_workspace_path(settings.worker_lock_dir)
    # Ownership includes queue wait. Duplicated/stale BackgroundTasks must not
    # run inference twice; terminal status is checked again inside the lock.
    with try_task_lock(job_lock_root(root), job_lock_key(job_id)) as owned:
        if not owned:
            return
        # Waiting jobs remain queued and hold no database session/connection.
        with cpu_slot(root, settings.cpu_max_concurrent_jobs):
            db = SessionLocal()
            try:
                DocumentProcessingService(db).run_pipeline(document_id, job_id, Path(file_path))
            finally:
                db.close()
