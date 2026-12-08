"""Allowlisted local generation evidence; never persist request headers or provider error bodies."""
import hashlib
import json
import math
import re

VERSION = "vision-diagnostic-v1"


def redact(text, secrets):
    for secret in sorted((s for s in secrets if s), key=len, reverse=True):
        text = text.replace(secret, "[REDACTED]")
    return text


def response_metadata(data, secrets=()):
    if not isinstance(data, dict):
        return {}
    result = {}
    model = data.get("model")
    if isinstance(model, str) and re.fullmatch(r"[A-Za-z0-9._/-]{1,256}", model):
        result["model"] = redact(model, secrets)
    usage = data.get("usage")
    if isinstance(usage, dict):
        result["usage"] = {key: usage[key] for key in ("prompt_tokens", "completion_tokens", "total_tokens")
            if type(usage.get(key)) is int and 0 <= usage[key] <= 10**9}
    served = data.get("scanofy")
    if isinstance(served, dict):
        meta = {}
        for key in ("device", "revision"):
            value = served.get(key)
            if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9._-]{1,128}", value):
                meta[key] = redact(value, secrets)
        for key in ("patches", "max_tokens", "completion_tokens"):
            if type(served.get(key)) is int and 0 <= served[key] <= 10**9:
                meta[key] = served[key]
        elapsed = served.get("elapsed_seconds")
        if type(elapsed) in (int, float) and math.isfinite(elapsed) and 0 <= elapsed <= 10**9:
            meta["elapsed_seconds"] = elapsed
        result["scanofy"] = meta
    return result


def save_diagnostic(path, record, *, data=None, text=None, finish=None, text_limit=16384, secrets=()):
    snapshot = {**record, **response_metadata(data, secrets)}
    snapshot["finish_reason"] = finish if finish in ("stop", "length", "content_filter", "tool_calls", "function_call") else None
    if isinstance(text, str):
        snapshot["response_text_chars"] = len(text)
        snapshot["response_text_sha256"] = hashlib.sha256(text.encode("utf-8", errors="surrogatepass")).hexdigest()
        if not record.get("accepted"):
            cleaned = redact(text, secrets).encode("utf-8", errors="replace").decode("utf-8")
            snapshot["partial_text"] = cleaned[:text_limit]
            snapshot["stored_text_chars"] = len(cleaned[:text_limit])
            snapshot["partial_text_truncated"] = len(cleaned) > text_limit
    path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
