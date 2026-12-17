"""Freeze the v2 candidates and baselines before any new test source is labelled, then score a locked test once.

`freeze` records hashes of every model, adapter and code file, the pre-registered metrics/criteria and the sources a
test may not reuse. `run` refuses to score unless the test revision is new (no pilot family or parent PDF), complete,
annotated, aligned and unchanged since its lock, and writes the result exactly once. Nothing here deploys a model.
"""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import pickle
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "be"))

from .alignment import ordered
from .compare import ADAPTER, FoldBooster, SklearnPredictor, bootstrap_delta, engine_unified, load_reference, v1_unified
from .data import digest, file_hash, load_manifest, read, write
from .fragments import MERGE_VERSION, expand, merge
from .pipeline import macro_metrics, score_source
from .pilot_study import without_geometry

REPO = Path(__file__).resolve().parents[3]
CANDIDATE = "mixed_bbox_dropout"
PROTOCOL = dict(
    primary_metric="parent_accuracy: share of observed source section headings whose predicted parent is the right "
                   "source node (missing headings count as wrong); macro over families, reported per engine",
    secondary_metrics=["heading F1 (source-ID matched, split fragments counted once)", "level_accuracy",
                       "precision/recall", "per-domain and per-family values", "alignment coverage (1-1/split/merged/missing)",
                       "seconds per document (inference only, this machine, excludes OCR)"],
    engines_in_scope=["mineru", "paddleocr"],
    comparisons=["hybrid_r1 vs B2_v1_integrated (primary)", "candidate_v2 vs B2_v1_integrated", "hybrid_r1 vs candidate_v2",
                 "logistic / random_forest as simple-learner controls", "B0 / B1 as input and rules baselines"],
    criteria=dict(
        note="Pre-registered research criteria for this test, fixed before test labels exist. Not course requirements.",
        supported_if="hybrid_r1 parent_accuracy >= B2 + 0.05 on PaddleOCR and >= B2 - 0.02 on MinerU, with heading F1 "
                     "not lower than B2 by more than 0.01 on MinerU",
        uncertainty="family bootstrap percentile interval of the per-family delta, descriptive only (few families)",
        no_change_after_scoring="If the test is used to change any model, rule, adapter or threshold, relabel it "
                                "development and collect a new test."),
    unchanged_after_freeze=["models", "merge rules", "routing rule", "adapter", "decoder off (argmax)", "feature extractor"])


class Hybrid:
    """hybrid_r1: fragment merge, then v1 rules when the engine types headings (>= 2 heading/title blocks),
    else the frozen v2 LightGBM candidate (argmax). Chosen on development folds."""
    def __init__(self, model, merge_fragments=True, route=True):
        self.model, self.merge_fragments, self.route = model, merge_fragments, route

    def predict(self, normalized):
        document, mapping = merge(normalized) if self.merge_fragments else (normalized, {})
        typed = sum(b["block_type"] in {"heading", "title"} for b in normalized["blocks"]) >= 2
        predicted = v1_unified(document, rules_only=True) if self.route and typed else self.model.predict(document)
        return expand(predicted, mapping, normalized) if mapping else predicted


def methods(models):
    return {
        "B0_engine": engine_unified,
        "B1_rules": lambda n: v1_unified(n, rules_only=True),
        "B2_v1_integrated": lambda n: v1_unified(n, rules_only=False),
        "candidate_v2": models["candidate"].predict,
        "candidate_v2_merged": Hybrid(models["candidate"], route=False).predict,
        "hybrid_r1": Hybrid(models["candidate"]).predict,
        "logistic": models["logistic"].predict,
        "random_forest": models["random_forest"].predict}


INFERENCE_CODE = ("alignment.py", "compare.py", "data.py", "decoder.py", "experiment.py", "features.py", "final_test.py",
                  "fragments.py", "pilot_study.py", "pipeline.py")


def code_hashes():
    """Everything on the scoring path; tools such as the demo or review packet may still change."""
    files = [Path(__file__).parent / name for name in INFERENCE_CODE] + [REPO / "be/app/services/heading_model.py",
                                                                        REPO / "be/app/services/hierarchy.py"]
    return {p.relative_to(REPO).as_posix(): file_hash(p) for p in files}


def freeze(root, reference, output, ood_names=("bao-tcgd", "lich-su-10", "luat-giao-duc", "wiki-lsvn")):
    root, reference, output = Path(root), Path(reference), Path(output)
    if output.exists():
        raise ValueError("Freeze exists; it is never rewritten")
    protocol, dataset = load_reference(reference)
    manifest = load_manifest(root)
    keys = {(c["source_id"], c["engine"], c["run_id"]) for c in protocol["coverage"]}
    rows = without_geometry([r for r in dataset["rows"] if (r["source_id"], r["engine"], r["run_id"]) in keys], root)
    output.mkdir(parents=True)
    hashes = {}
    for learner in ("logistic", "random_forest"):
        model = SklearnPredictor(learner, rows, dataset["feature_names"])
        with open(output / f"{learner}.pkl", "wb") as handle:
            pickle.dump(model, handle)
        hashes[f"{learner}.pkl"] = file_hash(output / f"{learner}.pkl")
    final = reference / "final" / CANDIDATE
    v1 = read(REPO / "ai/datasets/local/heading-levels-v1/manifest.json") if (REPO / "ai/datasets/local/heading-levels-v1/manifest.json").exists() else {}
    record = dict(created_utc=datetime.now(timezone.utc).isoformat(), deployment_approved=False,
        candidate=dict(directory=str(final), model_sha256=file_hash(final / "model.txt"),
                       metadata_sha256=file_hash(final / "model.json"), decoder="argmax (jump_cost=0)"),
        simple_learners=dict(hashes=hashes, trained_on="all pilot development rows, same augmentation and weights"),
        v1_model_sha256=file_hash(REPO / "be/app/ml/heading-levels-v1-levels.txt"),
        merge_version=MERGE_VERSION, adapter=ADAPTER, code_sha256=code_hashes(), protocol=PROTOCOL,
        reference_protocol_sha256=digest(protocol), development_dataset_sha256=protocol["dataset_sha256"],
        excluded=dict(families=sorted({s["family_id"] for s in manifest["sources"]}),
                      parent_sha256=sorted({s.get("parent_sha256") or s["sha256"] for s in manifest["sources"]}),
                      ood_v1_development=list(ood_names),
                      v1_wikipedia="any Wikipedia article or v1 manifest source",
                      v1_manifest_sha256=digest(v1) if v1 else None,
                      templates_to_avoid=["Dong Thap University journal (dthujs)", "VJE Tap chi Giao duc",
                                          "UNICEF Viet Nam report design", "Ket noi tri thuc SGK 10 series",
                                          "Wikisource law pages"]))
    write(output / "freeze.json", record)
    return record


def verify_freeze(freeze_dir):
    freeze_dir = Path(freeze_dir)
    record = read(freeze_dir / "freeze.json")
    final = Path(record["candidate"]["directory"])
    if file_hash(final / "model.txt") != record["candidate"]["model_sha256"] or \
            file_hash(final / "model.json") != record["candidate"]["metadata_sha256"]:
        raise ValueError("Frozen candidate changed")
    for name, expected in record["simple_learners"]["hashes"].items():
        if file_hash(freeze_dir / name) != expected:
            raise ValueError(f"Frozen learner changed: {name}")
    if file_hash(REPO / "be/app/ml/heading-levels-v1-levels.txt") != record["v1_model_sha256"]:
        raise ValueError("v1 model changed")
    changed = [path for path, expected in record["code_sha256"].items() if file_hash(REPO / path) != expected]
    if changed:
        raise ValueError(f"Code changed since freeze: {changed}")
    return record


def check_test_revision(root, record, lock):
    """The test revision must be new, complete and unchanged since its lock (hashes of manifest/split/labels/alignments)."""
    root = Path(root)
    manifest = load_manifest(root)
    excluded = record["excluded"]
    problems = []
    for source in manifest["sources"]:
        if source["family_id"] in excluded["families"] or (source.get("parent_sha256") or source["sha256"]) in excluded["parent_sha256"]:
            problems.append(f"{source['source_id']}: reuses a development family or parent PDF")
        if source.get("development_only"):
            problems.append(f"{source['source_id']}: marked development_only")
        annotation = read(root / source["annotation"])
        if not annotation["complete"] or annotation["status"] not in {"reviewed", "independent_review"}:
            problems.append(f"{source['source_id']}: annotation incomplete or draft")
    split = read(root / "split.json")
    if any(value != "test" for value in split["assignments"].values()):
        problems.append("every source of the test revision must be assigned to test")
    current = lock_state(root)
    if current != lock["state"]:
        problems.append("test revision changed since lock")
    if problems:
        raise ValueError("; ".join(problems))
    return manifest


def lock_state(root):
    root = Path(root)
    files = [root / "manifest.json", root / "split.json"] + sorted((root / "annotations").glob("*.json")) + \
        sorted((root / "alignments").glob("*/*.json")) + sorted((root / "runs").glob("*/*/*/record.json"))
    return {p.relative_to(root).as_posix(): digest(read(p)) for p in files}


def lock(root, freeze_dir):
    """Lock sources, split, labels, alignments and scheduled runs before scoring. Written once."""
    root = Path(root)
    path = root / "test-lock.json"
    if path.exists():
        raise ValueError("Test revision already locked")
    record = verify_freeze(freeze_dir)
    write(path, dict(locked_utc=datetime.now(timezone.utc).isoformat(), freeze_sha256=digest(record), state=lock_state(root)))
    return read(path)


def run(root, freeze_dir, output):
    root, freeze_dir, output = Path(root), Path(freeze_dir), Path(output)
    if output.exists():
        raise ValueError("Test already scored for this freeze; a second opening is not allowed")
    record = verify_freeze(freeze_dir)
    test_lock = read(root / "test-lock.json")
    if test_lock["freeze_sha256"] != digest(record):
        raise ValueError("Test lock belongs to another freeze")
    manifest = check_test_revision(root, record, test_lock)
    models = {"candidate": FoldBooster(Path(record["candidate"]["directory"]))}
    for learner in ("logistic", "random_forest"):
        with open(freeze_dir / f"{learner}.pkl", "rb") as handle:
            models[learner] = pickle.load(handle)
    arms = methods(models)
    records, coverage = [], []
    for source in manifest["sources"]:
        annotation = read(root / source["annotation"])
        for engine in record["protocol"]["engines_in_scope"]:
            runs = [read(p) for p in sorted((root / "runs" / source["source_id"] / engine).glob("*/record.json"))]
            latest = max(runs, key=lambda r: (r.get("provenance", {}).get("utc_started_at", ""), r["run_id"])) if runs else None
            status = latest["status"] if latest else "not_run"
            coverage.append(dict(source_id=source["source_id"], engine=engine, status=status,
                                 attempts=dict(Counter(r["status"] for r in runs))))
            base = dict(source_id=source["source_id"], family_id=source["family_id"], domain=source["domain"], engine=engine,
                        run_id=latest["run_id"] if latest else None, status=status)
            alignment_path = root / "alignments" / source["source_id"] / f"{latest['run_id']}.json" if latest else None
            if status != "completed" or not alignment_path or not alignment_path.exists():
                # Scheduled but unscored output keeps every source heading in the denominator.
                for name in arms:
                    records.append({**base, "variant": name, "seconds": None, **score_source(annotation, {"links": []}, [])})
                continue
            normalized = read(root / "runs" / source["source_id"] / engine / latest["run_id"] / "normalized.json")
            alignment = read(alignment_path)
            order = {b["id"]: i for i, b in enumerate(ordered(normalized))}
            for name, predict in arms.items():
                started = datetime.now(timezone.utc)
                predicted = predict(normalized)
                seconds = (datetime.now(timezone.utc) - started).total_seconds()
                sequence = sorted(((p["block_id"], p["level"]) for p in predicted), key=lambda item: order[item[0]])
                records.append({**base, "variant": name, "seconds": seconds, **score_source(annotation, alignment, sequence)})
    summary = {}
    for name in arms:
        chosen = [r for r in records if r["variant"] == name]
        summary[name] = dict(per_engine={e: macro_metrics([r for r in chosen if r["engine"] == e]) for e in record["protocol"]["engines_in_scope"]},
            per_domain={d: macro_metrics([r for r in chosen if r["domain"] == d]) for d in sorted({r["domain"] for r in chosen})},
            per_family={f: macro_metrics([r for r in chosen if r["family_id"] == f]) for f in sorted({r["family_id"] for r in chosen})})
    deltas = {name: {e: {k: bootstrap_delta(records, name, "B2_v1_integrated", e, k) for k in ("parent_accuracy", "f1")}
                     for e in record["protocol"]["engines_in_scope"]} for name in arms if name != "B2_v1_integrated"}
    output.mkdir(parents=True)
    write(output / "records.json", records)
    write(output / "test.json", dict(freeze_sha256=digest(record), lock_sha256=digest(test_lock), coverage=coverage,
        summary=summary, deltas_vs_B2=deltas, independent_labels=all(read(root / s["annotation"])["status"] == "independent_review"
                                                                     for s in manifest["sources"]),
        deployment_approved=False, protocol=record["protocol"]))
    return summary


if __name__ == "__main__":
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    f = sub.add_parser("freeze")
    f.add_argument("root", type=Path)
    f.add_argument("reference", type=Path)
    f.add_argument("output", type=Path)
    l = sub.add_parser("lock")
    l.add_argument("root", type=Path)
    l.add_argument("freeze", type=Path)
    r = sub.add_parser("run")
    r.add_argument("root", type=Path)
    r.add_argument("freeze", type=Path)
    r.add_argument("output", type=Path)
    a = parser.parse_args()
    if a.command == "freeze":
        result = freeze(a.root, a.reference, a.output)
        print(json.dumps({k: v for k, v in result.items() if k not in {"code_sha256", "excluded"}}, ensure_ascii=False, indent=1))
    elif a.command == "lock":
        print(json.dumps(lock(a.root, a.freeze), indent=1)[:2000])
    else:
        print(json.dumps(run(a.root, a.freeze, a.output), indent=1))
