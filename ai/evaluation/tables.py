"""Explicit grid scoring for preassigned table IDs, independent of page CER.

This is an internal strict-coordinate metric, not TEDS or table detection AP.
"""
import json
from pathlib import Path

from .dataset import identifier, sha256, _local_file
from .metrics import aggregate, canonical_text, score_text

VERSION = "scanofy.table-grid.v2"
IDENTITY = ("document_id", "page_number", "table_id")


def _integer(value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"Table integer must be between {minimum} and {maximum}.")
    return value


def validate_grid(table):
    if not isinstance(table, dict):
        raise ValueError("Table must be an object.")
    identifier(table.get("document_id"))
    identifier(table.get("table_id"))
    _integer(table.get("page_number"), 1, 10000)
    rows = _integer(table.get("rows"), 1, 200)
    columns = _integer(table.get("columns"), 1, 200)
    cells = table.get("cells")
    if rows * columns > 10000 or not isinstance(cells, list) or not 1 <= len(cells) <= 10000:
        raise ValueError("Table grid/cell count exceeds limits or is empty.")
    occupied = set()
    for cell in cells:
        if not isinstance(cell, dict) or set(cell) != {"row", "column", "rowspan", "colspan", "text"}:
            raise ValueError("Cell requires row, column, rowspan, colspan and text only.")
        row = _integer(cell["row"], 0, rows - 1)
        column = _integer(cell["column"], 0, columns - 1)
        height = _integer(cell["rowspan"], 1, rows - row)
        width = _integer(cell["colspan"], 1, columns - column)
        if not isinstance(cell["text"], str) or len(cell["text"]) > 4096:
            raise ValueError("Cell text must be a string of at most 4096 characters.")
        region = {(r, c) for r in range(row, row + height) for c in range(column, column + width)}
        if occupied & region:
            raise ValueError("Table cells overlap.")
        occupied.update(region)
    if len(occupied) != rows * columns:
        raise ValueError("Table cells must cover the grid, including explicit empty cells.")
    _cell_kinds(table)
    return table


def _cell_kinds(table):
    """Only reference annotations determine the text scoring scope."""
    cells = {(c["row"], c["column"]): c for c in table["cells"]}
    annotations = table.get("cell_annotations")
    if annotations is None:
        return {anchor: "text" if canonical_text(c["text"]) else "blank" for anchor, c in cells.items()}
    if not isinstance(annotations, list) or len(annotations) != len(cells):
        raise ValueError("Cell annotations must cover every anchor exactly once.")
    kinds = {}
    for annotation in annotations:
        if not isinstance(annotation, dict) or not {"row", "column", "content_kind"} <= annotation.keys() or annotation.keys() - {"row", "column", "content_kind", "symbol_tag", "visible_form", "notes"}:
            raise ValueError("Invalid cell annotation fields.")
        anchor = (_integer(annotation["row"], 0, table["rows"] - 1),
                  _integer(annotation["column"], 0, table["columns"] - 1))
        kind = annotation["content_kind"]
        if anchor not in cells or anchor in kinds or kind not in ("text", "blank", "graphic"):
            raise ValueError("Invalid or duplicate cell annotation anchor/kind.")
        if (kind == "text") != bool(canonical_text(cells[anchor]["text"])):
            raise ValueError("Text annotations require text; blank/graphic annotations require empty text.")
        for field in ("symbol_tag", "visible_form", "notes"):
            if field in annotation and (not isinstance(annotation[field], str) or len(annotation[field]) > 4096):
                raise ValueError("Annotation metadata must be bounded strings.")
        kinds[anchor] = kind
    return kinds


def _tables(items):
    if not isinstance(items, list) or len(items) > 100:
        raise ValueError("Expected at most 100 tables.")
    indexed = {}
    for table in items:
        validate_grid(table)
        key = tuple(table[field] for field in IDENTITY)
        if key in indexed:
            raise ValueError("Duplicate table identity.")
        indexed[key] = table
    return indexed


def load_reference(path: Path):
    path = path.resolve()
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != "scanofy.table-reference.v1":
        raise ValueError("Unsupported table reference version.")
    if data.get("human_review") not in {"pending", "complete"} or data.get("review_status") not in {"assistant_visual", "independently_verified"}:
        raise ValueError("Table reference needs explicit review status.")
    tables = _tables(data.get("tables"))
    if not tables:
        raise ValueError("Reference requires at least one table.")
    for table in tables.values():
        for kind in ("source", "evidence"):
            source = _local_file(path.parent, table.get(f"{kind}_file"))
            if sha256(source) != table.get(f"{kind}_sha256"):
                raise ValueError(f"Table {kind} hash differs from reference.")
    return data


def _geometry(table):
    return {(c["row"], c["column"], c["rowspan"], c["colspan"]) for c in table["cells"]} if table else set()


def _f1(matched, expected, predicted):
    return {"matched": matched, "reference_cells": expected, "predicted_cells": predicted,
            "precision": matched / predicted if predicted else (1.0 if not expected else 0.0),
            "recall": matched / expected if expected else (1.0 if not predicted else 0.0),
            "f1": 2 * matched / (expected + predicted) if expected + predicted else 1.0}


def score_tables(reference, predictions):
    if not isinstance(predictions, dict) or predictions.get("version") != "scanofy.table-predictions.v1":
        raise ValueError("Unsupported table predictions version.")
    variant = identifier(predictions.get("variant"))
    expected, actual = _tables(reference.get("tables")), _tables(predictions.get("tables"))
    if not expected:
        raise ValueError("Reference requires at least one table.")
    results, all_text = [], []
    for key in sorted(expected.keys() | actual.keys()):
        a, b = expected.get(key), actual.get(key)
        ga, gb = _geometry(a), _geometry(b)
        ca = {(c["row"], c["column"]): c["text"] for c in a["cells"]} if a else {}
        cb = {(c["row"], c["column"]): c["text"] for c in b["cells"]} if b else {}
        kinds = _cell_kinds(a) if a else {}
        graphics = [c for c in a["cells"] if kinds[(c["row"], c["column"])] == "graphic"] if a else []
        graphic_positions = {(r, col) for c in graphics for r in range(c["row"], c["row"] + c["rowspan"])
                             for col in range(c["column"], c["column"] + c["colspan"])}
        excluded_predictions = sum(anchor in graphic_positions for anchor in cb)
        ca = {anchor: text for anchor, text in ca.items() if kinds[anchor] != "graphic"}
        cb = {anchor: text for anchor, text in cb.items() if anchor not in graphic_positions}
        text_scores = [score_text(ca.get(anchor, ""), cb.get(anchor, "")) for anchor in sorted(ca.keys() | cb.keys())]
        all_text.extend(text_scores)
        exact = sum(anchor in cb and canonical_text(text) == canonical_text(cb[anchor]) for anchor, text in ca.items())
        empty_errors = sum(anchor not in cb or bool(canonical_text(cb[anchor])) for anchor, text in ca.items() if not canonical_text(text))
        results.append({**dict(zip(IDENTITY, key)), "status": "matched" if a and b else "missing" if a else "extra",
            "grid_convention": a.get("grid_convention", "visible_border_grid_v1") if a else None,
            "structure": _f1(len(ga & gb), len(ga), len(gb)),
            "grid_exact": bool(a and b and (a["rows"], a["columns"]) == (b["rows"], b["columns"]) and ga == gb),
            "cell_text": {**aggregate(text_scores), "alignment": "top_left_row_column_ignoring_span",
                "scope": "reference_text_and_blank_anchors_graphics_unscored",
                "total_reference_cells": len(ga), "graphic_reference_cells": len(graphics),
                "excluded_predicted_anchors": excluded_predictions,
                "exact_reference_cells": exact, "reference_cells": len(ca),
                "extra_anchors": len(cb.keys() - ca.keys()), "empty_reference_cells": sum(not canonical_text(t) for t in ca.values()),
                "empty_cell_errors": empty_errors}})
    topology = _f1(sum(r["structure"]["matched"] for r in results),
                   sum(r["structure"]["reference_cells"] for r in results),
                   sum(r["structure"]["predicted_cells"] for r in results))
    text_total = aggregate(all_text)
    text_total["cells"] = text_total.pop("pages")
    for result in results:
        result["cell_text"]["cells"] = result["cell_text"].pop("pages")
    return {"metric": VERSION, "variant": variant, "table_pairing": "declared_document_page_table_id_no_detection_matching",
        "reference_review": {"status": reference.get("review_status"), "human_review": reference.get("human_review")},
        "independently_reviewed": reference.get("review_status") == "independently_verified" and reference.get("human_review") == "complete",
        "requested_tables": len(expected), "returned_reference_tables": len(expected.keys() & actual.keys()),
        "extra_tables": len(actual.keys() - expected.keys()), "structure": topology, "cell_text": text_total,
        "graphic_content": {"status": "unscored", "reference_cells": sum(r["cell_text"]["graphic_reference_cells"] for r in results),
                            "excluded_predicted_anchors": sum(r["cell_text"]["excluded_predicted_anchors"] for r in results)},
        "empty_cell_errors": sum(r["cell_text"]["empty_cell_errors"] for r in results), "tables": results}


def score_files(reference_path, predictions_path, output):
    reference = load_reference(reference_path)
    predictions = json.loads(predictions_path.read_text(encoding="utf-8"))
    report = score_tables(reference, predictions)
    report["provenance"] = {"reference_sha256": sha256(reference_path), "predictions_sha256": sha256(predictions_path),
        "metric_source_sha256": sha256(Path(__file__)), "text_metric_source_sha256": sha256(Path(__file__).with_name("metrics.py"))}
    output.mkdir(parents=True, exist_ok=False)
    (output / "table-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
