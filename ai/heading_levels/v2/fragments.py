"""Engine-neutral heading fragment merging before level prediction. Reads only OCR text, boxes and reading order.

A merged unit keeps every original block ID. Predictions on the unit go back to its representative block (the
structural prefix if there is one, else the first block); the other blocks get level 0, so a split heading counts
once. Never used to edit OCR output or labels.
"""
import re
import unicodedata

from .alignment import bbox, ordered

MERGE_VERSION = "fragments-v1.1"
BARE_PREFIX = re.compile(r"^(?:chuong|chude|bai|phan)(?:\d{1,3}|[ivxlc]{1,6})$")
NUMBERED = re.compile(r"^(?:\d{1,3}(?:\.\d{1,3})*\.?|dieu\d{1,3}\.?|chuong[ivxlc\d]+\.?)")
# A numbered heading has words after its number; "0,995" or "13,3" in a table is not one.
NUMBERED_HEADING = re.compile(r"^(?:\d{1,3}(?:\.\d{1,3})*\.?|dieu\d{1,3}\.?|chuong[ivxlc\d]+\.?)[^\W\d_]")
TERMINAL = (".", ";", ":", "?", "!", ",")


def squash(text):
    text = unicodedata.normalize("NFD", (text or "").casefold().replace("đ", "d"))
    return "".join(c for c in text if not unicodedata.combining(c) and not c.isspace())


def alnum(text):
    return "".join(c for c in squash(text) if c.isalnum())


def upper_ratio(text):
    letters = [c for c in text or "" if c.isalpha()]
    return sum(c.isupper() for c in letters) / len(letters) if letters else 0.0


def title_like(block, box):
    text = " ".join((block.get("text") or "").split())
    return (box is not None and 3 <= len(text) <= 90 and upper_ratio(text) >= .6 and not text.endswith(TERMINAL[:2])
            and not BARE_PREFIX.match(alnum(text)) and not NUMBERED.match(squash(text)))


def vertical_overlap(a, b):
    return max(0.0, min(a[3], b[3]) - max(a[1], b[1])) / max(1e-6, min(a[3] - a[1], b[3] - b[1]))


def groups(normalized):
    """[(representative_index, [indexes in reading order])] over ordered blocks."""
    blocks = ordered(normalized)
    pages = {p["page_number"]: p for p in normalized["pages"]}
    boxes = [bbox(b, pages) for b in blocks]
    used, result = set(), []
    right = {}
    for block, box in zip(blocks, boxes):
        if box:
            right[block["page_number"]] = max(right.get(block["page_number"], 0.0), box[2])
    def same_page(i, j):
        return 0 <= j < len(blocks) and blocks[i]["page_number"] == blocks[j]["page_number"]
    prefixes = [i for i, b in enumerate(blocks) if BARE_PREFIX.match(alnum(b.get("text"))) and boxes[i] is not None]
    for i in prefixes:
        if i in used:
            continue
        members, height = [i], boxes[i][3] - boxes[i][1]
        # A title line printed beside the prefix (side-by-side layout) may come just before it in reading order.
        j = i - 1
        if same_page(i, j) and j not in used and title_like(blocks[j], boxes[j]) and vertical_overlap(boxes[i], boxes[j]) > .2:
            members.insert(0, j)
        last = i
        for j in range(i + 1, min(i + 4, len(blocks))):
            if not same_page(i, j) or j in used or not title_like(blocks[j], boxes[j]):
                break
            # Belongs to a later prefix it sits beside, not to this one.
            if any(k in prefixes and k != i and vertical_overlap(boxes[k], boxes[j]) > .2 for k in (j + 1, j + 2)
                   if same_page(i, k)):
                break
            gap = boxes[j][1] - boxes[last][3]
            if gap > 1.5 * max(height, boxes[last][3] - boxes[last][1]) and vertical_overlap(boxes[i], boxes[j]) <= .2:
                break
            members.append(j)
            last = j
        if len(members) > 1:
            used.update(members)
            result.append((i, members))
    for i in range(len(blocks) - 1):
        if i in used or boxes[i] is None:
            continue
        j = i + 1
        if j in used or not same_page(i, j) or boxes[j] is None:
            continue
        text, after = " ".join((blocks[i].get("text") or "").split()), " ".join((blocks[j].get("text") or "").split())
        line = boxes[i][3] - boxes[i][1]
        gap = boxes[j][1] - boxes[i][3]
        if title_like(blocks[i], boxes[i]) and title_like(blocks[j], boxes[j]) and 0 <= gap < .8 * line:
            # Stacked capitals of one centred or left-aligned title.
            centre = abs((boxes[i][0] + boxes[i][2]) - (boxes[j][0] + boxes[j][2])) / 2
            if centre < .08 or abs(boxes[i][0] - boxes[j][0]) < .03:
                members = [i, j]
                k = j + 1
                while k < len(blocks) and k not in used and same_page(i, k) and title_like(blocks[k], boxes[k]) \
                        and 0 <= boxes[k][1] - boxes[members[-1]][3] < .8 * line and len(members) < 4:
                    members.append(k)
                    k += 1
                used.update(members)
                result.append((i, members))
                continue
        # A numbered heading wrapped onto a short second line with no closing punctuation.
        widest = right.get(blocks[i]["page_number"], 1.0)
        if NUMBERED_HEADING.match(squash(text)) and len(text) <= 160 and not text.endswith(TERMINAL) \
                and boxes[i][2] >= widest - .06 and len(after) <= 80 and not after.endswith(TERMINAL) \
                and -.5 * line <= gap < .8 * line and not NUMBERED.match(squash(after)):
            used.update((i, j))
            result.append((i, [i, j]))
    return sorted(result)


def merge(normalized):
    """(merged normalized document, {representative id: [original ids]})."""
    blocks = ordered(normalized)
    pages = {p["page_number"]: p for p in normalized["pages"]}
    found = groups(normalized)
    absorbed, mapping, replaced = set(), {}, {}
    for representative, members in found:
        prefix_first = [representative] + [m for m in members if m != representative]
        boxes = [bbox(blocks[m], pages) for m in members]
        rep = blocks[representative]
        types = {blocks[m]["block_type"] for m in members}
        levels = [blocks[m].get("heading_level") for m in members if blocks[m].get("heading_level")]
        replaced[members[0]] = {**rep, "id": rep["id"],
            "text": " ".join(" ".join((blocks[m].get("text") or "").split()) for m in prefix_first),
            "bbox": [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)],
            "coordinate_system": "normalized_0_1", "reading_order": blocks[members[0]].get("reading_order", 0),
            "block_type": "heading" if "heading" in types else rep["block_type"],
            "heading_level": min(levels) if levels else rep.get("heading_level")}
        absorbed.update(members[1:])
        mapping[rep["id"]] = [blocks[m]["id"] for m in members]
    out = []
    for i, block in enumerate(blocks):
        if i in replaced:
            out.append(replaced[i])
        elif i not in absorbed:
            out.append(block)
    return {**normalized, "blocks": out}, mapping


def expand(predicted, mapping, normalized):
    """Map unit predictions back to every original block, in original reading order."""
    level = {p["block_id"]: p["level"] for p in predicted}
    result = []
    owner = {member: rep for rep, members in mapping.items() for member in members}
    for block in ordered(normalized):
        rep = owner.get(block["id"])
        if rep is None:
            result.append(dict(block_id=block["id"], level=level.get(block["id"], 0)))
        else:
            result.append(dict(block_id=block["id"], level=level.get(rep, 0) if block["id"] == rep else 0))
    return result


def merge_quality(mapping, alignment, annotation):
    """Against the alignment (evaluation only): exact split recovered, partial, or wrong (mixed nodes/body)."""
    owner = {b: link["node_id"] for link in alignment["links"] for b in link["block_ids"]}
    links = {link["node_id"]: link for link in alignment["links"]}
    roles = {n["id"]: n["role"] for n in annotation["nodes"]}
    outcome = dict(groups=len(mapping), exact=0, partial=0, body_only=0, wrong=0, wrong_involving_section=0)
    recovered = set()
    for members in mapping.values():
        nodes = {owner.get(m) for m in members}
        if nodes == {None}:
            outcome["body_only"] += 1  # unlabelled lines joined together; no labelled unit is changed
        elif len(nodes) == 1:
            node = nodes.pop()
            if set(members) == set(links[node]["block_ids"]):
                outcome["exact"] += 1
                recovered.add(node)
            else:
                outcome["partial"] += 1
        else:
            outcome["wrong"] += 1
            outcome["wrong_involving_section"] += any(roles.get(n) == "section_heading" for n in nodes if n)
    section_splits = [l["node_id"] for l in alignment["links"] if l["relation"] == "split" and roles.get(l["node_id"]) == "section_heading"]
    outcome["section_splits"] = len(section_splits)
    outcome["section_splits_recovered"] = sum(n in recovered for n in section_splits)
    return outcome
