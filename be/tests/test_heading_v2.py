"""Integrity and structural failure cases for the standalone heading research pipeline."""
import copy
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ai"))
from heading_levels.v2.alignment import propose, validate_alignment
from heading_levels.v2.data import VERSION, digest, file_hash, make_split, validate_annotation, validate_split, write
from heading_levels.v2.decoder import decode
from heading_levels.v2.features import extract
from heading_levels.v2.pipeline import score_source


def source(key="source", family="family"):
    return dict(source_id=key, family_id=family, sha256="a" * 64, pages=[1], domain="textbook", layout="single")


def node(key, depth=1, parent=None, text="Khái niệm", role="section_heading", box=None):
    return dict(id=key, text=text, role=role, depth=depth if role == "section_heading" else None,
                parent_id=parent, regions=[dict(page=1, bbox=box or [0.1, 0.1, 0.8, 0.15])])


def annotation(nodes=None):
    return dict(version=VERSION, source_id="source", source_sha256="a" * 64, status="draft",
                annotator=None, reviewer=None, complete=False, nodes=nodes or [node("h1")])


def normalized():
    return dict(pages=[dict(page_number=1, width=600, height=800)], blocks=[
        dict(id="b1", page_number=1, reading_order=0, block_type="heading", text="Khái niệm", heading_level=2,
             bbox=[0.1, 0.1, 0.8, 0.15], coordinate_system="normalized_0_1"),
        dict(id="b2", page_number=1, reading_order=1, block_type="paragraph", text="Nội dung " * 30,
             bbox=[0.1, 0.2, 0.8, 0.6], coordinate_system="normalized_0_1")])


def test_variants_of_same_book_never_leak_and_seen_sources_cannot_be_blind_test():
    sources = [source(f"s{i}", f"f{i}") for i in range(12)]
    sources.append(source("scan-book", "f0"))
    sources[0]["development_only"] = True
    manifest = dict(version=VERSION, sources=sources)
    split = make_split(manifest)
    assert split["assignments"]["s0"] == split["assignments"]["scan-book"] == "dev"
    split["assignments"]["scan-book"] = "train"
    with pytest.raises(ValueError, match="leakage"):
        validate_split(manifest, split)


@pytest.mark.parametrize("mutation", ["unknown_parent", "depth", "bbox", "reviewer"])
def test_annotation_rejects_inconsistent_ground_truth(mutation):
    data = annotation()
    if mutation == "unknown_parent":
        data["nodes"][0]["parent_id"] = "missing"
    elif mutation == "depth":
        data["nodes"][0]["depth"] = 3
    elif mutation == "bbox":
        data["nodes"][0]["regions"][0]["bbox"][0] = float("nan")
    else:
        data.update(status="independent_review", annotator="same", reviewer="same")
    with pytest.raises(ValueError):
        validate_annotation(data, source())


def test_context_parent_preserves_true_depth_in_excerpt():
    parent = node("outside")
    parent.update(regions=[], context_only=True)
    data = annotation([parent, node("inside", 2, "outside")])
    validate_annotation(data, source())
    score = score_source(data, {"links": [dict(node_id="inside", block_ids=["b"], relation="one_to_one")]}, [("b", 2)])
    assert score["contextual"] == 1
    assert score["parent_accuracy"] is None
    assert score["level_accuracy"] == 1


def test_alignment_needs_geometry_and_invalidates_after_source_annotation_edit():
    data, ocr = annotation(), normalized()
    result = propose(data, ocr, "run")
    assert result["links"][0]["block_ids"] == ["b1"]
    assert result["links"][0]["status"] == "proposed"
    validate_alignment(result, data, ocr)
    data["nodes"][0]["text"] = "Changed"
    with pytest.raises(ValueError, match="Stale"):
        validate_alignment(result, data, ocr)


def test_missing_heading_remains_in_end_to_end_denominator():
    data = annotation([node("h1"), node("h2", 2, "h1")])
    alignment = {"links": [dict(node_id="h1", block_ids=["b1"], relation="one_to_one"),
                           dict(node_id="h2", block_ids=[], relation="missing")]}
    score = score_source(data, alignment, [("b1", 1)])
    assert score["recall"] == score["parent_accuracy"] == 0.5


def test_unknown_false_heading_is_not_treated_as_document_root():
    data = annotation()
    alignment = {"links": [dict(node_id="h1", block_ids=["b1"], relation="one_to_one")]}
    score = score_source(data, alignment, [("false-heading", 1), ("b1", 2)])
    assert score["parent_accuracy"] == 0
    assert score["precision"] == 0.5


def test_split_heading_duplicates_do_not_inflate_recall():
    score = score_source(annotation(), {"links": [dict(node_id="h1", block_ids=["a", "b"], relation="split")]},
                         [("a", 1), ("b", 1)])
    assert score["recall"] == 1 and score["precision"] == 0.5


def test_soft_decoder_changes_uncertain_jump_but_allows_strong_evidence():
    assert decode([[0.01, 0.99, 0.0, 0.0], [0.0, 0.05, 0.45, 0.5]], [0, 1, 2, 4], jump_cost=1) == [1, 2]
    assert decode([[0.0, 0.001, 0.001, 0.998]], [0, 1, 2, 4], jump_cost=0.1) == [4]
    assert decode([[0.2, 0.8]], [0, 1], jump_cost=0) == [1]


def test_feature_extraction_is_label_free_and_finite_with_missing_bbox():
    ocr = normalized()
    before, names = extract(ocr)
    changed = copy.deepcopy(ocr)
    changed["irrelevant_gt"] = {"label": 99}
    assert extract(changed) == (before, names)
    changed["blocks"][0].update(bbox=None, coordinate_system=None)
    rows, _ = extract(changed)
    assert rows[0]["features"]["bbox_missing"] == 1


def test_header_misclassified_by_engine_remains_a_model_candidate():
    ocr = normalized()
    ocr["blocks"][0]["block_type"] = "header"
    rows, _ = extract(ocr)
    assert "b1" in {r["block_id"] for r in rows}


def test_register_preserves_parent_hash_and_refuses_locked_revision(tmp_path):
    from pypdf import PdfWriter
    from heading_levels.v2.register import register
    pdf = tmp_path / "input.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=600, height=800)
    writer.add_blank_page(width=600, height=800)
    with pdf.open("wb") as handle:
        writer.write(handle)
    selection = tmp_path / "selection.json"
    write(selection, dict(sources=[dict(source_id="excerpt", family_id="book", path="input.pdf", pages=[2],
          domain="report", layout="single", input_kind="digital", provenance={"origin": "test_fixture"})]))
    root = tmp_path / "dataset"
    register(root, selection)
    import json
    manifest = json.loads((root / "manifest.json").read_text())
    assert manifest["sources"][0]["parent_sha256"] == file_hash(pdf)
    assert manifest["sources"][0]["parent_pages"] == [2]
    with pytest.raises(ValueError, match="locked"):
        register(root, selection)


def test_runner_reuses_completed_retry_and_rejects_tampered_cache(tmp_path, monkeypatch):
    from heading_levels.v2 import runner
    import evaluation.runner as engine_runner
    source_pdf = tmp_path / "source.pdf"
    source_pdf.write_bytes(b"isolated fixture, never passed to a live adapter")
    meta = {**source(), "sha256": file_hash(source_pdf), "file": "source.pdf", "annotation": "annotation.json"}
    ann = annotation()
    ann["source_sha256"] = meta["sha256"]
    write(tmp_path / "manifest.json", dict(version=VERSION, sources=[meta]))
    write(tmp_path / "annotation.json", ann)
    monkeypatch.setattr(runner, "configuration", lambda engine: {})
    monkeypatch.setattr(engine_runner, "provenance", lambda: {"source_tree_sha256": "fixture", "utc_started_at": "fixture"})
    attempts = []
    def execute(sample, variant, engine, deskew, output, timeout):
        attempts.append(engine)
        if len(attempts) == 1:
            return dict(status="failed", phase="inference")
        write(output / "trial/normalized.json", normalized())
        return dict(status="completed", phase="completed", trial_dir="trial")
    monkeypatch.setattr(engine_runner, "execute_trial", execute)
    runner.run(tmp_path, ["paddleocr"])
    completed = runner.run(tmp_path, ["paddleocr"], retry=True)[0]
    assert completed["status"] == "completed"
    assert runner.run(tmp_path, ["paddleocr"])[0]["run_id"] == completed["run_id"]
    assert len(attempts) == 2
    folder = tmp_path / "runs/source/paddleocr" / completed["run_id"]
    (folder / "normalized.json").write_text("{}")
    with pytest.raises(ValueError, match="modified"):
        runner.run(tmp_path, ["paddleocr"])


def test_formal_test_refuses_draft_even_when_model_is_frozen(tmp_path):
    from heading_levels.v2.experiment import test_frozen
    from heading_levels.v2.features import contract_hash
    from heading_levels.v2.data import read
    manifest = dict(version=VERSION, sources=[])
    split = make_split(manifest)
    write(tmp_path / "manifest.json", manifest)
    write(tmp_path / "split.json", split)
    data = dict(feature_names=[], feature_contract_sha256=contract_hash([]), manifest_sha256=digest(manifest),
                split_sha256=digest(split), snapshots={}, exploratory=True, rows=[])
    dataset_path = tmp_path / "dataset.json"
    write(dataset_path, data)
    folder = tmp_path / "experiment"
    write(folder / "freeze.json", {"dataset_sha256": file_hash(dataset_path)})
    with pytest.raises(ValueError, match="Draft"):
        test_frozen(tmp_path, dataset_path, folder)


def test_public_fetch_refuses_path_traversal_before_network(tmp_path):
    from heading_levels.v2.fetch_sources import fetch
    selection = tmp_path / "selection.json"
    write(selection, {"sources": [{"source_id": "../escape", "url": "https://example.org/source.pdf"}]})
    with pytest.raises(ValueError, match="identifier"):
        fetch(selection, tmp_path / "inbox")


def test_public_fetch_pdf_cache_requires_same_url_and_hash(tmp_path, monkeypatch):
    import heading_levels.v2.fetch_sources as fetching
    selection = tmp_path / "selection.json"
    write(selection, {"sources": [{"source_id": "report", "url": "https://example.org/report.pdf"}]})
    class Response:
        url = "https://example.org/report.pdf"
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def read(self, limit):
            return b"%PDF-fixture-only"
    monkeypatch.setattr(fetching, "urlopen", lambda *args, **kwargs: Response())
    inbox = tmp_path / "inbox"
    assert fetching.fetch(selection, inbox)[0]["status"] == "downloaded"
    assert fetching.fetch(selection, inbox)[0]["status"] == "cached"
    (inbox / "report.pdf").write_bytes(b"%PDF-modified")
    result = fetching.fetch(selection, inbox)[0]
    assert result["status"] == "failed" and "mismatch" in result["error"]


def test_public_fetch_resolves_ojs_pdf_metadata_without_executing_html():
    from heading_levels.v2.fetch_sources import Links
    parser = Links()
    parser.feed('<script>neverExecute()</script><meta name="citation_pdf_url" content="/article/download/1/2">')
    assert parser.pdfs == ["/article/download/1/2"]


def test_no_accent_ocr_aligns_without_modifying_vietnamese_source_label():
    data, ocr = annotation(), normalized()
    ocr["blocks"][0]["text"] = "Khai niem"
    result = propose(data, ocr, "run")
    assert result["links"][0]["relation"] == "one_to_one"
    assert result["links"][0]["block_ids"] == ["b1"]
    assert data["nodes"][0]["text"] == "Khái niệm"


def test_adjacent_punctuation_is_not_an_independent_ambiguous_alignment():
    data, ocr = annotation(), normalized()
    ocr["blocks"][1]["text"] = "?"
    result = propose(data, ocr, "run")
    assert result["links"][0]["relation"] == "one_to_one"


def test_missing_heading_ocr_region_never_becomes_a_negative_training_row(tmp_path):
    from heading_levels.v2.pipeline import build
    pdf = tmp_path / "source.pdf"
    pdf.write_bytes(b"source fixture")
    meta = {**source(), "sha256": file_hash(pdf), "file": "source.pdf", "annotation": "annotation.json"}
    ann = annotation()
    ann.update(source_sha256=meta["sha256"], complete=True)
    ocr = normalized()
    # A severely misspelled heading remains geometrically inside the true source heading.
    ocr["blocks"][0].update(text="unrecognizable OCR", block_type="paragraph")
    manifest = dict(version=VERSION, sources=[meta])
    write(tmp_path / "manifest.json", manifest)
    write(tmp_path / "split.json", make_split(manifest))
    write(tmp_path / "annotation.json", ann)
    folder = tmp_path / "runs/source/paddleocr/run"
    write(folder / "record.json", dict(engine="paddleocr", run_id="run", status="completed", source_sha256=meta["sha256"], normalized_sha256=digest(ocr)))
    write(folder / "normalized.json", ocr)
    write(tmp_path / "alignments/source/run.json", dict(annotation_sha256=digest(ann), normalized_sha256=digest(ocr),
        negatives_reviewed=False, links=[dict(node_id="h1", block_ids=[], relation="missing", status="proposed")]))
    rows = build(tmp_path, allow_draft=True)["rows"]
    assert {r["block_id"] for r in rows} == {"b2"}
    assert all(r["label"] == 0 for r in rows)


def test_engine_neutral_numbering_features_tolerate_missing_spaces_and_accents():
    ocr = normalized()
    ocr["blocks"][0].update(text="Dieu 5. Nguyen tac", block_type="paragraph")
    rows, _ = extract(ocr)
    assert rows[0]["features"]["ascii_prefix_tier"] == 5
    ocr["blocks"][0]["text"] = "1.2.Phuong phap"
    rows, _ = extract(ocr)
    assert rows[0]["features"]["compact_numbering_depth"] == 2


def test_pilot_folds_keep_shared_template_family_together_without_relabelling_dev():
    from heading_levels.v2.pilot_study import family_folds
    manifest = dict(sources=[{**source("a", "template"), "development_only": True},
        {**source("b", "template"), "development_only": True}, source("c", "another")])
    folds = family_folds(manifest)
    assert folds[manifest["sources"][0]["family_id"]] == folds[manifest["sources"][1]["family_id"]]
    assert manifest["sources"][0]["development_only"] is True


def test_curated_source_labels_archive_draft_and_never_claim_independent_review(tmp_path):
    from heading_levels.v2.curate import apply_review
    from heading_levels.v2.data import read
    pdf = tmp_path / "source.pdf"
    pdf.write_bytes(b"source fixture")
    meta = {**source(), "sha256": file_hash(pdf), "file": "source.pdf", "annotation": "annotation.json"}
    old = annotation()
    old["source_sha256"] = meta["sha256"]
    write(tmp_path / "manifest.json", dict(version=VERSION, sources=[meta]))
    write(tmp_path / "annotation.json", old)
    write(tmp_path / "evidence/source.source-lines.json", {"source_sha256": meta["sha256"], "lines": [
        dict(id="p1l1", page=1, text="Khái niệm", bbox=[.1,.1,.8,.15])]})
    decision = tmp_path / "decision.json"
    write(decision, {"source": dict(reviewed_pages=[1], nodes=[dict(id="heading", lines=["p1l1"], role="section_heading", depth=1)])})
    apply_review(tmp_path, decision)
    current = read(tmp_path / "annotation.json")
    assert current["complete"] and current["status"] == "reviewed"
    assert current["independent_review"] is False
    assert len(list((tmp_path / "annotation_history/source").glob("*.json"))) == 1


def test_unique_no_geometry_vlm_alignment_requires_unique_text_on_page():
    data, ocr = annotation(), normalized()
    ocr["blocks"][0].update(text="**Khai niem**", bbox=None, coordinate_system=None)
    result = propose(data, ocr, "run")
    assert result["links"][0]["relation"] == "one_to_one"
    assert result["links"][0]["method"] == "unique_text_no_geometry"
    ocr["blocks"][1].update(text="Khai niem", bbox=None, coordinate_system=None)
    result = propose(data, ocr, "run")
    assert result["links"][0]["relation"] == "missing"


def test_rank_hint_uses_document_structure_and_preserves_exercise_context():
    ocr = normalized()
    template = ocr["blocks"][0]
    texts = ["Chuong I. Hinh hoc", "**Bai 5. Tam giac**", "1.Gia tri", "Bai tap", "3.1.Tinh gia tri"]
    ocr["blocks"] = [{**template, "id": f"b{i}", "reading_order": i, "text": text} for i, text in enumerate(texts)]
    rows, _ = extract(ocr)
    assert rows[1]["features"]["structural_rank_hint"] == 2
    assert rows[2]["features"]["structural_rank_hint"] == 3
    assert rows[3]["features"]["in_exercises"] == 0
    assert rows[4]["features"]["in_exercises"] == 1
    assert rows[4]["features"]["numbered_parent_conflict"] == 1


def test_geometry_dropout_uses_only_training_sources_and_retains_labels(tmp_path):
    from heading_levels.v2.pilot_study import without_geometry
    from heading_levels.v2.data import read
    ocr = normalized()
    folder = tmp_path / "runs/train-source/mineru/run"
    write(folder / "normalized.json", ocr)
    features, _ = extract(ocr)
    training = [dict(source_id="train-source", family_id="train-family", engine="mineru", run_id="run",
                     block_id="b1", features=features[0]["features"], label=2)]
    augmented = without_geometry(training, tmp_path)
    assert len(augmented) == 2
    assert all(r["label"] == 2 and r["family_id"] == "train-family" for r in augmented)
    assert augmented[1]["features"]["bbox_missing"] == 1
    assert augmented[0]["augmentation_mass"] + augmented[1]["augmentation_mass"] == 1
    assert read(folder / "normalized.json")["blocks"][0]["bbox"] is not None
