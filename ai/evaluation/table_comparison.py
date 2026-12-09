"""Report all four engines without turning missing capability/runtime into quality zero."""
import json
from pathlib import Path

from .dataset import _local_file, sha256
from .tables import load_reference, score_tables

ENGINES = ("mineru", "paddleocr", "vintern", "chandra")
STATUSES = ("completed", "not_run", "unavailable", "unsupported_structure", "failed", "timeout")


def compare_files(reference_path: Path, runs_path: Path, output: Path):
    reference = load_reference(reference_path)
    ledger = json.loads(runs_path.read_text(encoding="utf-8"))
    if not isinstance(ledger, dict) or ledger.get("version") != "scanofy.table-runs.v1":
        raise ValueError("Unsupported table run ledger.")
    if ledger.get("run_kind") not in ("synthetic", "recorded"):
        raise ValueError("Declare synthetic or recorded run evidence.")
    if ledger.get("reference_sha256") != sha256(reference_path):
        raise ValueError("Run ledger reference hash differs.")
    entries = ledger.get("engines")
    if not isinstance(entries, list) or len(entries) != 4:
        raise ValueError("Table comparison requires exactly four engine entries.")
    runs = {}
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("engine") not in ENGINES or entry["engine"] in runs:
            raise ValueError("Engine entries must cover each supported engine exactly once.")
        if entry.get("status") not in STATUSES:
            raise ValueError("Unknown table run status.")
        runs[entry["engine"]] = entry
    bindings = {}
    for table in reference["tables"]:
        name, digest = table["document_id"], table["source_sha256"]
        if name in bindings and bindings[name] != digest:
            raise ValueError("Reference document has conflicting source hashes.")
        bindings[name] = digest
    rows = []
    for engine in ENGINES:
        entry = runs[engine]
        row = {"engine": engine, "status": entry["status"], "score": None}
        if entry["status"] != "completed":
            reason = entry.get("reason")
            if not isinstance(reason, str) or not reason.strip() or len(reason) > 500:
                raise ValueError("Unscored engine requires a short explicit reason.")
            if any(field in entry for field in ("predictions_file", "predictions_sha256", "source_bindings")):
                raise ValueError("Non-completed engine cannot attach predictions for scoring.")
            row["reason"] = reason
        else:
            if entry.get("source_bindings") != bindings:
                raise ValueError("Prediction input bindings differ from reference sources.")
            prediction_path = _local_file(runs_path.resolve().parent, entry.get("predictions_file"))
            if sha256(prediction_path) != entry.get("predictions_sha256"):
                raise ValueError("Prediction file hash differs from run ledger.")
            predictions = json.loads(prediction_path.read_text(encoding="utf-8"))
            if not isinstance(predictions, dict) or predictions.get("engine") != engine:
                raise ValueError("Prediction engine differs from run entry.")
            row["score"] = score_tables(reference, predictions)
            row["predictions_sha256"] = entry["predictions_sha256"]
        rows.append(row)
    report = {"version": "scanofy.table-comparison.v1", "run_kind": ledger["run_kind"],
        "all_four_scored": all(row["score"] is not None for row in rows),
        "scored_engines": sum(row["score"] is not None for row in rows),
        "requested_engines": 4, "requested_tables_per_engine": len(reference["tables"]),
        "scope": "Same reference tables for each completed engine; missing/extra tables scored, runtime/capability failures unscored.",
        "reference_review": {"status": reference["review_status"], "human_review": reference["human_review"]},
        "provenance": {"reference_sha256": sha256(reference_path), "runs_sha256": sha256(runs_path),
            "comparison_source_sha256": sha256(Path(__file__)),
            "metric_source_sha256": sha256(Path(__file__).with_name("tables.py")),
            "text_metric_source_sha256": sha256(Path(__file__).with_name("metrics.py"))},
        "engines": rows}
    lines = ["# So sánh bảng — bốn engine", "", f"Evidence: `{report['run_kind']}`; có điểm: {report['scored_engines']}/4.",
        "", f"Reference: {reference['review_status']}; human review: {reference['human_review']}.",
        "", "N/A là chưa có điểm, không phải điểm 0. Không kết luận xếp hạng đủ bốn khi chưa có đủ lượt chấm.",
        "", "| Engine | Trạng thái | Bảng trả về / yêu cầu | Structure F1 | Cell CER |", "| --- | --- | --- | --- | --- |"]
    graphic_cells = sum(annotation["content_kind"] == "graphic" for table in reference["tables"]
                        for annotation in table.get("cell_annotations", []))
    report["graphic_content"] = {"status": "unscored", "reference_cells": graphic_cells}
    lines[2:2] = [f"Ô đồ họa chưa chấm nội dung: {graphic_cells}; Cell CER chỉ áp dụng cho chữ và ô trống đã khai báo.", ""]
    for row in rows:
        score = row["score"]
        coverage = f"{score['returned_reference_tables']}/{score['requested_tables']}" if score else "N/A"
        f1 = f"{score['structure']['f1']:.4f}" if score else "N/A"
        cer = f"{score['cell_text']['cer']:.2%}" if score and score['cell_text']['cer'] is not None else "N/A"
        label=f"{row['engine']} ({score['variant']})" if score else row['engine']
        lines.append(f"| {label} | {row['status']} | {coverage} | {f1} | {cer} |")
    # Reasons remain in JSON as data; do not interpolate untrusted prose into Markdown.
    output.mkdir(parents=True, exist_ok=False)
    (output / "table-comparison.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report
