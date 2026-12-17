"""Development study of fragment merging, the structural decoder and engine routing on the reference folds.

Same probability models for every arm: the reference study's candidate fold boosters (hash-checked) and a logistic
regression fit on the same training folds. The decoder's jump cost is chosen per held-out fold on the other folds'
out-of-fold results only (nested), never on the fold being scored. Fixes and breaks are counted per source heading.
The merge rules were written after looking at these development splits, so this is development evidence only.
"""
from collections import Counter, defaultdict
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "be"))

import numpy as np

from .alignment import ordered
from .compare import FoldBooster, SklearnPredictor, load_reference, v1_unified
from .data import digest, file_hash, load_manifest, read, write
from .decoder import decode, parents
from .fragments import MERGE_VERSION, expand, merge, merge_quality
from .pipeline import macro_metrics, score_source
from .pilot_study import without_geometry

COSTS = (0.25, 0.5, 1.0, 2.0)
CANDIDATE = "mixed_bbox_dropout"


def node_outcomes(annotation, alignment, predicted):
    """Per source heading: detected / right level / right parent, with the same rules as score_source."""
    truth = {n["id"]: n for n in annotation["nodes"] if n["role"] == "section_heading" and not n.get("context_only")}
    nodes = {n["id"]: n for n in annotation["nodes"]}
    owner = {b: l["node_id"] for l in alignment["links"] if l["relation"] in {"one_to_one", "split"} for b in l["block_ids"]}
    up = parents(predicted)
    result = {nid: dict(hit=False, level=False, parent=False,
                        evaluable=not (n.get("parent_id") and nodes[n["parent_id"]].get("context_only")))
              for nid, n in truth.items()}
    seen = set()
    for block, level in predicted:
        nid = owner.get(block)
        if level <= 0 or nid not in truth or nid in seen:
            continue
        seen.add(nid)
        guessed_block = up[block]
        guessed = owner.get(guessed_block) if guessed_block is not None else None
        result[nid].update(hit=True, level=level == truth[nid]["depth"],
            parent=result[nid]["evaluable"] and (guessed_block is None or guessed is not None)
                   and guessed == truth[nid].get("parent_id"))
    return result


def levels_of(predicted, classes, cost):
    if cost == 0:
        return [(p["block_id"], p["level"]) for p in predicted]
    path = decode([p["probabilities"] for p in predicted], classes, jump_cost=cost)
    return [(p["block_id"], int(level)) for p, level in zip(predicted, path)]


def study(root, reference, output):
    root, reference, output = Path(root), Path(reference), Path(output)
    if output.exists():
        raise ValueError("Study exists; keep it and choose a new revision")
    protocol, dataset = load_reference(reference)
    manifest = load_manifest(root)
    sources = {s["source_id"]: s for s in manifest["sources"]}
    folds, selected = protocol["family_folds"], protocol["coverage"]
    keys = {(c["source_id"], c["engine"], c["run_id"]) for c in selected}
    rows = [r for r in dataset["rows"] if (r["source_id"], r["engine"], r["run_id"]) in keys]
    names = dataset["feature_names"]
    output.mkdir(parents=True)
    records, outcomes, merges, timing = [], {}, [], defaultdict(list)
    for fold in sorted(set(folds.values())):
        training = [r for r in rows if folds[r["family_id"]] != fold]
        models = {"candidate": FoldBooster(reference / f"fold-{fold}" / CANDIDATE),
                  "logistic": SklearnPredictor("logistic", without_geometry(training, root), names)}
        for cohort in [c for c in selected if folds[c["family_id"]] == fold]:
            source = sources[cohort["source_id"]]
            annotation = read(root / source["annotation"])
            normalized = read(root / "runs" / source["source_id"] / cohort["engine"] / cohort["run_id"] / "normalized.json")
            alignment = read(root / "alignments" / source["source_id"] / f"{cohort['run_id']}.json")
            started = time.perf_counter()
            merged, mapping = merge(normalized)
            timing["merge"].append(time.perf_counter() - started)
            merges.append({**cohort, **merge_quality(mapping, alignment, annotation)})
            typed = sum(b["block_type"] in {"heading", "title"} for b in normalized["blocks"]) >= 2
            arms = {}
            for joined, document in (("plain", normalized), ("merged", merged)):
                rules = v1_unified(document, rules_only=True)
                if joined == "merged":
                    rules = expand(rules, mapping, normalized)
                arms[f"B1_rules|{joined}"] = [(p["block_id"], p["level"]) for p in rules]
                for name, model in models.items():
                    predicted = model.predict(document)
                    for cost in (0,) + COSTS:
                        started = time.perf_counter()
                        sequence = levels_of(predicted, model.classes, cost)
                        timing[f"decode:{cost}"].append(time.perf_counter() - started)
                        if joined == "merged":
                            sequence = [(p["block_id"], p["level"]) for p in expand(
                                [dict(block_id=b, level=l) for b, l in sequence], mapping, normalized)]
                        arms[f"{name}|{joined}|cost={cost}"] = sequence
                        if cost == 0:
                            # Routing rule fixed in advance of scoring: an engine that types headings goes to rules.
                            arms[f"route_{name}|{joined}"] = arms[f"B1_rules|{joined}"] if typed else sequence
            order = {b["id"]: i for i, b in enumerate(ordered(normalized))}
            for arm, sequence in arms.items():
                sequence = sorted(sequence, key=lambda item: order[item[0]])
                score = score_source(annotation, alignment, sequence)
                per_node = node_outcomes(annotation, alignment, sequence)
                assert sum(o["hit"] for o in per_node.values()) == score["true_positive"]
                records.append({**cohort, "variant": arm, "fold": fold, **score})
                outcomes[f"{arm}|{cohort['source_id']}|{cohort['engine']}"] = per_node
        print(f"fold {fold} done", flush=True)
    # Nested decoder cost: chosen on the other folds' records, per model and merge setting.
    nested = []
    for name in ("candidate", "logistic"):
        for joined in ("plain", "merged"):
            choice = {}
            for fold in sorted(set(folds.values())):
                def value(cost):
                    chosen = [r for r in records if r["fold"] != fold and r["variant"] == f"{name}|{joined}|cost={cost}"]
                    metrics = macro_metrics(chosen)
                    return (metrics["parent_accuracy"] or 0, metrics["f1"] or 0, -cost)
                choice[fold] = max((0,) + COSTS, key=value)
                for record in records:
                    if record["fold"] == fold and record["variant"] == f"{name}|{joined}|cost={choice[fold]}":
                        nested.append({**record, "variant": f"{name}|{joined}|decoder_nested", "jump_cost": choice[fold]})
                        key = f"{name}|{joined}|cost={choice[fold]}|{record['source_id']}|{record['engine']}"
                        outcomes[f"{name}|{joined}|decoder_nested|{record['source_id']}|{record['engine']}"] = outcomes[key]
            write(output / f"nested-cost-{name}-{joined}.json", choice)
    records.extend(nested)
    def changes(after, before):
        fixed, broken = Counter(), Counter()
        for key, per_node in outcomes.items():
            if not key.startswith(after + "|"):
                continue
            tail = key[len(after) + 1:]
            base = outcomes.get(f"{before}|{tail}")
            if base is None:
                continue
            for nid, o in per_node.items():
                for field in ("hit", "level", "parent"):
                    fixed[field] += o[field] and not base[nid][field]
                    broken[field] += base[nid][field] and not o[field]
        return dict(fixed=dict(fixed), broken=dict(broken))
    comparisons = {}
    for name in ("candidate", "logistic"):
        comparisons[f"{name}: merge vs plain"] = changes(f"{name}|merged|cost=0", f"{name}|plain|cost=0")
        comparisons[f"{name}: decoder vs argmax (plain)"] = changes(f"{name}|plain|decoder_nested", f"{name}|plain|cost=0")
        comparisons[f"{name}: decoder vs argmax (merged)"] = changes(f"{name}|merged|decoder_nested", f"{name}|merged|cost=0")
        comparisons[f"{name}: route vs model (merged)"] = changes(f"route_{name}|merged", f"{name}|merged|cost=0")
    comparisons["B1: merge vs plain"] = changes("B1_rules|merged", "B1_rules|plain")
    summary = {}
    for variant in sorted({r["variant"] for r in records}):
        chosen = [r for r in records if r["variant"] == variant]
        summary[variant] = dict(
            per_engine={e: macro_metrics([r for r in chosen if r["engine"] == e]) for e in sorted({r["engine"] for r in chosen})},
            per_domain_engine={f"{d}|{e}": macro_metrics([r for r in chosen if r["domain"] == d and r["engine"] == e])
                               for d in sorted({r["domain"] for r in chosen}) for e in sorted({r["engine"] for r in chosen})})
    merge_totals = {e: dict(sum((Counter({k: v for k, v in m.items() if isinstance(v, int)}) for m in merges
                                 if m["engine"] == e), Counter())) for e in sorted({m["engine"] for m in merges})}
    write(output / "records.json", records)
    write(output / "outcomes.json", outcomes)
    write(output / "merges.json", merges)
    write(output / "summary.json", dict(exploratory=True,
        purpose="development study; merge rules were written while inspecting these splits", reference=str(reference),
        reference_protocol_sha256=digest(protocol), merge_version=MERGE_VERSION, costs=COSTS,
        decoder_selection="nested over folds: cost chosen on the other folds' OOF records",
        routing="B1 rules when the engine output has >= 2 heading/title blocks, else the model",
        merge_quality=merge_totals, fixes_and_breaks=comparisons,
        seconds=dict({k: float(np.mean(v)) for k, v in timing.items()}),
        variants=summary, code_sha256={p.name: file_hash(p) for p in Path(__file__).parent.glob("*.py")}))
    return summary


if __name__ == "__main__":
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = study(args.root, args.reference, args.output)
    print(json.dumps({v: s["per_engine"] for v, s in result.items() if "cost=" not in v}, indent=1))
