import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ai.evaluation.dataset import load_dataset  # noqa: E402
from ai.evaluation.metrics import aggregate, canonical_text, edit_distance, score_text  # noqa: E402
from ai.evaluation.report import build_summary, score_records  # noqa: E402
from ai.evaluation.runner import execute_trial, run_dataset  # noqa: E402


def make_dataset(tmp_path, count=2):
    documents = []
    for index in range(count):
        (tmp_path / f"input{index}.png").write_bytes(b"synthetic source")
        (tmp_path / f"truth{index}.txt").write_text("Học tập", encoding="utf-8")
        documents.append({"id": f"sample{index}", "file": f"input{index}.png", "category": "printed",
                          "pages": [{"page_number": 1, "text_file": f"truth{index}.txt"}]})
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"version": "scanofy.ocr-eval.v1", "dataset_id": "test", "synthetic": True,
                                   "documents": documents}), encoding="utf-8")
    return manifest


def prediction(document="sample0", variant="a", text="Học tập", **extra):
    return {"document_id": document, "variant": variant, "status": "completed",
            "pages": [{"page_number": 1, "text": text}], **extra}


def test_metrics_preserve_vietnamese_accents_case_and_punctuation():
    assert score_text("Học tập", "Học   tập\n")["cer"] == 0
    assert canonical_text(" Đúng\t rồi. ") == "Đúng rồi."
    assert score_text("Học tập", "Hoc tap")["char_edits"] == 2
    assert score_text("Học tập", "Hoc tap")["wer"] == 1
    assert score_text("A.", "a")["char_edits"] == 2
    assert score_text("a", "aaaa")["cer"] == 3


@pytest.mark.parametrize("reference,prediction,expected", [("", "", 0), ("", "abc", 3), ("abc", "", 3),
    ("kitten", "sitting", 3), (["a", "b"], ["b", "a"], 2)])
def test_levenshtein_known_insertions_deletions_and_substitutions(reference, prediction, expected):
    assert edit_distance(reference, prediction) == expected


def test_empty_reference_and_micro_average_do_not_invent_zero_or_average_rates():
    blank = score_text("", "noise")
    assert blank["cer"] is None and blank["wer"] is None
    result = aggregate([blank, score_text("abc", "abc")])
    assert result["char_edits"] == 5 and result["cer"] == pytest.approx(5 / 3)
    assert aggregate([])["cer"] is None
    result = aggregate([score_text("a", "b"), score_text("a" * 9, "a" * 9)])
    assert result["cer"] == 0.1


def test_dataset_hashes_blank_truth_and_annotation_bounds(tmp_path):
    path = make_dataset(tmp_path)
    data = json.loads(path.read_text())
    data["documents"][0]["pages"][0]["blocks"] = [{"reading_order": 0, "block_type": "paragraph", "text": "Học tập", "bbox": [0.1, 0.1, 0.8, 0.2]}]
    path.write_text(json.dumps(data))
    (tmp_path / "truth1.txt").write_text("")
    dataset = load_dataset(path)
    assert dataset.samples[1].pages[0].text == ""
    assert len(dataset.samples[0].source_sha256) == 64
    assert dataset.samples[0].pages[0].blocks[0]["bbox"] == [0.1, 0.1, 0.8, 0.2]


@pytest.mark.parametrize("mutation", ["duplicate_id", "escape", "page_gap", "bad_bbox", "missing_truth", "image_pages", "synthetic_missing"])
def test_dataset_rejects_ambiguous_or_incomplete_annotations(tmp_path, mutation):
    path = make_dataset(tmp_path)
    data = json.loads(path.read_text())
    if mutation == "duplicate_id":
        data["documents"][1]["id"] = "sample0"
    elif mutation == "escape":
        data["documents"][0]["file"] = "../outside.png"
    elif mutation == "page_gap":
        data["documents"][0]["pages"][0]["page_number"] = 2
    elif mutation == "bad_bbox":
        data["documents"][0]["pages"][0]["blocks"] = [{"reading_order": 0, "block_type": "paragraph", "text": "test", "bbox": [0, 0, 100, 100]}]
    elif mutation == "missing_truth":
        data["documents"][0]["pages"][0]["text_file"] = "missing.txt"
    elif mutation == "image_pages":
        data["documents"][0]["pages"] *= 2
    else:
        data.pop("synthetic")
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        load_dataset(path)


def test_missing_predictions_and_offline_engine_remain_in_coverage(tmp_path):
    dataset = load_dataset(make_dataset(tmp_path))
    rows = score_records(dataset, [prediction(), {"document_id": "sample0", "variant": "b", "status": "unavailable"}], ["a", "b"])
    summary = build_summary(dataset, rows, ["a", "b"], {})
    assert len(rows) == 4
    assert summary["variants"]["a"]["coverage"] == 0.5
    assert summary["variants"]["b"]["statuses"] == {"unavailable": 1, "not_run": 1}
    assert summary["variants"]["b"]["metrics"]["cer"] is None
    assert summary["common_scored_document_ids"] == []


def test_common_cohort_excludes_samples_with_missing_variant_output(tmp_path):
    dataset = load_dataset(make_dataset(tmp_path))
    predictions = [prediction(), prediction("sample1", text="Hoc tap"), prediction(variant="b")]
    rows = score_records(dataset, predictions, ["a", "b"])
    summary = build_summary(dataset, rows, ["a", "b"], {})
    assert summary["common_scored_document_ids"] == ["sample0"]
    assert summary["variants"]["a"]["metrics"]["cer"] > 0
    assert summary["variants"]["a"]["common_cohort"]["metrics"]["cer"] == 0


def test_missing_and_extra_output_pages_are_scored_not_dropped(tmp_path):
    dataset = load_dataset(make_dataset(tmp_path, 1))
    row = prediction(pages=[{"page_number": 2, "text": "Noise"}])
    result = score_records(dataset, [row], ["a"])[0]
    assert result["status"] == "page_mismatch"
    assert result["page_scores"][0]["prediction_missing"]
    assert result["page_scores"][1]["reference_missing"]
    assert result["metrics"]["cer"] > 1


@pytest.mark.parametrize("records", [
    [prediction(), prediction()], [prediction(document="unknown")],
    [prediction(pages=[{"page_number": 1, "text": "x"}, {"page_number": 1, "text": "y"}])],
    [prediction(wall_seconds=float("nan"))], [prediction(status="invented")], [prediction(document=[])],
])
def test_prediction_identity_and_duplicate_validation(tmp_path, records):
    dataset = load_dataset(make_dataset(tmp_path, 1))
    with pytest.raises(ValueError):
        score_records(dataset, records, ["a"])


def test_sequential_runner_writes_reports_and_keeps_bad_quality_outputs(tmp_path):
    dataset = load_dataset(make_dataset(tmp_path, 1))
    calls = []
    def fixture(sample, variant, engine, deskew, output, timeout):
        calls.append((engine, deskew))
        return prediction(variant=variant, engine=engine, quality_gate={"decision": "reject"}, wall_seconds=1.5)
    output = tmp_path / "run"
    summary = run_dataset(dataset, output, ["paddleocr", "vintern"], "both", execute=fixture)
    assert calls == [("paddleocr", False), ("paddleocr", True), ("vintern", False)]
    assert summary["provenance"]["origin"] == "fixture"
    assert all(result["metrics"]["cer"] == 0 for result in summary["variants"].values())
    assert set(path.name for path in output.iterdir()) == {"attempts.jsonl", "results.jsonl", "summary.json", "pages.csv", "report.md"}
    assert summary["common_scored_document_ids"] == ["sample0"]
    assert "Chấm / yêu cầu" in (output / "report.md").read_text(encoding="utf-8")
    with pytest.raises(FileExistsError):
        run_dataset(dataset, output, ["paddleocr"], execute=fixture)


def test_live_worker_can_report_disabled_engine_without_model_or_database(tmp_path, monkeypatch):
    dataset = load_dataset(make_dataset(tmp_path, 1))
    monkeypatch.setenv("PADDLEOCR_ENABLED", "false")
    output = tmp_path / "run"
    output.mkdir()
    record = execute_trial(dataset.samples[0], "paddleocr_deskew_off", "paddleocr", False, output, 20)
    assert record["status"] == "unavailable"
    assert record["wall_seconds"] > 0
    assert (output / record["trial_dir"] / "trial.json").is_file()
    assert dataset.samples[0].source.read_bytes() == b"synthetic source"


def test_backend_worker_does_not_filter_quality_rejection(tmp_path, monkeypatch):
    from app.commands.ocr_evaluation_worker import run_trial
    from app.core.config import get_settings
    from app.services.engine_orchestrator import default_orchestrator
    from tests.pdf_fixtures import write_pdf
    from tests.test_paddleocr import raw_output
    source = tmp_path / "source.pdf"
    write_pdf(source)
    monkeypatch.setattr(get_settings(), "worker_lock_dir", tmp_path / "locks")
    monkeypatch.setattr("app.services.engine_readiness.unavailable_reason", lambda name: None)
    orchestrator = default_orchestrator()
    async def parse(path):
        raw = raw_output()
        raw["pages"][0]["result"]["rec_scores"] = [0.1]
        return {"engine": "paddleocr", "status": "completed", "raw_output": raw}
    monkeypatch.setattr(orchestrator.registry.require("paddleocr").adapter, "parse", parse)
    monkeypatch.setattr("app.services.engine_orchestrator.default_orchestrator", lambda: orchestrator)
    record = run_trial("paddleocr", source, tmp_path, 1)
    assert record["status"] == "completed" and record["quality_gate"]["decision"] == "reject"
    assert record["pages"][0]["text"] == "Tài liệu tiếng Việt"
    assert record["adapter_seconds"] >= 0
    assert run_trial("paddleocr", source, tmp_path, 2)["status"] == "invalid_ground_truth"


def test_cli_offline_scoring_and_validation_do_not_run_models(tmp_path):
    manifest = make_dataset(tmp_path, 1)
    predictions = tmp_path / "predictions.jsonl"
    predictions.write_text(json.dumps(prediction()) + "\n", encoding="utf-8")
    result = subprocess.run([sys.executable, "-m", "ai.evaluation", "score", "--manifest", str(manifest),
                             "--predictions", str(predictions), "--output", str(tmp_path / "report")],
                            cwd=ROOT, capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr
    summary = json.loads((tmp_path / "report/summary.json").read_text(encoding="utf-8"))
    assert summary["provenance"]["origin"] == "saved_predictions"
    assert summary["variants"]["a"]["metrics"]["cer"] == 0


def test_changed_source_is_not_silently_benchmarked(tmp_path):
    dataset = load_dataset(make_dataset(tmp_path, 1))
    dataset.samples[0].source.write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed"):
        execute_trial(dataset.samples[0], "paddleocr_deskew_off", "paddleocr", False, tmp_path / "run", 20)


def test_timed_out_child_is_stopped_and_recorded(tmp_path, monkeypatch):
    from ai.evaluation import runner
    dataset = load_dataset(make_dataset(tmp_path, 1))
    stopped = []
    class TimedOutProcess:
        def wait(self, timeout):
            raise subprocess.TimeoutExpired("fixture-worker", timeout)
    monkeypatch.setattr(runner.subprocess, "Popen", lambda *args, **kwargs: TimedOutProcess())
    monkeypatch.setattr(runner, "_stop_tree", lambda process: stopped.append(process))
    record = execute_trial(dataset.samples[0], "paddleocr_deskew_off", "paddleocr", False, tmp_path / "run", 1)
    assert record["status"] == "timeout" and len(stopped) == 1


def test_synthetic_dataset_is_explicit_and_loadable(tmp_path):
    from ai.evaluation.synthetic import make_synthetic
    manifest = make_synthetic(tmp_path / "synthetic")
    dataset = load_dataset(manifest)
    assert dataset.synthetic and len(dataset.samples) == 3
    assert len(dataset.samples[0].pages[0].blocks) == 3
    assert all("tiếng Việt" in sample.pages[0].text for sample in dataset.samples)
