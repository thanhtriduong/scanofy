"""Publish versioned single-page pilot corrections without changing upstream GT."""
from copy import deepcopy
import json
import re
from pathlib import Path

from .dataset import identifier, load_dataset, sha256


def apply_review(manifest_path: Path, decisions_path: Path) -> dict:
    source = load_dataset(manifest_path)
    root = source.manifest.parent
    original = json.loads(source.manifest.read_text(encoding="utf-8"))
    review = json.loads(decisions_path.read_text(encoding="utf-8"))
    name = identifier(review["review_id"])
    dataset_id = identifier(review.get("dataset_id", f"{source.id}-{name}"))
    smoke_id = identifier(f"{dataset_id}-text")
    policy = review.get("scoring_policy")
    if policy is not None:
        if (not isinstance(policy, dict) or set(policy) != {"id", "sha256"} or
            not isinstance(policy.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", policy["sha256"])):
            raise ValueError("Scoring policy must contain an ID and SHA-256.")
        identifier(policy.get("id"))
    if review.get("source_manifest_sha256") != source.manifest_sha256:
        raise ValueError("Review was prepared for a different manifest version.")
    entries = review.get("documents", [])
    if not isinstance(entries, list) or len(entries) != len(source.samples):
        raise ValueError("Review must cover every source document exactly once.")
    if any(not isinstance(entry, dict) or not isinstance(entry.get("id"), str) for entry in entries):
        raise ValueError("Review entries require document IDs.")
    decisions = {entry["id"]: entry for entry in entries}
    if len(decisions) != len(entries) or set(decisions) != {sample.id for sample in source.samples}:
        raise ValueError("Review document IDs differ from source dataset.")
    folder = root / "reviews" / name
    full_path = root / f"manifest-{name}.json"
    smoke_path = root / f"manifest-{name}-text-smoke.json"
    if folder.exists() or full_path.exists() or smoke_path.exists():
        raise FileExistsError("Review version already exists; choose a new review_id.")
    prepared = []
    for document, sample in zip(original["documents"], source.samples, strict=True):
        entry = decisions[sample.id]
        if len(sample.pages) != 1 or entry.get("source_truth_sha256") != sample.pages[0].text_sha256:
            raise ValueError("Review truth hash differs from the single-page source.")
        if type(entry.get("text_smoke_eligible")) is not bool or not isinstance(entry.get("status"), str) or not entry["status"] or not isinstance(entry.get("notes"), str) or not entry["notes"]:
            raise ValueError("Review requires an explicit eligibility flag, status and notes.")
        if entry["text_smoke_eligible"] != (entry["status"] == "text_smoke_ready"):
            raise ValueError("Eligibility flag differs from the review status.")
        if not isinstance(entry.get("evidence_file"), str):
            raise ValueError("Review requires local image evidence.")
        evidence = (root / entry["evidence_file"]).resolve()
        if not evidence.is_relative_to(root) or not evidence.is_file() or sha256(evidence) != entry.get("evidence_sha256"):
            raise ValueError("Review image evidence differs from the source.")
        blocks = deepcopy(document["pages"][0].get("blocks", []))
        if sample.pages[0].text.rstrip("\r\n") != "\n\n".join(block["text"] for block in blocks).rstrip("\r\n"):
            raise ValueError("Source transcript and source blocks differ; refusing to rebuild the page.")
        replacements, inserts = {}, {}
        edits = entry.get("edits", [])
        if not isinstance(edits, list) or any(not isinstance(edit, dict) for edit in edits):
            raise ValueError("Review edits must be a list of objects.")
        for edit in edits:
            index = edit.get("reading_order")
            if type(index) is not int or not 0 <= index < len(blocks) or not edit.get("reason"):
                raise ValueError("Review edit needs a valid source block and reason.")
            if edit.get("operation") == "replace_text":
                if index in replacements or edit.get("before") != blocks[index]["text"] or not isinstance(edit.get("after"), str):
                    raise ValueError("Replacement does not match the original block text.")
                replacements[index] = edit["after"]
            elif edit.get("operation") == "insert_after":
                if not isinstance(edit.get("text"), str) or not edit["text"].strip():
                    raise ValueError("Inserted transcription must be non-empty.")
                inserts.setdefault(index, []).append({"text": edit["text"], "block_type": "paragraph", "bbox": None,
                    "review_inserted": True, "review_evidence": entry["evidence_file"]})
            else:
                raise ValueError("Unsupported review edit operation.")
        revised = []
        for index, block in enumerate(blocks):
            revised.append({**block, "text": replacements.get(index, block["text"])})
            revised.extend(inserts.get(index, []))
        for index, block in enumerate(revised):
            block["reading_order"] = index
        updated = deepcopy(document)
        updated.update(annotation_status="assistant_visual_text_checked" if entry["text_smoke_eligible"] else "assistant_visual_triage_partial", review_status=entry["status"],
                       text_smoke_eligible=entry["text_smoke_eligible"], review_notes=entry["notes"])
        updated["pages"][0].update(blocks=revised, text_file=f"reviews/{name}/truth/{sample.id}.txt")
        prepared.append((updated, "\n\n".join(block["text"] for block in revised) + "\n"))
    eligible = [document for document, _ in prepared if document["text_smoke_eligible"]]
    if not eligible:
        raise ValueError("Review has no eligible text smoke sample.")
    (folder / "truth").mkdir(parents=True, exist_ok=False)
    for document, text in prepared:
        (root / document["pages"][0]["text_file"]).write_text(text, encoding="utf-8")
    provenance = {"source_manifest_sha256": source.manifest_sha256, "decisions_sha256": sha256(decisions_path),
                  "reviewer_kind": "assistant_visual", "human_review": "pending", "review_id": name}
    full = {**original, "dataset_id": dataset_id,
            "ground_truth_status": "assistant_visual_triaged_partial", "review_provenance": provenance,
            "documents": [document for document, _ in prepared]}
    if policy is not None:
        full["scoring_policy"] = policy
    full_path.write_text(json.dumps(full, ensure_ascii=False, indent=2), encoding="utf-8")
    smoke = {**full, "dataset_id": smoke_id, "ground_truth_status": "assistant_visual_text_smoke_only",
             "selection_scope": {"parent_documents": len(prepared), "included": len(eligible),
                                 "purpose": "Exploratory smoke only, not a 20-page gold benchmark."}, "documents": eligible}
    smoke_path.write_text(json.dumps(smoke, ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "decisions.json").write_text(json.dumps(review, ensure_ascii=False, indent=2), encoding="utf-8")
    load_dataset(full_path)
    load_dataset(smoke_path)
    return {"review_id": name, "documents_triaged": len(prepared), "edited_documents": sum(bool(decisions[doc["id"]].get("edits")) for doc, _ in prepared),
            "text_smoke_documents": len(eligible), "remaining_documents": len(prepared) - len(eligible),
            "full_manifest": str(full_path), "text_smoke_manifest": str(smoke_path)}
