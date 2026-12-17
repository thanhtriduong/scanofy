"""Write a source-label, grouped-CV and transfer error report from immutable study artifacts."""
from collections import Counter
from pathlib import Path

from .data import read


def report(root, study, output):
    root, study, output = Path(root), Path(study), Path(output)
    manifest, summary = read(root / "manifest.json"), read(study / "summary.json")
    annotations = [read(root / s["annotation"]) for s in manifest["sources"]]
    nodes = [n for a in annotations for n in a["nodes"]]
    observed = [n for n in nodes if n["role"] == "section_heading" and not n.get("context_only")]
    depths = Counter(n["depth"] for n in observed)
    coverage, protocol = read(study / "alignment-coverage.json"), read(study / "protocol.json")
    classifications = read(study / "classification.json")
    errors = read(study / "errors.json")
    deltas = read(study / "paired-deltas.json")
    rows = ["# LightGBM v2 — nhãn pilot và phân tích chuyển miền giữa các engine", "",
        "**Trạng thái: thí nghiệm phát triển có nhãn nguồn tự kiểm; chưa là benchmark độc lập hoặc model production.**", "",
        "## Nhãn đã hoàn thiện", "",
        f"Đã nhìn trực tiếp toàn bộ {sum(len(s['pages']) for s in manifest['sources'])} trang gốc của {len(annotations)} tài liệu. "
        f"Có {len(nodes)} node có nhãn, {len(observed)} heading quan sát được và "
        f"{sum(n['role']=='section_heading' and n.get('context_only',False) for n in nodes)} heading ngữ cảnh ngoài đoạn trích.",
        f"Phân bố depth quan sát: `{dict(sorted(depths.items()))}`. Role khác gồm tên tài liệu, nhãn khung, caption, "
        "header/footer và mẫu body dễ nhầm. Đã tách số bài tập, số điều khoản và chữ trong hình khỏi outline.", "",
        "Cả 12 annotation có `complete=true`, `status=reviewed`, ghi rõ self-review của cùng agent; "
        "không nâng thành independent_review. Bản nhãn draft cũ, bằng chứng text/ảnh và quyết định gán nhãn được giữ local.", "",
        "## Protocol và phạm vi", "",
        f"Study: `{study.as_posix()}`; feature `{protocol['feature_version']}`. "
        "Ba fold chia theo family, giữ hai bài cùng template Đồng Tháp trong một fold. "
        "Các split gốc vẫn là development; không chuyển pilot đã xem thành test mù.",
        f"Hiện có output đưa vào study của {summary['sources_with_outputs']} tài liệu, "
        f"{summary['families_with_outputs']} family, engines `{summary['engines']}`. "
        f"Tập rows thuần có {summary['rows']} mẫu, {summary['positive_rows']} mẫu heading. "
        "Đây không phải số heading độc lập: cùng heading có nhiều output engine.",
        "Bảng dưới dùng prediction out-of-fold, mỗi family được giữ ngoài train khi chấm. "
        "Artifact final được fit lại trên toàn development sau khi chấm, không dùng để tạo điểm OOF.",
        "Các feature đã được phát triển khi xem lỗi pilot, nên điểm CV này là chẩn đoán phát triển; cần tập nguồn mới để xác nhận.", "",
        "## Thay đổi dựa trên lỗi quan sát", "",
        "- Đối sánh tiếng Việt có/không dấu và khoảng trắng OCR; giữ nguyên transcription nguồn.",
        "- Bỏ ambiguity giả khi phương án cạnh tranh chỉ thêm block kề vào cùng vị trí; không ghi đè alignment đã duyệt.",
        "- Chặn vùng heading bị mất/tách/gộp rơi thành negative, kể cả output không bbox.",
        "- Chuẩn hóa khối lượng sample weight để regularization/Hessian không làm pilot nhỏ bị underfit.",
        "- Thêm prefix/đánh số chịu lỗi OCR, cấu trúc Chương–Bài–Điều, ngữ cảnh bài tập/callout và đánh số lệch mục cha.",
        "- Thử bỏ engine features và augmentation thiếu bbox chỉ trên train; không sửa bbox/labels của validation.",
        "- Sửa staging đường dẫn ngắn Windows và cache theo source/config/code OCR, tránh chạy lại vì thay code nhãn/ML.", "",
        "## Kết quả end-to-end trên cohort có output", "",
        "F1 và đúng mục cha lấy macro theo family. Missing heading vẫn nằm trong mẫu số; "
        "split fragment dự đoán trùng không được cộng thêm recall. Các lỗi OCR/alignment được phân tích riêng.", "",
        "| Phương pháp | Engine | F1 heading | Đúng mục cha | Đúng cấp |", "|---|---|---:|---:|---:|"]
    ordered = ("frozen_wikipedia04", "mineru_only", "paddle_only", "mixed_baseline", "mixed_full", "mixed_neutral", "mixed_bbox_dropout", "mixed_no_rank_dropout")
    for variant in ordered:
        for engine, metrics in summary["variants"].get(variant, {}).get("per_engine", {}).items():
            rows.append(f"| {variant} | {engine} | {metrics['f1']:.3f} | {metrics['parent_accuracy']:.3f} | {metrics['level_accuracy']:.3f} |")
    rows += ["", "`mineru_only`/`paddle_only`: train một engine với feature cũ trên cùng fold. "
        "`mixed_baseline`: train cả hai với feature cũ. `mixed_full`: thêm feature mới. "
        "`mixed_neutral`: bỏ bốn feature engine trực tiếp, vẫn có đặc trưng gián tiếp phụ thuộc output. "
        "`mixed_bbox_dropout`: feature mới + augmentation thiếu hình học với 25% trọng số train.",
        "`mixed_no_rank_dropout`: cùng augmentation nhưng bỏ bảy feature context/rank để đo phụ thuộc tri thức cấu trúc.",
        "`frozen_wikipedia04` là model exploratory cũ để chẩn đoán; baseline chính để so sánh dữ liệu là model một engine retrain cùng protocol.", "",
        "## Độ bất định của mức thay đổi", "",
        "Bootstrap mô tả theo family trên prediction OOF đã cố định; không phải nested CV hoặc kiểm định test mù.", "",
        "| So với mineru_only | Engine | Delta F1 | Khoảng percentile 95% |", "|---|---|---:|---|"]
    for variant, engines in deltas["intervals"].items():
        for engine, item in engines.items():
            if item["f1_delta"] is not None:
                lo, hi = item["percentile_95"]
                rows.append(f"| {variant} | {engine} | {item['f1_delta']:+.3f} | [{lo:+.3f}, {hi:+.3f}] |")
    rows += ["", "## Trần coverage của rows thuần", "",
        "Đối sánh vẫn là proposal tự động sau nhãn nguồn self-review, chưa phải alignment đã duyệt độc lập. "
        "Không gán cấp giả cho block gộp heading-body. Nhiều heading nằm trong split/merged, nên "
        "classifier trên block thuần chưa giải quyết hết cây end-to-end.", "",
        "| Engine | Heading nguồn lặp theo run | 1–1 | Split | Merged | Missing |", "|---|---:|---:|---:|---:|---:|"]
    for engine in sorted({c["engine"] for c in coverage}):
        group = [c for c in coverage if c["engine"] == engine]
        totals = Counter()
        for c in group:
            totals.update(c["relations"])
        rows.append(f"| {engine} | {sum(c['headings'] for c in group)} | {totals['one_to_one']} | {totals['split']} | {totals['merged']} | {totals['missing']} |")
    rows += ["", "## Phân tích lỗi candidate mixed_bbox_dropout", "",
        "Các nhóm lỗi có thể chồng lấp (một heading vừa sai cấp vừa sai cha). "
        "`ocr_or_alignment_missing` chưa phân biệt lỗi OCR với lỗi mapping; không quy hết cho model.", "",
        "| Engine | Nhóm lỗi | Số ca |", "|---|---|---:|"]
    chosen = [e for e in errors if e["variant"] == "mixed_bbox_dropout"]
    for engine in sorted({e["engine"] for e in chosen}):
        for kind, count in Counter(e["kind"] for e in chosen if e["engine"] == engine).most_common():
            rows.append(f"| {engine} | {kind} | {count} |")
    rows += ["", "Các trường hợp cần tiếp tục xử lý: số 2.1/2.2 trong khung Tư liệu và số 3.1–3.4 của bài tập; "
        "heading dài nhiều dòng; header/caption lặp; cha bị OCR bỏ hoặc model không phát hiện. "
        "Chỉ đúng cấp từng block chưa bảo đảm đúng cây cha–con.", "",
        ]
    importance_path = study / "final/mixed_bbox_dropout/feature-importance.json"
    if importance_path.exists():
        rows += ["## Feature importance của candidate", "",
            "Gain của booster final là mô tả phụ thuộc model/tập train, không phải quan hệ nhân quả. "
            "Mô hình vẫn kết hợp tín hiệu học máy và đặc trưng mang tri thức cấu trúc; xem ablation cùng protocol.", "",
            "| Feature | Tỷ trọng gain |", "|---|---:|"]
        rows += [f"| {item['feature']} | {item['share']:.1%} |" for item in read(importance_path)[:10]]
        rows.append("")
    rows += ["## Vintern/Chandra: chẩn đoán ngoài cohort chính", ""]
    external = study / "external-pages.json"
    if external.exists():
        value = read(external)
        rows += ["Dùng lại output trang đầu đã có, kiểm hash PDF cha và chỉ dùng fold không học family đó. "
            "Vintern hiện chỉ có một trang thành công không bbox; Chandra có timeout, chưa có output hợp lệ để chấm model. "
            "Không suy các ca này thành kết quả đủ 59 trang/bốn engine.",
            "Một heading Vintern bị thiếu cuối tên bài đã được đối chiếu nguồn để xác nhận identity, lưu override kèm hash text. "
            "Đây là alignment cấu trúc, không chứng nhận OCR transcription đầy đủ.", "",
            "| Model | Vintern F1 trên 1 trang | Đúng mục cha |", "|---|---:|---:|"]
        for r in value["records"]:
            if r["engine"] == "vintern":
                rows.append(f"| {r['variant']} | {r['f1']:.3f} | {r['parent_accuracy']:.3f} |")
    rows += ["", "## Artifact và giới hạn sử dụng", "",
        f"Model nghiên cứu: `{study.as_posix()}/final/`. Metadata lưu feature contract, class map, "
        "model hash và family đã học; không tự thay artifact của ứng dụng. "
        "`deployment_approved=false` và independent review vẫn mở.",
        "Muốn kết luận tổng quát hóa: thêm family/template mới, duyệt nhãn và alignment độc lập, "
        "khóa protocol trước khi chấm test, tăng mẫu depth 3–4, và có cohort Vintern/Chandra đủ chất lượng.", "",
        "Tái lập: xem [hướng dẫn v2](../ai/heading_levels/v2/README.md). "
        "Nguồn/ảnh/OCR/nhãn chi tiết giữ local; báo cáo chỉ công bố thống kê.", ""]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(rows), encoding="utf-8")
    return str(output)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("study", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(report(args.root, args.study, args.output))
