"""Small generated smoke dataset, explicitly not a representative OCR pilot."""
import json
import os
from pathlib import Path

from .dataset import VERSION


def make_synthetic(output: Path, font_path: Path | None = None) -> Path:
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype(str(font_path) if font_path else
                             "C:/Windows/Fonts/arial.ttf" if os.name == "nt" else "DejaVuSans.ttf", 40)
    image = Image.new("RGB", (1200, 600), "white")
    draw = ImageDraw.Draw(image)
    lines = ["SCANOFY - Tài liệu giáo dục", "Học tập và nhận dạng tiếng Việt.", "Bài kiểm tra OCR: 12345."]
    blocks = []
    for index, line in enumerate(lines):
        position = (60, 90 + index * 90)
        draw.text(position, line, font=font, fill="black")
        left, top, right, bottom = draw.textbbox(position, line, font=font)
        blocks.append({"reading_order": index, "block_type": "paragraph", "text": line,
                       "bbox": [left / image.width, top / image.height, right / image.width, bottom / image.height]})
    output.mkdir(parents=True, exist_ok=False)
    (output / "inputs").mkdir()
    (output / "truth").mkdir()
    (output / "truth/page.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    image.save(output / "inputs/printed.png")
    image.save(output / "inputs/scan.pdf", "PDF", resolution=144)
    image.rotate(3, resample=Image.Resampling.BICUBIC, expand=True, fillcolor="white").save(
        output / "inputs/scan-skew3.pdf", "PDF", resolution=144)
    documents = []
    for name, source, category, annotations in (
        ("printed", "inputs/printed.png", "synthetic_printed", blocks),
        ("scan", "inputs/scan.pdf", "synthetic_scan", blocks),
        ("scan-skew3", "inputs/scan-skew3.pdf", "synthetic_skew", []),
    ):
        documents.append({"id": name, "file": source, "category": category,
                          "pages": [{"page_number": 1, "text_file": "truth/page.txt", "blocks": annotations}]})
    manifest = output / "manifest.json"
    manifest.write_text(json.dumps({"version": VERSION, "dataset_id": "synthetic-ocr-v1", "synthetic": True,
        "description": "Generated software smoke only; repeated text, not representative pilot data.",
        "documents": documents}, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest
