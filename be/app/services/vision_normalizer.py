"""Shared page/chunk envelope for vision engines; no inferred confidence or bbox."""
import math

from app.services.block_types import canonical_block_type


def validate_vision_output(raw):
    if not isinstance(raw, dict) or raw.get("schema") != "scanofy.vision.v1" or raw.get("engine") not in {"chandra", "vintern"}:
        raise ValueError("Unsupported vision output schema/engine.")
    pages = raw.get("pages")
    if not isinstance(pages, list) or not pages:
        raise ValueError("Vision output requires pages.")
    for number, page in enumerate(pages, 1):
        if not isinstance(page, dict) or type(page.get("page_number")) is not int or page["page_number"] != number:
            raise ValueError("Vision pages must be contiguous.")
        if any(type(page.get(k)) not in (int, float) or not math.isfinite(page[k]) or page[k] <= 0 for k in ("width", "height")):
            raise ValueError("Invalid vision raster dimensions.")
        if not isinstance(page.get("chunks"), list) or any(not isinstance(c, dict) or not isinstance(c.get("text"), str) for c in page["chunks"]):
            raise ValueError("Invalid vision chunks.")


def normalize_vision_output(envelope):
    raw = envelope["raw_output"]
    validate_vision_output(raw)
    if raw["engine"] != envelope["engine"]:
        raise ValueError("Vision raw engine differs from envelope.")
    pages, blocks = [], []
    for page in raw["pages"]:
        number = page["page_number"]
        pages.append({"page_number": number, "width": page["width"], "height": page["height"],
                      "raw_text": "\n\n".join(c["text"] for c in page["chunks"])})
        for order, chunk in enumerate(page["chunks"]):
            bbox = chunk.get("bbox") if raw["engine"] == "chandra" else None
            if not (isinstance(bbox, list) and len(bbox) == 4 and
                    all(type(n) in (int, float) and math.isfinite(n) for n in bbox) and
                    0 <= bbox[0] < bbox[2] <= 1 and 0 <= bbox[1] < bbox[3] <= 1):
                bbox = None
            geometry = {"bbox": bbox, "coordinate_system": "normalized_0_1" if bbox else None}
            block_type = canonical_block_type(raw["engine"], chunk.get("type", "text"))
            blocks.append({"page_number": number, "reading_order": order, "block_type": block_type,
                           "text": chunk["text"], "source_engine": raw["engine"], "needs_review": bbox is None or block_type == "unknown",
                           "heading_level": chunk.get("heading_level"), "raw_json": chunk, **geometry,
                           "spans": [{"reading_order": 0, "span_type": "text", "text": chunk["text"], **geometry}]})
    return {"source": raw["engine"], "status": "completed", "pages": pages, "blocks": blocks}
