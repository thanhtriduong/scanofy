import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.evaluation.dataset import dataset_metadata, load_dataset, sha256  # noqa: E402
from ai.evaluation.report import build_summary, score_records, write_reports  # noqa: E402
from ai.evaluation.review import apply_review  # noqa: E402


def fixture(tmp_path):
    (tmp_path / "source.png").write_bytes(b"image-evidence")
    (tmp_path / "truth.txt").write_text("Sai nhãn\n", encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    data = {"version": "scanofy.ocr-eval.v1", "dataset_id": "test", "synthetic": False,
            "ground_truth_status": "upstream_pending_transcription_review", "documents": [{
        "id": "doc1", "file": "source.png", "category": "printed", "annotation_status": "upstream",
        "review_flags": ["missing_figure_text"], "pages": [{"page_number": 1, "text_file": "truth.txt",
        "blocks": [{"reading_order": 0, "block_type": "paragraph", "text": "Sai nhãn", "bbox": None}]}]}]}
    manifest.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    decisions = {"review_id": "r1", "source_manifest_sha256": sha256(manifest), "documents": [{
        "id": "doc1", "source_truth_sha256": sha256(tmp_path / "truth.txt"),
        "evidence_file": "source.png", "evidence_sha256": sha256(tmp_path / "source.png"),
        "status": "text_smoke_ready", "text_smoke_eligible": True, "notes": "Visual evidence checked.",
        "edits": [{"operation": "replace_text", "reading_order": 0, "before": "Sai nhãn", "after": "Đúng nhãn", "reason": "Visible text."},
                  {"operation": "insert_after", "reading_order": 0, "text": "Chữ trong hình", "reason": "Missing labels."}]}]}
    path = tmp_path / "decisions.json"
    path.write_text(json.dumps(decisions, ensure_ascii=False), encoding="utf-8")
    return manifest, path, decisions


def test_review_versions_truth_and_keeps_source_unchanged(tmp_path):
    manifest, path, _ = fixture(tmp_path)
    original = {name: (tmp_path / name).read_bytes() for name in ("manifest.json", "truth.txt", "source.png")}
    result = apply_review(manifest, path)
    assert result["documents_triaged"] == result["text_smoke_documents"] == 1
    for name, content in original.items():
        assert (tmp_path / name).read_bytes() == content
    revised = load_dataset(Path(result["full_manifest"]))
    assert revised.samples[0].pages[0].text == "Đúng nhãn\n\nChữ trong hình\n"
    assert revised.samples[0].pages[0].blocks[1]["bbox"] is None
    assert revised.samples[0].pages[0].blocks[1]["review_inserted"]
    assert dataset_metadata(revised)["ground_truth_status"] == "assistant_visual_triaged_partial"
    assert revised.samples[0].review_flags == ("missing_figure_text",)
    with pytest.raises(FileExistsError):
        apply_review(manifest, path)


@pytest.mark.parametrize("change", ["manifest", "truth", "evidence", "before", "eligibility", "id"])
def test_stale_review_or_unmatched_edit_cannot_be_applied(tmp_path, change):
    manifest, path, decisions = fixture(tmp_path)
    if change == "manifest":
        decisions["source_manifest_sha256"] = "wrong"
    elif change == "truth":
        (tmp_path / "truth.txt").write_text("changed", encoding="utf-8")
    elif change == "evidence":
        (tmp_path / "source.png").write_bytes(b"changed")
    elif change == "before":
        decisions["documents"][0]["edits"][0]["before"] = "not source text"
    elif change == "eligibility":
        decisions["documents"][0]["status"] = "needs_structured_metric"
    else:
        decisions["documents"][0]["id"] = "other"
    path.write_text(json.dumps(decisions, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(ValueError):
        apply_review(manifest, path)
    assert not (tmp_path / "manifest-r1.json").exists()
    assert not (tmp_path / "reviews/r1").exists()


def test_reports_carry_gt_status_instead_of_implying_verified_reference(tmp_path):
    manifest, _, _ = fixture(tmp_path)
    dataset = load_dataset(manifest)
    rows = score_records(dataset, [{"document_id": "doc1", "variant": "fixture", "pages": [{"page_number": 1, "text": "Sai nhãn"}]}], ["fixture"])
    summary = build_summary(dataset, rows, ["fixture"], {"origin": "fixture"})
    write_reports(tmp_path, summary, rows)
    assert "upstream_pending_transcription_review" in (tmp_path / "report.md").read_text(encoding="utf-8")
    assert summary["dataset"]["samples"][0]["annotation_status"] == "upstream"


def test_block_transcript_mismatch_is_not_silently_rewritten(tmp_path):
    manifest, path, decisions = fixture(tmp_path)
    (tmp_path / "truth.txt").write_text("Extra words not covered by blocks", encoding="utf-8")
    decisions["documents"][0]["source_truth_sha256"] = sha256(tmp_path / "truth.txt")
    path.write_text(json.dumps(decisions), encoding="utf-8")
    with pytest.raises(ValueError, match="transcript and source blocks"):
        apply_review(manifest, path)


@pytest.mark.parametrize("explicit_id", [None, "x" * 60, "bad/id"])
def test_invalid_result_ids_fail_before_writing_any_review(tmp_path, explicit_id):
    manifest, path, decisions = fixture(tmp_path)
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["dataset_id"] = "x" * 64
    manifest.write_text(json.dumps(data), encoding="utf-8")
    decisions["source_manifest_sha256"] = sha256(manifest)
    if explicit_id is not None:
        decisions["dataset_id"] = explicit_id
    path.write_text(json.dumps(decisions), encoding="utf-8")
    with pytest.raises(ValueError, match="IDs"):
        apply_review(manifest, path)
    assert not (tmp_path / "reviews").exists()
    assert not (tmp_path / "manifest-r1.json").exists()


def test_explicit_dataset_id_allows_review_of_long_source_id(tmp_path):
    manifest, path, decisions = fixture(tmp_path)
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["dataset_id"] = "x" * 64
    manifest.write_text(json.dumps(data), encoding="utf-8")
    decisions.update(source_manifest_sha256=sha256(manifest), dataset_id="test-review-v5")
    path.write_text(json.dumps(decisions), encoding="utf-8")
    result = apply_review(manifest, path)
    assert load_dataset(Path(result["full_manifest"])).id == "test-review-v5"
    assert load_dataset(Path(result["text_smoke_manifest"])).id == "test-review-v5-text"
