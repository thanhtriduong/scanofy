"""Source-level annotations and family-safe splits. No model or database imports."""
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re

VERSION = "scanofy.headings.v2"
ENGINES = ("mineru", "paddleocr", "vintern", "chandra")
ROLES = {"section_heading", "document_title", "callout_title", "caption", "running_header",
         "toc_entry", "body", "other", "uncertain"}


def io_path(path):
    """Support long Windows artifact paths, including sandbox-provided temp roots."""
    path = Path(path)
    if os.name == "nt":
        resolved = str(path.resolve())
        if not resolved.startswith("\\\\?\\"):
            resolved = "\\\\?\\UNC\\" + resolved[2:] if resolved.startswith("\\\\") else "\\\\?\\" + resolved
        return Path(resolved)
    return path


def read(path):
    return json.loads(io_path(path).read_text(encoding="utf-8-sig"))


def write(path, value):
    path = io_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def file_hash(path):
    result = hashlib.sha256()
    with io_path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}", value):
        raise ValueError(f"Invalid identifier: {value!r}")
    return value


def local_path(root, relative):
    if not isinstance(relative, str) or Path(relative).is_absolute():
        raise ValueError("Expected a relative dataset path")
    target = (Path(root) / relative).resolve()
    if not target.is_relative_to(Path(root).resolve()):
        raise ValueError("Path escapes dataset root")
    return target


def validate_annotation(annotation, source):
    if annotation.get("version") != VERSION or annotation.get("source_id") != source["source_id"]:
        raise ValueError("Annotation version/source mismatch")
    if annotation.get("source_sha256") != source["sha256"]:
        raise ValueError("Annotation source hash mismatch")
    if annotation.get("status") not in {"draft", "reviewed", "independent_review"}:
        raise ValueError("Unknown annotation status")
    if annotation.get("status") != "draft" and not annotation.get("reviewer"):
        raise ValueError("Reviewed annotation requires reviewer")
    if annotation.get("status") == "independent_review" and (
            not annotation.get("annotator") or annotation["annotator"] == annotation["reviewer"]):
        raise ValueError("Independent review requires two different named reviewers")
    if not isinstance(annotation.get("complete"), bool):
        raise ValueError("Annotation must declare whether source coverage is complete")
    nodes = annotation.get("nodes")
    if not isinstance(nodes, list):
        raise ValueError("Annotation nodes must be a list")
    by_id = {}
    for node in nodes:
        key = identifier(node["id"])
        if key in by_id:
            raise ValueError("Duplicate annotation node")
        by_id[key] = node
        if node.get("role") not in ROLES or not isinstance(node.get("text"), str):
            raise ValueError("Unknown role or invalid text")
        if node["role"] in {"section_heading", "document_title"} and not node["text"].strip():
            raise ValueError("Heading/title text cannot be empty")
        if not isinstance(node.get("context_only", False), bool):
            raise ValueError("context_only must be boolean")
        if node["role"] == "section_heading":
            if type(node.get("depth")) is not int or node["depth"] < 1:
                raise ValueError("Section depth must be a positive integer")
        elif node.get("depth") is not None or node.get("parent_id") is not None:
            raise ValueError("Non-section roles cannot have section depth/parent")
        if not node.get("regions") and not node.get("context_only"):
            raise ValueError("Observed node needs at least one source region")
        for region in node.get("regions", []):
            page, box = region.get("page"), region.get("bbox")
            if type(page) is not int or page not in source["pages"]:
                raise ValueError("Region page outside source")
            if not isinstance(box, list) or len(box) != 4 or any(
                    not isinstance(x, (int, float)) or not math.isfinite(x) or not 0 <= x <= 1 for x in box):
                raise ValueError("Expected finite normalized bbox")
            if box[0] >= box[2] or box[1] >= box[3]:
                raise ValueError("Empty/reversed bbox")
    for node in nodes:
        if node["role"] != "section_heading":
            continue
        parent = by_id.get(node.get("parent_id"))
        if node.get("parent_id") is not None and parent is None:
            raise ValueError("Unknown parent")
        if parent and (parent["role"] != "section_heading" or parent["depth"] + 1 != node["depth"]):
            raise ValueError("Parent role/depth inconsistent")
        if parent is None and node["depth"] != 1:
            raise ValueError("Missing ancestor; add explicit context_only parent")
        seen, current = set(), node
        while current is not None:
            if current["id"] in seen:
                raise ValueError("Parent cycle")
            seen.add(current["id"])
            current = by_id.get(current.get("parent_id"))
    return annotation


def load_manifest(root, verify_files=True):
    root = Path(root)
    manifest = read(root / "manifest.json")
    if manifest.get("version") != VERSION:
        raise ValueError("Unsupported manifest version")
    seen, hashes = set(), {}
    for source in manifest["sources"]:
        key = identifier(source["source_id"])
        identifier(source["family_id"])
        if key in seen:
            raise ValueError("Duplicate source")
        seen.add(key)
        if not source.get("domain") or not source.get("layout"):
            raise ValueError("Missing domain/layout")
        pages = source.get("pages")
        if not pages or any(type(p) is not int or p < 1 for p in pages) or pages != sorted(set(pages)):
            raise ValueError("Pages must be sorted unique positive integers")
        previous = hashes.setdefault(source["sha256"], source["family_id"])
        if previous != source["family_id"]:
            raise ValueError("Identical files belong to different families")
        if source.get("parent_sha256"):
            previous = hashes.setdefault(source["parent_sha256"], source["family_id"])
            if previous != source["family_id"]:
                raise ValueError("Excerpts from the same original belong to different families")
        path = local_path(root, source["file"])
        if verify_files and file_hash(path) != source["sha256"]:
            raise ValueError(f"Source changed: {key}")
        if source.get("annotation"):
            validate_annotation(read(local_path(root, source["annotation"])), source)
    return manifest


def make_split(manifest, seed=13):
    """Stratify family groups. Previously inspected sources stay development-only."""
    groups = {}
    for source in manifest["sources"]:
        groups.setdefault(source["family_id"], []).append(source)
    strata, assignments = {}, {}
    for family, sources in sorted(groups.items()):
        if any(s.get("development_only") for s in sources):
            assignments[family] = "dev"
        else:
            domain = "+".join(sorted({s["domain"] for s in sources}))
            strata.setdefault(domain, []).append(family)
    rng = random.Random(seed)
    for families in strata.values():
        rng.shuffle(families)
        # Small strata cannot substantiate held-out evaluation; keep them in train.
        held = max(1, round(len(families) / 6)) if len(families) >= 6 else 0
        for i, family in enumerate(families):
            assignments[family] = "test" if i < held else "val" if i < 2 * held else "train"
    result = {"version": VERSION, "seed": seed, "manifest_sha256": digest(manifest),
              "assignments": {s["source_id"]: assignments[s["family_id"]] for s in manifest["sources"]}}
    validate_split(manifest, result)
    return result


def validate_split(manifest, split):
    if split.get("manifest_sha256") != digest(manifest):
        raise ValueError("Split belongs to another manifest revision")
    assignments, families = split["assignments"], {}
    if set(assignments) != {s["source_id"] for s in manifest["sources"]}:
        raise ValueError("Split must cover exactly all sources")
    for source in manifest["sources"]:
        part = assignments[source["source_id"]]
        if part not in {"train", "val", "test", "dev"}:
            raise ValueError("Unknown split")
        if source.get("development_only") and part != "dev":
            raise ValueError("Previously inspected source cannot become blind test")
        if families.setdefault(source["family_id"], part) != part:
            raise ValueError("Family leakage across splits")
    return split
