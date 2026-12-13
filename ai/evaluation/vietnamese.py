"""Vietnamese diacritic error analysis across one or more evaluation runs.

CER counts a wrong tone the same as a wrong letter. To show how much of each engine's error is Vietnamese-
specific, texts are also scored with every mark removed (base CER), and characters whose base letter was read
correctly are checked mark by mark:

- tone: dấu thanh (huyền, sắc, ngã, hỏi, nặng) differs;
- modifier: dấu mũ/móc/trăng or đ/d differs;
- stripped: the reference letter had marks and the prediction has none.

Usage:
    python -m ai.evaluation.vietnamese --manifest M.json --runs RUN_DIR [RUN_DIR@label ...] --output OUT_DIR
"""
import argparse
import difflib
import json
import unicodedata
from collections import defaultdict
from pathlib import Path

from .metrics import aggregate, canonical_text, edit_distance, score_text

TONES = {"̀", "́", "̃", "̉", "̣"}
MODIFIERS = {"̂", "̆", "̛"}


def marks(char: str) -> tuple[str, frozenset, frozenset]:
    """Base letter, tone marks and modifier marks of one character (đ counts as d plus a modifier)."""
    if char in "đĐ":
        return ("d" if char == "đ" else "D"), frozenset(), frozenset({"stroke"})
    parts = unicodedata.normalize("NFD", char)
    base = "".join(p for p in parts if not unicodedata.combining(p))
    return base, frozenset(p for p in parts if p in TONES), frozenset(p for p in parts if p in MODIFIERS)


def strip(text: str) -> str:
    return "".join(marks(c)[0] for c in text)


def analyse(reference: str, prediction: str) -> dict:
    expected, actual = canonical_text(reference), canonical_text(prediction)
    base_expected, base_actual = strip(expected), strip(actual)
    counts = {"marked_aligned": 0, "tone": 0, "modifier": 0, "stripped": 0, "any": 0}
    # Align on base letters so a wrong mark never breaks the alignment; then compare marks per pair.
    matcher = difflib.SequenceMatcher(None, base_expected, base_actual, autojunk=False)
    for block in matcher.get_matching_blocks():
        for offset in range(block.size):
            _, ref_tone, ref_mod = marks(expected[block.a + offset])
            _, got_tone, got_mod = marks(actual[block.b + offset])
            if not (ref_tone or ref_mod or got_tone or got_mod):
                continue
            counts["marked_aligned"] += 1
            wrong_tone, wrong_mod = ref_tone != got_tone, ref_mod != got_mod
            counts["tone"] += wrong_tone
            counts["modifier"] += wrong_mod
            counts["any"] += wrong_tone or wrong_mod
            counts["stripped"] += bool((ref_tone or ref_mod) and not (got_tone or got_mod))
    return {**score_text(reference, prediction), "base_chars": len(base_expected),
            "base_char_edits": edit_distance(base_expected, base_actual), **counts}


def load_truth(manifest_path: Path) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    truth = {}
    for document in manifest["documents"]:
        for page in document["pages"]:
            text = (manifest_path.parent / page["text_file"]).read_text(encoding="utf-8")
            truth[(document["id"], page["page_number"])] = (document.get("category", ""), text)
    return truth


def collect(truth: dict, runs: list[str]) -> list[dict]:
    """Each run is a directory, optionally `DIR@label` to rename its non-MinerU variants (e.g. two PaddleOCR versions)."""
    rows = []
    for spec in runs:
        path, _, label = spec.partition("@")
        run = Path(path)
        for line in (run / "results.jsonl").read_text(encoding="utf-8").splitlines():
            trial = json.loads(line)
            predicted = {p["page_number"]: p.get("text") or "" for p in trial.get("pages") or []}
            for (document_id, page), (category, reference) in truth.items():
                if document_id != trial["document_id"]:
                    continue
                completed = trial.get("status") == "completed" and page in predicted
                # A label renames only the PaddleOCR variant, so a mixed MinerU+PaddleOCR run keeps MinerU apart.
                variant = label if label and trial["variant"] != "mineru" else trial["variant"]
                row = {"variant": variant, "document_id": document_id, "page": page,
                       "category": category, "status": trial.get("status"),
                       "wall_seconds": trial.get("wall_seconds"), "scored": completed}
                if completed:
                    row |= analyse(reference, predicted[page])
                rows.append(row)
    return rows


def summarise(rows: list[dict]) -> dict:
    by_variant = defaultdict(list)
    for row in rows:
        by_variant[row["variant"]].append(row)
    pages = {(r["document_id"], r["page"]) for r in rows}
    common = {key for key in pages if all(any((r["document_id"], r["page"]) == key and r["scored"] for r in group)
                                          for group in by_variant.values())}
    result = {}
    for variant, group in sorted(by_variant.items()):
        scored = [r for r in group if r["scored"]]
        def block(selection):
            if not selection:
                return None
            total = aggregate(selection)
            base_chars = sum(r["base_chars"] for r in selection)
            marked = sum(r["marked_aligned"] for r in selection)
            share = lambda key: sum(r[key] for r in selection) / marked if marked else None
            return {**total, "base_cer": sum(r["base_char_edits"] for r in selection) / base_chars if base_chars else None,
                    "diacritic_error_rate": share("any"), "tone_error_rate": share("tone"),
                    "modifier_error_rate": share("modifier"), "stripped_rate": share("stripped")}
        categories = defaultdict(list)
        for r in scored:
            categories[r["category"]].append(r)
        result[variant] = {"requested": len(group), "scored": len(scored),
                           "wall_seconds": sum(r["wall_seconds"] or 0 for r in group),
                           "all": block(scored),
                           "common": block([r for r in scored if (r["document_id"], r["page"]) in common]),
                           "by_category": {k: block(v) for k, v in sorted(categories.items())},
                           "failures": [f"{r['document_id']}: {r['status']}" for r in group if not r["scored"]]}
    return {"common_pages": sorted(f"{d}#{p}" for d, p in common), "variants": result}


def percent(value):
    return "—" if value is None else f"{value * 100:.1f}%"


def markdown(summary: dict) -> str:
    variants = summary["variants"]
    lines = ["# So sánh OCR và lỗi dấu tiếng Việt", "",
             f"Cohort chung (mọi engine đều chấm được): {len(summary['common_pages'])} trang.", "",
             "## Tổng hợp trên trang chấm được", "",
             "| Engine | Chấm được | CER | WER | CER bỏ dấu | Lỗi dấu | Dấu thanh | Dấu mũ/móc/đ | Mất hết dấu | Thời gian (s) |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name, data in variants.items():
        a = data["all"] or {}
        lines.append(f"| {name} | {data['scored']}/{data['requested']} | {percent(a.get('cer'))} | {percent(a.get('wer'))} | "
                     f"{percent(a.get('base_cer'))} | {percent(a.get('diacritic_error_rate'))} | {percent(a.get('tone_error_rate'))} | "
                     f"{percent(a.get('modifier_error_rate'))} | {percent(a.get('stripped_rate'))} | {data['wall_seconds']:.0f} |")
    lines += ["", "## Cùng cohort chung", "", "| Engine | CER | WER | CER bỏ dấu | Lỗi dấu |", "|---|---:|---:|---:|---:|"]
    for name, data in variants.items():
        c = data["common"] or {}
        lines.append(f"| {name} | {percent(c.get('cer'))} | {percent(c.get('wer'))} | {percent(c.get('base_cer'))} | "
                     f"{percent(c.get('diacritic_error_rate'))} |")
    lines += ["", "## Theo loại tài liệu (CER / lỗi dấu)", ""]
    categories = sorted({k for d in variants.values() for k in d["by_category"]})
    lines += ["| Engine | " + " | ".join(categories) + " |", "|---|" + "---:|" * len(categories)]
    for name, data in variants.items():
        cells = []
        for category in categories:
            c = data["by_category"].get(category)
            cells.append("—" if not c else f"{percent(c['cer'])} / {percent(c['diacritic_error_rate'])}")
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    failures = [f"- {name}: {item}" for name, data in variants.items() for item in data["failures"]]
    if failures:
        lines += ["", "## Trang không chấm được", ""] + failures
    lines += ["", "**Cách đọc.** CER bỏ dấu tính sau khi xóa mọi dấu; khoảng cách giữa CER và CER bỏ dấu là phần lỗi do dấu.",
              "Lỗi dấu = tỉ lệ ký tự có dấu (đã khớp đúng chữ cái gốc) bị sai dấu thanh hoặc dấu mũ/móc/đ.",
              "Mất hết dấu là trường hợp riêng của lỗi dấu: chữ gốc có dấu nhưng kết quả không còn dấu nào.",
              "CER/WER là micro-average theo policy chấm đã khóa; thời gian gồm cả nạp model, không phải latency thuần."]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--runs", required=True, nargs="+", help="Run directories; DIR@label renames variants.")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    rows = collect(load_truth(args.manifest), args.runs)
    summary = summarise(rows)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "vietnamese-pages.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    (args.output / "vietnamese-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    (args.output / "vietnamese-report.md").write_text(markdown(summary), encoding="utf-8")
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    print(markdown(summary))


if __name__ == "__main__":
    main()
