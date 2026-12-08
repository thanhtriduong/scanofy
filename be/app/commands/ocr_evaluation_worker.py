"""One isolated evaluation trial; never connect to the application database."""
import argparse
import asyncio
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import time
import traceback


def failure_diagnostics(output: Path) -> list[dict]:
    records = []
    for path in sorted((output / "artifacts" / "ocr").glob("*/*/page-*-diagnostic.json")):
        if path.stat().st_size > 1024 * 1024:
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            records.append({"artifact": path.relative_to(output).as_posix(), **{key: data.get(key)
                for key in ("version", "page_number", "code", "http_status", "finish_reason", "usage",
                            "response_text_chars", "stored_text_chars", "partial_text_truncated", "transport")}})
        except (OSError, ValueError, AttributeError):
            continue
    return records


def recognized_pages(normalized: dict) -> list[dict]:
    pages = []
    for page in normalized["pages"]:
        blocks = sorted((block for block in normalized["blocks"] if block["page_number"] == page["page_number"]),
                        key=lambda block: block["reading_order"])
        text = "\n".join(block.get("text") or "" for block in blocks)
        pages.append({"page_number": page["page_number"], "text": text if text.strip() else page.get("raw_text") or ""})
    return pages


def run_trial(engine: str, source: Path, output: Path, expected_pages: int) -> dict:
    # Import only after the CLI has installed isolated artifact roots in env.
    from app.core.config import get_settings
    from app.services.cpu_slots import cpu_slot
    from app.services.engine_orchestrator import default_orchestrator
    from app.services.file_profiler import FileProfiler
    from app.services.quality_gate import evaluate_quality
    settings = get_settings()
    config_fields = {
        "mineru": ["mineru_ocr_mode", "mineru_timeout_seconds"],
        "paddleocr": ["paddleocr_lang", "paddleocr_render_dpi", "paddleocr_timeout_seconds", "paddleocr_deskew_enabled"],
        "vintern": ["vintern_model", "vintern_prompt_profile", "vision_render_dpi", "vision_max_tokens", "vision_timeout_seconds"],
        "chandra": ["chandra_model", "vision_render_dpi", "vision_max_tokens", "vision_timeout_seconds"],
    }
    for name in ("vintern", "chandra"):
        config_fields[name].extend(["vision_max_image_bytes", "vision_max_request_bytes", "vision_min_image_long_edge",
                                   "vision_max_response_bytes", "vision_diagnostic_text_chars"])
    packages = {}
    for name in ("mineru", "paddleocr", "paddlepaddle", "torch", "transformers", "Pillow"):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    record = {"engine": engine, "phase": "waiting_cpu_slot", "pages": [],
              "config": {field: getattr(settings, field) for field in config_fields[engine]}, "packages": packages}
    started = time.perf_counter()
    try:
        with cpu_slot(settings._resolve_workspace_path(settings.worker_lock_dir), settings.cpu_max_concurrent_jobs):
            record["slot_wait_seconds"] = time.perf_counter() - started
            orchestrator = default_orchestrator()
            record["phase"] = "planning"
            spec = orchestrator.registry.require(engine).spec
            file_type = source.suffix.lower().lstrip(".")
            if file_type not in spec.input_types:
                return {**record, "status": "unsupported_input"}
            plan = orchestrator.plan({"file_type": file_type}, engine)
            if plan.status != "ready":
                return {**record, "status": "unavailable", "error": plan.unavailable_reason}
            record["phase"] = "profiling"
            profile = FileProfiler().profile(source, file_type)
            if profile.get("page_count") is not None and profile["page_count"] != expected_pages:
                return {**record, "status": "invalid_ground_truth", "error": "Ground truth does not cover every source page."}
            record["phase"] = "inference"
            adapter_started = time.perf_counter()
            try:
                result = asyncio.run(orchestrator.execute(plan, source))
            finally:
                record["adapter_seconds"] = time.perf_counter() - adapter_started
            raw = result["raw_output"]
            (output / "raw_output.json").write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
            record["phase"] = "normalizing"
            normalized = orchestrator.normalize(result)
            # Report gate outcomes, but never filter poor outputs or run fallback.
            record["quality_gate"] = evaluate_quality(normalized, profile)
            (output / "normalized.json").write_text(json.dumps(normalized, ensure_ascii=False, indent=2), encoding="utf-8")
            metadata, scanofy = raw.get("metadata", {}), raw.get("_scanofy", {})
            record["model"] = {"source_version": scanofy.get("source_version"), "model": metadata.get("model"),
                "model_revision": metadata.get("model_revision"), "device": metadata.get("device"),
                "prompt_version": metadata.get("prompt_version"),
                "page_inference": [{key: page.get("inference_metadata", {}).get(key)
                                    for key in ("revision", "device", "patches", "elapsed_seconds")}
                                   for page in raw.get("pages", []) if isinstance(page.get("inference_metadata"), dict)]}
            record["deskew"] = [page.get("preprocessing") for page in raw.get("pages", []) if page.get("preprocessing")]
            record["transport"] = [page["transport"] for page in raw.get("pages", []) if page.get("transport")]
            record["token_usage"] = [page["usage"] for page in raw.get("pages", []) if page.get("usage")]
            return {**record, "phase": "completed", "status": "completed", "pages": recognized_pages(normalized)}
    except Exception as exc:
        traceback.print_exc()  # Local trial log only; reports never copy exception bodies.
        message = str(exc).lower()
        timed_out = "timed out" in message or "timeout" in message or "exceeded its document timeout" in message
        code = "truncated_response" if "response was truncated or did not finish normally" in message else record["phase"] + "_error"
        diagnostics = failure_diagnostics(output)
        failed = next((row for row in reversed(diagnostics) if row.get("code") != "completed"), None)
        if failed:
            code = failed["code"]
            timed_out = timed_out or code == "document_timeout" or failed.get("http_status") in {408, 504}
        return {**record, "status": "timeout" if timed_out else "failed", "error_type": type(exc).__name__, "error_code": code,
                "failure_diagnostics": diagnostics, "error": "Trial failed; inspect isolated worker.log and engine artifacts."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", required=True, choices=["mineru", "paddleocr", "vintern", "chandra"])
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--expected-pages", required=True, type=int)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    os.environ.update(MINERU_OUTPUT_DIR=str(output / "artifacts" / "mineru"),
                      OCR_OUTPUT_DIR=str(output / "artifacts" / "ocr"))
    record = run_trial(args.engine, args.input.resolve(), output, args.expected_pages)
    (output / "trial.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    raise SystemExit(0 if record["status"] == "completed" else 1)


if __name__ == "__main__":
    main()
