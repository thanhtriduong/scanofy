"""Opt-in real Chandra/Vintern model smoke against the configured endpoint."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import shutil
import time
from uuid import uuid4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=["chandra", "vintern"], required=True)
    parser.add_argument("--input", type=Path, required=True)
    args = parser.parse_args()
    if not args.input.is_file() or args.input.suffix.lower() not in {".pdf", ".jpg", ".jpeg", ".png", ".webp"}:
        parser.error("Provide an existing PDF/image file.")
    root = Path(__file__).resolve().parents[2] / "tmp" / f"vision-model-smoke-{uuid4()}"
    document = root / "input" / str(uuid4())
    document.mkdir(parents=True)
    source = document / f"original{args.input.suffix.lower()}"
    shutil.copyfile(args.input, source)
    os.environ["OCR_OUTPUT_DIR"] = str(root / "outputs")
    from app.services.engine_orchestrator import default_orchestrator
    orchestrator = default_orchestrator()
    plan = orchestrator.plan({"file_type": source.suffix.lstrip(".")}, args.engine)
    if plan.status != "ready":
        raise RuntimeError(plan.unavailable_reason)
    started = time.monotonic()
    result = asyncio.run(orchestrator.execute(plan, source))
    normalized = orchestrator.normalize(result)
    summary = {"engine": args.engine, "endpoint_kind": "configured_service_no_fixture",
        "model": result["raw_output"]["metadata"]["model"], "pages": len(normalized["pages"]),
        "blocks": len(normalized["blocks"]), "geometry": sum(bool(b["bbox"]) for b in normalized["blocks"]),
        "elapsed_seconds": round(time.monotonic() - started, 3), "root": str(root)}
    (root / "result.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
