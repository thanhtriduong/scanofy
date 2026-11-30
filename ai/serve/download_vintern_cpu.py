"""Download a pinned public checkpoint into the workspace (no model execution)."""
import json
from vintern_cpu_bootstrap import MODEL_ID, MODEL_DIR, REVISION, activate


def main():
    activate()
    from huggingface_hub import snapshot_download
    snapshot_download(MODEL_ID, revision=REVISION, local_dir=MODEL_DIR,
                      allow_patterns=["*.json", "*.py", "*.txt", "*.safetensors"], max_workers=2)
    config_path = MODEL_DIR / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    # Resolve custom classes only from this downloaded revision, never Hub main.
    config["auto_map"] = {key: value.split("--")[-1] for key, value in config.get("auto_map", {}).items()}
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest = {"model": MODEL_ID, "revision": REVISION, "auto_map_localized": True,
                "weights_bytes": (MODEL_DIR / "model.safetensors").stat().st_size}
    (MODEL_DIR / "scanofy-model.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest), flush=True)


if __name__ == "__main__":
    main()
