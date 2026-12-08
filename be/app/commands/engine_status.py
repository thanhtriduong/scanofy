"""Read-only CPU runtime diagnostics; no downloads or document processing."""
import argparse
import json
from pathlib import Path

from app.core.config import BE_ROOT, get_settings
from app.services.engine_orchestrator import default_orchestrator


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require", nargs="+", choices=["mineru", "paddleocr", "vintern", "chandra"],
                        default=["mineru", "paddleocr", "vintern"])
    args = parser.parse_args()
    settings = get_settings()
    roots = {
        "paddleocr": BE_ROOT / "storage" / "model_cache" / "paddleocr",
        "vintern": BE_ROOT.parent / "ai" / "models" / "vintern-1b-v3_5",
    }
    try:
        from mineru.config import get_config
        roots["mineru"] = Path(get_config().model.base_dir)
    except (ImportError, OSError, ValueError):
        pass
    catalog = default_orchestrator().catalog()
    print(json.dumps({
        "engines": catalog,
        "model_roots": {name: {"path": str(path.resolve()), "exists": path.is_dir()}
                        for name, path in roots.items()},
        "cpu_max_concurrent_jobs": settings.cpu_max_concurrent_jobs,
        "worker_lock_dir": str(settings._resolve_workspace_path(settings.worker_lock_dir)),
        "note": "Local readiness checks CLI/dependencies only. VLM readiness probes /models; inference is not run.",
    }, ensure_ascii=False, indent=2))
    raise SystemExit(0 if all(item["available"] for item in catalog if item["name"] in args.require) else 1)


if __name__ == "__main__":
    main()
