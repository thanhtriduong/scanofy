"""Synthetic sources only; no OCR/model, database or private document required.

Run from repo root with be/.venv/Scripts/python.exe fe/tests/make_viewer_fixtures.py.
PDFium provides an independent reference for PDF.js geometry/pixel assertions.
"""
import json
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageDraw, ImageOps
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject, RectangleObject

root = Path(__file__).parent / "fixtures"
root.mkdir(exist_ok=True)
writer = PdfWriter()
for rotation in (0, 90, 180, 270):
    page = writer.add_blank_page(width=480, height=720)
    page.cropbox = RectangleObject([40, 60, 440, 660])
    stream = DecodedStreamObject()
    stream.set_data(b"1 0 0 rg 100 160 60 80 re f")
    page[NameObject("/Contents")] = writer._add_object(stream)
    page.rotate(rotation)
writer.write(root / "geometry.pdf")


def red_bbox(image):
    pixels = image.convert("RGB")
    points = [(x, y) for y in range(pixels.height) for x in range(pixels.width)
              if (lambda c: c[0] > 200 and c[1] < 60 and c[2] < 60)(pixels.getpixel((x, y))) ]
    xs, ys = zip(*points)
    return [min(xs) / pixels.width, min(ys) / pixels.height,
            (max(xs) + 1) / pixels.width, (max(ys) + 1) / pixels.height]


with pdfium.PdfDocument(root / "geometry.pdf") as pdf:
    boxes = [red_bbox(page.render(scale=2).to_pil()) for page in pdf]
image = Image.new("RGB", (400, 300), "white")
ImageDraw.Draw(image).rectangle((40, 60, 119, 119), fill="red")
image.save(root / "geometry.png")
image_boxes = {"geometry.png": red_bbox(image)}
for orientation in (3, 6, 8):
    exif = image.getexif()
    exif[274] = orientation
    name = f"exif-{orientation}.jpg"
    image.save(root / name, quality=100, subsampling=0, exif=exif)
    with Image.open(root / name) as source:
        image_boxes[name] = red_bbox(ImageOps.exif_transpose(source))
(root / "geometry.json").write_text(json.dumps({"pdf": boxes, "images": image_boxes}, indent=2) + "\n")
