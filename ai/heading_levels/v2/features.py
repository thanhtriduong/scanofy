"""Feature extraction shared by experiments and inference; never consumes GT labels."""
import math
import re
import statistics
import unicodedata
from types import SimpleNamespace

from .alignment import bbox, norm, ordered
from .data import digest, file_hash

FEATURE_VERSION = "heading-context-v2.3"
NEUTRAL = ["ascii_prefix_tier", "compact_numbering_depth", "ascii_callout", "single_line_height_ratio",
           "ascii_abstract", "ends_sentence", "text_length_log", "document_has_chapter", "document_has_lesson",
           "document_has_articles", "structural_rank_hint", "numbered_parent_conflict", "in_exercises", "after_callout"]
CONTEXT = ["bbox_missing", "previous_size_ratio", "next_size_ratio", "previous_indent_delta",
           "next_indent_delta", "previous_heading_distance", "next_heading_distance", "same_numbering_before",
           "same_numbering_after", "repeated_text", "near_image_table", "same_column_gap_before"]


def extract(normalized):
    from app.services.heading_model import FEATURES, features
    blocks = ordered(normalized)
    pages = {p["page_number"]: p for p in normalized["pages"]}
    wrapped = [SimpleNamespace(**{**b, "id": b["id"], "corrected_text": None, "corrected_block_type": None,
                                  "heading_level": b.get("heading_level"),
                                  "coordinate_system": b.get("coordinate_system"), "bbox": b.get("bbox")}) for b in blocks]
    # Recover potential headings labelled header/caption by OCR as well. Preserve their
    # original categorical type after calculating the generic layout/text features.
    from app.services.heading_model import TYPES
    extra = {i: b.block_type for i, b in enumerate(wrapped) if b.block_type in {"header", "footer", "caption", "reference"}}
    for i in extra:
        wrapped[i].block_type = "unknown"
    base = features(wrapped, pages)
    for i, kind in extra.items():
        wrapped[i].block_type = kind
        if i in base:
            base[i]["block_type"] = TYPES.index(kind) if kind in TYPES else TYPES.index("other")
    # Broad visual/text candidates, defined without GT or model predictions.
    anchors = [i for i in base if len(norm(blocks[i].get("text"))) < 180 and (
        blocks[i]["block_type"] in {"heading", "title", "header"} or base[i]["numbering_depth"] > 0
        or base[i]["prefix_tier"] > 0 or base[i]["size"] >= 1.15)]
    keys = [norm(b.get("text")) for b in blocks]
    frequencies = {key: keys.count(key) for key in set(keys)}
    body_line_heights = []
    for i, block in enumerate(blocks):
        box = bbox(block, pages)
        text = block.get("text") or ""
        if box and 25 <= len(text) <= 160 and block["block_type"] in {"paragraph", "unknown"}:
            body_line_heights.append(box[3] - box[1])
    typical_height = statistics.median(body_line_heights) if body_line_heights else 0.02
    def fold_text(text):
        folded = " ".join("".join(c for c in unicodedata.normalize("NFD", (text or "").casefold().replace("đ", "d"))
                                  if not unicodedata.combining(c)).split())
        return re.sub(r"^[#*>_\s]+", "", folded)
    ascii_blocks = [fold_text(block.get("text")) for block in blocks]
    prefix_pattern = re.compile(r"^(tieu\s*muc|chu\s*de|chuong|phan|muc|bai|dieu)\s*(?:\d+|[ivxlcdm]+)(?=[\s.:\-]|$)")
    document_prefixes = [match.group(1).replace(" ", "") for text in ascii_blocks if (match := prefix_pattern.match(text))]
    chapter_present = any(p in {"phan", "chuong", "chude"} for p in document_prefixes)
    lesson_present = "bai" in document_prefixes
    articles_present = document_prefixes.count("dieu") >= 2
    sequence_context = {}
    current_number, exercises, callout = None, False, False
    for i, text in enumerate(ascii_blocks):
        numbered_prefix = re.match(r"^(\d{1,3})(?:\.\d{1,3})+[.)]?\s*", text)
        conflict = int(numbered_prefix is not None and current_number is not None and
                       numbered_prefix.group(1) != current_number)
        sequence_context[i] = dict(numbered_parent_conflict=conflict, in_exercises=int(exercises), after_callout=int(callout))
        if re.match(r"^(?:bai|chuong|chu\s*de)\s*(?:\d+|[ivxlcdm]+)(?=[\s.:\-]|$)", text):
            current_number, exercises, callout = None, False, False
        if re.match(r"^(?:tu\s*lieu|vi\s*du|hd)\s*\d", text):
            callout = True
        main = re.match(r"^(\d{1,3})[.)](?!\d)\s*[^\W\d_]", text)
        if main and len(text) <= 180:
            current_number, callout = main.group(1), False
        if text.strip(" .:") in {"bai tap", "luyen tap va van dung", "bai tap cuoi chuong"}:
            exercises = True
    rows = []
    for i, values in base.items():
        before = next((j for j in reversed(anchors) if j < i), None)
        after = next((j for j in anchors if j > i), None)
        own = bbox(blocks[i], pages)
        def ratio(j):
            return values["size"] / max(base[j]["size"], 1e-6) if j is not None else 1.0
        def indent(j):
            return values["indent"] - base[j]["indent"] if j is not None else 0.0
        def numbering(j):
            return int(j is not None and values["numbering_depth"] > 0 and
                       values["numbering_depth"] == base[j]["numbering_depth"])
        same_column = []
        for j in range(max(0, i - 15), i):
            box = bbox(blocks[j], pages)
            if box and own and blocks[j]["page_number"] == blocks[i]["page_number"]:
                horizontal = max(0, min(box[2], own[2]) - max(box[0], own[0]))
                if horizontal / max(1e-6, min(box[2] - box[0], own[2] - own[0])) > 0.5 and box[3] <= own[1]:
                    same_column.append(own[1] - box[3])
        extras = dict(bbox_missing=int(own is None), previous_size_ratio=ratio(before), next_size_ratio=ratio(after),
            previous_indent_delta=indent(before), next_indent_delta=indent(after),
            previous_heading_distance=i - before if before is not None else -1,
            next_heading_distance=after - i if after is not None else -1,
            same_numbering_before=numbering(before), same_numbering_after=numbering(after),
            repeated_text=frequencies[keys[i]],
            near_image_table=int(any(b["block_type"] in {"image", "table"} and b["page_number"] == blocks[i]["page_number"]
                                     for b in blocks[max(0, i - 2):i + 3])),
            same_column_gap_before=min(same_column) if same_column else -1)
        raw_text = blocks[i].get("text") or ""
        ascii_text = ascii_blocks[i]
        prefix = prefix_pattern.match(ascii_text)
        tiers = {"phan": 1, "chude": 2, "chuong": 2, "muc": 3, "bai": 3, "tieumuc": 4, "dieu": 5}
        numbered = re.match(r"^(\d{1,3}(?:\.\d{1,3}){0,5})[.)]?\s*[^\W\d_]", ascii_text, re.UNICODE)
        token = prefix.group(1).replace(" ", "") if prefix else None
        hint = 0
        if token in {"phan", "chuong", "chude"}:
            hint = 1
        elif token in {"bai", "dieu"}:
            hint = 1 + int(chapter_present)
        elif numbered and not articles_present:
            hint = numbered.group(1).count(".") + 1 + int(chapter_present) + int(lesson_present)
        elif re.match(r"^[a-z]\)\s*", ascii_text) and lesson_present:
            hint = 2 + int(chapter_present) + int(lesson_present)
        extras.update(ascii_prefix_tier=tiers.get(token, 0),
            compact_numbering_depth=numbered.group(1).count(".") + 1 if numbered else 0,
            ascii_callout=int(bool(re.match(r"^(?:vi\s*du|tu\s*lieu|hd\s*\d|em\s*co\s*biet|hoc\s*xong|thuat\s*ngu|kien\s*thuc,?\s*ki\s*nang)", ascii_text))),
            single_line_height_ratio=(own[3] - own[1]) / max(typical_height, 1e-6) if own else 1.0,
            ascii_abstract=int(ascii_text.strip(" .:") in {"abstract", "tom tat"}),
            ends_sentence=int(ascii_text.endswith((".", ";", ","))), text_length_log=math.log1p(len(raw_text)),
            document_has_chapter=int(chapter_present), document_has_lesson=int(lesson_present),
            document_has_articles=int(articles_present), structural_rank_hint=hint)
        extras.update(sequence_context[i])
        row = dict(block_id=blocks[i]["id"], index=i, page=blocks[i]["page_number"],
                   features={**values, **extras})
        if any(not math.isfinite(float(v)) for v in row["features"].values()):
            raise ValueError("Non-finite feature")
        rows.append(row)
    return rows, list(FEATURES) + CONTEXT + NEUTRAL


def contract_hash(names):
    from pathlib import Path
    base = Path(__file__).resolve().parents[3] / "be/app/services/heading_model.py"
    return digest({"version": FEATURE_VERSION, "features": names,
                   "extractor_sha256": file_hash(__file__), "base_extractor_sha256": file_hash(base)})
