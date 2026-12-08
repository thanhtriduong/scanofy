"""Sequential subprocess trials sharing the application's CPU admission control."""
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import signal
import subprocess
import sys
import time

from .dataset import Dataset, sha256
from .report import build_summary, score_records, write_reports

ROOT = Path(__file__).resolve().parents[2]


def variants_for(engines: list[str], deskew: str) -> list[tuple[str, str, bool]]:
    if not engines or len(set(engines)) != len(engines) or any(engine not in {"mineru", "paddleocr", "vintern", "chandra"} for engine in engines):
        raise ValueError("Engines must be unique supported names.")
    if deskew not in {"off", "on", "both"}:
        raise ValueError("Deskew must be off, on or both.")
    result = []
    for engine in engines:
        if engine == "paddleocr":
            states = [False, True] if deskew == "both" else [deskew == "on"]
            result.extend((f"paddleocr_deskew_{'on' if enabled else 'off'}", engine, enabled) for enabled in states)
        else:
            result.append((engine, engine, False))
    return result


def provenance() -> dict:
    digest = hashlib.sha256()
    for path in sorted([*ROOT.joinpath("ai/evaluation").glob("*.py"), *ROOT.joinpath("be/app").rglob("*.py")]):
        digest.update(path.relative_to(ROOT).as_posix().encode())
        digest.update(bytes.fromhex(sha256(path)))
    return {"origin": "live_adapters", "utc_started_at": datetime.now(timezone.utc).isoformat(),
            "python": sys.version, "platform": platform.platform(), "processor": platform.processor(),
            "logical_cpus": os.cpu_count(), "source_tree_sha256": digest.hexdigest(),
            "cache_policy": "Existing caches retained; no server/model warmup or restart.",
            "inference_load_timing": "Adapter wall time only; model load and inference not separated."}


def _stop_tree(process: subprocess.Popen):
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, check=False)
        except (OSError, subprocess.TimeoutExpired):
            pass
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if process.poll() is None:
        process.kill()
    process.wait(timeout=15)


def execute_trial(sample, variant: str, engine: str, deskew: bool, output: Path, timeout: float) -> dict:
    trial = output / "trials" / sample.id / variant
    input_dir = trial / "input" / sample.id
    input_dir.mkdir(parents=True, exist_ok=False)
    source = input_dir / f"original{sample.source.suffix.lower()}"
    shutil.copyfile(sample.source, source)
    if sha256(source) != sample.source_sha256:
        raise ValueError("Dataset source changed after validation.")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PADDLEOCR_DESKEW_ENABLED": str(deskew).lower()}
    command = [sys.executable, "-m", "app.commands.ocr_evaluation_worker", "--engine", engine,
               "--input", str(source), "--output", str(trial), "--expected-pages", str(len(sample.pages))]
    started = time.perf_counter()
    with (trial / "worker.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(command, cwd=ROOT / "be", env=env, stdout=log, stderr=subprocess.STDOUT,
                                   start_new_session=os.name != "nt")
        try:
            process.wait(timeout=timeout)
            path = trial / "trial.json"
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(record, dict):
                    raise ValueError("Worker result is not an object.")
            except (OSError, ValueError):
                record = {"status": "failed", "error": "Worker exited without a valid result; inspect worker.log."}
        except subprocess.TimeoutExpired:
            _stop_tree(process)
            record = {"status": "timeout", "error": "Trial exceeded the configured wall timeout."}
        except BaseException:
            if process.poll() is None:
                _stop_tree(process)
            raise
    return {**record, "document_id": sample.id, "variant": variant, "engine": engine,
            "wall_seconds": time.perf_counter() - started, "trial_dir": trial.relative_to(output).as_posix()}


def run_dataset(dataset: Dataset, output: Path, engines: list[str], deskew: str = "off", timeout: float = 1200,
                execute=execute_trial) -> dict:
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("Trial timeout must be positive.")
    matrix = variants_for(engines, deskew)
    output.mkdir(parents=True, exist_ok=False)
    meta = provenance()
    if execute is not execute_trial:
        meta["origin"] = "fixture"
    records = []
    with (output / "attempts.jsonl").open("w", encoding="utf-8") as journal:
        for sample in dataset.samples:
            for variant, engine, enabled in matrix:
                row = execute(sample, variant, engine, enabled, output, timeout)
                records.append(row)
                journal.write(json.dumps(row, ensure_ascii=False) + "\n")
                journal.flush()
                print(f"{sample.id} / {variant}: {row['status']}", flush=True)
    variants = [variant for variant, _, _ in matrix]
    rows = score_records(dataset, records, variants)
    summary = build_summary(dataset, rows, variants, meta)
    write_reports(output, summary, rows)
    return summary
