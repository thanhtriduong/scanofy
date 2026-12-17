"""Create a new dataset revision from an explicit local source selection."""
from pathlib import Path
import shutil

from .data import VERSION, file_hash, identifier, load_manifest, make_split, read, write


def register(root, selection):
    from pypdf import PdfReader, PdfWriter
    root, selection = Path(root).resolve(), Path(selection).resolve()
    if (root / "manifest.json").exists():
        raise ValueError("Use a new dataset revision; registration never mutates a locked split")
    config = read(selection)
    entries = config.get("sources")
    if not entries:
        raise ValueError("Selection needs sources")
    sources = []
    seen = set()
    # Validate IDs/paths first, before copying potentially large files.
    for item in entries:
        key = identifier(item["source_id"])
        identifier(item["family_id"])
        if key in seen:
            raise ValueError("Duplicate source ID")
        seen.add(key)
        path = Path(item["path"])
        if not path.is_absolute():
            path = selection.parent / path
        if path.suffix.lower() != ".pdf" or not path.is_file():
            raise ValueError("Registered input must be an existing local PDF")
        if not item.get("domain") or not item.get("layout") or not item.get("provenance"):
            raise ValueError("Declare domain/layout/provenance explicitly")
        if item.get("input_kind") not in {"digital", "scan_real", "raster_published", "synthetic_raster", "photo_real"}:
            raise ValueError("Declare input_kind explicitly")
    for item in entries:
        original = Path(item["path"])
        if not original.is_absolute():
            original = selection.parent / original
        pdf = PdfReader(original)
        parent_pages = item.get("pages", list(range(1, len(pdf.pages) + 1)))
        if not parent_pages or parent_pages != sorted(set(parent_pages)) or any(
                type(p) is not int or not 1 <= p <= len(pdf.pages) for p in parent_pages):
            raise ValueError("Invalid original page selection")
        folder = root / "sources" / item["source_id"]
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / "source.pdf"
        if target.exists():
            raise ValueError("Partial source already exists; preserve it and choose a clean revision")
        if parent_pages == list(range(1, len(pdf.pages) + 1)):
            shutil.copyfile(original, target)
        else:
            writer = PdfWriter()
            for page in parent_pages:
                writer.add_page(pdf.pages[page - 1])
            with target.open("wb") as handle:
                writer.write(handle)
        source = {k: item[k] for k in ("source_id", "family_id", "domain", "layout", "input_kind", "provenance")}
        source.update(file=target.relative_to(root).as_posix(), sha256=file_hash(target), pages=list(range(1, len(parent_pages) + 1)),
                      parent_sha256=file_hash(original), parent_pages=parent_pages,
                      development_only=bool(item.get("development_only", False)), annotation=f"annotations/{item['source_id']}.json")
        write(root / source["annotation"], dict(version=VERSION, source_id=source["source_id"],
            source_sha256=source["sha256"], status="draft", annotator=None, reviewer=None, complete=False, nodes=[]))
        sources.append(source)
    manifest = dict(version=VERSION, dataset_id=config.get("dataset_id", "heading-levels-v2"), status="registered_unlabelled", sources=sources)
    write(root / "manifest.json", manifest)
    write(root / "split.json", make_split(manifest))
    load_manifest(root)
    return dict(sources=len(sources), manifest=str(root / "manifest.json"))
