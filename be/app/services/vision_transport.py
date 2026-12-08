"""Bounded VLM image encoding. Source raster and normalized coordinate axes stay intact."""
import base64
import hashlib
from io import BytesIO
import json
from pathlib import Path
import time

from PIL import Image

VERSION = "vision-transport-v1"


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def prepare_payload(image: Path, output: Path, page: int, *, model: str, prompt: str, max_tokens: int,
                    max_image_bytes: int, max_request_bytes: int, min_long_edge: int,
                    deadline: float | None = None) -> tuple[bytes, dict]:
    payload = {"model": model, "temperature": 0, "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": ""}}, {"type": "text", "text": prompt}]}]}
    def serialize():
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
    overhead = len(serialize())
    with Image.open(image) as original:
        width, height = original.size
        metadata = {"version": VERSION, "source_raster": image.name, "source_raster_sha256": file_sha256(image),
            "source_dimensions": [width, height], "source_image_bytes": image.stat().st_size,
            "max_image_bytes": max_image_bytes, "max_request_bytes": max_request_bytes,
            "coordinate_mapping": "same_normalized_axes_no_crop_pad_or_rotation", "attempts": []}
        metadata_path = output / f"page-{page:04d}-transport.json"
        def check_time():
            if deadline is not None and time.monotonic() >= deadline:
                metadata["status"] = "document_timeout"
                metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
                raise RuntimeError("Document inference timed out during image transport preparation.")
        def fits(size, mime):
            request_size = overhead + len(f"data:{mime};base64,") + 4 * ((size + 2) // 3)
            return size <= max_image_bytes and request_size <= max_request_bytes
        def accept(data, mime, dimensions, quality):
            check_time()
            prefix = f"data:{mime};base64,"
            payload["messages"][0]["content"][0]["image_url"]["url"] = prefix + base64.b64encode(data).decode("ascii")
            body = serialize()
            if len(data) > max_image_bytes or len(body) > max_request_bytes:
                raise RuntimeError("Image/request payload budget exceeded before inference.")
            path = image if mime == "image/png" else output / f"page-{page:04d}-transport.jpg"
            if path != image:
                path.write_bytes(data)
            metadata.update(status="prepared", encoded_file=path.name, mime_type=mime, jpeg_quality=quality,
                encoded_dimensions=list(dimensions), resized=list(dimensions) != [width, height],
                scale_x=dimensions[0] / width, scale_y=dimensions[1] / height,
                encoded_image_bytes=len(data), encoded_image_sha256=hashlib.sha256(data).hexdigest(), request_bytes=len(body))
            metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
            return body, metadata
        check_time()
        if fits(metadata["source_image_bytes"], "image/png"):
            return accept(image.read_bytes(), "image/png", original.size, None)
        rgb = original.convert("RGB")
        longest = max(width, height)
        minimum = min(longest, min_long_edge)
        edge = longest
        for _ in range(9):
            dimensions = (max(1, round(width * edge / longest)), max(1, round(height * edge / longest)))
            resized = rgb if dimensions == rgb.size else rgb.resize(dimensions, Image.Resampling.LANCZOS)
            for quality in (95, 85, 75, 60, 45):
                check_time()
                buffer = BytesIO()
                resized.save(buffer, format="JPEG", quality=quality, subsampling=0)
                data = buffer.getvalue()
                metadata["attempts"].append({"dimensions": list(dimensions), "quality": quality, "image_bytes": len(data)})
                if fits(len(data), "image/jpeg"):
                    return accept(data, "image/jpeg", dimensions, quality)
            if edge == minimum:
                break
            edge = max(minimum, int(edge * 0.75))
        metadata["status"] = "payload_budget_exceeded"
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        raise RuntimeError("Image/request payload budget exceeded before inference.")
