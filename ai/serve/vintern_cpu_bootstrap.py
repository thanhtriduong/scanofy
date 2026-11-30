"""Activate Vintern-only dependencies and caches without changing backend imports."""
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
MODEL_ID = "5CD-AI/Vintern-1B-v3_5"
REVISION = "ec2e328c74b76d17e8ba6abbc1a4308d0a07962b"
MODEL_DIR = ROOT / "ai" / "models" / "vintern-1b-v3_5" / REVISION


def activate():
    overlay = ROOT / "ai" / "runtime" / "vintern-cpu"
    if not (overlay / "transformers").is_dir():
        raise RuntimeError("Vintern CPU dependencies missing; follow ai/serve/VINTERN_CPU.md.")
    sys.path.insert(0, str(overlay))
    cache = ROOT / "ai" / ".cache" / "huggingface"
    os.environ.update(HF_HOME=str(cache), HF_HUB_CACHE=str(cache / "hub"),
                      HF_MODULES_CACHE=str(cache / "modules"), HF_XET_CACHE=str(cache / "xet"),
                      HF_HUB_DISABLE_XET="1", TOKENIZERS_PARALLELISM="false")
