"""Local dataset/annotation contract. Source files are read, never modified."""
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import re

VERSION = "scanofy.ocr-eval.v1"
INPUT_TYPES = {"pdf", "docx", "jpg", "jpeg", "png", "webp"}


def identifier(value) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value):
        raise ValueError("IDs must have 1-64 ASCII letters/digits/underscore/hyphen.")
    return value


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _local_file(root: Path, name) -> Path:
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError("Dataset files must be relative local paths.")
    target = (root / name).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise ValueError("Dataset file is missing or outside the manifest directory.")
    return target


@dataclass(frozen=True)
class GroundTruth:
    page_number: int
    text: str
    text_sha256: str
    blocks: list[dict]


@dataclass(frozen=True)
class Sample:
    id: str
    source: Path
    source_sha256: str
    category: str
    pages: tuple[GroundTruth, ...]
    annotation_status: str = "not_declared"
    review_status: str = "not_declared"
    review_flags: tuple[str, ...] = ()


@dataclass(frozen=True)
class Dataset:
    id: str
    manifest: Path
    manifest_sha256: str
    synthetic: bool
    samples: tuple[Sample, ...]
    ground_truth_status: str = "not_declared"
    protocol_lock: dict | None = None


def load_dataset(path: Path) -> Dataset:
    path = path.resolve()
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.get("version") != VERSION or type(data.get("synthetic")) is not bool:
        raise ValueError("Expected scanofy.ocr-eval.v1 manifest with explicit synthetic flag.")
    dataset_id = identifier(data.get("dataset_id"))
    documents = data.get("documents")
    if not isinstance(documents, list) or not documents:
        raise ValueError("Dataset requires documents.")
    samples, seen = [], set()
    for document in documents:
        if not isinstance(document, dict):
            raise ValueError("Document entries must be objects.")
        name = identifier(document.get("id"))
        if name in seen:
            raise ValueError("Duplicate document ID.")
        seen.add(name)
        source = _local_file(path.parent, document.get("file"))
        if source.suffix.lower().lstrip(".") not in INPUT_TYPES:
            raise ValueError("Unsupported dataset source type.")
        category = document.get("category")
        if not isinstance(category, str) or not category.strip():
            raise ValueError("Document requires a category.")
        for key in ("annotation_status", "review_status"):
            if key in document and (not isinstance(document[key], str) or not document[key]):
                raise ValueError("Annotation/review status must be a non-empty string.")
        flags = document.get("review_flags", [])
        if not isinstance(flags, list) or any(not isinstance(flag, str) for flag in flags):
            raise ValueError("Review flags must be strings.")
        pages = document.get("pages")
        if not isinstance(pages, list) or not pages:
            raise ValueError("Ground truth must cover all pages, starting at 1.")
        if source.suffix.lower() != ".pdf" and source.suffix.lower() != ".docx" and len(pages) != 1:
            raise ValueError("Image ground truth must contain exactly page 1.")
        truths = []
        for number, page in enumerate(pages, 1):
            if not isinstance(page, dict) or type(page.get("page_number")) is not int or page["page_number"] != number:
                raise ValueError("Ground-truth pages must be ordered and contiguous from 1.")
            text_path = _local_file(path.parent, page.get("text_file"))
            blocks = page.get("blocks", [])
            if not isinstance(blocks, list):
                raise ValueError("Annotation blocks must be a list.")
            for order, block in enumerate(blocks):
                if not isinstance(block, dict) or type(block.get("reading_order")) is not int or block["reading_order"] != order:
                    raise ValueError("Annotation block order must be contiguous from 0.")
                if not isinstance(block.get("text"), str) or not isinstance(block.get("block_type"), str) or not block["block_type"]:
                    raise ValueError("Annotation requires text and block_type.")
                box = block.get("bbox")
                if box is not None and (not isinstance(box, list) or len(box) != 4 or
                    any(type(n) not in (int, float) or not math.isfinite(n) for n in box) or
                    not (0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1)):
                    raise ValueError("Annotation bbox must be null or normalized x0,y0,x1,y1.")
            truths.append(GroundTruth(number, text_path.read_text(encoding="utf-8-sig"), sha256(text_path), blocks))
        samples.append(Sample(name, source, sha256(source), category, tuple(truths),
                              document.get("annotation_status", "not_declared"),
                              document.get("review_status", "not_declared"), tuple(flags)))
    status = data.get("ground_truth_status", "not_declared")
    if not isinstance(status, str) or not status:
        raise ValueError("Ground-truth status must be a non-empty string.")
    return Dataset(dataset_id, path, sha256(path), data["synthetic"], tuple(samples), status)


def dataset_metadata(dataset: Dataset) -> dict:
    metadata = {"id": dataset.id, "manifest_sha256": dataset.manifest_sha256,
            "synthetic": dataset.synthetic, "documents": len(dataset.samples),
            "ground_truth_status": dataset.ground_truth_status,
            "pages": sum(len(sample.pages) for sample in dataset.samples),
            "samples": [{"id": sample.id, "category": sample.category,
                         "annotation_status": sample.annotation_status,
                         "review_status": sample.review_status, "review_flags": list(sample.review_flags),
                         "source_sha256": sample.source_sha256,
                         "truth_sha256": {str(page.page_number): page.text_sha256 for page in sample.pages}}
                        for sample in dataset.samples]}
    if dataset.protocol_lock is not None:
        metadata["protocol_lock"] = dataset.protocol_lock
    return metadata
