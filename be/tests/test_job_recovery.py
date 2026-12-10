from datetime import datetime, timedelta, timezone
from pathlib import Path
import subprocess
import sys
import time

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.models.document import Document
from app.models.document_job import DocumentJob
from app.models.ocr_output import OCROutput
from app.models.page import Page
from app.models.block import Block
from app.services import document_processing, job_recovery
from app.services.cpu_slots import cpu_slot, try_task_lock, try_cpu_idle


@pytest.fixture
def runtime(db_session, tmp_path, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "worker_lock_dir", tmp_path / "locks")
    monkeypatch.setattr(settings, "cpu_max_concurrent_jobs", 2)
    factory = sessionmaker(bind=db_session.get_bind(), autoflush=False)
    monkeypatch.setattr(job_recovery, "SessionLocal", factory)
    monkeypatch.setattr(document_processing, "SessionLocal", factory)
    return settings


def seed(db, tmp_path, status="running", old=True):
    source = tmp_path / "original.pdf"
    source.write_bytes(b"preserved original source")
    document = Document(filename="original.pdf", file_type="pdf", storage_url=str(source),
                        status="processing", router_decision={"published_output_id": "published-output"})
    db.add(document)
    db.flush()
    job = DocumentJob(document_id=document.id, status=status, current_step="paddleocr_parsing",
                      options={"engine": "paddleocr", "content_hint": "printed"},
                      attempts=[{"engine": "paddleocr", "status": "running"}],
                      created_at=datetime.now(timezone.utc) - timedelta(seconds=120 if old else 0))
    db.add(job)
    db.commit()
    return document, job


@pytest.mark.parametrize("status", ["running", "queued"])
def test_abandoned_job_becomes_retryable_without_touching_snapshot(runtime, db_session, tmp_path, status):
    document, job = seed(db_session, tmp_path, status)
    output = OCROutput(id="published-output", document_id=document.id, engine="paddleocr",
                       raw_output={"original": "raw"})
    page = Page(document_id=document.id, page_number=1, raw_text="published")
    db_session.add_all([output, page])
    db_session.flush()
    block = Block(document_id=document.id, page_id=page.id, page_number=1,
                  block_type="paragraph", text="original", corrected_text="correction",
                  bbox=[0.1, 0.1, 0.5, 0.5], reading_order=0)
    db_session.add(block)
    db_session.commit()
    assert job_recovery.recover_abandoned_jobs() == [job.id]
    db_session.expire_all()
    assert (job.status, job.current_step, document.status) == ("failed", "interrupted", "failed")
    assert job.finished_at and job.attempts[0]["status"] == "failed"
    assert document.router_decision == {"published_output_id": "published-output"}
    assert output.raw_output == {"original": "raw"}
    assert (block.text, block.corrected_text, block.bbox, page.raw_text) == (
        "original", "correction", [0.1, 0.1, 0.5, 0.5], "published")
    assert Path(document.storage_url).read_bytes() == b"preserved original source"
    assert job_recovery.recover_abandoned_jobs() == []


def test_recent_dispatch_is_not_abandoned_and_later_sweep_recovers(runtime, db_session, tmp_path):
    document, job = seed(db_session, tmp_path, "queued", old=False)
    assert job_recovery.recover_abandoned_jobs() == []
    job.created_at = datetime.now(timezone.utc) - timedelta(seconds=31)
    db_session.commit()
    assert job_recovery.recover_abandoned_jobs() == [job.id]


@pytest.mark.parametrize("status", ["queued", "running"])
def test_live_owner_in_other_process_is_preserved_until_process_death(runtime, db_session, tmp_path, status):
    document, job = seed(db_session, tmp_path, status)
    root = job_recovery.job_lock_root(runtime.worker_lock_dir)
    key = job_recovery.job_lock_key(job.id)
    signal = tmp_path / "owned"
    code = (
        "import sys; from pathlib import Path; from app.services.cpu_slots import try_task_lock\n"
        "with try_task_lock(Path(sys.argv[1]), sys.argv[2]) as owned:\n"
        " assert owned\n"
        " Path(sys.argv[3]).touch()\n"
        " sys.stdin.read()\n"
    )
    child = subprocess.Popen([sys.executable, "-c", code, str(root), key, str(signal)],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        deadline = time.monotonic() + 8
        while not signal.exists() and child.poll() is None and time.monotonic() < deadline:
            time.sleep(0.05)
        assert signal.exists()
        assert job_recovery.recover_abandoned_jobs() == []
        db_session.refresh(job)
        assert job.status == status
        child.terminate()
        child.wait(timeout=5)
        assert job_recovery.recover_abandoned_jobs() == [job.id]
    finally:
        if child.poll() is None:
            child.kill()
        child.communicate(timeout=5)


def test_legacy_worker_cpu_slot_blocks_recovery_and_partial_locks_are_released(runtime, db_session, tmp_path):
    document, job = seed(db_session, tmp_path)
    with cpu_slot(runtime.worker_lock_dir, 2):
        assert job_recovery.recover_abandoned_jobs() == []
        # A failed idle probe must release all slots it acquired.
        with cpu_slot(runtime.worker_lock_dir, 2):
            pass
    assert job_recovery.recover_abandoned_jobs() == [job.id]
    with try_cpu_idle(runtime.worker_lock_dir, 2) as idle:
        assert idle


def test_superseded_orphan_does_not_fail_newer_document_job(runtime, db_session, tmp_path):
    document, old = seed(db_session, tmp_path)
    newer = DocumentJob(document_id=document.id, status="queued", created_at=datetime.now(timezone.utc))
    db_session.add(newer)
    db_session.commit()
    assert job_recovery.recover_abandoned_jobs() == [old.id]
    db_session.expire_all()
    assert document.status == "processing" and newer.status == "queued"


@pytest.mark.parametrize("status", ["failed", "completed", "running"])
def test_late_duplicate_background_task_never_restarts_terminal_or_running_job(runtime, db_session, tmp_path, monkeypatch, status):
    document, job = seed(db_session, tmp_path, status)
    def unexpected(*args):
        pytest.fail("Duplicate task must not profile or infer")
    monkeypatch.setattr(document_processing.FileProfiler, "profile", unexpected)
    document_processing.run_document_processing(document.id, job.id, document.storage_url)
    db_session.refresh(job)
    assert job.status == status


def test_duplicate_delivery_while_owned_does_not_even_open_db(runtime, db_session, tmp_path, monkeypatch):
    document, job = seed(db_session, tmp_path)
    def unexpected():
        pytest.fail("A duplicate owner must not open a database session")
    monkeypatch.setattr(document_processing, "SessionLocal", unexpected)
    with try_task_lock(job_recovery.job_lock_root(runtime.worker_lock_dir), job_recovery.job_lock_key(job.id)) as owned:
        assert owned
        document_processing.run_document_processing(document.id, job.id, document.storage_url)


@pytest.mark.anyio
async def test_recovered_document_retry_keeps_options_and_prevents_second_retry(client, runtime, db_session, tmp_path, monkeypatch):
    document, job = seed(db_session, tmp_path)
    monkeypatch.setattr("app.api.v1.documents.validate_processing_options", lambda *args: None)
    assert job_recovery.recover_abandoned_jobs() == [job.id]
    response = await client.post(f"/documents/{document.id}/retry")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "uploaded" and body["latest_job"]["id"] != job.id
    assert body["latest_job"]["options"]["engine"] == "paddleocr"
    assert (await client.post(f"/documents/{document.id}/retry")).status_code == 409


@pytest.mark.anyio
async def test_lifespan_runs_startup_and_periodic_sweeps_and_stops(monkeypatch):
    import asyncio
    import app.main as main
    calls = []
    monkeypatch.setattr(main, "recover_abandoned_jobs", lambda: calls.append(1) or [])
    monkeypatch.setattr(main.settings, "job_recovery_interval_seconds", 0.02)
    async with main.lifespan(main.app):
        assert len(calls) == 1
        deadline = asyncio.get_running_loop().time() + 2
        while len(calls) < 2 and asyncio.get_running_loop().time() < deadline:
            await asyncio.sleep(0.01)
        assert len(calls) >= 2
    total = len(calls)
    await asyncio.sleep(0.05)
    assert len(calls) == total
