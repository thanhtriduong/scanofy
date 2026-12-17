"""Apply explicit source-reviewed annotation decisions, preserving previous revisions."""
from pathlib import Path

from .data import digest, load_manifest, read, validate_annotation, write


def apply_review(root, specification):
    root = Path(root)
    manifest = load_manifest(root)
    specs = read(specification)
    results = []
    for source in manifest["sources"]:
        key = source["source_id"]
        if key not in specs:
            continue
        decisions = specs[key]
        if decisions["reviewed_pages"] != source["pages"]:
            raise ValueError("Complete review must cover every materialized source page")
        evidence_path = root / "evidence" / f"{key}.source-lines.json"
        evidence = read(evidence_path)
        if evidence["source_sha256"] != source["sha256"]:
            raise ValueError("Source line evidence is stale")
        lines = {line["id"]: line for line in evidence["lines"]}
        nodes = []
        for decision in decisions["nodes"]:
            node = dict(decision)
            ids = node.pop("lines", [])
            if ids:
                selected = [lines[i] for i in ids]
                node["text"] = " ".join(line["text"] for line in selected)
                node["regions"] = [dict(page=line["page"], bbox=line["bbox"]) for line in selected]
                node["source_line_ids"] = ids
            node.setdefault("parent_id", None)
            node.setdefault("depth", None)
            node.setdefault("regions", [])
            nodes.append(node)
        annotation = dict(version=manifest["version"], source_id=key, source_sha256=source["sha256"],
            status="reviewed", annotator="Codex-source-review", reviewer="Codex-self-review", complete=True,
            independent_review=False, basis="All materialized pages visually inspected; embedded PDF text supplies coordinates where available.",
            reviewed_pages=decisions["reviewed_pages"], review_notes=decisions.get("notes", []),
            source_evidence_sha256=digest(evidence), decisions_sha256=digest(decisions), nodes=nodes)
        validate_annotation(annotation, source)
        target = root / source["annotation"]
        old = read(target)
        write(root / "annotation_history" / key / f"{digest(old)}.json", old)
        write(target, annotation)
        results.append(dict(source_id=key, headings=sum(n["role"] == "section_heading" for n in nodes), nodes=len(nodes)))
    return results


if __name__ == "__main__":
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("specification", type=Path)
    args = parser.parse_args()
    print(json.dumps(apply_review(args.root, args.specification)))
