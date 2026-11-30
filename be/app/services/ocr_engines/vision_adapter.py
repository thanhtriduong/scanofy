import asyncio
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

from app.core.config import BE_ROOT, get_settings
from app.services.engine_readiness import unavailable_reason
from app.services.ocr_engines.base import OCRAdapter
from app.services.vision_normalizer import validate_vision_output


class VisionServiceAdapter(OCRAdapter):
    async def parse(self, file_path: Path) -> dict:
        return await asyncio.to_thread(self._parse_sync, file_path)

    def _parse_sync(self, source: Path) -> dict:
        reason = unavailable_reason(self.engine_name)
        if reason:
            raise RuntimeError(reason)
        settings = get_settings()
        root = settings.ocr_output_root / source.parent.name
        run = root / str(uuid4())
        run.mkdir(parents=True)
        command = [sys.executable, "-m", "app.commands.vision_worker", "--engine", self.engine_name,
                   "--input", str(source.resolve()), "--output", str(run)]
        with (run / "worker.log").open("w", encoding="utf-8") as log:
            try:
                result = subprocess.run(command, cwd=BE_ROOT, env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                                        stdout=log, stderr=subprocess.STDOUT, check=False, timeout=settings.vision_timeout_seconds)
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError(f"{self.engine_name} exceeded its document timeout.") from exc
        if result.returncode:
            # Worker writes a sanitized error separately; never expose headers or server body.
            error = run / "error.txt"
            detail = error.read_text(encoding="utf-8") if error.is_file() else "Worker failed; inspect local worker.log."
            raise RuntimeError(f"{self.engine_name}: {detail[:500]}")
        raw = json.loads((run / "vision.json").read_text(encoding="utf-8"))
        validate_vision_output(raw)
        raw["_scanofy"] = {"storage_kind": "ocr", "source_engine": self.engine_name,
            "source_version": raw["metadata"]["model"], "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
            "json_artifact": (run / "vision.json").relative_to(root).as_posix(),
            "markdown_artifact": (run / "markdown.md").relative_to(root).as_posix(),
            "artifacts": [{"path": p.relative_to(root).as_posix(), "size_bytes": p.stat().st_size}
                          for p in sorted(run.rglob("*")) if p.is_file() and p.name not in {"worker.log", "error.txt"}]}
        return {"engine": self.engine_name, "status": "completed", "raw_output": raw,
                "markdown_output": (run / "markdown.md").read_text(encoding="utf-8")}
