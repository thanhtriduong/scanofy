"""Source-anchored hierarchy metrics. No OCR/model calls or application DB access."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re


def _tree(data, reference=False):
    if not isinstance(data, dict) or not re.fullmatch(r"[0-9a-f]{64}", data.get("source_fingerprint", "")):
        raise ValueError("A source_fingerprint SHA256 is required.")
    nodes = data.get("nodes")
    if not isinstance(nodes, list) or not nodes or len(nodes) > 100000:
        raise ValueError("Expected 1–100000 nodes.")
    indexed, owners = {}, Counter()
    for node in nodes:
        if not isinstance(node, dict) or not isinstance(node.get("id"), str) or not node["id"] or node["id"] in indexed:
            raise ValueError("Node IDs must be unique nonempty strings.")
        if node.get("node_type") not in {"document", "chapter", "section", "block"}:
            raise ValueError("Unsupported node_type.")
        blocks = node.get("block_ids")
        if not isinstance(blocks, list) or any(not isinstance(b, str) or not b for b in blocks):
            raise ValueError("block_ids must be a string list.")
        if node["node_type"] != "document" and not blocks:
            raise ValueError("Every non-root node needs direct source anchors.")
        if type(node.get("order_index")) is not int or node["order_index"] < 0:
            raise ValueError("Each node needs a nonnegative order_index.")
        if node.get("level") is not None and (type(node["level"]) is not int or node["level"] < 0):
            raise ValueError("level must be a nonnegative integer.")
        start, end = node.get("page_start"), node.get("page_end")
        if (start is not None or end is not None) and (type(start) is not int or type(end) is not int or not 1 <= start <= end):
            raise ValueError("Page ranges must be positive ordered integers or both null.")
        indexed[node["id"]] = node
        owners.update(blocks)
    roots = [node for node in nodes if node.get("parent_id") is None]
    if len(roots) != 1 or roots[0]["node_type"] != "document" or roots[0]["block_ids"]:
        raise ValueError("Expected one document root without direct blocks.")
    root = roots[0]["id"]
    if len({n["order_index"] for n in nodes}) != len(nodes):
        raise ValueError("order_index must be unique.")
    paths = {root: []}
    for node in nodes:
        pending, visiting, current = [], set(), node["id"]
        while current not in paths:
            if current in visiting or current not in indexed:
                raise ValueError("Cycle or missing parent.")
            visiting.add(current)
            if len(visiting) > 64:
                raise ValueError("Tree depth exceeds the evaluation limit64.")
            pending.append(current)
            current = indexed[current].get("parent_id")
        for item in reversed(pending):
            parent = indexed[item]["parent_id"]
            paths[item] = paths[parent] + [parent]
        if node.get("level") is not None and node["level"] != len(paths[node["id"]]):
            raise ValueError("Declared level differs from actual parent depth.")
        if node["id"] != root and node["node_type"] == "document":
            raise ValueError("Only the root may be a document.")
    if reference and any(value != 1 for value in owners.values()):
        raise ValueError("Ground truth must assign each block exactly once.")
    return indexed, root, paths, owners


def _prf(predicted, expected):
    predicted, expected = Counter(predicted), Counter(expected)
    matched = sum((predicted & expected).values())
    p, r = sum(predicted.values()), sum(expected.values())
    precision = matched / p if p else (1.0 if not r else 0.0)
    recall = matched / r if r else 1.0
    return dict(precision=precision, recall=recall,
        f1=2 * precision * recall / (precision + recall) if precision + recall else 0.0,
        matched=matched, predicted=p, reference=r)


def evaluate(reference, prediction):
    ref, rr, rp, rb = _tree(reference, reference=True)
    pred, pr, pp, pb = _tree(prediction)
    if reference["source_fingerprint"] != prediction["source_fingerprint"]:
        raise ValueError("Cannot compare trees from different source snapshots.")
    def anchors(nodes, root):
        return {key: ("root",) if key == root else ("node", *sorted(n["block_ids"])) for key, n in nodes.items()}
    ra, pa = anchors(ref, rr), anchors(pred, pr)
    def heading(nodes, anchor):
        return [anchor[key] for key, n in nodes.items() if n["node_type"] in {"chapter", "section"}]
    def edges(nodes, anchor, root):
        return [(anchor[n["parent_id"]], anchor[key]) for key, n in nodes.items() if key != root]
    def ancestors(nodes, anchor, paths):
        return [(block, anchor[parent]) for key, n in nodes.items() for block in n["block_ids"]
            for parent in paths[key] + [key] if nodes[parent]["node_type"] in {"chapter", "section"}]
    def order(nodes, anchor, root):
        sequence = [anchor[n["id"]] for n in sorted(nodes.values(), key=lambda n: n["order_index"]) if n["id"] != root]
        return list(zip(sequence, sequence[1:]))
    by_anchor = {anchor: n for key, n in pred.items() for anchor in [pa[key]]}
    aligned = [(n, by_anchor[ra[key]]) for key, n in ref.items() if ra[key] in by_anchor]
    headings = _prf(heading(pred, pa), heading(ref, ra))
    parent_edges = _prf(edges(pred, pa, pr), edges(ref, ra, rr))
    ancestor_links = _prf(ancestors(pred, pa, pp), ancestors(ref, ra, rp))
    order_links = _prf(order(pred, pa, pr), order(ref, ra, rr))
    covered = sum(1 for b in rb if pb[b] == 1)
    typed = sum(n["node_type"] == p["node_type"] for n, p in aligned)
    depths = sum(len(rp[n["id"]]) == len(pp[p["id"]]) for n, p in aligned)
    page_pairs = [(n, p) for n, p in aligned if n.get("page_start") is not None and n.get("page_end") is not None]
    return dict(version="hierarchy-metrics-v1", source_fingerprint=reference["source_fingerprint"],
        reference_review_status=reference.get("review_status", "unreviewed"),
        heading=headings, parent_edge=parent_edges, block_ancestor=ancestor_links, order_adjacency=order_links,
        source_coverage=covered / len(rb) if rb else 1.0, missing_blocks=len(set(rb) - set(pb)),
        unexpected_blocks=len(set(pb) - set(rb)), duplicate_assignments=sum(max(0, count - 1) for count in pb.values()),
        aligned_nodes=len(aligned), reference_nodes=len(ref), predicted_nodes=len(pred),
        node_type_accuracy=typed / len(ref), depth_accuracy=depths / len(ref),
        page_range_accuracy=sum((n["page_start"], n["page_end"]) == (p.get("page_start"), p.get("page_end")) for n, p in page_pairs) / len(page_pairs) if page_pairs else None,
        exact_structure=(parent_edges["f1"] == headings["f1"] == order_links["f1"] == 1.0
            and covered == len(rb) and not set(pb) - set(rb) and len(aligned) == len(ref) == len(pred) and typed == depths == len(ref)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--prediction", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        raw_reference, raw_prediction = args.reference.read_bytes(), args.prediction.read_bytes()
        result = evaluate(json.loads(raw_reference), json.loads(raw_prediction))
        result["reference_sha256"] = hashlib.sha256(raw_reference).hexdigest()
        result["prediction_sha256"] = hashlib.sha256(raw_prediction).hexdigest()
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Hierarchy report: {args.output}")
    except (ValueError, OSError, TypeError) as exc:
        parser.exit(2, f"Invalid hierarchy evaluation: {exc}\n")


if __name__ == "__main__":
    main()
