"""Conservative alignment proposals, never silently promoted to reviewed labels."""
from difflib import SequenceMatcher
import unicodedata

from .data import digest

ALIGNER_VERSION = "accent-spatial-v2.2"


def norm(text):
    return " ".join("".join(c if c.isalnum() else " " for c in
                    unicodedata.normalize("NFC", text or "").casefold()).split())


def ocr_key(text):
    """Comparison key only; source labels retain original Vietnamese spelling."""
    text = unicodedata.normalize("NFD", norm(text)).replace("đ", "d")
    return "".join(c for c in text if not unicodedata.combining(c) and not c.isspace())


def bbox(block, pages):
    box = block.get("bbox")
    if not box or len(box) != 4:
        return None
    if block.get("coordinate_system") == "normalized_0_1":
        return box
    page = pages.get(block["page_number"], {})
    w, h = page.get("width"), page.get("height")
    return [box[0] / w, box[1] / h, box[2] / w, box[3] / h] if w and h else None


def overlap(a, b):
    if not a or not b:
        return 0.0
    intersection = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    area = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return intersection / area if area > 0 else 0.0


def ordered(normalized):
    return sorted(normalized["blocks"], key=lambda b: (b["page_number"], b.get("reading_order", 0) or 0))


def propose(annotation, normalized, run_id):
    blocks = ordered(normalized)
    # Some normalizers omit stable IDs; the runner supplies run-scoped IDs before alignment.
    if any(not b.get("id") for b in blocks) or len({b["id"] for b in blocks}) != len(blocks):
        raise ValueError("Normalized blocks require unique IDs")
    pages = {p["page_number"]: p for p in normalized["pages"]}
    proposals = []
    for node in annotation["nodes"]:
        if node.get("context_only"):
            continue
        wanted = ocr_key(node["text"])
        options = []
        for i, first in enumerate(blocks):
            regions = [r for r in node["regions"] if r["page"] == first["page_number"]]
            if not regions or not wanted:
                continue
            for width in (1, 2, 3, 4):
                group = blocks[i:i + width]
                if len(group) != width or any(b["page_number"] != first["page_number"] for b in group):
                    continue
                got = ocr_key(" ".join(b.get("text") or "" for b in group))
                geometry = max(overlap(r["bbox"], bbox(b, pages)) for r in regions for b in group)
                similarity = SequenceMatcher(None, wanted, got).ratio()
                merged = width == 1 and wanted in got and len(got) > len(wanted) + 15
                if geometry < 0.2 or (similarity < 0.65 and not merged):
                    continue
                score = 0.75 * (0.8 if merged else similarity) + 0.25 * geometry - 0.025 * (width - 1)
                options.append((score, group, "merged" if merged else "one_to_one" if width == 1 else "split"))
        options.sort(key=lambda x: x[0], reverse=True)
        if not options:
            # Some VLM adapters truthfully return no geometry. Only a unique near-exact
            # text match on an observed source page may propose an alignment in that case.
            text_matches = [b for b in blocks if b["page_number"] in {r["page"] for r in node["regions"]}
                            and bbox(b, pages) is None and wanted and
                            SequenceMatcher(None, wanted, ocr_key(b.get("text"))).ratio() >= .97]
            if len(text_matches) == 1:
                row = dict(node_id=node["id"], block_ids=[text_matches[0]["id"]], relation="one_to_one", score=.97,
                           method="unique_text_no_geometry")
            else:
                row = dict(node_id=node["id"], block_ids=[], relation="missing", score=0.0)
        else:
            score, group, relation = options[0]
            best_ids = {b["id"] for b in group}
            other_ids = {b["id"] for b in options[1][1]} if len(options) > 1 else set()
            # Appending an adjacent punctuation-only block or body line is not an
            # independent competing location. Keep the best minimal text match.
            nested = bool(other_ids) and (best_ids <= other_ids or other_ids <= best_ids)
            ambiguous = len(options) > 1 and score - options[1][0] < 0.04 and not nested
            row = dict(node_id=node["id"], block_ids=[b["id"] for b in group],
                       relation="ambiguous" if ambiguous else relation, score=round(score, 4))
        proposals.append({**row, "status": "proposed"})
    # A shared block cannot become multiple clean training examples.
    for row in proposals:
        if row["block_ids"] and any(other is not row and set(other["block_ids"]) & set(row["block_ids"])
                                    for other in proposals):
            row["relation"] = "merged"
    return dict(version="alignment-v2", aligner_version=ALIGNER_VERSION, source_id=annotation["source_id"], run_id=run_id,
                annotation_sha256=digest(annotation), normalized_sha256=digest(normalized),
                status="proposed", negatives_reviewed=False, links=proposals)


def validate_alignment(alignment, annotation, normalized):
    if alignment.get("annotation_sha256") != digest(annotation) or alignment.get("normalized_sha256") != digest(normalized):
        raise ValueError("Stale alignment; annotation or OCR output changed")
    nodes = {n["id"] for n in annotation["nodes"] if not n.get("context_only")}
    blocks = {b["id"] for b in normalized["blocks"]}
    seen, clean = set(), set()
    for link in alignment["links"]:
        if link["node_id"] not in nodes or link["node_id"] in seen:
            raise ValueError("Unknown/duplicate alignment node")
        seen.add(link["node_id"])
        if link["relation"] not in {"one_to_one", "split", "merged", "missing", "ambiguous"}:
            raise ValueError("Unknown alignment relation")
        ids = link["block_ids"]
        if not isinstance(ids, list) or len(ids) != len(set(ids)) or not set(ids) <= blocks:
            raise ValueError("Unknown/duplicate alignment block")
        if (link["relation"] == "missing") != (len(ids) == 0):
            raise ValueError("Missing relation must have no blocks")
        if link["relation"] == "one_to_one" and len(ids) != 1:
            raise ValueError("one_to_one requires one block")
        if link["relation"] == "split" and len(ids) < 2:
            raise ValueError("split requires multiple blocks")
        if link["status"] not in {"proposed", "reviewed"}:
            raise ValueError("Unknown review status")
        if link["status"] == "reviewed" and link["relation"] == "one_to_one":
            if clean & set(ids):
                raise ValueError("Block assigned to multiple reviewed pure nodes")
            clean.update(ids)
    if seen != nodes:
        raise ValueError("Alignment must account for every observed annotation node")
    return alignment
