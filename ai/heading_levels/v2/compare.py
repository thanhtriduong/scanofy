"""Baselines on the pilot's own protocol: same folds, source GT, alignments and source-ID metrics as a reference study.

B0 engine levels, B1 rules, B2 the integrated rules + frozen LightGBM v1, the reference study's fold models (reloaded,
hash-checked, not retrained) and two simple learners (logistic regression, random forest) fit on the same training
folds. v1 trees are compared through one published adapter (`v1_unified`); the older research wrapper is kept beside
it (`*_legacy`) so the effect of the adapter is visible. Development diagnostics, not a blind test.
"""
from collections import Counter, defaultdict
from pathlib import Path
import random
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "be"))

import numpy as np

from .alignment import ordered
from .data import digest, file_hash, load_manifest, read, write
from .experiment import Baseline, probabilities
from .features import extract
from .pipeline import macro_metrics, score_source
from .pilot_study import without_geometry

ADAPTER = dict(
    name="v1-unified-adapter-1",
    rules=[
        "One prediction per v1 heading node, on its first source block; blocks v1 merged into it ('Bài 1' + title) get 0.",
        "Callout nodes (box labels) are not sections; their children re-attach to the nearest section ancestor.",
        "An engine 'title' block that v1 classifies as plain text (no Chương/Bài/number prefix) is the document title, "
        "not a section; v2 GT keeps document_title outside the outline. Prefixed titles ('Chương 4') stay sections.",
        "Depth = 1 + number of kept section ancestors in v1's own tree (document root is depth 0).",
        "B0: engine heading levels are dense-ranked (lowest level present becomes depth 1); engine titles are documents.",
    ],
    no_tuning="Adapter fixed before scoring; no GT, weights or v1 model changed.")
CATEGORICAL = ("block_type", "prev_type", "next_type")


def preview_of(normalized):
    from datetime import datetime, timezone
    from app.schemas.document import DocumentPreviewResponse, DocumentRead
    now = datetime.now(timezone.utc)
    doc = DocumentRead(id="research", user_id=None, filename="source.pdf", file_type="pdf", storage_url="isolated",
                       status="parsed", profile=None, router_decision=None, created_at=now, updated_at=now)
    blocks = [{"confidence": None, "source_engine": None, "coordinate_system": None, **b} for b in normalized["blocks"]]
    return DocumentPreviewResponse(document=doc, pages=[{"raw_text": None, **p} for p in normalized["pages"]],
                                   blocks=blocks, source_engine="research")


def v1_nodes(normalized, rules_only):
    from unittest.mock import patch
    from app.services import hierarchy
    preview = preview_of(normalized)
    if not rules_only:
        return hierarchy.build_nodes(preview), preview
    original = hierarchy.Context
    class RulesContext(original):
        def __init__(self, blocks, pages=None):
            super().__init__(blocks, None)
    with patch.object(hierarchy, "Context", RulesContext):
        return hierarchy.build_nodes(preview), preview


def v1_unified(normalized, rules_only):
    from app.services import hierarchy
    nodes, preview = v1_nodes(normalized, rules_only)
    by_id = {n.id: n for n in nodes}
    blocks = {b.id: b for b in preview.blocks}
    def section(node):
        if node.node_type in {"document", "block"} or not node.heading_basis or node.heading_basis == "callout":
            return False
        first = blocks[node.block_ids[0]]
        if first.block_type == "title":
            info = hierarchy.classify(first)
            return bool(info) and info[0] in {"prefix", "roman", "numbered"}
        return True
    levels = {}
    for node in nodes:
        if not section(node):
            continue
        depth, up = 1, by_id.get(node.parent_id)
        while up is not None:
            depth += section(up)
            up = by_id.get(up.parent_id)
        levels[node.block_ids[0]] = depth
    return [dict(block_id=b["id"], level=levels.get(b["id"], 0)) for b in ordered(normalized)]


def engine_unified(normalized):
    present = sorted({b.get("heading_level") or 1 for b in normalized["blocks"] if b["block_type"] == "heading"})
    rank = {level: i + 1 for i, level in enumerate(present)}
    return [dict(block_id=b["id"], level=rank[b.get("heading_level") or 1] if b["block_type"] == "heading" else 0)
            for b in ordered(normalized)]


def matrix(rows, names):
    return np.asarray([[r["features"][f] for f in names] for r in rows], dtype=float)


def weights(rows):
    """The reference study's training weights: equal family mass, tempered class frequency, augmentation mass."""
    counts, families = Counter(r["label"] for r in rows), Counter(r["family_id"] for r in rows)
    values = np.asarray([1 / families[r["family_id"]] / (counts[r["label"]] / len(rows)) ** 0.5 for r in rows])
    values *= np.asarray([r.get("augmentation_mass", 1.0) for r in rows])
    return values * sum(r.get("augmentation_mass", 1.0) for r in rows) / values.sum()


class SklearnPredictor:
    """Preprocessing (one-hot, scaling) is part of the pipeline and fit on training rows only."""
    def __init__(self, kind, rows, names):
        from sklearn.compose import ColumnTransformer
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import OneHotEncoder, StandardScaler
        self.names = names
        self.classes = sorted({r["label"] for r in rows})
        categorical = [i for i, n in enumerate(names) if n in CATEGORICAL]
        numeric = [i for i, n in enumerate(names) if n not in CATEGORICAL]
        if kind == "logistic":
            prep = ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore"), categorical),
                                      ("num", StandardScaler(), numeric)])
            model = LogisticRegression(C=1.0, max_iter=5000)
        else:
            prep = ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore"), categorical)], remainder="passthrough")
            model = RandomForestClassifier(n_estimators=300, min_samples_leaf=2, max_features="sqrt",
                                           random_state=17, n_jobs=4)
        self.pipeline = make_pipeline(prep, model)
        labels = np.asarray([self.classes.index(r["label"]) for r in rows])
        self.pipeline.fit(matrix(rows, names), labels, **{f"{self.pipeline.steps[-1][0]}__sample_weight": weights(rows)})
        self.parameters = model.get_params()

    def predict(self, normalized):
        rows, _ = extract(normalized)
        if not rows:
            return []
        scores = self.pipeline.predict_proba(matrix(rows, self.names))
        full = np.zeros((len(rows), len(self.classes)))
        full[:, self.pipeline.classes_] = scores
        return [dict(block_id=r["block_id"], level=self.classes[int(p.argmax())], probabilities=p.tolist())
                for r, p in zip(rows, full)]


class FoldBooster:
    """A reference-study fold model, reloaded and hash-checked."""
    def __init__(self, folder):
        import lightgbm as lgb
        self.meta = read(folder / "model.json")
        if file_hash(folder / "model.txt") != self.meta["model_sha256"]:
            raise ValueError(f"Fold model changed: {folder}")
        self.booster = lgb.Booster(model_file=str(folder / "model.txt"))
        self.names, self.classes = self.meta["features"], list(map(int, self.meta["classes"]))

    def predict(self, normalized):
        rows, _ = extract(normalized)
        if not rows:
            return []
        scores = probabilities(self.booster, matrix(rows, self.names), self.classes)
        return [dict(block_id=r["block_id"], level=self.classes[int(p.argmax())], probabilities=p.tolist())
                for r, p in zip(rows, scores)]


def load_reference(reference):
    reference = Path(reference)
    protocol, dataset = read(reference / "protocol.json"), read(reference / "dataset-snapshot.json")
    if digest(dataset) != protocol["dataset_sha256"]:
        raise ValueError("Reference dataset snapshot does not match its protocol")
    return protocol, dataset


def bootstrap_delta(records, method, reference, engine, key, seed=17, rounds=2000):
    values = defaultdict(dict)
    for r in records:
        if r["engine"] == engine and r["variant"] in {method, reference} and r.get(key) is not None:
            values[r["family_id"]].setdefault(r["variant"], []).append(r[key])
    deltas = [np.mean(v[method]) - np.mean(v[reference]) for v in values.values() if method in v and reference in v]
    if not deltas:
        return None
    rng = random.Random(seed)
    sampled = [float(np.mean(rng.choices(deltas, k=len(deltas)))) for _ in range(rounds)]
    return dict(families=len(deltas), delta=float(np.mean(deltas)),
                percentile_95=list(map(float, np.quantile(sampled, [.025, .975]))))


def compare(root, reference, output, learners=("logistic", "random_forest")):
    root, reference, output = Path(root), Path(reference), Path(output)
    if output.exists():
        raise ValueError("Comparison exists; keep it and choose a new revision")
    protocol, dataset = load_reference(reference)
    manifest = load_manifest(root)
    sources = {s["source_id"]: s for s in manifest["sources"]}
    folds = protocol["family_folds"]
    selected = protocol["coverage"]
    keys = {(c["source_id"], c["engine"], c["run_id"]) for c in selected}
    rows = [r for r in dataset["rows"] if (r["source_id"], r["engine"], r["run_id"]) in keys]
    names = dataset["feature_names"]
    for source in manifest["sources"]:
        if digest(read(root / source["annotation"])) != protocol["annotation_hashes"][source["source_id"]]:
            raise ValueError(f"Annotation changed since the reference study: {source['source_id']}")
    output.mkdir(parents=True)
    records, timings, predictions = [], defaultdict(list), {}
    reference_variants = protocol["candidates"]
    for fold in sorted(set(folds.values())):
        training = [r for r in rows if folds[r["family_id"]] != fold]
        augmented = without_geometry(training, root)
        models = {f"v2_{v}": FoldBooster(reference / f"fold-{fold}" / v) for v in reference_variants
                  if (reference / f"fold-{fold}" / v / "model.json").exists()}
        for learner in learners:
            started = time.perf_counter()
            models[learner] = SklearnPredictor(learner, augmented, names)
            timings[f"fit:{learner}"].append(time.perf_counter() - started)
        for cohort in [c for c in selected if folds[c["family_id"]] == fold]:
            source = sources[cohort["source_id"]]
            annotation = read(root / source["annotation"])
            normalized = read(root / "runs" / source["source_id"] / cohort["engine"] / cohort["run_id"] / "normalized.json")
            alignment = read(root / "alignments" / source["source_id"] / f"{cohort['run_id']}.json")
            methods = {
                "B0_engine": lambda: engine_unified(normalized),
                "B0_legacy": lambda: Baseline("B0").predict(normalized),
                "B1_rules": lambda: v1_unified(normalized, rules_only=True),
                "B1_legacy": lambda: Baseline("B1").predict(normalized),
                "B2_v1_integrated": lambda: v1_unified(normalized, rules_only=False),
                "B2_legacy": lambda: Baseline("B2").predict(normalized),
                **{name: (lambda m=model: m.predict(normalized)) for name, model in models.items()}}
            for name, run in methods.items():
                started = time.perf_counter()
                predicted = run()
                elapsed = time.perf_counter() - started
                timings[name].append(elapsed)
                score = score_source(annotation, alignment, [(p["block_id"], p["level"]) for p in predicted])
                records.append({**cohort, "variant": name, "fold": fold, "seconds": elapsed, **score})
                predictions[f"{name}|{cohort['source_id']}|{cohort['engine']}"] = [
                    (p["block_id"], p["level"]) for p in predicted]
        print(f"fold {fold} done", flush=True)
    # Reproduction check: reloaded fold models must give the reference study's OOF scores.
    reproduced = {}
    old = {(r["variant"], r["source_id"], r["engine"]): r for r in read(reference / "records.json")}
    for record in records:
        if record["variant"].startswith("v2_"):
            before = old[(record["variant"][3:], record["source_id"], record["engine"])]
            reproduced.setdefault(record["variant"], True)
            reproduced[record["variant"]] &= all(abs((before[k] or 0) - (record[k] or 0)) < 1e-9
                                                 for k in ("f1", "parent_accuracy", "level_accuracy"))
    summary = {}
    for variant in sorted({r["variant"] for r in records}):
        chosen = [r for r in records if r["variant"] == variant]
        summary[variant] = dict(
            per_engine={e: {**macro_metrics([r for r in chosen if r["engine"] == e]),
                            **{k: sum(r[k] for r in chosen if r["engine"] == e) for k in
                               ("headings", "predicted", "true_positive")}}
                        for e in sorted({r["engine"] for r in chosen})},
            per_domain={d: macro_metrics([r for r in chosen if r["domain"] == d]) for d in sorted({r["domain"] for r in chosen})},
            per_domain_engine={f"{d}|{e}": macro_metrics([r for r in chosen if r["domain"] == d and r["engine"] == e])
                               for d in sorted({r["domain"] for r in chosen}) for e in sorted({r["engine"] for r in chosen})},
            seconds_per_document=float(np.mean([r["seconds"] for r in chosen])))
    deltas = {}
    for variant in summary:
        if variant.startswith("B2"):
            continue
        deltas[variant] = {e: {k: bootstrap_delta(records, variant, "B2_v1_integrated", e, k)
                               for k in ("parent_accuracy", "f1")} for e in ("mineru", "paddleocr")}
    write(output / "records.json", records)
    write(output / "predictions.json", predictions)
    write(output / "summary.json", dict(exploratory=True, purpose="development comparison on reference folds, not a blind test",
        reference=str(reference), reference_protocol_sha256=digest(protocol), adapter=ADAPTER,
        reproduced_reference_oof=reproduced, learners={l: dict(fixed_parameters=True, tuned_on="none") for l in learners},
        variants=summary, deltas_vs_B2=dict(reference="B2_v1_integrated", values=deltas,
            limitation="Family bootstrap of fixed OOF predictions, descriptive only (11 families)."),
        v1_model_sha256=file_hash(Path(__file__).resolve().parents[3] / "be/app/ml/heading-levels-v1-levels.txt"),
        code_sha256={p.name: file_hash(p) for p in Path(__file__).parent.glob("*.py")}))
    return summary


if __name__ == "__main__":
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = compare(args.root, args.reference, args.output)
    print(json.dumps({v: s["per_engine"] for v, s in result.items()}, indent=1))
