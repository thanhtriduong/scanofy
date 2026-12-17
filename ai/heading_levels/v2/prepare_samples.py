"""Two source-checked first-page examples. Not an independent test set or complete pilot."""
from pathlib import Path

from .data import VERSION, file_hash, make_split, write


def prepare(root, local):
    from pypdf import PdfReader, PdfWriter
    root, local = Path(root), Path(local)
    if (root / "manifest.json").exists():
        raise ValueError("Source sample dataset already exists")
    samples = [
        ("paper-page1", "bao-tcgd", "digital/bao-tcgd-ai-robotics-2026.pdf", "paper", "mixed_columns", [
            ("title-vi", "document_title", None, None,
             "QUẢN LÍ GIÁO DỤC AI VÀ ROBOTICS Ở TRƯỜNG PHỔ THÔNG: KHUNG LÍ LUẬN THEO MÔ HÌNH XÃ HỘI HÓA VÀ THỰC TIỄN TẠI VIỆT NAM", [0.116, 0.143, 0.885, 0.178]),
            ("title-en", "document_title", None, None,
             "MANAGING AI AND ROBOTICS EDUCATION IN GENERAL SCHOOLS: A THEORETICAL FRAMEWORK ACCORDING TO THE SOCIALIZATION MODEL AND PRACTICE IN VIETNAM", [0.144, 0.178, 0.878, 0.207]),
            ("abstract", "section_heading", 1, None, "ABSTRACT", [0.363, 0.277, 0.468, 0.292]),
            ("intro", "section_heading", 1, None, "1. Mở đầu", [0.117, 0.508, 0.207, 0.525]),
            ("header", "running_header", None, None, "VJE Tạp chí Giáo dục (2026), 26(21), 37-44", [0.116, 0.084, 0.466, 0.117]),
            ("keywords", "body", None, None, "Keywords", [0.123, 0.347, 0.23, 0.362]),
        ]),
        ("textbook-page1", "lich-su-10", "sgk10/lich-su-10-chu-de-1-2.pdf", "textbook", "callouts", [
            ("topic", "section_heading", 1, None, "Chủ đề 1 LỊCH SỬ VÀ SỬ HỌC", [0.25, 0.035, 0.67, 0.112]),
            ("lesson", "section_heading", 2, "topic", "Bài 1 HIỆN THỰC LỊCH SỬ VÀ LỊCH SỬ ĐƯỢC CON NGƯỜI NHẬN THỨC", [0.082, 0.133, 0.892, 0.207]),
            ("goals", "callout_title", None, None, "Học xong bài này, em sẽ:", [0.235, 0.226, 0.447, 0.248]),
            ("caption", "caption", None, None, "Hình 1. Một phần cầu Long Biên (Hà Nội)", [0.537, 0.896, 0.938, 0.921]),
        ]),
    ]
    sources = []
    for source_id, family, relative, domain, layout, labels in samples:
        original = local / relative
        folder = root / "sources" / source_id
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / "source.pdf"
        writer = PdfWriter()
        writer.add_page(PdfReader(original).pages[0])
        with target.open("wb") as handle:
            writer.write(handle)
        source = dict(source_id=source_id, family_id=family, file=target.relative_to(root).as_posix(),
            sha256=file_hash(target), pages=[1], domain=domain, layout=layout,
            input_kind="digital" if domain == "paper" else "raster_published", development_only=True,
            provenance=dict(parent_file=relative, parent_sha256=file_hash(original), parent_pages=[1],
                            review_basis="Rendered original source page inspected on 2026-12-17"),
            annotation=f"annotations/{source_id}.json")
        nodes = [dict(id=key, role=role, text=text, depth=depth, parent_id=parent,
                      regions=[dict(page=1, bbox=box)]) for key, role, depth, parent, text, box in labels]
        annotation = dict(version=VERSION, source_id=source_id, source_sha256=source["sha256"],
            status="reviewed", annotator="Codex-source-annotation", reviewer="Codex-self-review",
            complete=True, basis="Source-checked heading enumeration on first page only; single-agent review, not independent.", nodes=nodes)
        write(root / source["annotation"], annotation)
        sources.append(source)
    manifest = dict(version=VERSION, dataset_id="heading-v2-source-samples", status="two_source_checked_examples_not_pilot", sources=sources)
    write(root / "manifest.json", manifest)
    write(root / "split.json", make_split(manifest))
    return dict(sources=len(sources), independent_review=False, pilot_ready=False)
