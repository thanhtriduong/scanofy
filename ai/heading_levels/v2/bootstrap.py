"""Inventory local sources and migrate legacy labels as explicitly unreviewed development data."""
from collections import Counter
import csv
from pathlib import Path
import shutil

from .alignment import ordered
from .data import VERSION, digest, file_hash, make_split, read, write


SOURCE_MAP = {
    "bao-tcgd": ("digital/bao-tcgd-ai-robotics-2026.pdf", "paper", "two_column", "digital"),
    "luat-giao-duc": ("digital/luat-giao-duc-2019.pdf", "legal", "numbered_single_column", "digital"),
    "wiki-lsvn": ("digital/wiki-lich-su-viet-nam-12tr.pdf", "reference", "single_column", "digital"),
    "wiki-quang-hop": ("digital/wiki-quang-hop.pdf", "reference", "single_column", "digital"),
    "lich-su-10": ("sgk10/lich-su-10-chu-de-1-2.pdf", "textbook", "callouts", "raster_published"),
    "dia-li-10": ("sgk10/dia-li-10-bai-9-khi-quyen.pdf", "textbook", "callouts", "raster_published"),
    "toan-10": ("sgk10/toan-10-bai-5-luong-giac.pdf", "textbook", "formulas_callouts", "raster_published"),
}


def normalize_blocks(data, run_id):
    normalized = {"pages": data["pages"], "blocks": [dict(b) for b in data["blocks"]]}
    for i, block in enumerate(normalized["blocks"]):
        block["id"] = block.get("id") or f"{run_id}-b{i}"
    return normalized


def create_source(root, original, source_id, family, domain, layout, kind, metadata=None):
    from pypdf import PdfReader
    destination = root / "sources" / source_id / "source.pdf"
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(original, destination)
    pages = list(range(1, len(PdfReader(destination).pages) + 1))
    return dict(source_id=source_id, family_id=family, file=destination.relative_to(root).as_posix(),
        sha256=file_hash(destination), pages=pages, domain=domain, layout=layout, input_kind=kind,
        provenance=metadata or {}, development_only=True,
        annotation=f"annotations/{source_id}.json", selection_status="available_not_pilot_locked")


def annotation_from_legacy(source, blocks, labels, merged=()):
    """Preserve legacy source basis without pretending OCR-index labels are independently reviewed GT."""
    nodes, stack = [], []
    label_map = dict(labels)
    title_level = min((level for level in label_map.values() if level > 0), default=1)
    # Legacy Wikipedia title is level 1, but textbooks' top level can be a chapter.
    strip_title = source["domain"] in {"reference", "paper"}
    for i, block in enumerate(blocks):
        if i not in label_map or i in merged or not block.get("bbox"):
            continue
        level = label_map[i]
        role = "body" if level == 0 else "document_title" if strip_title and level == title_level else "section_heading"
        parent = None
        depth = None
        if role == "section_heading":
            raw_depth = level - title_level + (0 if strip_title else 1)
            while stack and stack[-1][0] >= raw_depth:
                stack.pop()
            # Depth is the actual observable legacy tree, not arbitrary missing numeric levels.
            parent = stack[-1][1] if stack else None
            depth = len(stack) + 1
        node_id = f"n{i}"
        nodes.append(dict(id=node_id, role=role, text=block.get("text") or "", depth=depth, parent_id=parent,
                          regions=[{"page": block["page_number"], "bbox": block["bbox"]}]))
        if role == "section_heading":
            stack.append((raw_depth, node_id))
    return dict(version=VERSION, source_id=source["source_id"], source_sha256=source["sha256"],
        status="draft", annotator="legacy-import", reviewer=None, complete=False,
        basis="Imported legacy OCR-index labels; verify against source PDF, roles and missing/merged headings before review.",
        nodes=nodes)


def install_legacy(root, source, data, labels, merged=(), origin="legacy_preview"):
    run_id = "legacy-mineru"
    normalized = normalize_blocks(data, run_id)
    blocks = ordered(normalized)
    annotation = annotation_from_legacy(source, blocks, labels, merged)
    write(root / source["annotation"], annotation)
    run_dir = root / "runs" / source["source_id"] / "mineru" / run_id
    write(run_dir / "normalized.json", normalized)
    write(run_dir / "record.json", dict(source_id=source["source_id"], source_sha256=source["sha256"],
        engine="mineru", run_id=run_id, status="completed", origin=origin,
        inference_performed=False, normalized_sha256=digest(normalized),
        model_variant="unknown_legacy", config_provenance="incomplete_do_not_use_for_four_engine_benchmark"))
    links = [dict(node_id=node["id"], block_ids=[blocks[int(node["id"][1:])]["id"]],
                  relation="one_to_one", status="proposed", score=None) for node in annotation["nodes"]]
    write(root / "alignments" / source["source_id"] / f"{run_id}.json", dict(version="alignment-v2",
        source_id=source["source_id"], run_id=run_id, annotation_sha256=digest(annotation),
        normalized_sha256=digest(normalized), status="proposed", negatives_reviewed=False, links=links))
    return annotation


def bootstrap(root, local, include_v1=False):
    root, local = Path(root).resolve(), Path(local).resolve()
    if (root / "manifest.json").exists():
        raise ValueError("Dataset already exists; bootstrap never overwrites annotations")
    sources, annotations = [], []
    refs = read(local / "ood-headings/reference.json") if (local / "ood-headings/reference.json").exists() else {}
    for source_id, (relative, domain, layout, kind) in SOURCE_MAP.items():
        original = local / relative
        if not original.exists():
            continue
        sidecars = [original.with_suffix(original.suffix + ".source.json"), original.with_suffix(".source.json")]
        metadata = next((read(p) for p in sidecars if p.exists()), {})
        source = create_source(root, original, source_id, "wiki-quang-hop" if source_id == "wiki-quang-hop" else source_id,
                               domain, layout, kind, metadata)
        sources.append(source)
        preview = local / "ood-headings" / f"{source_id}.preview.json"
        if preview.exists() and source_id in refs:
            ref = refs[source_id]
            annotation = install_legacy(root, source, read(preview), {int(k): v for k, v in ref["levels"].items()}, ref["merged"])
        else:
            annotation = dict(version=VERSION, source_id=source_id, source_sha256=source["sha256"],
                              status="draft", annotator=None, reviewer=None, complete=False, nodes=[])
            write(root / source["annotation"], annotation)
        annotations.append(annotation)
    if include_v1:
        v1 = local / "heading-levels-v1"
        metadata = read(v1 / "manifest.json")
        by_doc = {}
        with (v1 / "blocks.csv").open(encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                by_doc.setdefault(row["doc_id"], {})[int(row["idx"])] = int(row["label"])
        existing_hashes = {s["sha256"] for s in sources}
        for doc_id, labels in sorted(by_doc.items()):
            folder = v1 / "docs" / doc_id
            original = folder / "source.pdf"
            if not original.exists() or not (folder / "mineru.normalized.json").exists():
                continue
            if file_hash(original) in existing_hashes:
                continue
            source_id = f"v1-{doc_id}"
            source = create_source(root, original, source_id, f"wiki-{doc_id}", "reference", "wikipedia_print", "digital", metadata.get(doc_id))
            source["development_only"] = doc_id in {"quang-hop", "lich-su-viet-nam"}
            source["selection_status"] = "auxiliary_wikipedia_not_pilot"
            sources.append(source)
            annotations.append(install_legacy(root, source, read(folder / "mineru.normalized.json"), labels,
                                               origin="automatic_html_alignment_v1"))
    manifest = dict(version=VERSION, dataset_id="heading-levels-v2", status="bootstrap_not_benchmark_ready", sources=sources)
    write(root / "manifest.json", manifest)
    write(root / "split.json", make_split(manifest))
    summary = dict(sources=len(sources), pages=sum(len(s["pages"]) for s in sources),
        families=len({s["family_id"] for s in sources}), domains=dict(Counter(s["domain"] for s in sources)),
        draft_nodes=sum(len(a["nodes"]) for a in annotations), reviewed_annotations=0,
        gaps=["Pilot 3 sources x 4 target domains is not met", "No new blind diverse-layout test set",
              "Legacy alignment requires source-based review", "No independent annotation review yet",
              "No paired four-engine heading runs yet"])
    write(root / "reports/bootstrap.json", summary)
    return summary
