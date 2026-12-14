"""Run MinerU on every fetched PDF exactly as the app does (same adapter, same normalizer), without touching the DB.

Usage (from ai/, with the backend venv): python -I -m heading_levels.parse DATASET_DIR
Sequential on purpose: MinerU runs on the CPU. Finished documents are skipped, so the run can be resumed.
"""
import asyncio
import json
import os
import sys
import time
from pathlib import Path

BE = Path(__file__).resolve().parents[2] / "be"


def main():
    dataset = Path(sys.argv[1]).resolve()
    # Keep MinerU's archives with the dataset, not in the app's storage. Must be set before the settings load.
    os.environ["MINERU_OUTPUT_DIR"] = str(dataset / "mineru")
    sys.path.insert(0, str(BE))
    from app.services.engine_orchestrator import default_orchestrator
    from app.services.ocr_engines.mineru_adapter import MinerUAdapter
    adapter, orchestrator = MinerUAdapter(), default_orchestrator()
    docs = sorted(p for p in (dataset / "docs").iterdir() if (p / "source.pdf").exists())
    for index, folder in enumerate(docs, 1):
        target = folder / "mineru.normalized.json"
        if target.exists():
            continue
        started = time.time()
        try:
            result = asyncio.run(adapter.parse(folder / "source.pdf"))
            normalized = orchestrator.normalize(result)
        except Exception as error:  # noqa: BLE001 - one bad document must not stop the batch
            (folder / "mineru.error.txt").write_text(str(error), encoding="utf-8")
            print(f"[{index}/{len(docs)}] {folder.name}: LỖI {error}", flush=True)
            continue
        normalized["_engine"] = {"name": "mineru", "seconds": round(time.time() - started, 1)}
        target.write_text(json.dumps(normalized, ensure_ascii=False, default=str), encoding="utf-8")
        print(f"[{index}/{len(docs)}] {folder.name}: {len(normalized['blocks'])} khối, {time.time() - started:.0f}s", flush=True)


if __name__ == "__main__":
    main()
