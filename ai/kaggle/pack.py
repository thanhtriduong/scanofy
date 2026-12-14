"""Pack the 8-page text smoke set and the code that reads it, for a Kaggle GPU run.

Usage (from the repo root): be\\.venv\\Scripts\\python.exe -I ai/kaggle/pack.py
Writes ai/kaggle/build/scanofy-ocr-text8.zip (Git ignores build/). Upload it as a private Kaggle dataset.

The zip holds only what the run needs: the backend code (no .env, no storage, no database), the evaluation harness,
the frozen v7 text-smoke manifest with its sources and ground truth, and the matching ground-truth lock. Every file is
listed with its SHA-256 in PACK.json, so the run can be tied back to this checkout.
"""
import hashlib
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "ai/datasets/local/mdpbench-vi20-v1"
MANIFEST = DATASET / "manifest-gt-review-v7-text-smoke.json"
LOCK = ROOT / "ai/evaluation_runs/gt-protocol-v7-20261209/text8"
OUT = ROOT / "ai/kaggle/build/scanofy-ocr-text8.zip"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def files():
    yield from sorted(p for p in (ROOT / "be/app").rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    for name in ("requirements.txt", "requirements-mineru.txt", "requirements-paddleocr.txt"):
        yield ROOT / "be" / name
    yield from sorted(p for p in (ROOT / "ai/evaluation").iterdir() if p.is_file() and p.suffix in {".py", ".json"})
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    yield MANIFEST
    yield DATASET / manifest["source"]["provenance_file"]
    for document in manifest["documents"]:
        yield DATASET / document["file"]
        for page in document["pages"]:
            yield DATASET / page["text_file"]
    yield LOCK / "ground-truth-lock.json"
    yield LOCK / "scoring-policy.json"


def main():
    chosen = list(dict.fromkeys(files()))
    for path in chosen:
        if not path.is_file():
            raise SystemExit(f"Missing: {path.relative_to(ROOT)}")
        if path.name == ".env" or path.suffix in {".db", ".sqlite"}:
            raise SystemExit(f"Refusing to pack {path.relative_to(ROOT)}")
    listing = {p.relative_to(ROOT).as_posix(): sha256(p) for p in chosen}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in chosen:
            archive.write(path, f"scanofy/{path.relative_to(ROOT).as_posix()}")
        archive.writestr("scanofy/PACK.json", json.dumps(dict(
            created_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            manifest=MANIFEST.relative_to(ROOT).as_posix(), lock=(LOCK / "ground-truth-lock.json").relative_to(ROOT).as_posix(),
            files=listing), indent=1))
    print(f"{OUT.relative_to(ROOT)}: {len(chosen)} files, {OUT.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
