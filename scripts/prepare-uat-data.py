"""Prepare an offline real-page UAT pack; never runs OCR, the app, or a model."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "be"))

from pypdf import PdfReader, PdfWriter  # noqa: E402
from app.services.file_profiler import FileProfiler  # noqa: E402


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(part)
    return value.hexdigest()


def local_file(directory, name):
    if not isinstance(name, str) or Path(name).is_absolute():
        raise ValueError("Input paths must be relative to the dataset.")
    path = (directory / name).resolve()
    if not path.is_relative_to(directory) or not path.is_file():
        raise ValueError("A selected dataset file is missing or outside its dataset.")
    return path


def prepare(manifest, output):
    manifest, output = manifest.resolve(), output.resolve()
    if output == (ROOT / "tmp").resolve() or not output.is_relative_to((ROOT / "tmp").resolve()):
        raise ValueError("UAT runtime output must be inside workspace/tmp.")
    if output.exists():
        raise ValueError("Output already exists; choose a new folder to preserve prior evidence.")
    if not manifest.is_relative_to(ROOT):
        raise ValueError("Use the existing pinned dataset inside this workspace.")
    data = json.loads(manifest.read_text(encoding="utf-8-sig"))
    if data.get("version") != "scanofy.ocr-eval.v1" or data.get("synthetic") is not False:
        raise ValueError("Expected the existing real-page OCR dataset manifest.")
    directory = manifest.parent
    provenance_path = local_file(directory, data["source"]["provenance_file"])
    provenance = json.loads(provenance_path.read_text(encoding="utf-8-sig"))
    if (provenance.get("repository"), provenance.get("revision")) != (
        "Delores-Lin/MDPBench", "252df132fe1b418dbd5830515ef4b5a06fa7164f"
    ) or data["source"].get("revision") != provenance["revision"]:
        raise ValueError("The pack uses the pinned MDPBench pilot, not an unreviewed replacement.")
    documents = {item["id"]: item for item in data["documents"]}
    sources = {item["id"]: item for item in provenance["samples"]}
    selection = [
        ("R01", "vi_textbook_41_digital", "pdf", "printed_text_raster_pdf"),
        ("R02", "vi_textbook_42_photo", "image", "photo_with_diagram"),
        ("R03", "vi_textbook_45_digital", "pdf", "table_raster_pdf"),
        ("R04", "vi_exampaper_5_digital", "pdf", "formula_raster_pdf"),
    ]
    inputs, before = [], {}
    for alias, sample_id, variant, role in selection:
        source = sources[sample_id]
        path = local_file(directory, documents[sample_id]["file"] if variant == "pdf" else "images/" + source["filename"])
        expected = source["pdf_sha256" if variant == "pdf" else "image_sha256"]
        measured = digest(path)
        if measured != expected:
            raise ValueError(f"Source hash changed for {alias}; do not prepare from changed evidence.")
        before[path] = measured
        inputs.append(dict(alias=alias, sample_id=sample_id, source=path, source_sha256=measured, role=role))
    catalog = ROOT / "docs/acceptance/cases.csv"
    with catalog.open(encoding="utf-8", newline="") as stream:
        cases = list(csv.DictReader(stream))
    if not cases or len({case["case_id"] for case in cases}) != len(cases) or any(
        case["initial_status"] not in {"NOT_RUN", "BLOCKED"} or None in case for case in cases
    ):
        raise ValueError("Acceptance cases need unique IDs and explicit initial states.")
    # Read/check sources first; no folder is declared ready before the final manifest.
    output.mkdir(parents=True)
    files = output / "files"
    files.mkdir()
    profiler, assets = FileProfiler(), []
    for item in inputs:
        path = files / (item["alias"] + item["source"].suffix.lower())
        shutil.copy2(item["source"], path)
        profile = profiler.profile(path, path.suffix)
        if digest(path) != item["source_sha256"]:
            raise ValueError("Input copy differs from the original; pack is incomplete.")
        assets.append(dict(alias=item["alias"], file=path.relative_to(output).as_posix(),
            role=item["role"], source_kind="real_page", source_ids=[item["sample_id"]],
            source_sha256=item["source_sha256"], sha256=digest(path),
            source_path=item["source"].relative_to(ROOT).as_posix(), profile=profile,
            application_document_id=None, uat_status="NOT_RUN", independent_review="pending"))
    # A composite tests scrolling; it is not a native multi-page digital original.
    composite = files / "R05.pdf"
    page_sources = [item for item in inputs if item["alias"] in {"R01", "R03", "R04"}]
    writer = PdfWriter()
    for item in page_sources:
        writer.append(str(item["source"]))
    writer.add_metadata({"/Title": "Scanofy UAT composite: three real raster pages, no native text layer"})
    with composite.open("wb") as stream:
        writer.write(stream)
    writer.close()
    profile = profiler.profile(composite, "pdf")
    if len(PdfReader(composite).pages) != 3 or profile["text_layer_ratio"] != 0:
        raise ValueError("Composite must contain three raster-only pages.")
    assets.append(dict(alias="R05", file="files/R05.pdf", role="three_page_composite_raster_pdf",
        source_kind="composite_of_real_pages", source_ids=[item["sample_id"] for item in page_sources],
        page_sources=[dict(page_number=i+1, sample_id=item["sample_id"], source_sha256=item["source_sha256"]) for i, item in enumerate(page_sources)],
        sha256=digest(composite), profile=profile, application_document_id=None,
        uat_status="NOT_RUN", independent_review="pending"))
    unchanged = all(digest(path) == expected for path, expected in before.items())
    if not unchanged:
        raise ValueError("Source changed during preparation; pack is incomplete.")
    columns = ["case_id", "input_aliases", "status", "blocker", "reviewer", "started_at", "actual_result", "evidence_paths", "defect_id"]
    with (output / "case-results.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        result = csv.DictWriter(stream, fieldnames=columns)
        result.writeheader()
        for case in cases:
            result.writerow(dict(case_id=case["case_id"], input_aliases=case["input_aliases"],
                status=case["initial_status"], blocker=case["initial_blocker"]))
    checkpoint = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    report = dict(version="scanofy.uat-pack.v1", prepared_at_utc=datetime.now(timezone.utc).isoformat(),
        application_checkpoint=checkpoint, preparation_only=True, application_uat_status="NOT_RUN",
        api_live_gate="BLOCKED_USER_DEFERRED_HTTP_429", model_calls=0, ocr_calls=0, database_writes=0,
        distinct_real_source_pages=len(inputs), files=len(assets), source_manifest_sha256=digest(manifest),
        case_catalog_sha256=digest(catalog), preparation_script_sha256=digest(Path(__file__)),
        provenance_sha256=digest(provenance_path), source_repository=provenance["repository"],
        source_revision=provenance["revision"], license_declared_by_source=provenance.get("license_declared_by_source"),
        source_unchanged=unchanged, ground_truth_status="independent_review_pending_not_benchmark_gold",
        missing_inputs=[dict(alias="R06", requirement="native_pdf_with_useful_text_layer", status="MISSING")],
        excluded_scopes=["handwriting", "DOCX", "mixed_native_text_and_scan_pdf"], assets=assets)
    (output / "manifest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return dict(output=str(output), files=len(assets), distinct_real_pages=len(inputs),
        source_unchanged=unchanged, native_pdf="MISSING", application_uat="NOT_RUN", model_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=ROOT / "ai/datasets/local/mdpbench-vi20-v1/manifest.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(prepare(args.manifest, args.output), ensure_ascii=False))
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, f"UAT preparation failed: {exc}\n")


if __name__ == "__main__":
    main()
