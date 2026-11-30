"""Real Vintern CPU -> isolated Scanofy HTTP upload, persistence and preview.

Requires the local service on port 8012; creates no inference fixture.
"""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from uuid import uuid4

import httpx
from PIL import Image, ImageDraw, ImageFont


def main():
    root = Path(__file__).resolve().parents[2] / "tmp" / f"vintern-cpu-api-smoke-{uuid4()}"
    root.mkdir(parents=True)
    source = root / "vietnamese.png"
    image = Image.new("RGB", (1000, 280), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 38)
    draw.text((50, 55), "SCANOFY", font=font, fill="black")
    draw.text((50, 135), "Tiếng Việt có dấu: học tập.", font=font, fill="black")
    image.save(source)
    health = httpx.get("http://127.0.0.1:8012/health", timeout=10)
    health.raise_for_status()
    os.environ.update(DATABASE_URL=f"sqlite:///{(root / 'smoke.db').as_posix()}", UPLOAD_DIR=str(root / "uploads"),
        OCR_OUTPUT_DIR=str(root / "outputs"), MINERU_OUTPUT_DIR=str(root / "mineru-outputs"),
        VINTERN_ENABLED="true", VINTERN_BASE_URL="http://127.0.0.1:8012/v1", VINTERN_MODEL="vintern")
    from alembic import command
    from alembic.config import Config
    command.upgrade(Config("alembic.ini"), "head")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0)); port = listener.getsockname()[1]
    log = (root / "server.log").open("w", encoding="utf-8")
    process = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
                               env=os.environ.copy(), stdout=log, stderr=log)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=20) as client:
            for _ in range(40):
                try:
                    if client.get("/health").is_success: break
                except httpx.HTTPError: pass
                time.sleep(0.5)
            started = time.monotonic()
            response = client.post("/documents/upload", data={"engine": "vintern"},
                                   files={"file": (source.name, source.read_bytes(), "image/png")})
            response.raise_for_status()
            id = response.json()["document"]["id"]
            assert client.get(f"/documents/{id}/file").is_success
            for _ in range(600):
                status = client.get(f"/documents/{id}/status").json()
                if status["status"] in {"parsed", "failed", "awaiting_ocr"}: break
                time.sleep(1)
            if status["status"] != "parsed":
                (root / "failure.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
                raise RuntimeError(f"CPU pipeline failed; diagnostics in {root}")
            preview = client.get(f"/documents/{id}/preview").json()
            assert preview["source_engine"] == "vintern" and preview["blocks"]
            assert all(block["bbox"] is None for block in preview["blocks"])
            text = "\n".join(block["text"] or "" for block in preview["blocks"])
            assert "SCANOFY" in text and "Tiếng Việt" in text
            output = client.get(f"/documents/{id}/ocr-output").json()[0]
            meta = output["raw_output"]["_scanofy"]
            assert client.get(f"/documents/{id}/outputs/{output['id']}/artifacts/{meta['markdown_artifact']}").is_success
            summary = {"real_model": True, "device": "cpu", "source": "synthetic two-line Vietnamese image",
                "status": status["status"], "engine": preview["source_engine"], "pages": len(preview["pages"]),
                "blocks": len(preview["blocks"]), "text": text, "revision": output["raw_output"]["metadata"].get("model_revision"),
                "elapsed_seconds": round(time.monotonic() - started, 3), "root": str(root)}
            (root / "result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
            print(json.dumps(summary, ensure_ascii=True), flush=True)
    finally:
        process.terminate(); process.wait(timeout=15); log.close()


if __name__ == "__main__":
    main()
