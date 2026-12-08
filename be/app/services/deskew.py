"""Bounded Pillow-only projection deskew, with explicit pixel-edge coordinates."""
import math
from pathlib import Path

from PIL import Image

MAX_ANGLE = 5.0


def _projection_score(image: Image.Image, angle: float) -> float:
    rotated = image.rotate(angle, resample=Image.Resampling.NEAREST, expand=True, fillcolor=0)
    width, height = rotated.size
    data = rotated.tobytes()
    rows = [sum(data[y * width:(y + 1) * width]) for y in range(height)]
    return sum((b - a) ** 2 for a, b in zip(rows, rows[1:]))


def estimate_correction(image: Image.Image) -> tuple[float, str, float | None]:
    sample = image.convert("L")
    sample.thumbnail((640, 640), Image.Resampling.LANCZOS)
    ink = sample.point(lambda value: 1 if value < 160 else 0)
    fraction = sum(ink.tobytes()) / (ink.width * ink.height)
    if not 0.002 <= fraction <= 0.30:
        return 0.0, "insufficient_text_evidence", None
    zero = _projection_score(ink, 0)
    if zero == 0:
        return 0.0, "insufficient_text_evidence", None
    coarse = [(i / 2, _projection_score(ink, i / 2)) for i in range(-10, 11)]
    best, score = max(coarse, key=lambda item: item[1])
    fine = [(round(best + i / 10, 1), _projection_score(ink, best + i / 10))
            for i in range(-4, 5) if abs(best + i / 10) <= MAX_ANGLE]
    best, score = max(fine + [(best, score)], key=lambda item: item[1])
    gain = score / zero
    if abs(best) < 0.3:
        return 0.0, "already_aligned", gain
    if abs(best) >= MAX_ANGLE:
        return 0.0, "angle_at_search_limit", gain
    if gain < 1.15:
        return 0.0, "ambiguous_angle", gain
    return best, "applied", gain


def rotation_geometry(width: int, height: int, angle: float) -> tuple[tuple[int, int], list[float]]:
    radians = math.radians(angle)
    cosine, sine = math.cos(radians), math.sin(radians)
    output_width = math.ceil(abs(cosine) * width + abs(sine) * height)
    output_height = math.ceil(abs(sine) * width + abs(cosine) * height)
    # Pillow AFFINE maps output (processed) pixels to input (source) pixels.
    inverse = [cosine, -sine, width / 2 - cosine * output_width / 2 + sine * output_height / 2,
               sine, cosine, height / 2 - sine * output_width / 2 - cosine * output_height / 2]
    return (output_width, output_height), inverse


def deskew_page(path: Path, max_pixels: int) -> tuple[Path, dict]:
    with Image.open(path) as opened:
        image = opened.convert("RGB")
    angle, reason, gain = estimate_correction(image)
    size, inverse = rotation_geometry(image.width, image.height, angle)
    if size[0] * size[1] > max_pixels:
        angle, reason = 0.0, "expanded_pixel_limit"
        size, inverse = image.size, [1, 0, 0, 0, 1, 0]
    target = path
    if angle:
        target = path.with_name(f"{path.stem}-deskew.png")
        image.transform(size, Image.Transform.AFFINE, inverse, resample=Image.Resampling.BICUBIC,
                        fillcolor="white").save(target)
    return target, {"version": "deskew-v1", "applied": bool(angle), "reason": reason,
                    "correction_degrees": angle, "projection_gain": gain,
                    "source_width": image.width, "source_height": image.height,
                    "processed_width": size[0], "processed_height": size[1],
                    "processed_to_source": inverse}


def validate_transform(transform: dict, width: float, height: float) -> None:
    if not isinstance(transform, dict) or transform.get("version") != "deskew-v1":
        raise ValueError("Unsupported deskew transform.")
    if type(transform.get("applied")) is not bool:
        raise ValueError("Deskew transform requires an applied flag.")
    if transform.get("source_width") != width or transform.get("source_height") != height:
        raise ValueError("Deskew source dimensions differ from page.")
    dimensions = [transform.get("processed_width"), transform.get("processed_height")]
    angle = transform.get("correction_degrees")
    if any(type(n) is not int or n <= 0 for n in dimensions) or type(angle) not in (int, float) or not math.isfinite(angle) or abs(angle) > MAX_ANGLE:
        raise ValueError("Invalid deskew dimensions/angle.")
    if bool(angle) != transform["applied"]:
        raise ValueError("Deskew applied flag differs from angle.")
    size, expected = rotation_geometry(width, height, angle)
    matrix = transform.get("processed_to_source")
    if tuple(dimensions) != size or not isinstance(matrix, list) or len(matrix) != 6 or any(
        type(value) not in (float, int) or not math.isfinite(value) or not math.isclose(value, wanted, abs_tol=1e-6)
        for value, wanted in zip(matrix, expected)
    ):
        raise ValueError("Deskew inverse matrix differs from recorded rotation.")


def source_polygon(polygon, transform: dict):
    if not isinstance(polygon, list) or len(polygon) < 4 or any(
        not isinstance(point, list) or len(point) != 2 or
        any(type(n) not in (int, float) or not math.isfinite(n) for n in point) for point in polygon
    ):
        return None
    if any(not (0 <= x <= transform["processed_width"] and 0 <= y <= transform["processed_height"]) for x, y in polygon):
        return None
    a, b, c, d, e, f = transform["processed_to_source"]
    return [[a * x + b * y + c, d * x + e * y + f] for x, y in polygon]
