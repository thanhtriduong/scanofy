from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.evaluation.dataset import sha256
from ai.evaluation.tables import load_reference, score_files, score_tables, validate_grid


def table(cells=None, **changes):
    return {"document_id": "doc1", "page_number": 1, "table_id": "table1", "rows": 1, "columns": 2,
        "cells": cells if cells is not None else [
            {"row": 0, "column": 0, "rowspan": 1, "colspan": 1, "text": "tiếng Việt"},
            {"row": 0, "column": 1, "rowspan": 1, "colspan": 1, "text": ""}], **changes}


def reference(tables=None):
    return {"version": "scanofy.table-reference.v1", "review_status": "assistant_visual", "human_review": "pending",
        "tables": [table()] if tables is None else tables}


def prediction(tables=None):
    return {"version": "scanofy.table-predictions.v1", "variant": "fixture",
        "tables": [table()] if tables is None else tables}


def test_exact_and_unicode_whitespace_normalization_keep_accents():
    p = prediction()
    p["tables"][0]["cells"][0]["text"] = "tiếng  Việt\n"
    result = score_tables(reference(), p)
    assert result["structure"]["f1"] == 1
    assert result["cell_text"]["cer"] == 0
    assert result["tables"][0]["grid_exact"]
    assert not result["independently_reviewed"]
    p["tables"][0]["cells"][0]["text"] = "tieng Viet"
    assert score_tables(reference(), p)["cell_text"]["cer"] > 0


def test_cell_swap_and_invented_blank_text_penalized_without_changing_structure():
    p = prediction()
    p["tables"][0]["cells"][0]["text"], p["tables"][0]["cells"][1]["text"] = "", "tiếng Việt"
    result = score_tables(reference(), p)
    assert result["structure"]["f1"] == 1
    assert result["cell_text"]["cer"] == 2
    assert result["empty_cell_errors"] == 1
    assert result["tables"][0]["cell_text"]["exact_reference_cells"] == 0


def test_missing_table_is_not_filtered_and_extra_table_is_false_positive():
    result = score_tables(reference(), prediction([]))
    assert result["structure"]["f1"] == 0
    assert result["cell_text"]["cer"] == 1
    assert result["returned_reference_tables"] == 0
    assert result["empty_cell_errors"] == 1
    extra = table(table_id="extra")
    result = score_tables(reference(), prediction([table(), extra]))
    assert result["structure"]["f1"] == pytest.approx(2 / 3)
    assert result["cell_text"]["char_edits"] == len("tiếng Việt")
    assert result["extra_tables"] == 1


def test_merge_topology_separate_from_anchor_text():
    merged = table([{ "row": 0, "column": 0, "rowspan": 1, "colspan": 2, "text": "tiếng Việt"}])
    result = score_tables(reference(), prediction([merged]))
    assert result["structure"]["f1"] == 0
    assert not result["tables"][0]["grid_exact"]
    assert result["cell_text"]["cer"] == 0  # Text at same anchor; topology/empty-cell report carries merge error.
    assert result["empty_cell_errors"] == 1
    assert validate_grid(merged) is merged


def test_blank_only_table_still_has_missing_structure_penalty():
    blank = table()
    blank["cells"][0]["text"] = ""
    result = score_tables(reference([blank]), prediction([]))
    assert result["cell_text"]["cer"] is None
    assert result["structure"]["f1"] == 0
    assert result["empty_cell_errors"] == 2


@pytest.mark.parametrize("change", ["overlap", "gap", "span", "bool", "negative", "missing_text", "not_string"])
def test_invalid_grids_are_rejected(change):
    t = table()
    if change == "overlap":
        t["cells"][1]["column"] = 0
    elif change == "gap":
        t["cells"].pop()
    elif change == "span":
        t["cells"][0]["rowspan"] = 2
    elif change == "bool":
        t["rows"] = True
    elif change == "negative":
        t["cells"][0]["column"] = -1
    elif change == "missing_text":
        del t["cells"][0]["text"]
    else:
        t["cells"][0]["text"] = 5
    with pytest.raises(ValueError):
        validate_grid(t)


def test_duplicate_identity_rejected_but_multiple_tables_allowed():
    with pytest.raises(ValueError, match="Duplicate"):
        score_tables(reference(), prediction([table(), table()]))
    result = score_tables(reference([table(), table(table_id="second")]), prediction())
    assert result["requested_tables"] == 2
    assert result["returned_reference_tables"] == 1


def files(tmp_path):
    (tmp_path / "image.jpg").write_bytes(b"local source fixture")
    ref = reference()
    ref["tables"][0].update(source_file="image.jpg", evidence_file="image.jpg",
        source_sha256=sha256(tmp_path / "image.jpg"), evidence_sha256=sha256(tmp_path / "image.jpg"))
    rp, pp = tmp_path / "reference.json", tmp_path / "prediction.json"
    rp.write_text(json.dumps(ref), encoding="utf-8")
    pp.write_text(json.dumps(prediction()), encoding="utf-8")
    return rp, pp


def test_file_provenance_hashes_and_no_overwrite(tmp_path):
    rp, pp = files(tmp_path)
    original = rp.read_bytes()
    out = tmp_path / "report"
    result = score_files(rp, pp, out)
    assert result["provenance"]["reference_sha256"] == sha256(rp)
    assert rp.read_bytes() == original
    assert json.loads((out / "table-report.json").read_text())["cell_text"]["cells"] == 2
    with pytest.raises(FileExistsError):
        score_files(rp, pp, out)
    (tmp_path / "image.jpg").write_bytes(b"changed")
    with pytest.raises(ValueError, match="hash"):
        load_reference(rp)


def test_reference_path_cannot_escape_dataset_root(tmp_path):
    rp, _ = files(tmp_path)
    ref = json.loads(rp.read_text())
    ref["tables"][0]["source_file"] = "../other.jpg"
    rp.write_text(json.dumps(ref))
    with pytest.raises(ValueError):
        load_reference(rp)


def test_cli_scores_saved_grid_without_engine_or_database(tmp_path, monkeypatch, capsys):
    from ai.evaluation.__main__ import main
    rp, pp = files(tmp_path)
    monkeypatch.setattr(sys, "argv", ["eval", "score-tables", "--reference", str(rp),
        "--predictions", str(pp), "--output", str(tmp_path / "report")])
    assert main() == 0
    assert "table-report.json" in capsys.readouterr().out
