"""Freeze GT/policy before prediction. No database, network, OCR or model imports."""
from collections import Counter
import json
import re
from pathlib import Path

from .dataset import Dataset, dataset_metadata, load_dataset, sha256
from .metrics import canonical_text, POLICY

POLICY_FILE = Path(__file__).with_name("scoring-policy-v1.json")
LOCK_VERSION = "scanofy.gt-lock.v1"


def audit_ground_truth(dataset: Dataset) -> dict:
    manifest = json.loads(dataset.manifest.read_text(encoding="utf-8-sig"))
    policy = json.loads(POLICY_FILE.read_text(encoding="utf-8"))
    binding = {"id": policy["id"], "sha256": sha256(POLICY_FILE)}
    if manifest.get("scoring_policy") != binding or policy["text_metric"] != POLICY:
        raise ValueError("Manifest must bind the current scoring policy ID and SHA-256.")
    declarations = {document["id"]: document for document in manifest["documents"]}
    rows = []
    for sample in dataset.samples:
        declared = declarations[sample.id]
        issues = []
        for page in sample.pages:
            if page.blocks and canonical_text(page.text) != canonical_text("\n\n".join(block["text"] for block in page.blocks)):
                issues.append("block_transcript_mismatch")
            if any(block["block_type"] in {"table", "equation"} for block in page.blocks):
                issues.append("structured_reference_requires_separate_metric")
            # Markup is evidence of a serialization problem, not a general HTML parser.
            if re.search(r"</?(?:table|tr|td|th|math)\b|\\(?:frac|begin|sqrt)\b|\$[^$]+\$", page.text, re.I):
                issues.append("reference_contains_structured_markup")
        smoke = declared.get("text_smoke_eligible") is True and sample.review_status == "text_smoke_ready" and not issues
        formal = (sample.review_status == policy["formal_pilot"]["review_status"] and
                  sample.annotation_status == policy["formal_pilot"]["annotation_status"] and not issues)
        rows.append({"id": sample.id, "pages": len(sample.pages), "category": sample.category,
            "source_group": declared.get("source_group"), "review_status": sample.review_status,
            "diagnostic_text_eligible": smoke, "formal_text_attested": formal,
            "technical_issues": sorted(set(issues)), "review_notes": declared.get("review_notes", "")})
    human = manifest.get("review_provenance", {}).get("human_review", "not_declared")
    groups = [row["source_group"] for row in rows]
    groups_declared = all(isinstance(group, str) and group for group in groups)
    duplicate_groups = sorted(group for group, count in Counter(groups).items() if count > 1) if groups_declared else []
    formal_pages = sum(row["pages"] for row in rows if row["formal_text_attested"])
    reasons = []
    if dataset.synthetic:
        reasons.append("synthetic_not_real_pilot")
    if human != policy["formal_pilot"]["human_review"]:
        reasons.append("independent_review_pending_or_not_declared")
    if any(not row["formal_text_attested"] for row in rows):
        reasons.append("some_pages_not_attested_for_whole_page_text")
    if formal_pages < policy["formal_pilot"]["minimum_pages"]:
        reasons.append("fewer_than_20_attested_text_pages")
    if not groups_declared or duplicate_groups:
        reasons.append("source_groups_missing_or_duplicated")
    return {"version": "scanofy.gt-readiness.v1", "policy": binding,
        "dataset": dataset_metadata(dataset), "human_review": human,
        "documents": rows, "review_status_counts": dict(Counter(row["review_status"] for row in rows)),
        "diagnostic_text_documents": sum(row["diagnostic_text_eligible"] for row in rows),
        "formal_text_attested_pages": formal_pages, "formal_pilot_ready": not reasons,
        "formal_pilot_pending_reasons": reasons, "duplicate_source_groups": duplicate_groups,
        "limitation": "Technical audit and declared review status only; does not prove transcription accuracy."}


def freeze_ground_truth(manifest: Path, output: Path) -> dict:
    dataset = load_dataset(manifest)
    report = audit_ground_truth(dataset)
    output = output.resolve()
    # A report must never create files inside or overwrite the source dataset.
    if output.is_relative_to(dataset.manifest.parent):
        raise ValueError("Freeze output must be outside the source dataset directory.")
    output.mkdir(parents=True, exist_ok=False)
    policy_bytes = POLICY_FILE.read_bytes()
    (output / "scoring-policy.json").write_bytes(policy_bytes)
    lock = {"version": LOCK_VERSION, "dataset": dataset_metadata(dataset), "policy": report["policy"],
        "formal_pilot_ready_at_freeze": report["formal_pilot_ready"]}
    (output / "ground-truth-lock.json").write_text(json.dumps(lock, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "readiness.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["# Ground-truth readiness", "", f"Policy: `{report['policy']['id']}`",
        f"Dataset: `{dataset.id}`; {len(dataset.samples)} documents.",
        f"Diagnostic text eligible: {report['diagnostic_text_documents']}; formal pilot ready: {report['formal_pilot_ready']}.",
        f"Human review: `{report['human_review']}`.", "", report["limitation"], "",
        "| Document | Review status | Diagnostic text | Issues |", "| --- | --- | --- | --- |"]
    for row in report["documents"]:
        lines.append(f"| {row['id']} | {row['review_status']} | {row['diagnostic_text_eligible']} | {', '.join(row['technical_issues']) or '—'} |")
    lines.extend(["", "Pending formal pilot:", "", *[f"- {reason}" for reason in report["formal_pilot_pending_reasons"]]])
    (output / "readiness.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"report": str(output / "readiness.md"), "lock": str(output / "ground-truth-lock.json"),
        "documents": len(dataset.samples), "diagnostic_text_documents": report["diagnostic_text_documents"],
        "formal_pilot_ready": report["formal_pilot_ready"]}


def verify_ground_truth_lock(dataset: Dataset, lock_path: Path) -> dict:
    lock_path = lock_path.resolve()
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    current = load_dataset(dataset.manifest)
    if dataset_metadata(current) != dataset_metadata(dataset):
        raise ValueError("Dataset changed since loading; reload and re-freeze the GT version.")
    report = audit_ground_truth(current)
    if (lock.get("version") != LOCK_VERSION or lock.get("dataset") != dataset_metadata(dataset) or
        lock.get("policy") != report["policy"] or
        sha256(lock_path.parent / "scoring-policy.json") != report["policy"]["sha256"]):
        raise ValueError("Frozen GT/policy differs from current manifest, source, truth or policy.")
    return {"lock_sha256": sha256(lock_path), "policy": report["policy"],
        "formal_pilot_ready": report["formal_pilot_ready"]}
