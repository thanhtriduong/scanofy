"""Score all requested trials, retaining failures and a common-document cohort."""
from collections import Counter
import csv
import json
import math
from pathlib import Path

from .dataset import Dataset, dataset_metadata, identifier
from .metrics import POLICY, aggregate, canonical_text, score_text

STATUSES = {"completed", "page_mismatch", "unavailable", "unsupported_input", "failed", "timeout", "not_run", "invalid_ground_truth"}
SCORED = {"completed", "page_mismatch"}


def score_records(dataset: Dataset, predictions: list[dict], variants: list[str]) -> list[dict]:
    if not variants or len(set(variants)) != len(variants):
        raise ValueError("Variants must be non-empty and unique.")
    for variant in variants:
        identifier(variant)
    samples = {sample.id: sample for sample in dataset.samples}
    supplied = {}
    for record in predictions:
        if not isinstance(record, dict) or not isinstance(record.get("document_id"), str) or not isinstance(record.get("variant"), str) or record["document_id"] not in samples or record["variant"] not in variants:
            raise ValueError("Prediction has an unknown document/variant.")
        if "wall_seconds" in record and (type(record["wall_seconds"]) not in (int, float) or
                not math.isfinite(record["wall_seconds"]) or record["wall_seconds"] < 0):
            raise ValueError("wall_seconds must be finite and non-negative.")
        key = (record["document_id"], record["variant"])
        if key in supplied:
            raise ValueError("Duplicate prediction for document/variant.")
        supplied[key] = record
    results = []
    for sample in dataset.samples:
        for variant in variants:
            record = supplied.get((sample.id, variant), {"document_id": sample.id, "variant": variant, "status": "not_run"})
            status = record.get("status", "completed")
            if status not in STATUSES:
                raise ValueError("Unknown prediction status.")
            row = {**record, "status": status, "category": sample.category,
                   "source_sha256": sample.source_sha256, "page_scores": [], "metrics": None}
            # Never accept precomputed metrics from an external prediction file.
            if status in SCORED:
                pages = record.get("pages")
                if not isinstance(pages, list):
                    raise ValueError("Completed prediction requires pages.")
                actual = {}
                for page in pages:
                    if not isinstance(page, dict) or type(page.get("page_number")) is not int or page["page_number"] < 1 or not isinstance(page.get("text"), str):
                        raise ValueError("Prediction requires unique positive page numbers and text.")
                    if page["page_number"] in actual:
                        raise ValueError("Duplicate prediction page number.")
                    actual[page["page_number"]] = page["text"]
                references = {page.page_number: page.text for page in sample.pages}
                row["status"] = "completed" if set(actual) == set(references) else "page_mismatch"
                for number in sorted(set(actual) | set(references)):
                    expected, text = references.get(number, ""), actual.get(number, "")
                    row["page_scores"].append({"page_number": number,
                        "prediction_missing": number not in actual, "reference_missing": number not in references,
                        "reference_text": expected, "prediction_text": text,
                        "canonical_reference": canonical_text(expected), "canonical_prediction": canonical_text(text),
                        **score_text(expected, text)})
                row["metrics"] = aggregate(row["page_scores"])
            results.append(row)
    return results


def _summary(rows: list[dict]) -> dict:
    counts = dict(Counter(row["status"] for row in rows))
    successful = [row for row in rows if row["status"] in SCORED]
    times = [row["wall_seconds"] for row in rows if type(row.get("wall_seconds")) in (int, float)]
    return {"requested": len(rows), "scored": len(successful), "statuses": counts,
            "coverage": len(successful) / len(rows) if rows else None,
            "wall_seconds_total": sum(times) if times else None,
            "metrics": aggregate([page for row in successful for page in row["page_scores"]])}


def build_summary(dataset: Dataset, rows: list[dict], variants: list[str], provenance: dict) -> dict:
    common = set.intersection(*({row["document_id"] for row in rows if row["variant"] == variant and row["status"] in SCORED}
                               for variant in variants))
    return {"version": "scanofy.ocr-report.v1", "scoring_policy": POLICY,
            "dataset": dataset_metadata(dataset), "provenance": provenance,
            "common_scored_document_ids": sorted(common),
            "variants": {variant: {**_summary([row for row in rows if row["variant"] == variant]),
                "common_cohort": _summary([row for row in rows if row["variant"] == variant and row["document_id"] in common]),
                "categories": {category: _summary([row for row in rows if row["variant"] == variant and row["category"] == category])
                               for category in sorted({sample.category for sample in dataset.samples})}}
                for variant in variants}}


def write_reports(output: Path, summary: dict, rows: list[dict]) -> None:
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "results.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    columns = ["document_id", "category", "variant", "status", "page_number", "prediction_missing", "reference_missing",
               "reference_chars", "reference_words", "char_edits", "word_edits", "cer", "wer"]
    with (output / "pages.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            for page in row["page_scores"]:
                writer.writerow({key: row.get(key, page.get(key)) for key in columns})
    def rate(value):
        return f"{value:.2%}" if value is not None else "N/A"
    text = ["# Báo cáo OCR", "",
            f"Dataset: `{summary['dataset']['id']}`; synthetic: `{str(summary['dataset']['synthetic']).lower()}`.", "",
            f"Trạng thái ground truth (theo manifest): `{summary['dataset'].get('ground_truth_status', 'not_declared')}`.", "",
            "CER/WER micro-average trên output chấm được. Các lần lỗi không có điểm; xem coverage trước khi so sánh.",
            "Unicode NFC + gộp khoảng trắng; giữ nguyên hoa/thường, dấu tiếng Việt và dấu câu.",
            "WER dùng token cách nhau bởi khoảng trắng, chưa tách từ tiếng Việt.", "",
            "| Variant | Chấm / yêu cầu | CER | WER | CER cùng tập | WER cùng tập | Wall tổng (s) |",
            "| --- | --- | --- | --- | --- | --- | --- |"]
    protocol = summary["dataset"].get("protocol_lock")
    if protocol:
        text[6:6] = [f"GT lock: `{protocol['lock_sha256']}`; policy: `{protocol['policy']['id']}`.",
            f"Đủ điều kiện pilot chính thức theo audit: `{protocol['formal_pilot_ready']}` (không tự chứng minh GT đúng).", ""]
    for name, result in summary["variants"].items():
        metrics, common = result["metrics"], result["common_cohort"]["metrics"]
        wall = f"{result['wall_seconds_total']:.3f}" if result["wall_seconds_total"] is not None else "N/A"
        text.append(f"| {name} | {result['scored']}/{result['requested']} | {rate(metrics['cer'])} | {rate(metrics['wer'])} | {rate(common['cer'])} | {rate(common['wer'])} | {wall} |")
    text += ["", f"Cùng tập: {len(summary['common_scored_document_ids'])} tài liệu có output ở mọi variant.", "",
             "Trang thiếu được chấm như text rỗng; trang thừa tính lỗi chèn. CER/WER có thể vượt 100%.",
             "Reference rỗng có CER/WER N/A, nhưng lỗi chèn vẫn được cộng khi aggregate có reference khác.", "",
             "Thời gian wall gồm subprocess, chờ slot CPU, profiling và adapter; adapter time gồm khởi tạo worker local.",
             "Không tách model-load/inference; không tính thời gian nạp service Vintern trước lượt chạy.",
             "Không chạy fallback, không loại output bị quality gate reject khỏi CER/WER.", "",
             "Chi tiết trạng thái, category, thời gian, model/config: summary.json và results.jsonl.",
             "Dữ liệu tổng hợp chỉ kiểm chứng công cụ, chưa thay thế pilot 20–50 trang có ground truth.", ""]
    (output / "report.md").write_text("\n".join(text), encoding="utf-8")
