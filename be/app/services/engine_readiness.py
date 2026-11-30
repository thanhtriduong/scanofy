"""Cheap configuration checks, not an inference health probe."""
from importlib.util import find_spec
from urllib.parse import urlsplit

from app.core.config import get_settings


def unavailable_reason(name: str) -> str | None:
    settings = get_settings()
    if not getattr(settings, f"{name}_enabled", False):
        return f"{name} is disabled in backend configuration."
    if name == "mineru":
        from app.services.ocr_engines.mineru_adapter import MinerUAdapter
        if not MinerUAdapter()._resolve_executable(settings.mineru_command):
            return "MinerU CLI is missing; install requirements-mineru.txt."
    elif name == "paddleocr":
        if not find_spec("paddleocr") or not find_spec("paddle"):
            return "PaddleOCR dependencies are missing; install requirements-paddleocr.txt."
    else:
        url = getattr(settings, f"{name}_base_url", None)
        if not url:
            return f"Configure {name.upper()}_BASE_URL and deploy its inference service."
        if not getattr(settings, f"{name}_model", "").strip():
            return f"Configure {name.upper()}_MODEL to match the served model name."
        parsed = urlsplit(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password or parsed.query or parsed.fragment:
            return f"{name.upper()}_BASE_URL must be an HTTP(S) URL without credentials/query."
    return None
