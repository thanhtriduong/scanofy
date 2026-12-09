import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from ai.evaluation.dataset import sha256
from ai.evaluation.table_comparison import ENGINES, compare_files


def write(path, value):
    path.write_text(json.dumps(value,ensure_ascii=False),encoding="utf-8")


def fixture(tmp_path):
    source=tmp_path/"source.png"
    source.write_bytes(b"source fixture")
    table={"document_id":"doc1","page_number":1,"table_id":"t1","rows":1,"columns":1,
        "cells":[{"row":0,"column":0,"rowspan":1,"colspan":1,"text":"chữ"}]}
    reference=tmp_path/"reference.json"
    write(reference,{"version":"scanofy.table-reference.v1","review_status":"assistant_visual","human_review":"pending",
        "tables":[{**table,"source_file":"source.png","source_sha256":sha256(source),
            "evidence_file":"source.png","evidence_sha256":sha256(source)}]})
    entries=[]
    for engine in ENGINES:
        path=tmp_path/f"{engine}.json"
        write(path,{"version":"scanofy.table-predictions.v1","engine":engine,"variant":engine,"tables":[table]})
        entries.append({"engine":engine,"status":"completed","predictions_file":path.name,
            "predictions_sha256":sha256(path),"source_bindings":{"doc1":sha256(source)}})
    ledger={"version":"scanofy.table-runs.v1","run_kind":"synthetic",
        "reference_sha256":sha256(reference),"engines":entries}
    runs=tmp_path/"runs.json"
    write(runs,ledger)
    return reference,runs,ledger


def test_all_four_score_same_reference_and_evidence_is_marked_synthetic(tmp_path):
    reference,runs,_=fixture(tmp_path)
    result=compare_files(reference,runs,tmp_path/"out")
    assert result["all_four_scored"] and result["scored_engines"]==4
    assert result["run_kind"]=="synthetic"
    assert [row["engine"] for row in result["engines"]]==list(ENGINES)
    assert all(row["score"]["structure"]["f1"]==1 for row in result["engines"])
    assert "chandra (chandra)" in (tmp_path/"out/report.md").read_text(encoding="utf-8")
    with pytest.raises(FileExistsError):
        compare_files(reference,runs,tmp_path/"out")


def test_comparison_discloses_graphic_content_scope_even_without_scores(tmp_path):
    reference, runs, ledger = fixture(tmp_path)
    data = json.loads(reference.read_text(encoding="utf-8"))
    t = data["tables"][0]
    t["cells"][0]["text"] = ""
    t["cell_annotations"] = [{"row": 0, "column": 0, "content_kind": "graphic"}]
    write(reference, data)
    ledger["reference_sha256"] = sha256(reference)
    ledger["engines"] = [{"engine": engine, "status": "not_run", "reason": "No inference."} for engine in ENGINES]
    write(runs, ledger)
    result = compare_files(reference, runs, tmp_path/"out")
    assert result["graphic_content"] == {"status": "unscored", "reference_cells": 1}
    assert "Ô đồ họa chưa chấm nội dung: 1" in (tmp_path/"out/report.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("status",["failed","timeout","unavailable","unsupported_structure","not_run"])
def test_noncompleted_engine_has_null_score_instead_of_zero(tmp_path,status):
    reference,runs,ledger=fixture(tmp_path)
    ledger["engines"][-1]={"engine":"chandra","status":status,"reason":"No accepted structured result."}
    write(runs,ledger)
    result=compare_files(reference,runs,tmp_path/"out")
    assert not result["all_four_scored"] and result["scored_engines"]==3
    assert result["engines"][-1]["score"] is None
    assert "| chandra | "+status+" | N/A | N/A | N/A |" in (tmp_path/"out/report.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("change",["missing","duplicate","unknown","reference_hash","prediction_hash","bindings","wrong_engine","failed_prediction","path"])
def test_invalid_evidence_rejected_before_report_written(tmp_path,change):
    reference,runs,ledger=fixture(tmp_path)
    entry=ledger["engines"][0]
    if change=="missing":
        ledger["engines"].pop()
    elif change=="duplicate":
        ledger["engines"][-1]=dict(entry)
    elif change=="unknown":
        entry["engine"]="unknown"
    elif change=="reference_hash":
        ledger["reference_sha256"]="bad"
    elif change=="prediction_hash":
        entry["predictions_sha256"]="bad"
    elif change=="bindings":
        entry["source_bindings"]={"doc1":"other-input"}
    elif change=="wrong_engine":
        path=tmp_path/entry["predictions_file"]
        data=json.loads(path.read_text(encoding="utf-8"))
        data["engine"]="vintern"
        write(path,data)
        entry["predictions_sha256"]=sha256(path)
    elif change=="failed_prediction":
        entry.update(status="failed",reason="Rejected output.")
    else:
        entry["predictions_file"]="../elsewhere.json"
    write(runs,ledger)
    with pytest.raises(ValueError):
        compare_files(reference,runs,tmp_path/"out")
    assert not (tmp_path/"out").exists()


def test_completed_empty_tables_is_detection_miss_not_runtime_failure(tmp_path):
    reference,runs,ledger=fixture(tmp_path)
    path=tmp_path/"mineru.json"
    data=json.loads(path.read_text(encoding="utf-8"))
    data["tables"]=[]
    write(path,data)
    ledger["engines"][0]["predictions_sha256"]=sha256(path)
    write(runs,ledger)
    result=compare_files(reference,runs,tmp_path/"out")
    assert result["all_four_scored"]
    assert result["engines"][0]["score"]["structure"]["f1"]==0


def test_cli_requires_all_four_scored_for_exit_zero(tmp_path,monkeypatch):
    from ai.evaluation.__main__ import main
    reference,runs,ledger=fixture(tmp_path)
    ledger["engines"][-1]={"engine":"chandra","status":"not_run","reason":"No real model run."}
    write(runs,ledger)
    monkeypatch.setattr(sys,"argv",["eval","compare-tables","--reference",str(reference),"--runs",str(runs),"--output",str(tmp_path/"out")])
    assert main()==1
    assert (tmp_path/"out/table-comparison.json").exists()
