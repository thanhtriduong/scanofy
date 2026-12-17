"""Validation-first LightGBM experiments. Blind test is a separate, frozen operation."""
from collections import Counter
from pathlib import Path
import random

import numpy as np

from .data import digest, file_hash, read, write
from .decoder import decode
from .features import CONTEXT, NEUTRAL, FEATURE_VERSION, contract_hash, extract
from .pipeline import macro_metrics, score_source

ENGINE_FEATURES = {"block_type", "engine_level", "prev_type", "next_type"}
SIZE_FEATURES = {"size", "size_pct", "est_lines", "previous_size_ratio", "next_size_ratio"}


def inference_hash():
    return digest({"decoder": file_hash(Path(__file__).with_name("decoder.py")),
                   "feature_version": FEATURE_VERSION})


def verify_dataset(root, dataset):
    root = Path(root)
    if digest(read(root / "manifest.json")) != dataset["manifest_sha256"] or digest(read(root / "split.json")) != dataset["split_sha256"]:
        raise ValueError("Manifest/split changed after dataset build")
    if dataset["feature_contract_sha256"] != contract_hash(dataset["feature_names"]):
        raise ValueError("Feature extractor changed; rebuild dataset")
    for relative, expected in dataset.get("snapshots", {}).items():
        if digest(read(root / relative)) != expected:
            raise ValueError(f"Dataset input changed: {relative}")


class Baseline:
    def __init__(self, method):
        self.method = method

    def predict(self, normalized, jump_cost=0):
        from datetime import datetime, timezone
        from unittest.mock import patch
        from app.schemas.document import DocumentPreviewResponse, DocumentRead
        from app.services import hierarchy
        from .alignment import ordered
        if self.method == "B0":
            return [dict(block_id=b["id"], level=(b.get("heading_level") or 1) if b["block_type"] == "heading" else 0)
                    for b in ordered(normalized)]
        now = datetime.now(timezone.utc)
        doc = DocumentRead(id="research", user_id=None, filename="source.pdf", file_type="pdf", storage_url="isolated",
            status="parsed", profile=None, router_decision=None, created_at=now, updated_at=now)
        blocks = [{
            "confidence": None, "source_engine": None, "coordinate_system": None, **b} for b in normalized["blocks"]]
        preview = DocumentPreviewResponse(document=doc, pages=[{"raw_text": None, **p} for p in normalized["pages"]],
                                          blocks=blocks, source_engine="research")
        original = hierarchy.Context
        class RulesContext(original):
            def __init__(self, blocks, pages=None):
                super().__init__(blocks, None)
        if self.method == "B1":
            with patch.object(hierarchy, "Context", RulesContext):
                nodes = hierarchy.build_nodes(preview)
        else:
            nodes = hierarchy.build_nodes(preview)
        by_block = {bid: n for n in nodes if n.node_type not in {"document", "block"} and n.heading_basis != "callout"
                    for bid in n.block_ids}
        return [dict(block_id=b["id"], level=by_block[b["id"]].level if b["id"] in by_block and b["block_type"] != "title" else 0)
                for b in ordered(normalized)]


def probabilities(model, matrix, classes):
    scores = np.asarray(model.predict(matrix))
    if scores.ndim == 1:
        scores = np.column_stack([1 - scores, scores])
    if scores.shape[1] != len(classes):
        raise ValueError("Model class contract mismatch")
    return scores


class Predictor:
    def __init__(self, directory):
        import lightgbm as lgb
        self.directory = Path(directory)
        self.meta = read(self.directory / "model.json")
        names = self.meta["features"]
        if self.meta["feature_version"] != FEATURE_VERSION or self.meta["feature_contract_sha256"] != contract_hash(names):
            raise ValueError("Feature schema mismatch")
        if self.meta.get("inference_sha256") != inference_hash():
            raise ValueError("Decoder/runtime contract changed")
        if file_hash(self.directory / "model.txt") != self.meta["model_sha256"]:
            raise ValueError("Model hash mismatch")
        self.model = lgb.Booster(model_file=str(self.directory / "model.txt"))
        if self.model.feature_name() != names:
            raise ValueError("Model feature order mismatch")

    def predict(self, normalized, jump_cost=None):
        rows, names = extract(normalized)
        if not set(self.meta["features"]) <= set(names):
            raise ValueError("Missing serving features")
        if not rows:
            return []
        matrix = np.array([[r["features"][f] for f in self.meta["features"]] for r in rows])
        scores = probabilities(self.model, matrix, self.meta["classes"])
        classes = self.meta["classes"]
        cost = self.meta.get("jump_cost", 0) if jump_cost is None else jump_cost
        labels = decode(scores.tolist(), classes, jump_cost=cost) if cost > 0 else [classes[int(x.argmax())] for x in scores]
        return [dict(block_id=row["block_id"], level=int(label), probabilities=dict(zip(map(str, classes), map(float, score))),
                     confidence=float(max(score))) for row, label, score in zip(rows, labels, scores)]


def evaluate(root, dataset, predictor, split="val", jump_cost=0):
    root = Path(root)
    manifest = read(root / "manifest.json")
    by_source = {s["source_id"]: s for s in manifest["sources"]}
    records, coverage = [], []
    # Keep scheduled failures in coverage. Avoid choosing only the best run after seeing outcomes.
    cohorts = [c for c in dataset["cohorts"] if c["split"] == split and c.get("selected", True)]
    for cohort in cohorts:
        coverage.append(cohort)
        if cohort["status"] != "completed":
            # Existing GT remains the denominator even when the engine produced nothing.
            annotation = read(root / by_source[cohort["source_id"]]["annotation"])
            if not dataset["exploratory"] and (annotation["status"] != "independent_review" or not annotation["complete"]):
                raise ValueError("Formal evaluation requires complete, independently reviewed source annotations")
            empty = score_source(annotation, {"links": []}, [])
            records.append({**cohort, **empty})
            continue
        folder = root / "runs" / cohort["source_id"] / cohort["engine"] / cohort["run_id"]
        align_path = root / "alignments" / cohort["source_id"] / f"{cohort['run_id']}.json"
        if not align_path.exists():
            if not dataset["exploratory"]:
                raise ValueError("Formal evaluation cannot omit a scheduled run with missing alignment")
            continue
        annotation = read(root / by_source[cohort["source_id"]]["annotation"])
        if not dataset["exploratory"] and (annotation["status"] != "independent_review" or not annotation["complete"]):
            raise ValueError("Formal evaluation requires complete, independently reviewed source annotations")
        normalized = read(folder / "normalized.json")
        alignment = read(align_path)
        if not dataset["exploratory"] and (not alignment["negatives_reviewed"] or
                any(link["status"] != "reviewed" for link in alignment["links"])):
            raise ValueError("Formal evaluation requires reviewed alignment and negative coverage")
        predicted = predictor.predict(normalized, jump_cost=jump_cost)
        score = score_source(annotation, alignment, [(p["block_id"], p["level"]) for p in predicted])
        records.append({**cohort, **score})
    grouped = {}
    for key in ("engine", "domain"):
        grouped[key] = {value: macro_metrics([r for r in records if r[key] == value]) for value in sorted({r[key] for r in records})}
    # Family bootstrap rather than treating engine variants/blocks as independent observations.
    rng = random.Random(13)
    families = sorted({r["family_id"] for r in records})
    samples = []
    for _ in range(300 if len(families) >= 2 else 0):
        batch = []
        for i, family in enumerate(rng.choices(families, k=len(families))):
            batch.extend({**r, "family_id": f"bootstrap-{i}"} for r in records if r["family_id"] == family)
        value = macro_metrics(batch)["parent_accuracy"]
        if value is not None:
            samples.append(value)
    interval = list(map(float, np.quantile(samples, [0.025, 0.975]))) if samples else None
    return dict(split=split, macro=macro_metrics(records), by=grouped, records=records,
        coverage=dict(scheduled=len(coverage), completed=sum(c["status"] == "completed" for c in coverage), scored=len(records)),
        parent_accuracy_family_bootstrap_95=interval,
        exploratory=dataset["exploratory"] or any(r["exploratory"] for r in dataset["rows"]),
        warning="Partial legacy GT is diagnostic, not a blind end-to-end benchmark." if dataset["exploratory"] else None)


def train(root, dataset_path, output):
    import lightgbm as lgb
    root, output = Path(root), Path(output)
    dataset = read(dataset_path)
    verify_dataset(root, dataset)
    if dataset["feature_contract_sha256"] != contract_hash(dataset["feature_names"]):
        raise ValueError("Dataset feature contract mismatch")
    if output.exists():
        raise ValueError("Experiment output exists; choose a new directory")
    training = [r for r in dataset["rows"] if r["split"] == "train"]
    validation = [r for r in dataset["rows"] if r["split"] == "val"]
    if not training or not validation:
        raise ValueError("Need nonempty family-disjoint train and val data")
    classes = sorted({r["label"] for r in training})
    if len(classes) < 2 or not {r["label"] for r in validation} <= set(classes):
        raise ValueError("Insufficient class coverage in train")
    label_index = {c: i for i, c in enumerate(classes)}
    output.mkdir(parents=True)
    full = dataset["feature_names"]
    base = [f for f in full if f not in CONTEXT and f not in NEUTRAL]
    variants = {"E1": base, "E2": full, "no_engine": [f for f in full if f not in ENGINE_FEATURES],
                "no_size": [f for f in full if f not in SIZE_FEATURES]}
    summaries = {name: evaluate(root, dataset, Baseline(name)) for name in ("B0", "B1", "B2")}
    for name, names in variants.items():
        folder = output / name
        folder.mkdir()
        def matrix(rows):
            return np.array([[r["features"][f] for f in names] for r in rows], dtype=float)
        counts = Counter(r["label"] for r in training)
        weights = np.array([r["weight"] / (counts[r["label"]] / len(training)) ** 0.5 for r in training])
        model = lgb.LGBMClassifier(n_estimators=500, learning_rate=0.03, num_leaves=15, min_child_samples=15,
            reg_lambda=1.0, random_state=13, deterministic=True, force_col_wise=True, verbosity=-1, n_jobs=4)
        cats = [f for f in ("block_type", "prev_type", "next_type") if f in names]
        model.fit(matrix(training), np.array([label_index[r["label"]] for r in training]), sample_weight=weights,
            eval_set=[(matrix(validation), np.array([label_index[r["label"]] for r in validation]))],
            feature_name=names, categorical_feature=cats, callbacks=[lgb.early_stopping(40, verbose=False)])
        model.booster_.save_model(str(folder / "model.txt"))
        meta = dict(version="heading-model-v2", feature_version=FEATURE_VERSION, features=names,
            inference_sha256=inference_hash(),
            feature_contract_sha256=contract_hash(names), classes=classes, jump_cost=0,
            model_sha256=file_hash(folder / "model.txt"), dataset_sha256=file_hash(dataset_path),
            manifest_sha256=dataset["manifest_sha256"], split_sha256=dataset["split_sha256"],
            exploratory=dataset["exploratory"], deployment_approved=False,
            training_rows=len(training), validation_rows=len(validation), best_iteration=model.best_iteration_,
            parameters=model.get_params())
        from importlib.metadata import version
        meta["packages"] = {name: version(name) for name in ("lightgbm", "numpy", "scikit-learn")}
        write(folder / "model.json", meta)
        predictor = Predictor(folder)
        summaries[name] = evaluate(root, dataset, predictor)
        write(folder / "validation.json", summaries[name])
        print(name, summaries[name]["macro"], flush=True)
    # Decoder cost is selected on validation only, compared against unmodified E2.
    predictor = Predictor(output / "E2")
    trials = [(0.0, summaries["E2"])]
    for cost in (0.25, 0.5, 1.0):
        trials.append((cost, evaluate(root, dataset, predictor, jump_cost=cost)))
    cost, decoder_result = max(trials, key=lambda pair: (pair[1]["macro"]["parent_accuracy"] or 0,
                                                       pair[1]["macro"]["f1"] or 0, -pair[0]))
    summaries["E3"] = {**decoder_result, "jump_cost": cost, "trials": [{"cost": c, "macro": r["macro"]} for c, r in trials]}
    selected = max(("E1", "E2", "E3"), key=lambda key: (summaries[key]["macro"]["parent_accuracy"] or 0,
                                                          summaries[key]["macro"]["f1"] or 0))
    selected_directory = "E2" if selected == "E3" else selected
    freeze = dict(selected=selected, directory=selected_directory, jump_cost=cost if selected == "E3" else 0,
        dataset_sha256=file_hash(dataset_path), manifest_sha256=dataset["manifest_sha256"], split_sha256=dataset["split_sha256"],
        model_sha256=file_hash(output / selected_directory / "model.txt"),
        model_metadata_sha256=file_hash(output / selected_directory / "model.json"),
        summaries_sha256=digest(summaries), exploratory=dataset["exploratory"], deployment_approved=False)
    write(output / "validation.json", summaries)
    write(output / "freeze.json", freeze)
    return freeze


def test_frozen(root, dataset_path, experiment, allow_exploratory=False):
    experiment = Path(experiment)
    freeze, dataset = read(experiment / "freeze.json"), read(dataset_path)
    verify_dataset(root, dataset)
    if (experiment / "test.json").exists():
        raise ValueError("Test already opened for this frozen experiment")
    if freeze["dataset_sha256"] != file_hash(dataset_path):
        raise ValueError("Dataset changed after model selection")
    if dataset["exploratory"] and not allow_exploratory:
        raise ValueError("Draft labels cannot support formal test; use exploratory diagnostics explicitly")
    if not any(r["split"] == "test" for r in dataset["rows"]):
        raise ValueError("No test data")
    folder = experiment / freeze["directory"]
    if file_hash(folder / "model.txt") != freeze["model_sha256"] or file_hash(folder / "model.json") != freeze["model_metadata_sha256"]:
        raise ValueError("Selected model changed after freeze")
    result = evaluate(root, dataset, Predictor(folder), "test", freeze["jump_cost"])
    baselines = {name: evaluate(root, dataset, Baseline(name), "test") for name in ("B0", "B1", "B2")}
    before, after = baselines["B2"]["macro"], result["macro"]
    manifest = read(Path(root) / "manifest.json")
    counts = Counter(s["domain"] for s in manifest["sources"])
    diversity = all(counts[domain] >= 12 for domain in ("textbook", "paper", "report", "legal"))
    candidate_gain = (after["parent_accuracy"] or 0) - (before["parent_accuracy"] or 0)
    gate = dict(parent_accuracy_gain=candidate_gain, target_gain=0.05,
                detection_f1_delta=(after["f1"] or 0) - (before["f1"] or 0),
                diversity_target_met=diversity, exploratory=result["exploratory"],
                deployment_approved=False,
                note="No automatic deployment. Independent labels, paired-engine coverage and per-domain regressions require review.")
    write(experiment / "test.json", {**result, "baselines": baselines, "gate": gate,
                                     "freeze_sha256": digest(freeze), "deployment_approved": False})
    return result
