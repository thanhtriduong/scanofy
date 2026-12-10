"""Conservative, single-host recovery; never re-run inference automatically.

Every background task owns its job lock before waiting for a CPU slot. The OS
releases ownership after process death. Recovery also requires all CPU slots to
be idle so a worker from before this protocol cannot be invalidated mid-run.
This is not a distributed lease or a durable queue.
"""
import hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select, desc

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.document import Document
from app.models.document_job import DocumentJob
from app.services.cpu_slots import try_task_lock, try_cpu_idle

ACTIVE_JOB_STATUSES = {"queued", "running"}
ACTIVE_DOCUMENT_STATUSES = {"uploaded", "queued", "processing", "normalizing"}
INTERRUPTED_MESSAGE = (
    "Phân tích bị gián đoạn do worker đã dừng. Bạn có thể thử lại; "
    "kết quả đã xuất bản được giữ nguyên."
)


def job_lock_key(job_id: str) -> str:
    # Separate databases may use the same lock root in development.
    return hashlib.sha256(f"ocr-job:{get_settings().database_url}:{job_id}".encode()).hexdigest()


def job_lock_root(root: Path) -> Path:
    return root / "jobs"


def recover_abandoned_jobs() -> list[str]:
    settings = get_settings()
    root = settings._resolve_workspace_path(settings.worker_lock_dir)
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=settings.job_recovery_queued_grace_seconds)
    # A committed upload may not have reached its BackgroundTask yet. Never
    # fail a fresh queued job in that dispatch window, even during startup.
    with SessionLocal() as db:
        ids = list(db.scalars(select(DocumentJob.id).where(
            DocumentJob.job_type == "process_document",
            (DocumentJob.status == "running") |
            ((DocumentJob.status == "queued") & (DocumentJob.created_at < cutoff)),
        )).all())
    recovered = []
    for job_id in ids:
        with try_task_lock(job_lock_root(root), job_lock_key(job_id)) as unowned:
            if not unowned:
                continue
            with try_cpu_idle(root, settings.cpu_max_concurrent_jobs) as idle:
                if not idle:
                    continue
                with SessionLocal() as db:
                    # Use the same document-row-first order as retry/reprocess.
                    candidate = db.get(DocumentJob, job_id)
                    if candidate is None:
                        continue
                    document = db.scalar(select(Document).where(
                        Document.id == candidate.document_id).with_for_update())
                    job = db.scalar(select(DocumentJob).where(
                        DocumentJob.id == job_id).execution_options(populate_existing=True).with_for_update())
                    if job is None or job.status not in ACTIVE_JOB_STATUSES:
                        continue
                    if job.status == "queued" and job.created_at.replace(tzinfo=timezone.utc) >= cutoff:
                        continue
                    now = datetime.now(timezone.utc)
                    job.status = "failed"
                    job.current_step = "interrupted"
                    job.error_message = INTERRUPTED_MESSAGE
                    job.finished_at = now
                    job.attempts = [
                        {**a, "status": "failed", "finished_at": now.isoformat(),
                         "error_message": INTERRUPTED_MESSAGE} if a.get("status") == "running" else a
                        for a in (job.attempts or [])
                    ]
                    latest_id = db.scalar(select(DocumentJob.id).where(
                        DocumentJob.document_id == job.document_id).order_by(
                        desc(DocumentJob.created_at), desc(DocumentJob.id)).limit(1))
                    if document is not None and latest_id == job.id and document.status in ACTIVE_DOCUMENT_STATUSES:
                        document.status = "failed"
                    # No writes to source, published output, pages, blocks,
                    # corrections, tree, or generated features.
                    db.commit()
                    recovered.append(job.id)
    return recovered
