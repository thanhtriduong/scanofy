"""Isolated HTTP smoke: real MinerU/PaddleOCR, fixture services for Chandra/Vintern.

This validates transport/orchestration, NOT quality or real inference of vision models.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from threading import Thread
import time
from uuid import uuid4

import httpx
from PIL import Image, ImageDraw, ImageFont
from tests.pdf_fixtures import write_pdf


class FixtureInference(BaseHTTPRequestHandler):
    fail_vintern = False

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"data": [{"id": "fixture-chandra"}, {"id": "fixture-vintern"}]}).encode())

    def log_message(self, *_args):
        pass

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert payload["messages"][0]["content"][0]["image_url"]["url"].startswith("data:image/png;base64,")
        model = payload["model"]
        if model == "fixture-vintern" and self.fail_vintern:
            self.send_response(503); self.end_headers(); return
        content = '<div data-label="Section-Header" data-bbox="50 50 900 200"><h1>SCANOFY</h1></div>' if model == "fixture-chandra" else "# SCANOFY\n\nVăn bản kiểm thử."
        result = {"model": model, "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": content}}]}
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(result).encode())


def main():
    root = Path(__file__).resolve().parents[2] / "tmp" / f"multi-engine-smoke-{uuid4()}"
    root.mkdir(parents=True)
    source_pdf, source_image = root / "lesson.pdf", root / "lesson.png"
    write_pdf(source_pdf)
    image = Image.new("RGB", (1000, 400), "white")
    ImageDraw.Draw(image).text((50, 80), "SCANOFY - Van ban kiem thu 12345", fill="black", font=ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 36))
    image.save(source_image)
    fixture = ThreadingHTTPServer(("127.0.0.1", 0), FixtureInference)
    Thread(target=fixture.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{fixture.server_port}/v1"
    os.environ.update(DATABASE_URL=f"sqlite:///{(root / 'smoke.db').as_posix()}", UPLOAD_DIR=str(root / "uploads"),
        OCR_OUTPUT_DIR=str(root / "outputs"), MINERU_OUTPUT_DIR=str(root / "mineru-outputs"),
        CHANDRA_ENABLED="true", CHANDRA_BASE_URL=base, CHANDRA_MODEL="fixture-chandra",
        VINTERN_ENABLED="true", VINTERN_BASE_URL=base, VINTERN_MODEL="fixture-vintern")
    from alembic import command
    from alembic.config import Config
    command.upgrade(Config("alembic.ini"), "head")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0)); port = listener.getsockname()[1]
    log = (root / "server.log").open("w", encoding="utf-8")
    process = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
                               env=os.environ.copy(), stdout=log, stderr=log)
    summary = {"root": str(root), "vision_inference": "fixture_only", "documents": []}
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=20) as client:
            for _ in range(40):
                try:
                    if client.get("/health").is_success: break
                except httpx.HTTPError: pass
                time.sleep(0.5)
            def wait_for(id, expected="parsed"):
                for _ in range(950):
                    status = client.get(f"/documents/{id}/status").json()
                    if status["status"] in {"parsed", "failed", "awaiting_ocr"}: break
                    time.sleep(1)
                if status["status"] != expected:
                    (root / "failure.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
                    raise RuntimeError(f"Unexpected processing outcome; diagnostics in {root}")
                return status
            for engine in ("mineru", "paddleocr", "chandra", "vintern"):
                source = source_pdf if engine == "mineru" else source_image
                response = client.post("/documents/upload", data={"engine": engine},
                    files={"file": (source.name, source.read_bytes(), "application/pdf" if engine == "mineru" else "image/png")})
                response.raise_for_status()
                id = response.json()["document"]["id"]
                status = wait_for(id)
                preview = client.get(f"/documents/{id}/preview").json()
                assert preview["source_engine"] == engine and preview["blocks"]
                if engine == "vintern":
                    assert all(b["bbox"] is None and b["confidence"] is None for b in preview["blocks"])
                else:
                    assert any(b["coordinate_system"] == "normalized_0_1" for b in preview["blocks"])
                output = client.get(f"/documents/{id}/ocr-output").json()[0]
                meta = output["raw_output"]["_scanofy"]
                assert client.get(f"/documents/{id}/outputs/{output['id']}/artifacts/{meta['markdown_artifact']}").is_success
                assert status["latest_job"]["attempts"][0]["status"] == "completed"
                summary["documents"].append({"engine": engine, "inference": "fixture" if engine in {"chandra", "vintern"} else "real", "blocks": len(preview["blocks"])})
                print(json.dumps(summary["documents"][-1]), flush=True)
            FixtureInference.fail_vintern = True
            response = client.post(f"/documents/{id}/reprocess", json={"engine": "vintern", "fallback_engine": "paddleocr"})
            response.raise_for_status()
            status = wait_for(id)
            assert [a["status"] for a in status["latest_job"]["attempts"]] == ["failed", "completed"]
            preview = client.get(f"/documents/{id}/preview").json()
            assert preview["source_engine"] == "paddleocr"
            published = preview["parse_run_id"]
            assert client.post(f"/documents/{id}/reprocess", json={"engine": "vintern"}).is_success
            wait_for(id, "failed")
            assert client.get(f"/documents/{id}/preview").json()["parse_run_id"] == published
            assert len(client.get(f"/documents/{id}/jobs").json()) == 3
            summary["fallback_and_failed_reprocess_preserve_snapshot"] = True
        (root / "result.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(json.dumps(summary), flush=True)
    finally:
        process.terminate(); process.wait(timeout=15); log.close()
        fixture.shutdown(); fixture.server_close()


if __name__ == "__main__":
    main()
