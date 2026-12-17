"""Exploratory grouped CV on the development pilot, including cross-engine transfer.

All variants of a family stay together. No source is relabelled as a blind test.
"""
from collections import Counter, defaultdict
from pathlib import Path
import random
import sys
import shutil

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "be"))

import numpy as np

from .alignment import bbox, overlap, propose, validate_alignment
from .data import digest, file_hash, load_manifest, read, write
from .decoder import parents
from .experiment import ENGINE_FEATURES, inference_hash, probabilities
from .features import FEATURE_VERSION, NEUTRAL, contract_hash, extract
from .pipeline import build, macro_metrics, score_source


def family_folds(manifest, folds=3):
    domains, assigned = defaultdict(set), {}
    for source in manifest["sources"]:
        domains[source["domain"]].add(source["family_id"])
    offset = 0
    for domain in sorted(domains):
        for i, family in enumerate(sorted(domains[domain])):
            if family not in assigned:
                assigned[family] = (i + offset) % folds
        offset = (offset + len(domains[domain])) % folds
    return assigned


class BoosterPredictor:
    """Explicit research adapter for an existing booster, not a production contract override."""
    def __init__(self, booster, names, classes):
        self.booster, self.names, self.classes = booster, names, list(map(int, classes))

    def predict(self, normalized, jump_cost=0):
        rows, names = extract(normalized)
        if not rows:
            return []
        matrix = np.asarray([[r["features"][f] for f in self.names] for r in rows], dtype=float)
        scores = probabilities(self.booster, matrix, self.classes)
        return [dict(block_id=row["block_id"], level=self.classes[int(p.argmax())],
                     confidence=float(max(p))) for row, p in zip(rows, scores)]


def fit(rows, names, output):
    import lightgbm as lgb
    classes = sorted({r["label"] for r in rows})
    if len(classes) < 2:
        raise ValueError("Training fold needs at least two classes")
    counts, families = Counter(r["label"] for r in rows), Counter(r["family_id"] for r in rows)
    # Equal total family mass, then temper class imbalance. Engine variants are not independent families.
    weights = np.asarray([1 / families[r["family_id"]] / (counts[r["label"]] / len(rows)) ** 0.5 for r in rows])
    # Preserve relative family/class weights, but keep regularisation and Hessian
    # thresholds independent of the number of rows in this small pilot.
    weights *= np.asarray([r.get("augmentation_mass", 1.0) for r in rows])
    weights *= sum(r.get("augmentation_mass", 1.0) for r in rows) / weights.sum()
    matrix = np.asarray([[r["features"][f] for f in names] for r in rows], dtype=float)
    model = lgb.LGBMClassifier(n_estimators=180, learning_rate=.04, num_leaves=7, min_child_samples=3,
        reg_lambda=2.0, random_state=17, deterministic=True, force_col_wise=True, n_jobs=4, verbosity=-1)
    model.fit(matrix, np.asarray([classes.index(r["label"]) for r in rows]), sample_weight=weights,
        feature_name=names, categorical_feature=[n for n in ("block_type", "prev_type", "next_type") if n in names])
    output.mkdir(parents=True, exist_ok=True)
    model.booster_.save_model(str(output / "model.txt"))
    write(output / "model.json", dict(version="heading-model-v2", feature_version=FEATURE_VERSION, features=names,
        feature_contract_sha256=contract_hash(names), classes=classes, model_sha256=file_hash(output / "model.txt"),
        inference_sha256=inference_hash(), exploratory=True, deployment_approved=False, jump_cost=0,
        training_families=sorted(families), training_engines=sorted({r["engine"] for r in rows}),
        parameters=model.get_params(), training_rows=len(rows)))
    gain = model.booster_.feature_importance(importance_type="gain")
    total = float(sum(gain))
    write(output / "feature-importance.json", sorted([
        dict(feature=name, gain=float(value), share=float(value / total) if total else 0)
        for name, value in zip(names, gain)], key=lambda item: -item["gain"]))
    return BoosterPredictor(model.booster_, names, classes)


def without_geometry(rows, root):
    """Training-only missing-geometry augmentation; validation retains actual OCR evidence."""
    lookup = {}
    for row in rows:
        key = (row["source_id"], row["engine"], row["run_id"])
        if key in lookup:
            continue
        normalized = read(Path(root) / "runs" / key[0] / key[1] / key[2] / "normalized.json")
        copied = {**normalized, "blocks": [{**b, "bbox": None, "coordinate_system": None} for b in normalized["blocks"]]}
        features, _ = extract(copied)
        lookup[key] = {r["block_id"]: r["features"] for r in features}
    result = []
    for row in rows:
        result.append({**row, "augmentation_mass": .75})
        missing = lookup[(row["source_id"], row["engine"], row["run_id"])].get(row["block_id"])
        if missing:
            result.append({**row, "features": missing, "augmentation_mass": .25})
    return result


def external_pages(root, external_root, output, assignments, variants, frozen):
    """Diagnostic first-page transfer, reusing verified same-parent OCR artifacts only."""
    import lightgbm as lgb
    sources = read(Path(root) / "manifest.json")["sources"]
    external_root, output = Path(external_root), Path(output)
    records, coverage = [], []
    override_path = Path(root) / "curation/external-page-alignment.json"
    overrides = read(override_path) if override_path.exists() else []
    for sample in load_manifest(external_root)["sources"]:
        provenance = sample.get("provenance", {})
        parent_hash = provenance.get("parent_sha256")
        matches = [s for s in sources if s.get("parent_sha256") == parent_hash]
        if len(matches) != 1 or provenance.get("parent_pages") != [1] or sample["pages"] != [1]:
            continue
        source = matches[0]
        if source.get("parent_pages", [])[0] != 1:
            continue
        original = read(Path(root) / source["annotation"])
        kept = {n["id"]: dict(n) for n in original["nodes"] if any(r["page"] == 1 for r in n.get("regions", []))}
        for n in kept.values():
            n["regions"] = [r for r in n["regions"] if r["page"] == 1]
        annotation = {**original, "nodes": list(kept.values())}
        fold = assignments[source["family_id"]]
        models = {"frozen_wikipedia04": frozen} if frozen else {}
        for variant in variants:
            folder = output / f"fold-{fold}" / variant
            if folder.exists():
                meta = read(folder / "model.json")
                if source["family_id"] in meta["training_families"]:
                    raise ValueError("External sample family leaked into training")
                models[variant] = BoosterPredictor(lgb.Booster(model_file=str(folder / "model.txt")), meta["features"], meta["classes"])
        for engine in ("mineru", "paddleocr", "vintern", "chandra"):
            available = [read(p) for p in (external_root / "runs" / sample["source_id"] / engine).glob("*/record.json")]
            # Completed cached artifacts may be reused; timeout attempts remain in coverage.
            completed = [r for r in available if r["status"] == "completed"]
            coverage.append(dict(source_id=source["source_id"], sample_id=sample["source_id"], engine=engine,
                                 page=1, statuses=dict(Counter(r["status"] for r in available))))
            if not completed:
                continue
            record = sorted(completed, key=lambda r: r["run_id"])[-1]
            if record["source_sha256"] != sample["sha256"]:
                raise ValueError("External run input hash mismatch")
            normalized = read(external_root / "runs" / sample["source_id"] / engine / record["run_id"] / "normalized.json")
            if digest(normalized) != record["normalized_sha256"]:
                raise ValueError("External OCR output changed")
            alignment = propose(annotation, normalized, record["run_id"])
            for override in overrides:
                if override["source_id"] != source["source_id"] or override["engine"] != engine:
                    continue
                matching = [b for b in normalized["blocks"] if b["id"] == override["block_id"] and
                            digest(b.get("text")) == override["block_text_sha256"]]
                if len(matching) != 1:
                    raise ValueError("Reviewed external text alignment is stale")
                link = next(l for l in alignment["links"] if l["node_id"] == override["node_id"])
                link.update(block_ids=[override["block_id"]], relation="one_to_one", status="reviewed",
                            method="source_reviewed_partial_text", review_basis=override["basis"], text_complete=False)
            validate_alignment(alignment, annotation, normalized)
            write(output / "external-alignments" / source["source_id"] / f"{engine}.json", alignment)
            for variant, model in models.items():
                predicted = model.predict(normalized)
                score = score_source(annotation, alignment, [(p["block_id"], p["level"]) for p in predicted])
                records.append(dict(source_id=source["source_id"], family_id=source["family_id"], engine=engine,
                    variant=variant, fold=fold, pages=[1], source_annotation_sha256=digest(annotation),
                    parent_sha256=parent_hash, external_input_sha256=sample["sha256"], normalized_sha256=digest(normalized), **score))
    write(output / "external-pages.json", dict(exploratory=True, scope="verified first pages only; not the 59-page cohort",
                                               coverage=coverage, records=records))


def error_rows(source, annotation, alignment, normalized, predicted, variant, fold):
    truth = {n["id"]: n for n in annotation["nodes"] if n["role"] == "section_heading" and not n.get("context_only")}
    nodes = {n["id"]: n for n in annotation["nodes"]}
    raw = {b["id"]: b for b in normalized["blocks"]}
    pages = {p["page_number"]: p for p in normalized["pages"]}
    matched = {bid: link["node_id"] for link in alignment["links"] if link["relation"] in {"one_to_one", "split"} for bid in link["block_ids"]}
    pred_parent = parents([(p["block_id"], p["level"]) for p in predicted])
    found, result = set(), []
    def entry(kind, block_id=None, node_id=None, **extra):
        return dict(source_id=source["source_id"], family_id=source["family_id"], domain=source["domain"], variant=variant,
            fold=fold, kind=kind, block_id=block_id, node_id=node_id, page=raw[block_id]["page_number"] if block_id else None, **extra)
    for pred in predicted:
        if pred["level"] <= 0:
            continue
        bid, nid = pred["block_id"], matched.get(pred["block_id"])
        if nid not in truth or nid in found:
            roles = [n["role"] for n in annotation["nodes"] for r in n.get("regions", [])
                     if r["page"] == raw[bid]["page_number"] and overlap(r["bbox"], bbox(raw[bid], pages)) >= .3]
            result.append(entry("duplicate_fragment" if nid in found else "false_positive", bid, nid,
                source_roles=sorted(set(roles)), predicted_level=pred["level"], text=(raw[bid].get("text") or "")[:160]))
            continue
        found.add(nid)
        node = truth[nid]
        if pred["level"] != node["depth"]:
            result.append(entry("wrong_level", bid, nid, true_level=node["depth"], predicted_level=pred["level"]))
        parent = node.get("parent_id")
        if parent and nodes[parent].get("context_only"):
            continue
        actual_bid = pred_parent.get(bid)
        actual_parent = matched.get(actual_bid)
        if actual_parent != parent or (actual_bid is not None and actual_parent is None):
            result.append(entry("wrong_parent", bid, nid, true_parent=parent, predicted_parent=actual_parent))
    links = {l["node_id"]: l for l in alignment["links"]}
    for nid in set(truth) - found:
        relation = links.get(nid, {}).get("relation", "missing")
        result.append(entry("ocr_or_alignment_missing" if relation == "missing" else "segmentation_or_ambiguous" if relation in {"merged", "ambiguous"} else "model_missed_heading",
                            node_id=nid, relation=relation, heading=truth[nid]["text"][:160]))
    return result


def study(root, output, frozen_baseline=None, external_root=None, ablate_structure=False):
    root, output = Path(root), Path(output)
    if output.exists():
        raise ValueError("Study exists; preserve it and choose a new revision")
    manifest = load_manifest(root)
    if any(not read(root / s["annotation"])["complete"] for s in manifest["sources"]):
        raise ValueError("Complete source annotations before pilot CV")
    dataset = build(root, allow_draft=True)
    assignments = family_folds(manifest)
    selected = [c for c in dataset["cohorts"] if c["selected"] and c["status"] == "completed" and
                (root / "alignments" / c["source_id"] / f"{c['run_id']}.json").exists()]
    # Use the same latest run for training and evaluation; do not double-weight retries.
    run_keys = {(c["source_id"], c["engine"], c["run_id"]) for c in selected}
    rows = [r for r in dataset["rows"] if (r["source_id"], r["engine"], r["run_id"]) in run_keys]
    sources = {s["source_id"]: s for s in manifest["sources"]}
    all_names = dataset["feature_names"]
    names_old = [f for f in all_names if f not in NEUTRAL]
    variants = {"mineru_only": (names_old, "mineru"), "paddle_only": (names_old, "paddleocr"), "mixed_baseline": (names_old, None),
                "mixed_full": (all_names, None),
                "mixed_bbox_dropout": (all_names, None),
                "mixed_neutral": ([f for f in all_names if f not in ENGINE_FEATURES], None)}
    if ablate_structure:
        priors = {"structural_rank_hint", "document_has_chapter", "document_has_lesson", "document_has_articles",
                  "numbered_parent_conflict", "in_exercises", "after_callout"}
        variants["mixed_no_rank_dropout"] = ([f for f in all_names if f not in priors], None)
    output.mkdir(parents=True)
    write(output / "dataset-snapshot.json", dataset)
    write(output / "manifest-snapshot.json", manifest)
    for source in manifest["sources"]:
        write(output / "annotations" / f"{source['source_id']}.json", read(root / source["annotation"]))
    source_files = list(Path(__file__).parent.glob("*.py")) + [Path(__file__).resolve().parents[3] / "be/app/services/heading_model.py"]
    code_hashes = {}
    (output / "code-snapshot").mkdir()
    for path in source_files:
        name = "backend-heading_model.py" if path.name == "heading_model.py" else path.name
        shutil.copyfile(path, output / "code-snapshot" / name)
        code_hashes[name] = file_hash(path)
    from importlib.metadata import version
    write(output / "protocol.json", dict(exploratory=True, purpose="development grouped CV, not blind test", family_folds=assignments,
        dataset_sha256=digest(dataset), annotation_hashes={s["source_id"]: digest(read(root / s["annotation"])) for s in manifest["sources"]},
        candidates=list(variants), selection="Report all predefined variants; no hidden test tuning", missing_runs="not imputed",
        coverage=selected, feature_version=FEATURE_VERSION, code_sha256=code_hashes,
        packages={name: version(name) for name in ("lightgbm", "numpy", "scikit-learn", "pypdfium2")}))
    records, errors, classification, alignment_coverage = [], [], [], []
    frozen = None
    if frozen_baseline:
        import lightgbm as lgb
        baseline = Path(frozen_baseline)
        meta = read(baseline / "model.json")
        if file_hash(baseline / "model.txt") != meta["model_sha256"]:
            raise ValueError("Frozen baseline modified")
        frozen = BoosterPredictor(lgb.Booster(model_file=str(baseline / "model.txt")), meta["features"], meta["classes"])
    for fold in sorted(set(assignments.values())):
        training = [r for r in rows if assignments[r["family_id"]] != fold]
        validation = [c for c in selected if assignments[c["family_id"]] == fold]
        if not training or not validation:
            continue
        models = {}
        if frozen:
            models["frozen_wikipedia04"] = frozen
        for variant, (names, engine) in variants.items():
            subset = [r for r in training if engine is None or r["engine"] == engine]
            if not subset:
                continue
            if variant in {"mixed_bbox_dropout", "mixed_no_rank_dropout"}:
                subset = without_geometry(subset, root)
            models[variant] = fit(subset, names, output / f"fold-{fold}" / variant)
        for cohort in validation:
            source = sources[cohort["source_id"]]
            annotation = read(root / source["annotation"])
            normalized = read(root / "runs" / source["source_id"] / cohort["engine"] / cohort["run_id"] / "normalized.json")
            alignment = read(root / "alignments" / source["source_id"] / f"{cohort['run_id']}.json")
            truth_nodes = {n["id"]: n for n in annotation["nodes"] if n["role"] == "section_heading" and not n.get("context_only")}
            if not any(c["source_id"] == source["source_id"] and c["engine"] == cohort["engine"] for c in alignment_coverage):
                relations = Counter(l["relation"] for l in alignment["links"] if l["node_id"] in truth_nodes)
                alignment_coverage.append(dict(source_id=source["source_id"], engine=cohort["engine"],
                    headings=len(truth_nodes), relations=dict(relations),
                    pure_heading_recall_ceiling=relations["one_to_one"] / len(truth_nodes) if truth_nodes else None))
            for variant, model in models.items():
                predicted = model.predict(normalized)
                metrics = score_source(annotation, alignment, [(p["block_id"], p["level"]) for p in predicted])
                records.append({**cohort, "variant": variant, "fold": fold, **metrics})
                errors.extend({**e, "engine": cohort["engine"]} for e in error_rows(source, annotation, alignment, normalized, predicted, variant, fold))
                guesses = {p["block_id"]: p["level"] for p in predicted}
                for row in rows:
                    if row["source_id"] == source["source_id"] and row["engine"] == cohort["engine"] and row["run_id"] == cohort["run_id"]:
                        classification.append(dict(variant=variant, engine=cohort["engine"], source_id=source["source_id"],
                            family_id=source["family_id"], truth=row["label"], predicted=guesses.get(row["block_id"], 0)))
        print(f"fold {fold}: train families={len(set(r['family_id'] for r in training))}, held-out sources={len(set(c['source_id'] for c in validation))}", flush=True)
    summary = {}
    for variant in sorted({r["variant"] for r in records}):
        chosen = [r for r in records if r["variant"] == variant]
        summary[variant] = dict(macro=macro_metrics(chosen),
            per_engine={e: macro_metrics([r for r in chosen if r["engine"] == e]) for e in sorted({r["engine"] for r in chosen})},
            per_domain={d: macro_metrics([r for r in chosen if r["domain"] == d]) for d in sorted({r["domain"] for r in chosen})},
            errors=dict(Counter(e["kind"] for e in errors if e["variant"] == variant)))
    write(output / "records.json", records)
    write(output / "errors.json", errors)
    write(output / "alignment-coverage.json", alignment_coverage)
    from sklearn.metrics import confusion_matrix, f1_score
    classification_metrics = {}
    classes = sorted({r["label"] for r in rows})
    for variant in summary:
        classification_metrics[variant] = {}
        for engine in sorted({r["engine"] for r in classification}):
            group = [r for r in classification if r["variant"] == variant and r["engine"] == engine]
            if group:
                y, p = [r["truth"] for r in group], [r["predicted"] for r in group]
                classification_metrics[variant][engine] = dict(rows=len(group), classes=classes,
                    macro_f1=float(f1_score(y, p, labels=classes, average="macro", zero_division=0)),
                    heading_f1=float(f1_score(np.asarray(y) > 0, np.asarray(p) > 0, zero_division=0)),
                    confusion=confusion_matrix(y, p, labels=classes).tolist())
    write(output / "classification.json", classification_metrics)
    intervals = {}
    for candidate in ("mixed_full", "mixed_neutral", "mixed_bbox_dropout", "mixed_no_rank_dropout"):
        if candidate not in summary:
            continue
        intervals[candidate] = {}
        for engine in sorted({r["engine"] for r in records}):
            baseline_values, candidate_values = defaultdict(list), defaultdict(list)
            for record in records:
                if record["engine"] != engine:
                    continue
                if record["variant"] == "mineru_only":
                    baseline_values[record["family_id"]].append(record["f1"])
                elif record["variant"] == candidate:
                    candidate_values[record["family_id"]].append(record["f1"])
            common = sorted(set(baseline_values) & set(candidate_values))
            deltas = [np.mean(candidate_values[f]) - np.mean(baseline_values[f]) for f in common]
            rng = random.Random(17)
            sampled = [float(np.mean(rng.choices(deltas, k=len(deltas)))) for _ in range(1000)] if deltas else []
            intervals[candidate][engine] = dict(families=len(common), f1_delta=float(np.mean(deltas)) if deltas else None,
                percentile_95=list(map(float, np.quantile(sampled, [.025, .975]))) if sampled else None)
    write(output / "paired-deltas.json", dict(reference="mineru_only", intervals=intervals,
        limitation="Descriptive bootstrap over families of fixed OOF predictions, not nested retraining or a blind-test significance claim."))
    write(output / "summary.json", dict(exploratory=True, independently_reviewed=False, deployment_approved=False,
        sources_with_outputs=len({c["source_id"] for c in selected}), families_with_outputs=len({c["family_id"] for c in selected}),
        engines=sorted({c["engine"] for c in selected}), rows=len(rows), positive_rows=sum(r["label"] > 0 for r in rows), variants=summary))
    if external_root:
        external_pages(root, external_root, output, assignments, variants, frozen)
    # Final research artifacts use all available development rows after reporting out-of-fold performance.
    for variant, (names, engine) in variants.items():
        subset = [r for r in rows if engine is None or r["engine"] == engine]
        if subset:
            if variant in {"mixed_bbox_dropout", "mixed_no_rank_dropout"}:
                subset = without_geometry(subset, root)
            fit(subset, names, output / "final" / variant)
    return summary


if __name__ == "__main__":
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--external-pages", type=Path)
    parser.add_argument("--ablate-structure", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(study(args.root, args.output, args.baseline, args.external_pages, args.ablate_structure), indent=2))
    except Exception as error:
        if args.output.exists():
            write(args.output / "study-failed.json", dict(status="failed", error_type=type(error).__name__, error=str(error)))
        raise
