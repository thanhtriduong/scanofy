"""Serialization fixtures, not model accuracy measurements."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.evaluation.dataset import sha256
from ai.evaluation.table_import import UnsupportedTable, html_grid, import_vintern_files
from ai.evaluation.table_serialization import VINTERN_REVISION, markdown_candidates, markdown_grid, vintern_candidates
from ai.evaluation.tables import score_tables

IDENTITY = dict(document_id="doc1", page_number=1, table_id="t1")


def test_opt_in_image_keeps_object_and_metadata_without_using_alt_as_ocr():
    markup = '<table><tr><td>abc</td><td>before<img src="https://example.invalid/a.png" alt="invented OCR"/>after</td></tr></table>'
    with pytest.raises(UnsupportedTable):
        html_grid(markup, **IDENTITY)
    t = html_grid(markup, **IDENTITY, allow_images=True)
    assert t["cells"][1]["text"] == "before\ufffcafter"
    assert t["cell_images"] == [dict(row=0, column=1, src="https://example.invalid/a.png", alt="invented OCR")]
    assert t["rows"] == 1 and t["columns"] == 2


def test_image_placeholder_is_scored_outside_graphic_scope():
    t = html_grid('<table><tr><td>abc</td><td><img src="local.jpg"></td></tr></table>', **IDENTITY, allow_images=True)
    ref = {**t, "cells":[{**c, "text":"" if c["column"] == 1 else c["text"]} for c in t["cells"]],
        "cell_annotations":[dict(row=0, column=0, content_kind="text"), dict(row=0, column=1, content_kind="graphic")]}
    reference = dict(tables=[ref], review_status="assistant_visual", human_review="pending")
    predictions = dict(version="scanofy.table-predictions.v1", variant="synthetic_images", tables=[t])
    result = score_tables(reference, predictions)
    assert result["cell_text"]["char_edits"] == 0 and result["structure"]["f1"] == 1
    ref["cell_annotations"][1]["content_kind"] = "blank"
    result = score_tables(reference, predictions)
    assert result["cell_text"]["char_edits"] == result["empty_cell_errors"] == 1
    ref["cell_annotations"][1]["content_kind"] = "text"
    ref["cells"][1]["text"] = "x"
    assert score_tables(reference, predictions)["cell_text"]["char_edits"] == 1


@pytest.mark.parametrize("markup", [
    '<table><img src="a"><tr><td>x</td></tr></table>',
    '<table><tr><td><img src="a" src="b"></td></tr></table>',
    '<table><tr><td><svg></svg></td></tr></table>',
    '<table><tr><td><math>x</math></td></tr></table>',
    '<table><tr><td><sup>2</sup></td></tr></table>',
    '<table><tr><td><img src="a"></table>',
])
def test_image_mode_does_not_relax_other_structure_rules(markup):
    with pytest.raises(UnsupportedTable):
        html_grid(markup, **IDENTITY, allow_images=True)


def test_markdown_preserves_header_blanks_unicode_repeats_and_escaped_pipes():
    text = '| Nhãn | Giá trị |\n| :--- | ---: |\n| má | a\\|b |\n| má | |'
    t = markdown_grid(text, **IDENTITY)
    assert (t["rows"], t["columns"]) == (3, 2)
    assert [c["text"] for c in t["cells"]] == ["Nhãn", "Giá trị", "má", "a|b", "má", ""]
    assert all(c["rowspan"] == c["colspan"] == 1 for c in t["cells"])


@pytest.mark.parametrize("text", [
    '|a|b|\n|---|---|\n|x|',
    '|a|b|\n|--|---|\n|x|y|',
    '|a|b|\n|---|---|\n|x|y|z|',
    '|a|b|\n|---|---|\n|---|---|',
    '|a|b|\n|---|---|\n|`x|y`|z|',
    '|a|b|\n|---|---|\n|<img src="a">|x|',
    '|a|b|',
    '|a|b|\n|---|---|\n|x|y\\|',
])
def test_markdown_ambiguous_or_ragged_input_is_not_repaired(text):
    with pytest.raises(UnsupportedTable):
        markdown_grid(text, **IDENTITY)


def test_native_markdown_extraction_keeps_order_and_ignores_prose_without_cells():
    a = '|A|\n|---|\n|x|'
    b = '|B|\n|---|\n|y|'
    candidates = markdown_candidates('Heading\n\n'+a+'\n\nparagraph\n'+b+'\n\nend')
    assert [markup for markup, _ in candidates] == [a, b]
    assert [native["raw_markdown_start_line"] for _, native in candidates] == [3, 8]
    assert markdown_candidates('Only prose, no grid.') == []
    with pytest.raises(UnsupportedTable, match="fences"):
        markdown_candidates('```markdown\n'+a+'\n```')
    with pytest.raises(UnsupportedTable, match="Borderless"):
        markdown_candidates('a | b\n--- | ---\nx | y')


def test_markdown_limits_are_enforced():
    with pytest.raises(UnsupportedTable):
        markdown_grid('|A|\n|---|\n'+'|x|\n'*200, **IDENTITY)
    with pytest.raises(UnsupportedTable):
        markdown_grid('|A|\n|---|\n|'+'x'*4097+'|', **IDENTITY)


def saved_files(tmp_path):
    def write(path, data):
        path.write_bytes(json.dumps(data, ensure_ascii=False).encode())
    source = tmp_path/"source.pdf"
    source.write_bytes(b"synthetic source fixture")
    markup = '|A|B|\n|---|---|\n|x||'
    t = markdown_grid(markup, **IDENTITY)
    reference = tmp_path/"reference.json"
    write(reference, dict(version="scanofy.table-reference.v1", review_status="assistant_visual", human_review="pending",
        tables=[{**t, "source_file":source.name, "source_sha256":sha256(source), "evidence_file":source.name, "evidence_sha256":sha256(source)}]))
    raw = dict(schema="scanofy.vision.v1", engine="vintern", metadata=dict(model="vintern", model_revision=VINTERN_REVISION),
        _scanofy=dict(source_engine="vintern", source_sha256=sha256(source), source_version="fixture"),
        pages=[dict(page_number=1, response_text="Heading\n\n"+markup, finish_reason="stop")])
    raw_path = tmp_path/"raw.json"
    write(raw_path, raw)
    registration = tmp_path/"registration.json"
    write(registration, dict(version="scanofy.table-registration.v1", reference_sha256=sha256(reference), engine="vintern",
        evidence_kind="synthetic", review_status="assistant_visual", human_review="pending", raw_files=[dict(
            raw_sha256=sha256(raw_path), source_sha256=sha256(source), pages=[dict(page_number=1,
                matches=[dict(native_table_index=0, reference_table_id="t1", notes="Synthetic source region.")], missing_reference_table_ids=[])])]))
    return reference, raw_path, registration, raw


def test_vintern_source_bound_import_and_cli_keep_originals_and_literal_variant(tmp_path, monkeypatch):
    from ai.evaluation.__main__ import main
    reference, raw_path, registration, _ = saved_files(tmp_path)
    before = [p.read_bytes() for p in (reference, raw_path, registration)]
    monkeypatch.setattr(sys, "argv", ["eval", "import-vintern-tables", "--reference", str(reference), "--raw-output", str(raw_path),
        "--registration", str(registration), "--output", str(tmp_path/"out")])
    assert main() == 0
    result = json.loads((tmp_path/"out/comparison/table-comparison.json").read_text())
    score = next(row["score"] for row in result["engines"] if row["engine"] == "vintern")
    assert score["structure"]["f1"] == 1 and score["cell_text"]["cer"] == 0
    assert score["variant"] == "vintern_markdown_pipe_literal_v1"
    assert result["run_kind"] == "synthetic"
    imported = json.loads((tmp_path/"out/import-report.json").read_text())
    assert imported["serialization"] == "markdown-pipe-literal-v1"
    assert imported["serialization_source_sha256"]
    assert before == [p.read_bytes() for p in (reference, raw_path, registration)]


@pytest.mark.parametrize("change", ["revision", "alias", "engine", "truncated", "missing_page", "duplicate_page", "prose", "diagnostic"])
def test_vintern_incomplete_wrong_or_unstructured_raw_is_not_a_grid(tmp_path, change):
    _, _, _, raw = saved_files(tmp_path)
    if change == "revision":
        raw["metadata"]["model_revision"] = "another-checkpoint"
    elif change == "alias":
        raw["metadata"]["model"] = "other-model"
    elif change == "engine":
        raw["engine"] = "chandra"
    elif change == "truncated":
        raw["pages"][0]["finish_reason"] = "length"
    elif change == "missing_page":
        raw["pages"] = []
    elif change == "duplicate_page":
        raw["pages"] *= 2
    elif change == "prose":
        raw["pages"][0]["response_text"] = "Only prose, no table."
    else:
        raw = dict(version="vision-diagnostic-v1", response_text="partial")
    with pytest.raises(UnsupportedTable):
        vintern_candidates(raw, 1)


def test_nondefault_serialization_requires_explicit_registration(tmp_path):
    from ai.evaluation.table_import import import_mineru_files
    reference, raw_path, _, _ = saved_files(tmp_path)
    with pytest.raises(ValueError, match="registration"):
        import_mineru_files(reference, [raw_path], tmp_path/"out", serialization="html-image-cells-v1")
    with pytest.raises(ValueError):
        import_vintern_files(reference, [raw_path], tmp_path/"out", None)
    assert not (tmp_path/"out").exists()


def test_image_cli_opt_in_is_separate_from_legacy_strict_import(tmp_path, monkeypatch):
    from ai.evaluation.__main__ import main
    reference, raw_path, registration, raw = saved_files(tmp_path)
    data = dict(schema="docvortex.middle", schema_version="2.0", _scanofy={**raw["_scanofy"], "source_engine":"mineru"},
        pages=[dict(page_idx=0, blocks=[dict(type="table", content=[dict(content='<table><tr><td>A</td><td>B</td></tr><tr><td>x</td><td><img src="local.png" alt="not OCR"></td></tr></table>')])])])
    raw_path.write_bytes(json.dumps(data).encode())
    reg = json.loads(registration.read_text())
    reg["engine"] = "mineru"
    reg["raw_files"][0]["raw_sha256"] = sha256(raw_path)
    registration.write_bytes(json.dumps(reg).encode())
    args = ["eval", "import-mineru-tables", "--reference", str(reference), "--raw-output", str(raw_path), "--registration", str(registration)]
    monkeypatch.setattr(sys, "argv", args+["--output", str(tmp_path/"strict")])
    assert main() == 1
    assert not (tmp_path/"strict/predictions.json").exists()
    monkeypatch.setattr(sys, "argv", args+["--output", str(tmp_path/"images"), "--serialization", "html-image-cells-v1"])
    assert main() == 0
    p = json.loads((tmp_path/"images/predictions.json").read_text())
    assert p["variant"] == "mineru_html_v1_image_cells_v1"
    assert p["tables"][0]["cell_images"][0]["alt"] == "not OCR"
    report = json.loads((tmp_path/"images/comparison/table-comparison.json").read_text())
    assert report["engines"][0]["score"]["empty_cell_errors"] == 1
