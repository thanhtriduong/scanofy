"""Draw a stratified sample of heading-levels-v1 blocks and crop each one from its PDF page, so the automatic labels
can be checked by eye. Usage (from ai/, backend venv): python -I -X utf8 -m heading_levels.label_audit DATASET_DIR OUT_DIR
Writes OUT_DIR/sample.csv (fill the `verdict` column: ok / wrong_heading / wrong_level / bad_block) and
OUT_DIR/sheet-*.png contact sheets. 30 heading blocks (all levels) and 30 non-headings (half of them short lines,
where a missed heading would hide)."""
import csv
import json
import random
import sys
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageDraw, ImageFont

SEED = 13


def main():
    dataset, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open(dataset / "blocks.csv", encoding="utf-8")))
    rng = random.Random(SEED)
    headings = [r for r in rows if r["label"] != "0"]
    short = [r for r in rows if r["label"] == "0" and len(r["text"]) <= 80]
    longer = [r for r in rows if r["label"] == "0" and len(r["text"]) > 80]
    by_level = {}
    for r in headings:
        by_level.setdefault(r["label"], []).append(r)
    picked = []
    for level, items in sorted(by_level.items()):  # 30 headings, at least 4 of each level
        picked += rng.sample(items, min(len(items), 4))
    rest = [r for r in headings if r not in picked]
    picked += rng.sample(rest, 30 - len(picked))
    picked += rng.sample(short, 15) + rng.sample(longer, 15)
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 18)
    crops = []
    for n, r in enumerate(picked, 1):
        doc = json.loads((dataset / "docs" / r["doc_id"] / "mineru.normalized.json").read_text(encoding="utf-8"))
        block = [b for b in doc["blocks"] if b.get("page_number") == int(r["page"])]
        block = next(b for b in doc["blocks"] if b.get("reading_order") is not None
                     and " ".join((b.get("text") or "").split())[:60] == " ".join(r["text"].split())[:60]
                     and b["page_number"] == int(r["page"]))
        page = pdfium.PdfDocument(str(dataset / "docs" / r["doc_id"] / "source.pdf"))[int(r["page"]) - 1]
        image = page.render(scale=1.6).to_pil()
        w, h = image.size
        x0, y0, x1, y1 = block["bbox"]
        box = (max(0, int(x0 * w) - 40), max(0, int(y0 * h) - 30), min(w, int(x1 * w) + 40), min(h, int(y1 * h) + 30))
        crop = image.crop(box)
        crop.thumbnail((900, 160))
        tile = Image.new("RGB", (920, crop.height + 30), "white")
        tile.paste(crop, (10, 28))
        ImageDraw.Draw(tile).text((10, 4), f"#{n}  {r['doc_id']} p{r['page']}  label={r['label']}", fill="red", font=font)
        crops.append(tile)
        r["sample"] = n
    for s in range(0, len(crops), 10):
        group = crops[s:s + 10]
        sheet = Image.new("RGB", (920, sum(t.height for t in group)), "white")
        y = 0
        for t in group:
            sheet.paste(t, (0, y)); y += t.height
        sheet.save(out / f"sheet-{s // 10 + 1}.png")
    with open(out / "sample.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["sample", "doc_id", "page", "idx", "label", "text", "verdict"])
        for r in picked:
            writer.writerow([r["sample"], r["doc_id"], r["page"], r["idx"], r["label"], r["text"][:120], ""])


if __name__ == "__main__":
    main()
