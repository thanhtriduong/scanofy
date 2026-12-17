"""Run from ai/: python -m heading_levels.v2 --help."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "be"))

from .data import load_manifest, local_path, make_split, read, validate_split, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    boot = commands.add_parser("bootstrap", help="Import existing sources/legacy labels as draft")
    boot.add_argument("root", type=Path)
    boot.add_argument("--local", type=Path, default=ROOT / "ai/datasets/local")
    boot.add_argument("--include-v1", action="store_true")
    samples = commands.add_parser("prepare-samples", help="Create two source-checked example pages; not an independent pilot")
    samples.add_argument("root", type=Path)
    samples.add_argument("--local", type=Path, default=ROOT / "ai/datasets/local")
    pilot = commands.add_parser("prepare-pilot", help="Materialize 12-source pilot after public downloads, with draft annotations")
    pilot.add_argument("root", type=Path)
    pilot.add_argument("--local", type=Path, default=ROOT / "ai/datasets/local")
    registration = commands.add_parser("register", help="Create a new revision from an explicit source selection JSON")
    registration.add_argument("root", type=Path)
    registration.add_argument("selection", type=Path)
    fetching = commands.add_parser("fetch-sources", help="Download PDFs from an explicit public-URL selection, bounded to 40 MiB each")
    fetching.add_argument("selection", type=Path)
    fetching.add_argument("output", type=Path)
    for name in ("validate", "split", "build", "align", "review", "run", "audit"):
        sub = commands.add_parser(name)
        sub.add_argument("root", type=Path)
        if name in {"align", "review", "run"}:
            sub.add_argument("--sources", nargs="+")
        if name == "build":
            sub.add_argument("--allow-draft", action="store_true")
        if name == "run":
            sub.add_argument("--engines", nargs="+", required=True)
            sub.add_argument("--timeout", type=float, default=600)
            sub.add_argument("--retry", action="store_true")
    training = commands.add_parser("train")
    training.add_argument("root", type=Path)
    training.add_argument("dataset", type=Path)
    training.add_argument("output", type=Path)
    test = commands.add_parser("test")
    test.add_argument("root", type=Path)
    test.add_argument("dataset", type=Path)
    test.add_argument("experiment", type=Path)
    test.add_argument("--allow-exploratory", action="store_true")
    prediction = commands.add_parser("predict", help="Standalone inference, without changing application trees")
    prediction.add_argument("model", type=Path)
    prediction.add_argument("normalized", type=Path)
    prediction.add_argument("output", type=Path)
    prediction.add_argument("--jump-cost", type=float, default=None)
    reporting = commands.add_parser("report", help="Write an aggregate implementation/evidence report")
    reporting.add_argument("root", type=Path)
    reporting.add_argument("experiment", type=Path)
    reporting.add_argument("output", type=Path)
    reporting.add_argument("--samples", type=Path)
    reporting.add_argument("--pilot", type=Path)
    args = parser.parse_args()
    if args.command == "fetch-sources":
        from .fetch_sources import fetch
        result = [{"source_id": r["source_id"], "status": r["status"]} for r in fetch(args.selection, args.output)]
    elif args.command == "report":
        from .report import report
        result = report(args.root, args.experiment, args.output, args.samples, args.pilot)
    elif args.command == "predict":
        from .experiment import Predictor
        rows = Predictor(args.model).predict(read(args.normalized), args.jump_cost)
        write(args.output, rows)
        result = {"predictions": len(rows), "output": str(args.output)}
    elif args.command == "register":
        from .register import register
        result = register(args.root, args.selection)
    elif args.command == "prepare-pilot":
        from .prepare_pilot import prepare
        result = prepare(args.root, args.local)
    elif args.command == "prepare-samples":
        from .prepare_samples import prepare
        result = prepare(args.root, args.local)
    elif args.command == "bootstrap":
        from .bootstrap import bootstrap
        result = bootstrap(args.root, args.local, args.include_v1)
    elif args.command in {"train", "test"}:
        from .experiment import train, test_frozen
        result = train(args.root, args.dataset, args.output) if args.command == "train" else test_frozen(
            args.root, args.dataset, args.experiment, args.allow_exploratory)
    else:
        manifest = load_manifest(args.root)
        if args.command == "split":
            if (args.root / "split.json").exists():
                raise ValueError("Split already locked; create a new dataset revision instead of overwriting")
            result = make_split(manifest)
            write(args.root / "split.json", result)
        elif args.command in {"validate", "audit"}:
            split = validate_split(manifest, read(args.root / "split.json"))
            annotations = [read(local_path(args.root, source["annotation"])) for source in manifest["sources"]]
            result = dict(sources=len(manifest["sources"]), families=len({s["family_id"] for s in manifest["sources"]}),
                domains=dict(Counter(s["domain"] for s in manifest["sources"])),
                split=dict(Counter(split["assignments"].values())),
                annotation_status=dict(Counter(a["status"] for a in annotations)),
                complete=sum(a["complete"] for a in annotations),
                formal_dataset_ready=all(a["complete"] and a["status"] == "independent_review" for a in annotations))
            if args.command == "audit":
                attempts, completed = [], {}
                for source in manifest["sources"]:
                    for path in (args.root / "runs" / source["source_id"]).glob("*/*/record.json"):
                        record = read(path)
                        attempts.append({"source": source["source_id"], "engine": record["engine"],
                                         "status": record["status"], "legacy": record.get("inference_performed") is False})
                        if record["status"] == "completed" and record.get("normalized_file_sha256"):
                            completed.setdefault(source["source_id"], set()).add(record["engine"])
                result["attempts_by_engine"] = {engine: dict(Counter(a["status"] for a in attempts if a["engine"] == engine))
                                                for engine in ("mineru", "paddleocr", "vintern", "chandra")}
                result["paired_four_engine_sources_nonlegacy"] = sum(len(engines) == 4 for engines in completed.values())
                result["labels_independently_reviewed"] = result.pop("formal_dataset_ready")
                result["target_domain_counts"] = {domain: sum(s["domain"] == domain for s in manifest["sources"])
                                                   for domain in ("textbook", "paper", "report", "legal")}
                result["formal_dataset_ready"] = (result["labels_independently_reviewed"] and
                    all(count >= 12 for count in result["target_domain_counts"].values()) and
                    result["paired_four_engine_sources_nonlegacy"] >= 12)
                result["note"] = "Dataset readiness is necessary, not sufficient: alignment and test protocol remain separately validated."
                write(args.root / "reports/audit.json", result)
        elif args.command == "build":
            from .pipeline import build
            built = build(args.root, args.allow_draft)
            result = dict(rows=len(built["rows"]), cohorts=len(built["cohorts"]), exploratory=built["exploratory"])
        elif args.command == "run":
            from .runner import run
            records = run(args.root, args.engines, args.sources, args.timeout, args.retry)
            result = dict(statuses=dict(Counter(r["status"] for r in records)))
        else:
            selected = [s for s in manifest["sources"] if not args.sources or s["source_id"] in args.sources]
            if args.sources and set(args.sources) - {s["source_id"] for s in selected}:
                raise ValueError("Unknown source ID")
            result = []
            for source in selected:
                if args.command == "review":
                    from .review import render
                    result.append(str(render(args.root, source)))
                else:
                    from .alignment import propose
                    annotation = read(local_path(args.root, source["annotation"]))
                    for path in sorted((args.root / "runs" / source["source_id"]).glob("*/*/record.json")):
                        record = read(path)
                        if record["status"] != "completed":
                            continue
                        target = args.root / "alignments" / source["source_id"] / f"{record['run_id']}.json"
                        if target.exists():
                            continue  # Never overwrite a human's alignment work.
                        write(target, propose(annotation, read(path.parent / "normalized.json"), record["run_id"]))
                        result.append(str(target))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
