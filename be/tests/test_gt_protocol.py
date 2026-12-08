from dataclasses import replace
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.evaluation.dataset import load_dataset, sha256  # noqa: E402
from ai.evaluation.protocol import POLICY_FILE, audit_ground_truth, freeze_ground_truth, verify_ground_truth_lock  # noqa: E402
from ai.evaluation.report import build_summary, score_records, write_reports  # noqa: E402


def dataset_fixture(tmp_path, count=1):
    root = tmp_path / "dataset"
    root.mkdir()
    documents = []
    for index in range(count):
        (root / f"source-{index}.png").write_bytes(f"source {index}".encode())
        (root / f"truth-{index}.txt").write_text("Nội dung Việt\n", encoding="utf-8")
        documents.append({"id": f"doc{index}", "file": f"source-{index}.png", "source_group": f"group{index}",
            "category": "printed", "annotation_status": "assistant_visual_text_checked", "review_status": "text_smoke_ready",
            "text_smoke_eligible": True, "pages": [{"page_number": 1, "text_file": f"truth-{index}.txt",
            "blocks": [{"reading_order": 0, "block_type": "paragraph", "text": "Nội dung Việt", "bbox": None}]}]})
    data = {"version": "scanofy.ocr-eval.v1", "dataset_id": "protocol", "synthetic": False,
        "ground_truth_status": "assistant_visual_text_smoke_only", "review_provenance": {"human_review": "pending"},
        "scoring_policy": {"id": "scanofy-ocr-scoring-v1", "sha256": sha256(POLICY_FILE)}, "documents": documents}
    manifest = root / "manifest.json"
    manifest.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return manifest, data


def test_freeze_is_non_destructive_and_smoke_is_not_formal_pilot(tmp_path):
    manifest, _ = dataset_fixture(tmp_path)
    original = {path.name: path.read_bytes() for path in manifest.parent.iterdir()}
    result = freeze_ground_truth(manifest, tmp_path / "locked")
    assert result["diagnostic_text_documents"] == 1 and result["formal_pilot_ready"] is False
    lock = verify_ground_truth_lock(load_dataset(manifest), Path(result["lock"]))
    assert lock["policy"]["id"] == "scanofy-ocr-scoring-v1"
    assert original == {path.name: path.read_bytes() for path in manifest.parent.iterdir()}
    with pytest.raises(FileExistsError):
        freeze_ground_truth(manifest, tmp_path / "locked")
    with pytest.raises(ValueError, match="outside"):
        freeze_ground_truth(manifest, manifest.parent / "bad-output")


@pytest.mark.parametrize("target", ["manifest", "source", "truth", "policy-copy"])
def test_changed_frozen_inputs_fail_verification_even_with_cached_dataset(tmp_path, target):
    manifest, _ = dataset_fixture(tmp_path)
    result = freeze_ground_truth(manifest, tmp_path / "locked")
    dataset = load_dataset(manifest)
    path = {"manifest": manifest, "source": manifest.parent / "source-0.png", "truth": manifest.parent / "truth-0.txt",
            "policy-copy": tmp_path / "locked/scoring-policy.json"}[target]
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError):
        verify_ground_truth_lock(dataset, Path(result["lock"]))


def test_false_smoke_flag_cannot_hide_markup_or_incomplete_blocks(tmp_path):
    manifest, data = dataset_fixture(tmp_path)
    page = data["documents"][0]["pages"][0]
    page["blocks"][0].update(text="<table><tr><td>A</td></tr></table>", block_type="table")
    manifest.write_text(json.dumps(data), encoding="utf-8")
    report = audit_ground_truth(load_dataset(manifest))
    assert report["diagnostic_text_documents"] == 0
    assert set(report["documents"][0]["technical_issues"]) == {"block_transcript_mismatch", "structured_reference_requires_separate_metric"}
    (manifest.parent / "truth-0.txt").write_text(page["blocks"][0]["text"], encoding="utf-8")
    assert "reference_contains_structured_markup" in audit_ground_truth(load_dataset(manifest))["documents"][0]["technical_issues"]


def test_attestation_and_scope_are_both_required_for_formal_pilot(tmp_path):
    manifest, data = dataset_fixture(tmp_path, count=20)
    for doc in data["documents"]:
        doc.update(review_status="text_benchmark_ready", annotation_status="independently_verified")
    manifest.write_text(json.dumps(data), encoding="utf-8")
    assert not audit_ground_truth(load_dataset(manifest))["formal_pilot_ready"]
    data["review_provenance"]["human_review"] = "complete"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    assert audit_ground_truth(load_dataset(manifest))["formal_pilot_ready"]
    data["documents"][1]["source_group"] = "group0"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    assert "source_groups_missing_or_duplicated" in audit_ground_truth(load_dataset(manifest))["formal_pilot_pending_reasons"]


def test_policy_binding_and_report_metadata(tmp_path):
    manifest, data = dataset_fixture(tmp_path)
    result = freeze_ground_truth(manifest, tmp_path / "locked")
    dataset = load_dataset(manifest)
    locked = replace(dataset, protocol_lock=verify_ground_truth_lock(dataset, Path(result["lock"])))
    rows = score_records(locked, [{"document_id": "doc0", "variant": "fixture", "pages": [{"page_number": 1, "text": "Nội dung Việt"}]}], ["fixture"])
    summary = build_summary(locked, rows, ["fixture"], {"origin": "fixture"})
    write_reports(tmp_path, summary, rows)
    assert summary["dataset"]["protocol_lock"]["formal_pilot_ready"] is False
    assert "scanofy-ocr-scoring-v1" in (tmp_path / "report.md").read_text(encoding="utf-8")
    data["scoring_policy"]["sha256"] = "0" * 64
    manifest.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="bind"):
        audit_ground_truth(load_dataset(manifest))


def test_cli_lock_failure_stops_before_inference(tmp_path, monkeypatch):
    from ai.evaluation import __main__ as cli
    manifest, _ = dataset_fixture(tmp_path)
    result = freeze_ground_truth(manifest, tmp_path / "locked")
    (manifest.parent / "truth-0.txt").write_text("Changed reference", encoding="utf-8")
    def forbid_run(*_args):
        raise AssertionError("Inference must not start after a stale GT lock")
    monkeypatch.setattr(cli, "run_dataset", forbid_run)
    monkeypatch.setattr(sys, "argv", ["evaluation", "run", "--manifest", str(manifest),
        "--lock", result["lock"], "--output", str(tmp_path / "predictions")])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2
    assert not (tmp_path / "predictions").exists()


def test_cli_validate_lock_records_protocol_without_model(tmp_path, monkeypatch, capsys):
    from ai.evaluation import __main__ as cli
    manifest, _ = dataset_fixture(tmp_path)
    result = freeze_ground_truth(manifest, tmp_path / "locked")
    monkeypatch.setattr(sys, "argv", ["evaluation", "validate", "--manifest", str(manifest), "--lock", result["lock"]])
    assert cli.main() == 0
    assert json.loads(capsys.readouterr().out)["protocol_lock"]["policy"]["id"] == "scanofy-ocr-scoring-v1"
