"""Dataset assembly and source-ID metrics. Proposed labels remain exploratory."""
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

from .alignment import bbox, ocr_key, overlap, validate_alignment
from .data import digest, load_manifest, local_path, read, validate_split, write
from .decoder import parents
from .features import FEATURE_VERSION, contract_hash, extract


def build(root, allow_draft=False):
    root = Path(root)
    manifest = load_manifest(root)
    split = validate_split(manifest, read(root / "split.json"))
    rows, cohorts, names, snapshots = [], [], None, {}
    for source in manifest["sources"]:
        annotation = read(local_path(root, source["annotation"]))
        snapshots[source["annotation"]] = digest(annotation)
        approved = annotation["status"] in {"reviewed", "independent_review"} and annotation["complete"]
        for record_path in sorted((root / "runs" / source["source_id"]).glob("*/*/record.json")):
            record = read(record_path)
            snapshots[record_path.relative_to(root).as_posix()] = digest(record)
            if record["source_sha256"] != source["sha256"]:
                raise ValueError("Engine run source hash mismatch")
            cohort = dict(source_id=source["source_id"], family_id=source["family_id"],
                domain=source["domain"], engine=record["engine"], run_id=record["run_id"],
                split=split["assignments"][source["source_id"]], status=record["status"])
            cohort["started_at"] = record.get("provenance", {}).get("utc_started_at", "")
            cohorts.append(cohort)
            if record["status"] != "completed":
                continue
            normalized = read(record_path.parent / "normalized.json")
            snapshots[(record_path.parent / "normalized.json").relative_to(root).as_posix()] = digest(normalized)
            if record.get("normalized_sha256") != digest(normalized):
                raise ValueError("Engine output changed after record was written")
            alignment_path = root / "alignments" / source["source_id"] / f"{record['run_id']}.json"
            if not alignment_path.exists():
                continue
            alignment = validate_alignment(read(alignment_path), annotation, normalized)
            snapshots[alignment_path.relative_to(root).as_posix()] = digest(alignment)
            reviewed_alignment = all(link["status"] == "reviewed" for link in alignment["links"])
            if not allow_draft and (not approved or not reviewed_alignment or not alignment["negatives_reviewed"]):
                continue
            pure, excluded = {}, set()
            nodes = {node["id"]: node for node in annotation["nodes"]}
            for link in alignment["links"]:
                if link["relation"] == "one_to_one":
                    pure[link["block_ids"][0]] = nodes[link["node_id"]]
                else:
                    excluded.update(link["block_ids"])
            # Incomplete GT cannot establish negatives. Permit only explicit labelled nodes.
            can_negative = annotation["complete"] and (alignment["negatives_reviewed"] or allow_draft)
            feature_rows, current_names = extract(normalized)
            pages = {page["page_number"]: page for page in normalized["pages"]}
            raw_blocks = {block["id"]: block for block in normalized["blocks"]}
            # Unmatched/split source headings must never silently become body negatives.
            uncertain_regions = [region for node in annotation["nodes"] if node["role"] in {"section_heading", "uncertain"}
                                 for region in node.get("regions", [])]
            names = current_names
            for feature_row in feature_rows:
                key = feature_row["block_id"]
                if key in excluded:
                    continue
                node = pure.get(key)
                if not node and not can_negative:
                    continue
                if not node and any(region["page"] == raw_blocks[key]["page_number"] and
                                    overlap(region["bbox"], bbox(raw_blocks[key], pages)) >= 0.3 for region in uncertain_regions):
                    continue
                if not node and bbox(raw_blocks[key], pages) is None:
                    text = ocr_key(raw_blocks[key].get("text"))
                    possible_heading = any(n["role"] == "section_heading" and
                        any(r["page"] == raw_blocks[key]["page_number"] for r in n.get("regions", [])) and
                        SequenceMatcher(None, text, ocr_key(n["text"])).ratio() >= .5 for n in annotation["nodes"])
                    if possible_heading:
                        continue
                if node and node["role"] == "uncertain":
                    continue
                rows.append({**cohort, **feature_row, "label": node["depth"] if node and node["role"] == "section_heading" else 0,
                    "node_id": node["id"] if node else None, "role": node["role"] if node else "body",
                    "annotation_sha256": digest(annotation), "alignment_sha256": digest(alignment),
                    "exploratory": not (approved and reviewed_alignment and alignment["negatives_reviewed"])})
    counts = Counter(row["family_id"] for row in rows)
    for row in rows:
        row["weight"] = 1 / counts[row["family_id"]]
    # Explicit deterministic run selection, not a choice of whichever attempt scored best.
    selected = {}
    for cohort in cohorts:
        key = (cohort["source_id"], cohort["engine"])
        if key not in selected or (cohort["started_at"], cohort["run_id"]) > (selected[key]["started_at"], selected[key]["run_id"]):
            selected[key] = cohort
    for cohort in cohorts:
        cohort["selected"] = selected[(cohort["source_id"], cohort["engine"])] is cohort
    output = dict(version=FEATURE_VERSION, manifest_sha256=digest(manifest), split_sha256=digest(split),
                  feature_names=names or [], feature_contract_sha256=contract_hash(names or []),
                  exploratory=allow_draft, snapshots=snapshots, rows=rows, cohorts=cohorts)
    write(root / "derived" / FEATURE_VERSION / ("exploratory.json" if allow_draft else "dataset.json"), output)
    return output


def score_source(annotation, alignment, predicted):
    """predicted = [(block_id, level)], all candidates, with no GT-informed filtering."""
    truth = {node["id"]: node for node in annotation["nodes"] if node["role"] == "section_heading"
             and not node.get("context_only")}
    all_nodes = {node["id"]: node for node in annotation["nodes"]}
    block_to_node = {}
    for link in alignment["links"]:
        if link["relation"] in {"one_to_one", "split"}:
            for block_id in link["block_ids"]:
                block_to_node[block_id] = link["node_id"]
    predicted = list(predicted)
    predicted_parent = parents(predicted)
    hits, parent_hits, depth_hits, observed, evaluable = set(), 0, 0, 0, 0
    seen = set()
    for block_id, level in predicted:
        if level <= 0:
            continue
        observed += 1
        node_id = block_to_node.get(block_id)
        if node_id not in truth or node_id in seen:
            continue
        seen.add(node_id)
        hits.add(node_id)
        node = truth[node_id]
        up = node.get("parent_id")
        contextual = up is not None and all_nodes[up].get("context_only", False)
        actual_parent_block = predicted_parent[block_id]
        guessed_parent = block_to_node.get(actual_parent_block) if actual_parent_block is not None else None
        # Unknown predicted parent is not the same as a true document-root parent.
        if not contextual and (actual_parent_block is None or guessed_parent is not None) and guessed_parent == up:
            parent_hits += 1
        depth_hits += level == node["depth"]
    evaluable = sum(not (n.get("parent_id") and all_nodes[n["parent_id"]].get("context_only", False)) for n in truth.values())
    precision = len(hits) / observed if observed else 0.0
    recall = len(hits) / len(truth) if truth else 0.0
    return dict(headings=len(truth), predicted=observed, true_positive=len(hits),
        precision=precision, recall=recall, f1=2 * precision * recall / (precision + recall) if precision + recall else 0.0,
        parent_accuracy=parent_hits / evaluable if evaluable else None,
        parent_evaluable=evaluable, contextual=len(truth) - evaluable,
        level_accuracy=depth_hits / len(truth) if truth else None)


def macro_metrics(records):
    """Equal weight per family, and within family per source/run."""
    grouped = defaultdict(list)
    for record in records:
        grouped[record["family_id"]].append(record)
    keys = ("f1", "parent_accuracy", "level_accuracy")
    families = []
    for family, group in grouped.items():
        item = {"family_id": family}
        for key in keys:
            values = [r[key] for r in group if r.get(key) is not None]
            item[key] = sum(values) / len(values) if values else None
        families.append(item)
    return {key: sum(values) / len(values) if (values := [f[key] for f in families if f[key] is not None]) else None
            for key in keys}
