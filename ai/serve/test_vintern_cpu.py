import base64
from io import BytesIO

from PIL import Image
import pytest
from httpx import ASGITransport, AsyncClient

from vintern_cpu_processing import decode_image, image_tiles


def data_uri():
    buffer = BytesIO()
    Image.new("RGB", (200, 100), "white").save(buffer, "PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def test_tiles_are_bounded_and_keep_thumbnail():
    image = Image.new("RGB", (1000, 200), "white")
    tiles = image_tiles(image, max_patches=2)
    assert len(tiles) == 3 and all(tile.size == (448, 448) for tile in tiles)
    assert len(image_tiles(image, max_patches=1)) == 1
    with pytest.raises(ValueError):
        image_tiles(image, max_patches=5)


def test_image_validation_rejects_urls_and_limits():
    assert decode_image(data_uri()).size == (200, 100)
    with pytest.raises(ValueError):
        decode_image("http://example.com/image.png")
    with pytest.raises(ValueError):
        decode_image(data_uri(), max_pixels=100)
    with pytest.raises(ValueError):
        decode_image(data_uri(), max_bytes=1)


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_cpu_protocol_no_model_load_and_busy_guard(monkeypatch):
    import vintern_cpu_server as server
    monkeypatch.setattr(server.runtime, "generate", lambda *_args: ("Tiếng Việt", "stop", 5, 3))
    body = {"model": "vintern", "messages": [{"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": data_uri()}}, {"type": "text", "text": "OCR"}]}]}
    async with AsyncClient(transport=ASGITransport(app=server.app), base_url="http://local") as client:
        response = await client.post("/v1/chat/completions", json=body)
        assert response.status_code == 200
        assert response.json()["choices"][0]["message"]["content"] == "Tiếng Việt"
        server.runtime.lock.acquire()
        try:
            assert (await client.post("/v1/chat/completions", json=body)).status_code == 429
        finally:
            server.runtime.lock.release()
        assert (await client.post("/v1/chat/completions", json=[])).status_code == 400
        assert (await client.post("/v1/chat/completions", json={**body, "messages": [{"role": "user", "content": "bad"}]})).status_code == 400
        assert (await client.post("/v1/chat/completions", json={**body, "model": "wrong"})).status_code == 404
