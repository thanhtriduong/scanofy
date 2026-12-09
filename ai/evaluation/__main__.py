import argparse
from dataclasses import replace
import json
from pathlib import Path

from .dataset import dataset_metadata, load_dataset
from .report import build_summary, score_records, write_reports
from .runner import run_dataset


def main():
    parser = argparse.ArgumentParser(description="Scanofy OCR evaluation: local ground truth, CER/WER and CPU adapter trials.")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="Validate and hash a local dataset without inference.")
    validate.add_argument("--manifest", required=True, type=Path)
    validate.add_argument("--lock", type=Path, help="Verify frozen source/GT/policy without inference.")
    synthetic = commands.add_parser("make-synthetic", help="Generate a tiny smoke dataset, not a pilot.")
    synthetic.add_argument("--output", required=True, type=Path)
    synthetic.add_argument("--font", type=Path)
    mdpbench = commands.add_parser("import-mdpbench", help="Import a pinned 20-page Vietnamese pilot with source annotations.")
    mdpbench.add_argument("--output", required=True, type=Path)
    mdpbench.add_argument("--cache", type=Path, default=Path("ai/.cache/datasets/mdpbench"))
    mdpbench.add_argument("--seed", default="scanofy-20261205")
    review = commands.add_parser("apply-review", help="Apply hash-bound GT edits as a new local review version.")
    review.add_argument("--manifest", required=True, type=Path)
    review.add_argument("--decisions", required=True, type=Path)
    freeze = commands.add_parser("freeze-gt", help="Audit review/metric scope and freeze source/GT/policy hashes, without inference.")
    freeze.add_argument("--manifest", required=True, type=Path)
    freeze.add_argument("--output", required=True, type=Path)
    run = commands.add_parser("run", help="Run isolated real adapters sequentially, without database writes.")
    run.add_argument("--manifest", required=True, type=Path)
    run.add_argument("--output", required=True, type=Path)
    run.add_argument("--engines", nargs="+", choices=["mineru", "paddleocr", "vintern", "chandra"], default=["mineru", "paddleocr", "vintern"])
    run.add_argument("--paddle-deskew", choices=["off", "on", "both"], default="off")
    run.add_argument("--timeout", type=float, default=1200)
    run.add_argument("--lock", type=Path, help="Refuse inference if frozen source/GT/policy differs.")
    score = commands.add_parser("score", help="Score saved predictions, without model calls.")
    score.add_argument("--manifest", required=True, type=Path)
    score.add_argument("--predictions", required=True, type=Path)
    score.add_argument("--variants", nargs="+")
    score.add_argument("--output", required=True, type=Path)
    score.add_argument("--lock", type=Path, help="Verify frozen source/GT/policy before scoring.")
    table_score = commands.add_parser("score-tables", help="Score explicit table grids/cell text, without model calls or table detection.")
    table_score.add_argument("--reference", required=True, type=Path)
    table_score.add_argument("--predictions", required=True, type=Path)
    table_score.add_argument("--output", required=True, type=Path)
    table_compare = commands.add_parser("compare-tables", help="Compare saved table evidence for all four engines; unavailable/failed outputs have no score.")
    table_compare.add_argument("--reference", required=True, type=Path)
    table_compare.add_argument("--runs", required=True, type=Path)
    table_compare.add_argument("--output", required=True, type=Path)
    table_import = commands.add_parser("import-mineru-tables", help="Convert source-bound MinerU raw HTML to cell grids, without inference or guessed structure.")
    table_import.add_argument("--reference", required=True, type=Path)
    table_import.add_argument("--raw-output", required=True, nargs="+", type=Path)
    table_import.add_argument("--output", required=True, type=Path)
    paddle_import = commands.add_parser("import-paddle-tables", help="Convert source-bound native PaddleOCR table HTML, without inferring cells from lines.")
    paddle_import.add_argument("--reference", required=True, type=Path)
    paddle_import.add_argument("--raw-output", required=True, nargs="+", type=Path)
    paddle_import.add_argument("--output", required=True, type=Path)
    chandra_import = commands.add_parser("import-chandra-tables", help="Import complete native Chandra Q4 layout HTML with captured source hashes.")
    chandra_import.add_argument("--reference", required=True, type=Path)
    chandra_import.add_argument("--raw-output", required=True, nargs="+", type=Path)
    chandra_import.add_argument("--output", required=True, type=Path)
    for importer in (table_import, paddle_import, chandra_import):
        importer.add_argument("--registration", type=Path, help="Hash-bound exhaustive native-table pairing for multi-table sources.")
        importer.add_argument("--serialization", choices=("plain-html-v1", "html-image-cells-v1"), default="plain-html-v1")
    vintern_import = commands.add_parser("import-vintern-tables", help="Import literal native Markdown grids with pinned Vintern provenance and explicit region registration.")
    vintern_import.add_argument("--reference", required=True, type=Path)
    vintern_import.add_argument("--raw-output", required=True, nargs="+", type=Path)
    vintern_import.add_argument("--registration", required=True, type=Path)
    vintern_import.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.command == "import-vintern-tables":
            from .table_import import import_vintern_files
            report = import_vintern_files(args.reference, args.raw_output, args.output, args.registration)
            print(f"Report: {args.output.resolve() / 'comparison/report.md'}")
            return 0 if next(row for row in report["engines"] if row["engine"] == "vintern")["score"] is not None else 1
        if args.command == "import-chandra-tables":
            from .table_import import import_chandra_files
            report = import_chandra_files(args.reference, args.raw_output, args.output, args.registration, args.serialization)
            print(f"Report: {args.output.resolve() / 'comparison/report.md'}")
            return 0 if next(row for row in report["engines"] if row["engine"] == "chandra")["score"] is not None else 1
        if args.command == "import-paddle-tables":
            from .table_import import import_paddle_files
            report = import_paddle_files(args.reference, args.raw_output, args.output, args.registration, args.serialization)
            print(f"Report: {args.output.resolve() / 'comparison/report.md'}")
            return 0 if next(row for row in report["engines"] if row["engine"] == "paddleocr")["score"] is not None else 1
        if args.command == "import-mineru-tables":
            from .table_import import import_mineru_files
            report = import_mineru_files(args.reference, args.raw_output, args.output, args.registration, args.serialization)
            print(f"Report: {args.output.resolve() / 'comparison/report.md'}")
            return 0 if report["engines"][0]["score"] is not None else 1
        if args.command == "compare-tables":
            from .table_comparison import compare_files
            report = compare_files(args.reference, args.runs, args.output)
            print(f"Report: {args.output.resolve() / 'report.md'}")
            return 0 if report["all_four_scored"] else 1
        if args.command == "score-tables":
            from .tables import score_files
            score_files(args.reference, args.predictions, args.output)
            print(f"Report: {args.output.resolve() / 'table-report.json'}")
            return 0
        if args.command == "freeze-gt":
            from .protocol import freeze_ground_truth
            print(json.dumps(freeze_ground_truth(args.manifest, args.output), ensure_ascii=False, indent=2))
            return 0
        if args.command == "apply-review":
            from .review import apply_review
            print(json.dumps(apply_review(args.manifest, args.decisions), ensure_ascii=False, indent=2))
            return 0
        if args.command == "import-mdpbench":
            from .mdpbench import import_pilot
            print(json.dumps(import_pilot(args.output.resolve(), args.cache.resolve(), seed=args.seed), ensure_ascii=False, indent=2))
            return 0
        if args.command == "make-synthetic":
            from .synthetic import make_synthetic
            print(make_synthetic(args.output.resolve(), args.font))
            return 0
        dataset = load_dataset(args.manifest)
        if getattr(args, "lock", None):
            from .protocol import verify_ground_truth_lock
            dataset = replace(dataset, protocol_lock=verify_ground_truth_lock(dataset, args.lock))
        if args.command == "validate":
            print(json.dumps(dataset_metadata(dataset), ensure_ascii=False, indent=2))
            return 0
        if args.command == "run":
            summary = run_dataset(dataset, args.output.resolve(), args.engines, args.paddle_deskew, args.timeout)
        else:
            predictions = [json.loads(line) for line in args.predictions.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
            if any(not isinstance(record, dict) or not isinstance(record.get("variant"), str) for record in predictions):
                raise ValueError("Predictions must be JSON objects with a variant name.")
            variants = args.variants or sorted({record["variant"] for record in predictions})
            rows = score_records(dataset, predictions, variants)
            summary = build_summary(dataset, rows, variants, {"origin": "saved_predictions"})
            args.output.mkdir(parents=True, exist_ok=False)
            write_reports(args.output, summary, rows)
        print(f"Report: {args.output.resolve() / 'report.md'}")
        return 0 if all(result["statuses"].get("completed", 0) == result["requested"] for result in summary["variants"].values()) else 1
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, f"Evaluation error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
