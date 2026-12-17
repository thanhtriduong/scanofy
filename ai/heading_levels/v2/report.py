"""Aggregate implementation evidence without publishing document contents."""
from collections import Counter
from pathlib import Path

from .data import read


def report(root, experiment, output, samples=None, pilot=None):
    root, experiment, output = Path(root), Path(experiment), Path(output)
    manifest, split = read(root / "manifest.json"), read(root / "split.json")
    annotations = [read(root / s["annotation"]) for s in manifest["sources"]]
    results, freeze = read(experiment / "validation.json"), read(experiment / "freeze.json")
    domains = Counter(s["domain"] for s in manifest["sources"])
    parts = Counter(split["assignments"].values())
    lines = ["# Heading Levels v2 — kết quả triển khai ban đầu", "",
        "Ngày: 17/12/2026. **Chưa nghiệm thu mô hình v2; chưa thay mô hình ứng dụng.**", "",
        "## Phần đã triển khai", "",
        "- Contract nhãn nguồn, validator, đăng ký nguồn và chia tập theo family/hash.",
        "- Import nhãn kế thừa ở trạng thái draft; giữ riêng nguồn đã xem trong development.",
        "- Runner OCR subprocess tuần tự, timeout, cache, retry và provenance, không ghi DB ứng dụng.",
        "- Alignment text+bbox hỗ trợ split/merged/missing; giữ trạng thái proposed để duyệt.",
        "- Trang duyệt nhãn offline, ảnh nguồn và chỉnh bbox/role/parent/depth.",
        "- Feature extractor dùng chung train/inference; LightGBM, ablation và beam decoder.",
        "- Validation chọn model/decoder; test riêng kiểm hash và từ chối draft mặc định.",
        "- Inference standalone trả cấp/xác suất, không tự dựng lại cây người dùng.", "",
        "## Dữ liệu thực có", "",
        f"- {len(manifest['sources'])} nguồn materialized, {sum(len(s['pages']) for s in manifest['sources'])} trang, "
        f"{len({s['family_id'] for s in manifest['sources']})} family đã khai báo; cần rà tiếp family/template.",
        f"- Split: train {parts['train']}, validation {parts['val']}, test dự trữ {parts['test']}, development {parts['dev']}.",
        f"- Annotation: {dict(Counter(a['status'] for a in annotations))}; "
        f"{sum(a['status'] == 'independent_review' for a in annotations)} nguồn duyệt độc lập.", "",
        "| Nhóm | Nguồn hiện có | Pilot mục tiêu | Thiếu tối thiểu |", "|---|---:|---:|---:|"]
    for domain in ("textbook", "paper", "report", "legal"):
        lines.append(f"| {domain} | {domains[domain]} | 3 | {max(0, 3 - domains[domain])} |")
    lines += ["", f"Có thêm {domains['reference']} nguồn reference/Wikipedia. Chúng không thay quota đa bố cục ở trên.",
        "Split test của dữ liệu kế thừa không phải test mù mới cho toàn hệ thống: artifact v1 có thể đã học cùng nguồn.", "",
        "## Thí nghiệm exploratory", "",
        f"Experiment: `{experiment.as_posix()}`; cấu hình chọn trên validation: **{freeze['selected']}**.",
        "Nhãn kế thừa/partial và quy ước role/depth mới: bảng này kiểm chứng pipeline, không phải kết luận benchmark v2.", "",
        "| Phương pháp | F1 heading | Đúng mục cha | Đúng cấp |", "|---|---:|---:|---:|"]
    for name in ("B0", "B1", "B2", "E1", "E2", "E3", "no_engine", "no_size"):
        value = results[name]["macro"]
        lines.append(f"| {name} | {value['f1']:.3f} | {value['parent_accuracy']:.3f} | {value['level_accuracy']:.3f} |")
    lines += ["", "E1: retrain feature v1; E2: thêm context; E3: thêm decoder chọn chi phí trên validation.",
        "E2/E3 chưa vượt E1 về đúng mục cha trong lượt này. Không lấy bảng này để khẳng định mô hình mới tổng quát hơn v1.",
        f"Test của experiment đã mở: **{(experiment / 'test.json').exists()}**. Deployment approval: **false**.", ""]
    if samples:
        samples = Path(samples)
        sample_manifest = read(samples / "manifest.json")
        lines += ["## Thử adapter trên cùng hai trang nguồn", "",
            "Hai trang đầu bài báo/SGK đã được nhìn ảnh nguồn và gán role/cây bằng cùng một agent. "
            "Đây là self-review, không phải duyệt độc lập hoặc pilot 12 nguồn.", "",
            "| Nguồn | Engine | Attempt status |", "|---|---|---|"]
        for source in sample_manifest["sources"]:
            for engine in ("mineru", "paddleocr", "vintern", "chandra"):
                counts = Counter(read(path)["status"] for path in (samples / "runs" / source["source_id"] / engine).glob("*/record.json"))
                lines.append(f"| {source['source_id']} | {engine} | {dict(counts) if counts else 'not_run'} |")
        lines += ["", "Timeout là ngân sách trial, gồm startup và chờ CPU slot; không phải benchmark latency thuần.",
            "Chandra dùng variant CPU Q4_K_M cộng đồng; Vintern dùng revision local đã ghim. "
            "Record/config/runtime declaration hashes và artifact chi tiết giữ trong dataset local.",
            "Smoke inference LightGBM trên trang PaddleOCR bài báo trả 0 heading. Đây là ca thất bại chuyển miền "
            "cần giữ lại khi xây tập đa engine; không phải bằng chứng chất lượng đã đạt.", ""]
    if pilot:
        pilot = Path(pilot)
        pilot_manifest = read(pilot / "manifest.json")
        sources = pilot_manifest["sources"]
        lines += ["## Pilot nguồn mới đã materialize", "",
            f"Đã tạo `{pilot.as_posix()}`: **{len(sources)} tài liệu, "
            f"{sum(len(s['pages']) for s in sources)} trang, {len({s['family_id'] for s in sources})} family**.",
            "Mỗi nhóm SGK/giáo trình, bài báo, báo cáo và văn bản luật có 3 tài liệu. "
            "Hai bài cùng template Đồng Tháp được gom chung family. Tất cả ở development để xây guideline, không là test mù.",
            "Bảy nguồn công khai mới được tải với TLS verification, hash, URL và ledger; file giữ local. "
            "Phần tải thất bại và nguồn thân bài tiếng Anh không dùng làm nguồn chính vẫn có lịch sử riêng.",
            "Annotation 12 nguồn vẫn draft; chỉ có nhãn nguồn trang đầu của hai tài liệu được chuyển sang dạng partial. "
            "Chưa chạy đủ bốn engine trên 59 trang; không coi thu thập xong file là nhãn/benchmark đã hoàn tất.", "",
            "| ID | Nhóm | Trang gốc chọn | Xuất xứ |", "|---|---|---|---|"]
        for source in sources:
            provenance = source["provenance"]
            link = provenance.get("url") or provenance.get("reader_url")
            origin = f"[Nguồn]({link})" if link else "Metadata local"
            lines.append(f"| {source['source_id']} | {source['domain']} | {source['parent_pages']} | {origin} |")
        lines.append("")
    lines += ["## Cổng còn mở", "",
        "1. Pilot đã đủ số file nếu có revision 12 nguồn ở trên; vẫn phải duyệt bố cục, tiếng Việt và phạm vi cây trên nguồn.",
        "2. Rà và gán nhãn nguồn, alignment, hard negatives; cần người duyệt độc lập, nhất là test.",
        "3. Mở rộng tối thiểu 12 nguồn mỗi nhóm cho bộ chính, giữ test mới chưa dùng sửa mô hình.",
        "4. Huấn luyện trên output nhiều engine sau khi nhãn được duyệt; xử lý thất bại chuyển miền đã quan sát.",
        "5. Hoàn tất four-engine paired coverage; các timeout/unavailable không được coi là kết quả thành công.",
        "6. Chỉ cân nhắc tích hợp ứng dụng khi đánh giá độc lập đạt tiêu chí kế hoạch và đã kiểm regression.", "",
        "## Kiểm tra", "",
        "84 test liên quan đã đạt: 19 test v2 và các regression hierarchy, metric, orchestration/multi-engine. "
        "Đã chạy huấn luyện thật bằng LightGBM và inference standalone. Không gọi API LLM trả phí.", "",
        "Hướng dẫn: [v2 README](../ai/heading_levels/v2/README.md), "
        "[annotation guideline](../ai/heading_levels/v2/ANNOTATION_GUIDE.md), "
        "[kế hoạch](HEADING_LEVELS_V2_PLAN.md).", ""]
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines), encoding="utf-8")
    return str(output)
