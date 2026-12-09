"""Synthetic native output tests; these are not engine accuracy trials."""
from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.evaluation.dataset import sha256
from ai.evaluation.table_import import import_chandra_files, import_mineru_files, import_paddle_files

IMPORTERS = {"mineru": import_mineru_files, "paddleocr": import_paddle_files, "chandra": import_chandra_files}


def write(path, data):
    path.write_bytes(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))


def fixture(tmp_path, engine):
    source = tmp_path / "source.pdf"
    source.write_bytes(b"synthetic source, not a PDF for inference")
    def table(name, text):
        return dict(document_id="doc1", page_number=1, table_id=name, rows=1, columns=1,
                    cells=[dict(row=0, column=0, rowspan=1, colspan=1, text=text)],
                    source_file=source.name, source_sha256=sha256(source), evidence_file=source.name, evidence_sha256=sha256(source))
    reference = tmp_path / "reference.json"
    write(reference, dict(version="scanofy.table-reference.v1", review_status="assistant_visual", human_review="pending",
                          tables=[table("first", "A"), table("second", "B"), table("third", "C")]))
    htmls = ["<table><tr><td>B</td></tr></table>", "<table><tr><td>X</td></tr></table>"]
    if engine == "mineru":
        raw = dict(schema="docvortex.middle", schema_version="2.0", pages=[dict(page_idx=0, blocks=[
            dict(type="text", content=[])] + [dict(type="table", bbox=[0, i*10, 20, i*10+5], content=[dict(content=h)]) for i, h in enumerate(htmls)])])
    elif engine == "paddleocr":
        raw = dict(schema="scanofy.paddle-table.v1", engine=engine, source_sha256=sha256(source),
                   metadata=dict(packages=dict(paddleocr="fixture")), pages=[dict(page_number=1, result=dict(table_res_list=[dict(pred_html=h) for h in htmls]))])
    else:
        raw = dict(schema="scanofy.vision.v1", engine=engine, metadata=dict(model="chandra-ocr-2-q4-k-m"),
                   pages=[dict(page_number=1, response_text="<div>"+"".join(htmls)+"</div>")])
    if engine != "paddleocr":
        raw["_scanofy"] = dict(source_engine=engine, source_sha256=sha256(source), source_version="fixture")
    raw_path = tmp_path / "raw.json"
    write(raw_path, raw)
    registration = dict(version="scanofy.table-registration.v1", reference_sha256=sha256(reference), engine=engine,
        evidence_kind="synthetic", review_status="assistant_visual", human_review="pending",
        raw_files=[dict(raw_sha256=sha256(raw_path), source_sha256=sha256(source), pages=[dict(page_number=1,
            matches=[dict(native_table_index=0, reference_table_id="second", notes="Synthetic second region appears first in native output."),
                     dict(native_table_index=1, reference_table_id=None, notes="Synthetic native region has no GT counterpart.")],
            missing_reference_table_ids=["first", "third"])])])
    reg_path = tmp_path / "registration.json"
    write(reg_path, registration)
    return reference, raw_path, reg_path, registration, raw


@pytest.mark.parametrize("engine", IMPORTERS)
def test_exhaustive_pairing_preserves_missing_extra_and_native_order(tmp_path, engine):
    reference, raw_path, reg_path, _, _ = fixture(tmp_path, engine)
    before = [p.read_bytes() for p in (reference, raw_path, reg_path)]
    result = IMPORTERS[engine](reference, [raw_path], tmp_path/"out", reg_path)
    row = next(r for r in result["engines"] if r["engine"] == engine)
    score = row["score"]
    assert result["run_kind"] == "synthetic"
    assert score["returned_reference_tables"] == 1
    assert score["extra_tables"] == 1
    assert score["structure"]["f1"] == pytest.approx(2/5)
    assert score["cell_text"]["char_edits"] == 3  # missing A/C and inserted X
    predictions = json.loads((tmp_path/"out/predictions.json").read_text())
    assert [(t["table_id"], t["cells"][0]["text"]) for t in predictions["tables"]] == [("second", "B"), ("native-extra-001", "X")]
    report = json.loads((tmp_path/"out/import-report.json").read_text())
    assert report["registration_sha256"] == sha256(reg_path)
    assert report["observations"][0]["registration"]["pages"][0]["missing_reference_table_ids"] == ["first", "third"]
    if engine == "mineru":
        assert report["observations"][0]["registration"]["pages"][0]["matches"][0]["raw_block_position"] == 1
    assert before == [p.read_bytes() for p in (reference, raw_path, reg_path)]
    with pytest.raises(FileExistsError):
        IMPORTERS[engine](reference, [raw_path], tmp_path/"out", reg_path)


@pytest.mark.parametrize("change", ["reference_hash", "raw_hash", "source_hash", "engine", "omit_native", "duplicate_native", "bool_index", "out_of_range", "omit_reference", "duplicate_target", "match_missing", "unknown_target", "extra_raw", "missing_page", "duplicate_page", "unknown_page", "notes", "unknown_field"])
def test_bad_registration_fails_before_any_output(tmp_path, change):
    reference, raw_path, reg_path, registration, _ = fixture(tmp_path, "mineru")
    entry = registration["raw_files"][0]
    page = entry["pages"][0]
    if change == "reference_hash":
        registration["reference_sha256"] = "0"*64
    elif change == "raw_hash":
        entry["raw_sha256"] = "0"*64
    elif change == "source_hash":
        entry["source_sha256"] = "0"*64
    elif change == "engine":
        registration["engine"] = "paddleocr"
    elif change == "omit_native":
        page["matches"].pop()
    elif change == "duplicate_native":
        page["matches"][1]["native_table_index"] = 0
    elif change == "bool_index":
        page["matches"][0]["native_table_index"] = False
    elif change == "out_of_range":
        page["matches"][1]["native_table_index"] = 9
    elif change == "omit_reference":
        page["missing_reference_table_ids"].pop()
    elif change == "duplicate_target":
        page["matches"][1]["reference_table_id"] = "second"
    elif change == "match_missing":
        page["missing_reference_table_ids"].append("second")
    elif change == "unknown_target":
        page["matches"][0]["reference_table_id"] = "unknown"
    elif change == "extra_raw":
        registration["raw_files"].append({**deepcopy(entry), "raw_sha256":"0"*64})
    elif change == "missing_page":
        entry["pages"] = []
    elif change == "duplicate_page":
        entry["pages"].append(deepcopy(page))
    elif change == "unknown_page":
        page["page_number"] = 2
    elif change == "notes":
        page["matches"][0]["notes"] = ""
    else:
        page["matches"][0]["copy_gt_grid"] = True
    write(reg_path, registration)
    with pytest.raises(ValueError):
        import_mineru_files(reference, [raw_path], tmp_path/"out", reg_path)
    assert not (tmp_path/"out").exists()


@pytest.mark.parametrize("engine", IMPORTERS)
def test_all_missing_is_detection_miss_only_with_successful_native_page(tmp_path, engine):
    reference, raw_path, reg_path, registration, raw = fixture(tmp_path, engine)
    if engine == "mineru":
        raw["pages"][0]["blocks"] = []
    elif engine == "paddleocr":
        raw["pages"][0]["result"]["table_res_list"] = []
    else:
        raw["pages"][0]["response_text"] = "<div><p>Native layout, no tables.</p></div>"
    write(raw_path, raw)
    entry = registration["raw_files"][0]
    entry["raw_sha256"] = sha256(raw_path)
    entry["pages"][0].update(matches=[], missing_reference_table_ids=["first", "second", "third"])
    write(reg_path, registration)
    result = IMPORTERS[engine](reference, [raw_path], tmp_path/"out", reg_path)
    score = next(r["score"] for r in result["engines"] if r["engine"] == engine)
    assert score["structure"]["f1"] == 0
    assert score["cell_text"]["cer"] == 1
    assert score["extra_tables"] == score["returned_reference_tables"] == 0


def test_one_invalid_native_grid_never_publishes_partial_score(tmp_path):
    reference, raw_path, reg_path, registration, raw = fixture(tmp_path, "mineru")
    raw["pages"][0]["blocks"][-1]["content"][0]["content"] = "<table><tr><td>unclosed"
    write(raw_path, raw)
    registration["raw_files"][0]["raw_sha256"] = sha256(raw_path)
    write(reg_path, registration)
    result = import_mineru_files(reference, [raw_path], tmp_path/"out", reg_path)
    assert result["engines"][0]["score"] is None
    assert result["engines"][0]["status"] == "unsupported_structure"
    assert not (tmp_path/"out/predictions.json").exists()


def test_multi_table_source_requires_registration_and_cli_accepts_it(tmp_path, monkeypatch):
    from ai.evaluation.__main__ import main
    reference, raw_path, reg_path, _, _ = fixture(tmp_path, "mineru")
    with pytest.raises(ValueError, match="registration"):
        import_mineru_files(reference, [raw_path], tmp_path/"without")
    monkeypatch.setattr(sys, "argv", ["eval", "import-mineru-tables", "--reference", str(reference),
        "--raw-output", str(raw_path), "--registration", str(reg_path), "--output", str(tmp_path/"out")])
    assert main() == 0


def test_same_table_id_on_two_pages_stays_separate_and_missing_page_is_rejected(tmp_path):
    reference, raw_path, reg_path, registration, raw = fixture(tmp_path, "mineru")
    data = json.loads(reference.read_text(encoding="utf-8"))
    data["tables"] = data["tables"][:1]
    data["tables"].append({**deepcopy(data["tables"][0]), "page_number":2})
    write(reference, data)
    raw["pages"][0]["blocks"] = [raw["pages"][0]["blocks"][1]]
    raw["pages"].append({**deepcopy(raw["pages"][0]), "page_idx":1})
    write(raw_path, raw)
    registration["reference_sha256"] = sha256(reference)
    entry = registration["raw_files"][0]
    entry["raw_sha256"] = sha256(raw_path)
    def page(number):
        return dict(page_number=number, matches=[dict(native_table_index=0, reference_table_id="first", notes="Synthetic page region.")], missing_reference_table_ids=[])
    entry["pages"] = [page(1)]
    write(reg_path, registration)
    with pytest.raises(ValueError, match="omits"):
        import_mineru_files(reference, [raw_path], tmp_path/"missing", reg_path)
    assert not (tmp_path/"missing").exists()
    entry["pages"].append(page(2))
    write(reg_path, registration)
    result = import_mineru_files(reference, [raw_path], tmp_path/"out", reg_path)
    score = result["engines"][0]["score"]
    assert score["requested_tables"] == score["returned_reference_tables"] == 2
    assert score["structure"]["f1"] == 1
    assert score["cell_text"]["char_edits"] == 2  # Native B on each page; never repaired to GT A.
