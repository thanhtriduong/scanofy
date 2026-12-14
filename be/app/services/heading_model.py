"""Levels for headings the rules cannot place, from a LightGBM model trained on page layout (ai/heading_levels).

The rules decide what is a heading and place every numbered or named one (Chương, Bài, 1., 1.1, a), box labels). A
heading with no number gets its level from this model, which reads how the block looks on the page: line height
relative to the document's body text, spacing, indent, width and wording. No font metadata is needed, so it works
for any engine that returns boxes. Same input, same levels: the model file is versioned with the tree builder.
"""
import bisect
import math
import statistics
from functools import lru_cache
from pathlib import Path

from app.services.hierarchy import LETTER, NUMBERING, PREFIX, ROMAN, TIERS

MODEL = Path(__file__).resolve().parents[1] / "ml" / "heading-levels-v1-levels.txt"
CANDIDATES = {"heading", "title", "paragraph", "list", "unknown"}
TYPES = ["heading", "title", "paragraph", "list", "unknown", "image", "table", "equation", "header", "footer",
         "page_number", "reference", "caption", "other"]
# Order matters: it is the column order the model was trained on (ai/heading_levels/model/features.json).
FEATURES = ["size", "size_pct", "est_lines", "x0", "width", "indent", "centered", "y0", "gap_before", "gap_after",
            "first_on_page", "page_pos", "n_chars", "n_words", "upper_ratio", "title_ratio", "ends_period", "ends_colon",
            "ends_question", "commas", "has_digit", "numbering_depth", "roman", "letter", "prefix_tier", "block_type",
            "engine_level", "prev_type", "next_type"]


def text_of(block):
    text = block.corrected_text if getattr(block, "corrected_text", None) is not None else block.text
    return text or ""


def type_of(block):
    return getattr(block, "corrected_block_type", None) or block.block_type


def page_size(page):
    if page is None:
        return None, None
    if isinstance(page, dict):
        return page.get("width"), page.get("height")
    return page.width, page.height


def bbox_of(block, pages):
    box = getattr(block, "bbox", None)
    if not box or len(box) != 4:
        return None
    if getattr(block, "coordinate_system", None) == "normalized_0_1":
        return list(box)
    w, h = page_size(pages.get(block.page_number))
    return [box[0] / w, box[1] / h, box[2] / w, box[3] / h] if w and h else None


def features(blocks, pages):
    """{index in blocks: feature dict} for every block that could be a heading. `pages`: {page_number: page}."""
    boxes = [bbox_of(b, pages) for b in blocks]

    def aspect(number):
        w, h = page_size(pages.get(number))
        return (h or 842) / (w or 595)

    def line_height(i):
        box, chars = boxes[i], max(1, len(text_of(blocks[i]).strip()))
        if not box:
            return None
        w, h = box[2] - box[0], box[3] - box[1]
        # Area per character, scaled to page proportions: a font-size proxy that needs no font metadata.
        return math.sqrt(max(w * h * aspect(blocks[i].page_number), 1e-9) / (0.5 * chars))

    kinds = [type_of(b) for b in blocks]
    heights = [line_height(i) for i in range(len(blocks))]
    body = [heights[i] for i, b in enumerate(blocks) if kinds[i] == "paragraph" and heights[i] and len(text_of(b)) > 80]
    base = statistics.median(body) if body else statistics.median([h for h in heights if h] or [0.02])
    lefts = [boxes[i][0] for i in range(len(blocks)) if kinds[i] == "paragraph" and boxes[i]]
    left = statistics.median(lefts) if lefts else 0.07
    ranked = sorted(heights[i] for i in range(len(blocks)) if kinds[i] in CANDIDATES and heights[i])
    last_page = max((b.page_number for b in blocks), default=1)
    index = lambda kind: TYPES.index(kind) if kind in TYPES else TYPES.index("other")
    out = {}
    for i, block in enumerate(blocks):
        text = " ".join(text_of(block).split())
        if kinds[i] not in CANDIDATES or not text:
            continue
        words, letters, box = text.split(), [c for c in text if c.isalpha()], boxes[i]
        same_page = lambda j: 0 <= j < len(blocks) and blocks[j].page_number == block.page_number
        prev_box = boxes[i - 1] if same_page(i - 1) else None
        next_box = boxes[i + 1] if same_page(i + 1) else None
        numbered, prefix = NUMBERING.match(text), PREFIX.match(text)
        out[i] = dict(
            size=heights[i] / base if heights[i] and base else 1.0,
            # Share of candidate line heights at or below this one; bisect keeps it O(log n) per block on long documents.
            size_pct=bisect.bisect_right(ranked, heights[i]) / len(ranked) if ranked and heights[i] else 0.5,
            est_lines=(box[3] - box[1]) / heights[i] if box and heights[i] else 1,
            x0=box[0] if box else -1, width=box[2] - box[0] if box else -1, indent=box[0] - left if box else 0,
            centered=int(bool(box) and abs((box[0] + box[2]) / 2 - 0.5) < 0.05 and box[2] - box[0] < 0.7),
            y0=box[1] if box else -1,
            gap_before=box[1] - prev_box[3] if box and prev_box else -1,
            gap_after=next_box[1] - box[3] if box and next_box else -1,
            first_on_page=int(not prev_box), page_pos=block.page_number / last_page,
            n_chars=len(text), n_words=len(words),
            upper_ratio=sum(c.isupper() for c in letters) / len(letters) if letters else 0,
            title_ratio=sum(w[:1].isupper() for w in words) / len(words) if words else 0,
            ends_period=int(text.endswith(".")), ends_colon=int(text.endswith(":")), ends_question=int(text.endswith("?")),
            commas=text.count(","), has_digit=int(any(c.isdigit() for c in text)),
            numbering_depth=numbered.group(1).count(".") + 1 if numbered else 0,
            roman=int(bool(ROMAN.match(text))), letter=int(bool(LETTER.match(text))),
            prefix_tier=TIERS[prefix.group(1).lower()] + 1 if prefix else 0,
            block_type=index(block.block_type), engine_level=block.heading_level or 0,
            prev_type=index(blocks[i - 1].block_type) if i else -1,
            next_type=index(blocks[i + 1].block_type) if i + 1 < len(blocks) else -1,
        )
    return out


@lru_cache(maxsize=1)
def booster():
    import lightgbm
    return lightgbm.Booster(model_file=str(MODEL))


def levels(blocks, pages, wanted):
    """{block id: level 1–4} for the blocks at the given indexes. Level 1 is a document title, 2–4 nest under it."""
    if not wanted:
        return {}
    rows = features(blocks, pages)
    # The model reads layout: a block without a box (plain-text OCR, a test fixture) keeps the rule rank.
    wanted = [i for i in wanted if i in rows and rows[i]["x0"] != -1]
    if not wanted:
        return {}
    import numpy
    scores = booster().predict(numpy.array([[float(rows[i][f]) for f in FEATURES] for i in wanted], dtype=float))
    return {blocks[i].id: int(row.argmax()) + 1 for i, row in zip(wanted, scores)}
