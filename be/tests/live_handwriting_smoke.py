"""Real handwritten inputs + real Vintern service, isolated HTTP/SQLite smoke.

Tests user-declared handwritten/mixed routing, not handwriting detection or OCR accuracy.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from uuid import uuid4

import httpx


def verify_pipeline(status: dict, preview: dict, output: dict, history: list[dict], engine_reason: str) -> None:
    assert status["status"] == "parsed"
    assert status["router_decision"]["reason"] == engine_reason
    assert preview["source_engine"] == "vintern" and len(preview["pages"]) == 1
    assert preview["blocks"] and any((block["text"] or "").strip() for block in preview["blocks"])
    assert all(block["bbox"] is None and block["confidence"] is None and block["quality_score"] is None
               and block["needs_review"] for block in preview["blocks"])
    assert output["engine"] == "vintern" and output["raw_output"]["metadata"]["model_revision"]
    assert history[0]["status"] == "completed"
    assert [attempt["engine"] for attempt in history[0]["attempts"]] == ["vintern"]
    assert history[0]["options"]["content_hint"] in {"handwritten", "mixed"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", required=True, type=Path)
    parser.add_argument("--vintern-url", required=True, help="Loopback service origin, e.g. http://127.0.0.1:8012")
    parser.add_argument("--timeout", type=float, default=600)
    args = parser.parse_args()
    inputs = sorted(args.input_dir.resolve().glob("line-*.png"))
    if not 3 <= len(inputs) <= 5:
        parser.error("Provide 3–5 real line-*.png images, not generated text.")
    provenance_path = args.input_dir.resolve() / "provenance.json"
    source_info = json.loads(provenance_path.read_text(encoding="utf-8")) if provenance_path.is_file() else {"origin": "user_supplied_handwriting"}
    base = args.vintern_url.rstrip("/")
    with httpx.Client(timeout=10) as client:
        health = client.get(base + "/health")
        health.raise_for_status()
        service = health.json()
        if service.get("device") != "cpu" or not service.get("revision"):
            parser.error("Expected a real CPU Vintern service with revision metadata.")
    root = Path(__file__).resolve().parents[2] / "tmp" / f"handwriting-smoke-{uuid4()}"
    root.mkdir(parents=True)
    os.environ.update(DATABASE_URL=f"sqlite:///{(root / 'smoke.db').as_posix()}",
        UPLOAD_DIR=str(root / "uploads"), OCR_OUTPUT_DIR=str(root / "outputs"),
        MINERU_OUTPUT_DIR=str(root / "mineru"), WORKER_LOCK_DIR=str(root / "locks"),
        CHANDRA_ENABLED="true", CHANDRA_BASE_URL="", VINTERN_ENABLED="true",
        VINTERN_BASE_URL=base + "/v1", VINTERN_MODEL="vintern", PYTHONIOENCODING="utf-8")
    from alembic import command
    from alembic.config import Config
    command.upgrade(Config("alembic.ini"), "head")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    log = (root / "server.log").open("w", encoding="utf-8")
    process = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
                               env=os.environ.copy(), stdout=log, stderr=log)
    summary = {"real_model": True, "real_handwriting": True, "source": source_info.get("repository", "user_supplied_handwriting"),
               "input_provenance": source_info,
               "device": "cpu", "service": service, "recognition_accuracy": "not_benchmarked",
               "handwriting_detection": "user_hint_not_auto_detected", "cases": [], "root": str(root)}
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=20) as client:
            for _ in range(40):
                try:
                    if client.get("/health").is_success:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(0.5)
            def wait_for(document_id):
                deadline = time.monotonic() + args.timeout
                while time.monotonic() < deadline:
                    response = client.get(f"/documents/{document_id}/status")
                    response.raise_for_status()
                    current = response.json()
                    if current["status"] in {"parsed", "failed", "awaiting_ocr"}:
                        return current
                    time.sleep(1)
                raise TimeoutError("Handwriting job exceeded smoke timeout.")
            catalog = client.get("/documents/engines").json()
            assert not next(engine for engine in catalog if engine["name"] == "chandra")["available"]
            assert next(engine for engine in catalog if engine["name"] == "vintern")["available"]
            for index, source in enumerate(inputs):
                hint = "mixed" if index == 1 else "handwritten"
                started = time.monotonic()
                case = {"input": source.name, "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                        "engine_option": "auto", "content_hint": hint}
                document_id = None
                try:
                    response = client.post("/documents/upload", data={"engine": "auto", "content_hint": hint},
                        files={"file": (source.name, source.read_bytes(), "image/png")})
                    response.raise_for_status()
                    document_id = response.json()["document"]["id"]
                    status = wait_for(document_id)
                    case["status"] = status["status"]
                    if status["status"] != "parsed":
                        case["job"] = status.get("latest_job")
                        raise RuntimeError("Real model did not publish a result.")
                    preview = client.get(f"/documents/{document_id}/preview").json()
                    output = client.get(f"/documents/{document_id}/ocr-output").json()[0]
                    history = client.get(f"/documents/{document_id}/jobs").json()
                    verify_pipeline(status, preview, output, history, "chandra_unavailable_using_vintern")
                    meta = output["raw_output"]["_scanofy"]
                    assert client.get(f"/documents/{document_id}/file").is_success
                    for path in (meta["markdown_artifact"], meta["json_artifact"]):
                        assert client.get(f"/documents/{document_id}/outputs/{output['id']}/artifacts/{path}").is_success
                    assert len(client.get(f"/documents/{document_id}/pages").json()) == 1
                    assert client.get(f"/documents/{document_id}/blocks").json()
                    spans = client.get(f"/documents/{document_id}/spans").json()
                    assert spans and all(span["bbox"] is None for span in spans)
                    case.update(pipeline_pass=True, routing_reason=status["router_decision"]["reason"],
                                blocks=len(preview["blocks"]), spans=len(spans),
                                revision=output["raw_output"]["metadata"]["model_revision"],
                                text="\n".join(block["text"] or "" for block in preview["blocks"]))
                    if index == 0:
                        # Same saved image, manual choice: prove no second upload is needed.
                        response = client.post(f"/documents/{document_id}/reprocess", json={"engine": "vintern", "content_hint": "handwritten"})
                        response.raise_for_status()
                        repeated = wait_for(document_id)
                        preview_again = client.get(f"/documents/{document_id}/preview").json()
                        output_again = client.get(f"/documents/{document_id}/ocr-output").json()[0]
                        history_again = client.get(f"/documents/{document_id}/jobs").json()
                        verify_pipeline(repeated, preview_again, output_again, history_again, "manual_selection")
                        assert len(history_again) == 2 and preview_again["parse_run_id"] != preview["parse_run_id"]
                        case["reprocess_pass"] = True
                except Exception as exc:
                    case.update(pipeline_pass=False, error_type=type(exc).__name__)
                finally:
                    if document_id:
                        case["delete_pass"] = client.delete(f"/documents/{document_id}").status_code == 204
                        assert not (root / "uploads" / document_id).exists()
                        assert not (root / "outputs" / document_id).exists()
                    case["elapsed_seconds"] = round(time.monotonic() - started, 3)
                    summary["cases"].append(case)
                    (root / "result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
                    print(json.dumps({key: value for key, value in case.items() if key not in {"text", "job"}}, ensure_ascii=True), flush=True)
        summary["pipeline_pass"] = all(case["pipeline_pass"] and case.get("delete_pass") for case in summary["cases"])
        (root / "result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Report: {root / 'result.json'}", flush=True)
        raise SystemExit(0 if summary["pipeline_pass"] else 1)
    finally:
        process.terminate()
        process.wait(timeout=15)
        log.close()


if __name__ == "__main__":
    main()
