from copy import deepcopy
import json
import sys
from types import SimpleNamespace

from PIL import Image, ImageDraw
import pytest

from app.commands import paddle_worker
from app.services import deskew
from app.services.paddleocr_normalizer import normalize_paddle_output, validate_paddle_output
from tests.test_paddleocr import raw_output


def text_pattern():
    image = Image.new("RGB", (800, 600), "white")
    draw = ImageDraw.Draw(image)
    for y in range(70, 470, 45):
        for x in range(70, 670, 45):
            draw.rectangle((x, y, x + 30, y + 10), fill="black")
    return image


def red_polygon(path):
    with Image.open(path) as opened:
        mask = opened.convert("RGB")
        pixels = [(index % mask.width, index // mask.width)
                  for index, (r, g, b) in enumerate(mask.get_flattened_data()) if r > 200 and g < 80 and b < 80]
    assert pixels
    xs, ys = [p[0] for p in pixels], [p[1] for p in pixels]
    left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
    return [[left, top], [right, top], [right, bottom], [left, bottom]]


@pytest.mark.parametrize("angle", [-3, 3])
def test_estimator_corrects_both_directions_on_multiline_pattern(angle):
    image = text_pattern().rotate(angle, expand=True, fillcolor="white")
    correction, reason, gain = deskew.estimate_correction(image)
    assert correction == pytest.approx(-angle, abs=0.2)
    assert reason == "applied" and gain > 1.15


@pytest.mark.parametrize("image", [Image.new("RGB", (400, 300), "white"), Image.new("RGB", (400, 300), "black"), text_pattern()])
def test_blank_dense_and_aligned_images_are_not_rotated(image):
    assert deskew.estimate_correction(image)[0] == 0


def test_angle_outside_search_range_is_not_partially_corrected():
    assert deskew.estimate_correction(text_pattern().rotate(7, expand=True, fillcolor="white"))[:2] == (0, "angle_at_search_limit")


def test_deskew_preserves_source_and_reverses_actual_marker_pixels(tmp_path, monkeypatch):
    source = tmp_path / "page.png"
    image = Image.new("RGB", (600, 400), "white")
    ImageDraw.Draw(image).rectangle((80, 100, 160, 140), fill="red")
    image.save(source)
    original = source.read_bytes()
    monkeypatch.setattr(deskew, "estimate_correction", lambda image: (3, "applied", 2.0))
    target, transform = deskew.deskew_page(source, 1_000_000)
    assert target != source and source.read_bytes() == original
    polygon = red_polygon(target)
    raw = raw_output()
    page = raw["pages"][0]
    page.update(width=600, height=400, preprocessing=transform)
    page["result"]["rec_polys"] = [polygon]
    block = normalize_paddle_output({"raw_output": raw})["blocks"][0]
    box = block["bbox"]
    assert (box[0] + box[2]) / 2 * 600 == pytest.approx(120, abs=1.5)
    assert (box[1] + box[3]) / 2 * 400 == pytest.approx(120, abs=1.5)
    assert box[0] * 600 <= 81 and box[2] * 600 >= 159
    assert box[1] * 400 <= 101 and box[3] * 400 >= 139
    assert block["spans"][0]["bbox"] == box
    assert block["raw_json"]["polygon"] == polygon
    assert block["raw_json"]["ocr_coordinate_frame"] == "deskewed_page"


@pytest.mark.parametrize("kind,expected_size,expected_center", [("exif", (80, 120), (55, 25)), ("pdf", (120, 200), (90, 30))])
def test_inverse_maps_after_exif_or_pdf_cropbox_rotation(tmp_path, monkeypatch, kind, expected_size, expected_center):
    image = Image.new("RGB", (120, 80), "white")
    ImageDraw.Draw(image).rectangle((20, 20, 30, 30), fill="red")
    if kind == "exif":
        source = tmp_path / "image.jpg"
        exif = image.getexif()
        exif[274] = 6
        image.save(source, exif=exif, quality=100, subsampling=0)
    else:
        from pypdf import PdfReader, PdfWriter
        original = tmp_path / "original.pdf"
        image.save(original, "PDF", resolution=72)
        page = PdfReader(original).pages[0]
        page.cropbox.lower_left = (10, 10)
        page.cropbox.upper_right = (110, 70)
        page.rotate(90)
        writer = PdfWriter()
        writer.add_page(page)
        source = tmp_path / "rotated.pdf"
        writer.write(source)
    _, raster, size, _ = list(paddle_worker.raster_pages(source, tmp_path, 144, 10, 1_000_000))[0]
    assert size == expected_size
    monkeypatch.setattr(deskew, "estimate_correction", lambda image: (3, "applied", 2.0))
    target, transform = deskew.deskew_page(raster, 1_000_000)
    raw = raw_output()
    page = raw["pages"][0]
    page.update(width=size[0], height=size[1], preprocessing=transform)
    page["result"]["rec_polys"] = [red_polygon(target)]
    block = normalize_paddle_output({"raw_output": raw})["blocks"][0]
    box = block["bbox"]
    assert (box[0] + box[2]) / 2 * size[0] == pytest.approx(expected_center[0], abs=2)
    assert (box[1] + box[3]) / 2 * size[1] == pytest.approx(expected_center[1], abs=2)


def transform_fixture():
    size, inverse = deskew.rotation_geometry(200, 100, 3)
    return {"version": "deskew-v1", "applied": True, "correction_degrees": 3,
            "source_width": 200, "source_height": 100, "processed_width": size[0],
            "processed_height": size[1], "processed_to_source": inverse}


@pytest.mark.parametrize("key,value", [("processed_to_source", [1, 0, 0, 0, 1, 0]),
    ("processed_to_source", [float("nan")] * 6), ("processed_to_source", None),
    ("source_width", 201), ("processed_width", 200), ("correction_degrees", 20), ("applied", False)])
def test_invalid_transform_is_rejected_before_normalization(key, value):
    raw = raw_output()
    transform = transform_fixture()
    transform[key] = value
    raw["pages"][0]["preprocessing"] = transform
    with pytest.raises(ValueError, match="[Dd]eskew"):
        validate_paddle_output(raw)


def test_polygon_in_rotation_padding_or_outside_processed_frame_requires_review():
    for polygon in ([[0, 0], [1, 0], [1, 1], [0, 1]], [[-1, 0], [5, 0], [5, 5], [-1, 5]]):
        raw = raw_output()
        raw["pages"][0]["preprocessing"] = transform_fixture()
        raw["pages"][0]["result"]["rec_polys"] = [polygon]
        block = normalize_paddle_output({"raw_output": raw})["blocks"][0]
        assert block["bbox"] is None and block["needs_review"]


def test_expanded_image_respects_pixel_budget(tmp_path, monkeypatch):
    source = tmp_path / "page.png"
    text_pattern().save(source)
    monkeypatch.setattr(deskew, "estimate_correction", lambda image: (3, "applied", 2.0))
    target, transform = deskew.deskew_page(source, 800 * 600)
    assert target == source and not transform["applied"]
    assert transform["reason"] == "expanded_pixel_limit"
    deskew.validate_transform(transform, 800, 600)


@pytest.mark.parametrize("enabled", [False, True])
def test_worker_uses_separate_ocr_raster_and_keeps_source_coordinates(tmp_path, monkeypatch, enabled):
    source = tmp_path / "input.png"
    text_pattern().rotate(3, expand=True, fillcolor="white").save(source)
    output = tmp_path / "output"
    output.mkdir()
    seen = []
    class FakeOCR:
        def __init__(self, **kwargs):
            assert kwargs["device"] == "cpu"
        def predict(self, path):
            seen.append(path)
            return [SimpleNamespace(json={"res": deepcopy(raw_output()["pages"][0]["result"])})]
    monkeypatch.setitem(sys.modules, "paddleocr", SimpleNamespace(PaddleOCR=FakeOCR))
    monkeypatch.setattr(paddle_worker, "version", lambda name: "fixture")
    monkeypatch.setattr(sys, "argv", ["paddle_worker", "--input", str(source), "--output", str(output)] + (["--deskew"] if enabled else []))
    paddle_worker.main()
    raw = json.loads((output / "paddleocr.json").read_text(encoding="utf-8"))
    page = raw["pages"][0]
    assert (output / page["raster_artifact"]).read_bytes() == source.read_bytes()
    assert raw["metadata"]["preprocessing"]["deskew_enabled"] is enabled
    if enabled:
        assert page["preprocessing"]["applied"]
        assert page["preprocessing"]["correction_degrees"] == pytest.approx(-3, abs=0.2)
        assert seen[0].endswith("-deskew.png")
        assert page["ocr_raster_artifact"] != page["raster_artifact"]
    else:
        assert "preprocessing" not in page
        assert seen[0].endswith("page-0001.png")
    with Image.open(source) as image:
        assert (page["width"], page["height"]) == image.size
