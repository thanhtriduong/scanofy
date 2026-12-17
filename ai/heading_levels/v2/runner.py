"""Sequential, resumable local engine runs through the existing isolated worker."""
from dataclasses import dataclass
import math
from pathlib import Path
import shutil
from uuid import uuid4
from urllib.parse import urlparse

from .bootstrap import normalize_blocks
from .data import ENGINES, digest, file_hash, load_manifest, local_path, read, write


@dataclass
class TrialInput:
    id: str
    source: Path
    source_sha256: str
    pages: list


def configuration(engine):
    from app.core.config import get_settings
    settings = get_settings()
    keys = {
        "mineru": ("mineru_ocr_mode", "mineru_timeout_seconds"),
        "paddleocr": ("paddleocr_lang", "paddleocr_render_dpi", "paddleocr_timeout_seconds", "paddleocr_deskew_enabled"),
        "vintern": ("vintern_model", "vintern_prompt_profile", "vision_render_dpi", "vision_max_tokens", "vision_timeout_seconds"),
        "chandra": ("chandra_model", "vision_render_dpi", "vision_max_tokens", "vision_timeout_seconds"),
    }[engine]
    values = {key: getattr(settings, key) for key in keys}
    if engine in {"vintern", "chandra"}:
        endpoint = getattr(settings, f"{engine}_base_url", "") or ""
        host = urlparse(endpoint).hostname
        if host not in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("This research runner only permits local inference endpoints")
        values["endpoint_host"] = host
        for key in ("vision_max_image_bytes", "vision_max_request_bytes", "vision_max_response_bytes", "vision_min_image_long_edge"):
            values[key] = getattr(settings, key)
        repository = Path(__file__).resolve().parents[3]
        declarations = [repository / "ai/serve/chandra-cpu.lock.json"] if engine == "chandra" else [
            repository / "ai/serve/vintern_cpu_bootstrap.py", repository / "ai/serve/vintern_cpu_server.py"]
        values["runtime_declarations"] = {p.name: file_hash(p) for p in declarations if p.is_file()}
    return values


def run(root, engines, source_ids=None, timeout=600, retry=False, staging_root=None):
    from evaluation.runner import execute_trial, provenance
    if not engines or len(set(engines)) != len(engines) or any(e not in ENGINES for e in engines):
        raise ValueError("Choose unique supported engines")
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("Timeout must be finite and positive")
    root = Path(root).resolve()
    manifest = load_manifest(root)
    known = {s["source_id"] for s in manifest["sources"]}
    if source_ids and not set(source_ids) <= known:
        raise ValueError("Unknown source ID")
    environment = provenance()
    environment["heading_pipeline_sha256"] = digest({p.name: file_hash(p) for p in sorted(Path(__file__).parent.glob("*.py"))})
    staging_root = Path(staging_root) if staging_root else Path(__file__).resolve().parents[3] / "tmp/hv2-ocr"
    # Match the application's shared CPU admission lock; the worker handles acquisition.
    records = []
    for source in manifest["sources"]:
        if source_ids and source["source_id"] not in source_ids:
            continue
        for engine in engines:
            config = configuration(engine)
            run_hash = digest(dict(source=source["sha256"], pages=source["pages"], engine=engine,
                                   config=config, code=environment["source_tree_sha256"], timeout=timeout))
            run_id = f"{engine}-{run_hash[:16]}"
            target = root / "runs" / source["source_id"] / engine / run_id
            record_path = target / "record.json"
            attempts = list(target.parent.glob("*/record.json"))
            for cached_path in sorted(attempts):
                cached = read(cached_path)
                compatible = (cached.get("source_sha256") == source["sha256"] and cached.get("config") == config and
                              cached.get("provenance", {}).get("source_tree_sha256") == environment["source_tree_sha256"])
                if cached["status"] == "completed" and compatible:
                    target, record_path, run_id = cached_path.parent, cached_path, cached["run_id"]
                    break
            if record_path.exists():
                previous = read(record_path)
                if previous["status"] == "completed":
                    if file_hash(target / "normalized.json") != previous["normalized_file_sha256"]:
                        raise ValueError("Cached output modified; refuse stale cache")
                    records.append(previous)
                    continue
                if not retry:
                    records.append(previous)
                    continue
                # Preserve prior failure rather than overwriting evidence.
                attempt = 2
                while target.with_name(f"{run_id}-retry{attempt}").exists():
                    attempt += 1
                run_id = f"{run_id}-retry{attempt}"
                target = target.with_name(run_id)
                record_path = target / "record.json"
            target.mkdir(parents=True, exist_ok=True)
            trial = TrialInput("src", local_path(root, source["file"]), source["sha256"], source["pages"])
            # Existing worker requires source coverage; subset PDFs must be materialized as separate sources first.
            if source["pages"] != list(range(1, len(source["pages"]) + 1)):
                raise ValueError("Runner expects full contiguous materialized input PDF")
            write(record_path, dict(source_id=source["source_id"], source_sha256=source["sha256"],
                                   engine=engine, run_id=run_id, status="running", config=config))
            stage = staging_root / uuid4().hex[:12]
            stage.mkdir(parents=True, exist_ok=False)
            result = execute_trial(trial, engine, engine, bool(config.get("paddleocr_deskew_enabled", False)), stage, timeout)
            phase = result.get("phase")
            record = {**result, "source_id": source["source_id"], "source_sha256": source["sha256"],
                      "engine": engine, "run_id": run_id, "config": config,
                      "artifact_root": str(stage.resolve()),
                      "provenance": environment,
                      "inference_performed": phase in {"inference", "normalizing", "completed"} if phase else None,
                      "inference_completed": result["status"] == "completed",
                      "timing_scope": "Trial wall time includes subprocess startup and CPU slot wait; not pure inference latency."}
            if result["status"] == "completed":
                trial_dir = stage / result["trial_dir"]
                normalized = normalize_blocks(read(trial_dir / "normalized.json"), run_id)
                write(target / "normalized.json", normalized)
                record.update(normalized_sha256=digest(normalized), normalized_file_sha256=file_hash(target / "normalized.json"))
            worker_log = stage / result.get("trial_dir", "trials/src/" + engine) / "worker.log"
            if worker_log.exists():
                shutil.copyfile(worker_log, target / "worker.log")
            write(record_path, record)
            records.append(record)
            print(f"{source['source_id']} / {engine}: {result['status']}", flush=True)
    return records
