import base64
from io import BytesIO
import json
from pathlib import Path
import random
import time

import httpx
from PIL import Image, ImageDraw
from pydantic import SecretStr
import pytest

from app.commands import vision_worker
from app.commands.ocr_evaluation_worker import failure_diagnostics
from app.core.config import get_settings
from app.services.vision_normalizer import normalize_vision_output
from app.services.vision_transport import prepare_payload, file_sha256


def prepare(image, output, **overrides):
    options = dict(model="vintern", prompt="Chép đúng tiếng Việt.", max_tokens=512,
        max_image_bytes=16 * 1024 * 1024, max_request_bytes=24 * 1024 * 1024, min_long_edge=128)
    return prepare_payload(image, output, 1, **{**options, **overrides})


def noise_image(path, size=(800, 400)):
    noise = Image.frombytes("L", size, random.Random(42).randbytes(size[0] * size[1])).convert("RGB")
    ImageDraw.Draw(noise).rectangle((80, 80, 239, 159), fill="red")
    noise.save(path)


def test_small_png_preserved_and_exact_utf8_body_budget(tmp_path):
    source = tmp_path / "raster.png"
    Image.new("RGB", (128, 64), "white").save(source)
    original = source.read_bytes()
    body, meta = prepare(source, tmp_path, prompt="Tiếng Việt có dấu " * 20)
    assert meta["mime_type"] == "image/png" and not meta["resized"]
    assert meta["request_bytes"] == len(body)
    uri = json.loads(body)["messages"][0]["content"][0]["image_url"]["url"]
    assert base64.b64decode(uri.split(",")[1]) == original
    exact, _ = prepare(source, tmp_path, prompt="Tiếng Việt có dấu " * 20, max_request_bytes=len(body))
    assert exact == body
    with pytest.raises(RuntimeError, match="payload budget"):
        prepare(source, tmp_path, prompt="Tiếng Việt có dấu " * 20, max_request_bytes=len(body) - 1)
    assert source.read_bytes() == original


def test_jpeg_before_resize_and_source_raster_unchanged(tmp_path):
    source = tmp_path / "raster.png"
    noise_image(source)
    before = file_sha256(source)
    body, meta = prepare(source, tmp_path, max_image_bytes=500_000, max_request_bytes=700_000)
    assert meta["source_image_bytes"] > 500_000
    assert meta["mime_type"] == "image/jpeg" and not meta["resized"]
    assert meta["jpeg_quality"] == 95 and meta["source_dimensions"] == meta["encoded_dimensions"]
    assert file_sha256(source) == before
    assert len(body) <= 700_000 and meta["encoded_image_bytes"] <= 500_000
    with Image.open(tmp_path / meta["encoded_file"]) as encoded:
        assert encoded.size == (800, 400)


def test_resize_tracks_axes_and_marker_geometry(tmp_path):
    source = tmp_path / "raster.png"
    noise_image(source)
    original = source.read_bytes()
    body, meta = prepare(source, tmp_path, max_image_bytes=20_000, max_request_bytes=30_000)
    assert meta["resized"] and meta["encoded_dimensions"][0] >= 128
    with Image.open(BytesIO(base64.b64decode(json.loads(body)["messages"][0]["content"][0]["image_url"]["url"].split(",")[1]))) as encoded:
        assert list(encoded.size) == meta["encoded_dimensions"]
        points = [(x, y) for y in range(encoded.height) for x in range(encoded.width)
                  if (lambda c: c[0] > 160 and c[1] < 80 and c[2] < 80)(encoded.getpixel((x, y)))]
        xs, ys = zip(*points)
        for actual, expected in zip((min(xs), min(ys), max(xs) + 1, max(ys) + 1),
                                    (0.1 * encoded.width, 0.2 * encoded.height, 0.3 * encoded.width, 0.4 * encoded.height)):
            assert abs(actual - expected) <= 2
    assert meta["scale_x"] == meta["encoded_dimensions"][0] / 800
    assert source.read_bytes() == original


def configure_worker(monkeypatch, handler):
    settings = get_settings()
    monkeypatch.setattr(settings, "vintern_base_url", "http://fixture/v1")
    monkeypatch.setattr(settings, "vintern_api_key", SecretStr("fixture-secret-123"))
    real_client = httpx.Client
    monkeypatch.setattr(vision_worker.httpx, "Client", lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs))
    return settings


def test_worker_rejects_impossible_budget_without_sending_request(tmp_path, monkeypatch):
    calls = []
    settings = configure_worker(monkeypatch, lambda request: calls.append(request))
    monkeypatch.setattr(settings, "vision_max_image_bytes", 1024)
    monkeypatch.setattr(settings, "vision_max_request_bytes", 1024)
    source = tmp_path / "source.png"
    noise_image(source)
    with pytest.raises(RuntimeError, match="payload budget"):
        vision_worker.run("vintern", source, tmp_path)
    assert not calls and not (tmp_path / "vision.json").exists()
    meta = json.loads((tmp_path / "page-0001-diagnostic.json").read_text())
    assert meta["code"] == "payload_budget_exceeded" and not meta["accepted"]


def test_truncation_saves_bounded_redacted_evidence_not_output(tmp_path, monkeypatch):
    partial = "Có dấu fixture-secret-123 http://fixture/v1 " + "x" * 100
    settings = configure_worker(monkeypatch, lambda request: httpx.Response(200, json={
        "model": "vintern", "headers": {"Authorization": "provider-secret"},
        "usage": {"completion_tokens": 512, "total_tokens": 600, "secret": "provider-secret"},
        "scanofy": {"device": "cpu", "revision": "abc", "headers": "provider-secret"},
        "choices": [{"finish_reason": "length", "message": {"content": partial}}]}))
    monkeypatch.setattr(settings, "vision_diagnostic_text_chars", 50)
    source = tmp_path / "source.png"
    Image.new("RGB", (200, 100), "white").save(source)
    with pytest.raises(RuntimeError, match="truncated"):
        vision_worker.run("vintern", source, tmp_path)
    artifact = tmp_path / "page-0001-diagnostic.json"
    diagnostic = json.loads(artifact.read_text(encoding="utf-8"))
    assert diagnostic["finish_reason"] == "length" and diagnostic["usage"]["completion_tokens"] == 512
    assert diagnostic["stored_text_chars"] == 50 and diagnostic["partial_text_truncated"]
    assert diagnostic["response_text_chars"] == len(partial) and not diagnostic["accepted"]
    assert not any(value in artifact.read_text(encoding="utf-8") for value in ("fixture-secret-123", "provider-secret", "http://fixture/v1", "Authorization"))
    assert not (tmp_path / "vision.json").exists() and not (tmp_path / "markdown.md").exists()
    destination = tmp_path / "trial/artifacts/ocr/doc/run"
    destination.mkdir(parents=True)
    (destination / artifact.name).write_bytes(artifact.read_bytes())
    record = failure_diagnostics(tmp_path / "trial")[0]
    assert record["finish_reason"] == "length" and "partial_text" not in record


@pytest.mark.parametrize("kind", ["http", "too_large", "malformed"])
def test_error_bodies_and_oversized_responses_not_persisted(tmp_path, monkeypatch, kind):
    settings = configure_worker(monkeypatch, lambda request: (
        httpx.Response(413, text="provider-secret") if kind == "http" else
        httpx.Response(200, content=b"provider-secret" * 200) if kind == "too_large" else
        httpx.Response(200, text="invalid provider-secret")))
    monkeypatch.setattr(settings, "vision_max_response_bytes", 1024)
    source = tmp_path / "source.png"
    Image.new("RGB", (200, 100), "white").save(source)
    with pytest.raises(RuntimeError):
        vision_worker.run("vintern", source, tmp_path)
    artifact = tmp_path / "page-0001-diagnostic.json"
    meta = json.loads(artifact.read_text(encoding="utf-8"))
    assert meta["code"] == {"http": "http_error", "too_large": "response_too_large", "malformed": "invalid_response"}[kind]
    assert "provider-secret" not in artifact.read_text() and not (tmp_path / "vision.json").exists()


def test_budgeted_chandra_keeps_normalized_geometry_and_source_dimensions(tmp_path, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "chandra_base_url", "http://fixture/v1")
    monkeypatch.setattr(settings, "vision_max_image_bytes", 20_000)
    monkeypatch.setattr(settings, "vision_max_request_bytes", 30_000)
    monkeypatch.setattr(settings, "vision_min_image_long_edge", 128)
    source = tmp_path / "source.png"
    noise_image(source)
    def respond(request):
        assert len(request.content) <= 30_000
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {
            "content": '<div data-label="Text" data-bbox="100 200 300 400">Chữ Việt</div>'}}]})
    real_client = httpx.Client
    monkeypatch.setattr(vision_worker.httpx, "Client", lambda **kwargs: real_client(transport=httpx.MockTransport(respond), **kwargs))
    vision_worker.run("chandra", source, tmp_path)
    raw = json.loads((tmp_path / "vision.json").read_text(encoding="utf-8"))
    assert raw["pages"][0]["transport"]["resized"]
    assert (raw["pages"][0]["width"], raw["pages"][0]["height"]) == (800, 400)
    normalized = normalize_vision_output({"engine": "chandra", "raw_output": raw})
    assert normalized["blocks"][0]["bbox"] == [0.1, 0.2, 0.3, 0.4]


def test_deadline_and_metadata_only_diagnostics(tmp_path, monkeypatch):
    source = tmp_path / "source.png"
    Image.new("RGB", (200, 100), "white").save(source)
    with pytest.raises(RuntimeError, match="timed out"):
        prepare(source, tmp_path, deadline=time.monotonic() - 1)
    settings = configure_worker(monkeypatch, lambda request: httpx.Response(200, json={
        "choices": [{"finish_reason": "length", "message": {"content": "Private partial"}}]}))
    monkeypatch.setattr(settings, "vision_diagnostic_text_chars", 0)
    with pytest.raises(RuntimeError):
        vision_worker.run("vintern", source, tmp_path)
    diagnostic = json.loads((tmp_path / "page-0001-diagnostic.json").read_text())
    assert diagnostic["partial_text"] == "" and diagnostic["stored_text_chars"] == 0


def test_later_page_truncation_never_publishes_partial_document(tmp_path, monkeypatch):
    paths = [tmp_path / f"source-{number}.png" for number in (1, 2)]
    for path in paths:
        Image.new("RGB", (200, 100), "white").save(path)
    monkeypatch.setattr(vision_worker, "raster_pages", lambda *_args: iter([
        (number, path, (200, 100), {"kind": "fixture"}) for number, path in enumerate(paths, 1)]))
    calls = []
    def respond(request):
        calls.append(request)
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop" if len(calls) == 1 else "length",
            "message": {"content": "First page" if len(calls) == 1 else "Second partial"}}],
            "usage": {"completion_tokens": 512}})
    configure_worker(monkeypatch, respond)
    with pytest.raises(RuntimeError, match="truncated"):
        vision_worker.run("vintern", paths[0], tmp_path)
    assert not (tmp_path / "vision.json").exists() and not (tmp_path / "markdown.md").exists()
    first = json.loads((tmp_path / "page-0001-diagnostic.json").read_text())
    second = json.loads((tmp_path / "page-0002-diagnostic.json").read_text())
    assert first["accepted"] and not second["accepted"] and second["partial_text"] == "Second partial"
