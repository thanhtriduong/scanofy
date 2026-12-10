from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.evaluation.hierarchy import evaluate  # noqa: E402


def tree():
    return dict(source_fingerprint="a"*64, nodes=[
        dict(id="r", parent_id=None, node_type="document", block_ids=[], level=0, order_index=0),
        dict(id="h", parent_id="r", node_type="chapter", block_ids=["b1"], level=1, order_index=1),
        dict(id="s", parent_id="h", node_type="section", block_ids=["b2"], level=2, order_index=2),
        dict(id="b", parent_id="s", node_type="block", block_ids=["b3"], level=3, order_index=3),
    ])


def test_metrics_ignore_node_ids_and_titles_but_detect_wrong_parent():
    ref = tree()
    pred = deepcopy(ref)
    for node in pred["nodes"]:
        node["id"] += "-new"
        if node["parent_id"]: node["parent_id"] += "-new"
        node["title"] = "Không dùng tên mục để khớp nguồn"
    assert evaluate(ref, pred)["exact_structure"]
    pred["nodes"][-1].update(parent_id="h-new", level=2)
    result = evaluate(ref, pred)
    assert result["heading"]["f1"] == 1 and result["parent_edge"]["f1"] < 1
    assert result["block_ancestor"]["recall"] < 1 and result["depth_accuracy"] < 1
    assert not result["exact_structure"]


def test_metrics_penalize_missing_duplicate_and_unknown_source():
    ref = tree(); pred = deepcopy(ref)
    pred["nodes"][-1]["block_ids"] = ["b2", "foreign"]
    result = evaluate(ref, pred)
    assert result["missing_blocks"] == result["unexpected_blocks"] == result["duplicate_assignments"] == 1
    assert result["source_coverage"] < 1 and not result["exact_structure"]


@pytest.mark.parametrize("mode", ["cycle", "missing_parent", "duplicate_id", "wrong_depth", "source"])
def test_metric_refuses_invalid_or_unrelated_trees(mode):
    ref = tree(); pred = deepcopy(ref)
    if mode == "cycle": pred["nodes"][1]["parent_id"] = "s"
    if mode == "missing_parent": pred["nodes"][-1]["parent_id"] = "foreign"
    if mode == "duplicate_id": pred["nodes"][-1]["id"] = "h"
    if mode == "wrong_depth": pred["nodes"][-1]["level"] = 1
    if mode == "source": pred["source_fingerprint"] = "b"*64
    with pytest.raises(ValueError): evaluate(ref, pred)


def test_hierarchy_metric_cli_pins_inputs_and_writes_aggregate_only(tmp_path):
    import subprocess
    ref = tmp_path / "reference.json"; pred = tmp_path / "prediction.json"; output = tmp_path / "report.json"
    ref.write_text(json.dumps(tree()), encoding="utf-8"); pred.write_text(ref.read_text(), encoding="utf-8")
    result = subprocess.run([sys.executable, "-m", "ai.evaluation.hierarchy", "--reference", str(ref), "--prediction", str(pred), "--output", str(output)],
        cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    data = json.loads(output.read_text())
    assert data["exact_structure"] and data["reference_sha256"] == data["prediction_sha256"]
    assert "nodes" not in data
