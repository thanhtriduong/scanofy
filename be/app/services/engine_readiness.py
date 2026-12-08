"""Configuration checks and bounded service probes; never load local models."""
from importlib.util import find_spec
from urllib.parse import urlsplit

import httpx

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
        key = getattr(settings, f"{name}_api_key", None)
        headers = {"Authorization": f"Bearer {key.get_secret_value()}"} if key else {}
        try:
            with httpx.Client(timeout=settings.engine_probe_timeout_seconds, follow_redirects=False) as client:
                response = client.get(f"{url.rstrip('/')}/models", headers=headers)
                response.raise_for_status()
                models = response.json().get("data")
                if not isinstance(models, list) or not any(
                    isinstance(model, dict) and model.get("id") == getattr(settings, f"{name}_model")
                    for model in models
                ):
                    return f"{name} service does not advertise the configured model."
        except (httpx.HTTPError, ValueError, AttributeError):
            # Do not expose URLs, credentials or remote response bodies.
            return f"{name} service is unreachable or returned an invalid model catalog."
    return None
