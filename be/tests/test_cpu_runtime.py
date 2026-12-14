from concurrent.futures import ThreadPoolExecutor
from threading import Event
import subprocess
import sys
import time

import httpx
import pytest
from pydantic import SecretStr

from app.core.config import get_settings
from app.services import engine_readiness
from app.services.cpu_slots import cpu_slot
from app.services.engine_orchestrator import default_orchestrator


def configure_service(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "vintern_enabled", True)
    monkeypatch.setattr(settings, "vintern_base_url", "http://fixture/v1")
    monkeypatch.setattr(settings, "vintern_model", "vintern")
    monkeypatch.setattr(settings, "vintern_api_key", SecretStr("private-test-key"))


def mock_service(monkeypatch, respond):
    real_client = httpx.Client
    monkeypatch.setattr(engine_readiness.httpx, "Client", lambda **kwargs: real_client(
        transport=httpx.MockTransport(respond), **kwargs))


def test_readiness_checks_served_model_and_passes_auth(monkeypatch):
    configure_service(monkeypatch)
    def respond(request):
        assert request.url.path == "/v1/models"
        assert request.headers["Authorization"] == "Bearer private-test-key"
        return httpx.Response(200, json={"data": [{"id": "vintern"}]})
    mock_service(monkeypatch, respond)
    assert engine_readiness.unavailable_reason("vintern") is None


@pytest.mark.parametrize("body", [{"data": [{"id": "other"}]}, {"data": None}, [], {}])
def test_readiness_rejects_invalid_or_mismatched_models(monkeypatch, body):
    configure_service(monkeypatch)
    mock_service(monkeypatch, lambda request: httpx.Response(200, json=body))
    assert engine_readiness.unavailable_reason("vintern")


@pytest.mark.parametrize("kind", ["timeout", "auth", "redirect", "invalid_json"])
def test_readiness_sanitizes_service_failures(monkeypatch, kind):
    configure_service(monkeypatch)
    def respond(request):
        if kind == "timeout":
            raise httpx.ConnectTimeout("private-test-key http://fixture", request=request)
        if kind == "invalid_json":
            return httpx.Response(200, text="private-test-key")
        return httpx.Response(401 if kind == "auth" else 302, text="private-test-key",
                              headers={"location": "http://other"})
    mock_service(monkeypatch, respond)
    reason = engine_readiness.unavailable_reason("vintern")
    assert reason and "private-test-key" not in reason and "http://" not in reason


@pytest.mark.parametrize("evidence", [{"content_hint": "handwritten"}, {"content_hint": "mixed"}, {"handwriting_score": 0.9}])
def test_unavailable_chandra_routes_to_ready_vintern_only_in_auto(monkeypatch, evidence):
    monkeypatch.setattr(engine_readiness, "unavailable_reason", lambda name: "offline" if name == "chandra" else None)
    orchestrator = default_orchestrator()
    profile = {"file_type": "png", **evidence}
    plan = orchestrator.plan(profile)
    assert (plan.engine, plan.status, plan.reason) == ("vintern", "ready", "chandra_unavailable_using_vintern")
    assert orchestrator.plan(profile, "chandra").status == "awaiting_engine"
    assert orchestrator.plan(profile, "paddleocr").engine == "paddleocr"
    monkeypatch.setattr(engine_readiness, "unavailable_reason", lambda name: "offline")
    assert default_orchestrator().plan(profile).status == "awaiting_engine"


def test_ready_chandra_and_docx_keep_primary_routing(monkeypatch):
    monkeypatch.setattr(engine_readiness, "unavailable_reason", lambda name: None)
    orchestrator = default_orchestrator()
    assert orchestrator.plan({"file_type": "png", "content_hint": "handwritten"}).engine == "chandra"
    assert orchestrator.plan({"file_type": "docx", "content_hint": "mixed"}).engine == "mineru"


@pytest.mark.anyio
async def test_offline_manual_upload_is_rejected_before_storage(client, monkeypatch):
    configure_service(monkeypatch)
    mock_service(monkeypatch, lambda request: httpx.Response(503))
    response = await client.post("/documents/upload", data={"engine": "vintern"},
                                 files={"file": ("test.png", b"image", "image/png")})
    assert response.status_code == 409
    root = get_settings().upload_root
    assert not root.exists() or not list(root.iterdir())
    catalog = (await client.get("/documents/engines")).json()
    assert not next(item for item in catalog if item["name"] == "vintern")["available"]


def test_cpu_slot_waits_and_releases_after_failure(tmp_path):
    attempted, acquired = Event(), Event()
    def waiting_job():
        attempted.set()
        with cpu_slot(tmp_path, 1):
            acquired.set()
    with ThreadPoolExecutor(max_workers=1) as pool:
        with pytest.raises(RuntimeError, match="inference"):
            with cpu_slot(tmp_path, 1):
                future = pool.submit(waiting_job)
                assert attempted.wait(2)
                assert not acquired.wait(0.2)
                raise RuntimeError("inference failed")
        future.result(timeout=3)
    assert acquired.is_set()


def test_cpu_slots_allow_configured_parallelism(tmp_path):
    with cpu_slot(tmp_path, 2):
        with cpu_slot(tmp_path, 2):
            pass


def test_cpu_slot_is_shared_between_processes_and_released_on_exit(tmp_path):
    signal = tmp_path / "locked"
    script = (
        "from pathlib import Path; import sys; "
        "from app.services.cpu_slots import cpu_slot; "
        "root=Path(sys.argv[1]); "
        "\nwith cpu_slot(root, 1):\n"
        "    (root / 'locked').touch()\n"
        "    sys.stdin.read()\n"
    )
    process = subprocess.Popen([sys.executable, "-c", script, str(tmp_path)], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        deadline = time.monotonic() + 5
        while not signal.exists() and process.poll() is None and time.monotonic() < deadline:
            time.sleep(0.05)
        assert signal.exists(), "Child process did not acquire the CPU slot."
        acquired = Event()
        def waiting_job():
            with cpu_slot(tmp_path, 1):
                acquired.set()
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(waiting_job)
            try:
                assert not acquired.wait(0.2)
            finally:
                process.terminate()
                process.wait(timeout=5)
            future.result(timeout=3)
        assert acquired.is_set()
    finally:
        if process.poll() is None:
            process.kill()
        process.communicate(timeout=5)


def test_background_job_waits_before_opening_database(tmp_path, monkeypatch):
    from app.services import document_processing
    settings = get_settings()
    monkeypatch.setattr(settings, "worker_lock_dir", tmp_path)
    monkeypatch.setattr(settings, "cpu_max_concurrent_jobs", 1)
    connected, finished = Event(), Event()
    class FakeSession:
        def close(self):
            finished.set()
    monkeypatch.setattr(document_processing, "SessionLocal", lambda: (connected.set() or FakeSession()))
    monkeypatch.setattr(document_processing.DocumentProcessingService, "run_pipeline", lambda *args: None)
    with ThreadPoolExecutor(max_workers=1) as pool:
        with cpu_slot(tmp_path, 1):
            future = pool.submit(document_processing.run_document_processing, "document", "job", "input.pdf")
            assert not connected.wait(0.2)
        future.result(timeout=3)
    assert connected.is_set() and finished.is_set()


@pytest.mark.parametrize("profile", [{"file_type": "png"}, {"file_type": "pdf", "scan_score": 1, "text_layer_ratio": 0}])
def test_photos_and_scans_go_to_mineru_and_fall_back_to_paddleocr_only_in_auto(monkeypatch, profile):
    monkeypatch.setattr(engine_readiness, "unavailable_reason", lambda name: None)
    assert default_orchestrator().plan(profile).engine == "mineru"
    monkeypatch.setattr(engine_readiness, "unavailable_reason", lambda name: "offline" if name == "mineru" else None)
    plan = default_orchestrator().plan(profile)
    assert (plan.engine, plan.status, plan.reason) == ("paddleocr", "ready", "mineru_unavailable_using_paddleocr")
    # Asked for by name, MinerU is never swapped silently.
    assert default_orchestrator().plan(profile, "mineru").status == "awaiting_engine"


def test_digital_pdf_does_not_fall_back_to_paddleocr(monkeypatch):
    monkeypatch.setattr(engine_readiness, "unavailable_reason", lambda name: "offline" if name == "mineru" else None)
    plan = default_orchestrator().plan({"file_type": "pdf", "text_layer_ratio": 1, "scan_score": 0})
    assert (plan.engine, plan.status) == ("mineru", "awaiting_engine")
