from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sys

from PIL import Image
from pypdf import PdfReader
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ai.evaluation.dataset import load_dataset  # noqa: E402
from ai.evaluation.mdpbench import (CATEGORIES, REVISION, convert_blocks, download_file, image_identity,
                                    import_pilot, lossless_image_pdf, select_records)  # noqa: E402


def source_record(name="vi_textbook_1.jpg"):
    return {"page_info": {"image_path": name, "page_attribute": {"language": "Vietnamese"}},
            "layout_dets": [
                {"category_type": "text_block", "text": "Nội dung chuẩn tiếng Việt. " * 8,
                 "poly": [10, 20, 140, 20, 140, 60, 10, 60], "anno_id": 1, "order": 0},
                {"category_type": "header", "text": "Đầu trang", "poly": [10, 2, 140, 2, 140, 10, 10, 10],
                 "anno_id": 2, "order": None},
                {"category_type": "footer", "text": "Cuối trang", "poly": [10, 80, 140, 80, 140, 90, 10, 90],
                 "anno_id": 3, "order": None},
            ], "extra": {"relation": []}}


def records():
    return [source_record(f"vi_{category}_{index}{suffix}.jpg") for category in CATEGORIES
            for index in range(6) for suffix in ("", "_indoor_blur", "_outdoor_top")]


def test_stratified_selection_is_deterministic_balanced_and_group_unique():
    rows = records()
    first = select_records(rows)
    assert select_records(list(reversed(rows))) == first
    identities = [image_identity(record) for record in first]
    assert len(first) == len({identity[0] for identity in identities}) == 20
    assert Counter(identity[1] for identity in identities) == {category: 5 for category in CATEGORIES}
    assert Counter(identity[2] for identity in identities) == {False: 10, True: 10}
    assert select_records(rows, seed="another") != first


def test_sparse_slide_does_not_silently_enter_page_transcription_pilot():
    rows = records()
    for record in rows:
        if record["page_info"]["image_path"] == "vi_slide_0.jpg":
            record["layout_dets"] = [{"category_type": "title", "text": "Title only", "order": 0}]
    chosen = select_records(rows)
    assert all(image_identity(record)[0] != "vi_slide_0" for record in chosen)
    with pytest.raises(ValueError, match="Not enough"):
        select_records(rows, per_category=6)


def test_photo_geometry_stays_null_and_digital_geometry_is_normalized():
    row = source_record()
    blocks, issues = convert_blocks(row, (160, 100), False)
    assert [block["text"] for block in blocks] == ["Đầu trang", row["layout_dets"][0]["text"], "Cuối trang"]
    assert [block["reading_order"] for block in blocks] == [0, 1, 2]
    assert blocks[1]["bbox"] == [10 / 160, 0.2, 140 / 160, 0.6]
    assert "header_footer_order_inferred" in issues
    photos, issues = convert_blocks(row, (500, 400), True)
    assert all(block["bbox"] is None for block in photos)
    assert "photo_bbox_not_transferred_from_canonical_page" in issues


def test_source_markup_is_preserved_and_bad_bbox_flagged_not_clamped():
    row = source_record()
    row["layout_dets"][0].update(category_type="table", text=None, html="<table><tr><td>Việt</td></tr></table>", latex="alternative")
    blocks, issues = convert_blocks(row, (20, 20), False)
    assert blocks[1]["text"].startswith("<table>")
    assert blocks[1]["bbox"] is None and "digital_bbox_invalid" in issues
    assert "reference_contains_markup" in issues


@pytest.mark.parametrize("change", ["missing_order", "duplicate_order", "unsafe_path"])
def test_ambiguous_reading_order_or_remote_filename_is_rejected(change):
    row = source_record()
    if change == "unsafe_path":
        row["page_info"]["image_path"] = "../../vi_textbook_1.jpg"
        with pytest.raises(ValueError, match="safe basename"):
            image_identity(row)
    else:
        if change == "missing_order":
            row["layout_dets"][0]["order"] = None
        else:
            row["layout_dets"].append(deepcopy(row["layout_dets"][0]))
        with pytest.raises(ValueError, match="order"):
            convert_blocks(row, (160, 100), False)


def test_pdf_wrapper_is_one_page_without_text_layer_and_preserves_rgb_pixels(tmp_path):
    image = Image.new("RGB", (160, 100), (20, 40, 80))
    target = tmp_path / "page.pdf"
    lossless_image_pdf(image, target)
    pdf = PdfReader(target)
    assert len(pdf.pages) == 1 and pdf.pages[0].extract_text() == ""
    assert float(pdf.pages[0].mediabox.width) == 80
    stream = pdf.pages[0]["/Resources"]["/XObject"]["/Im0"]
    assert stream.get_data() == image.tobytes()
    assert (stream["/Width"], stream["/Height"]) == image.size


def test_download_limit_leaves_no_trusted_cache_entry(tmp_path):
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def raise_for_status(self): pass
        def iter_bytes(self, size): return iter([b"ab", b"cd"])
    class Client:
        def stream(self, *args): return Response()
    target = tmp_path / "cached.json"
    with pytest.raises(ValueError, match="size limit"):
        download_file(Client(), "https://fixture", target, 3)
    assert not target.exists()


def test_full_import_from_pinned_cache_does_not_call_network_or_overwrite(tmp_path, monkeypatch):
    cache = tmp_path / "cache" / REVISION
    (cache / "images").mkdir(parents=True)
    rows = records()
    (cache / "MDPBench_public.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    for row in rows:
        Image.new("RGB", (160, 100), "white").save(cache / "images" / row["page_info"]["image_path"])
    class OfflineClient:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def stream(self, *args): raise AssertionError("Network must not be used for cached data.")
    monkeypatch.setattr("httpx.Client", OfflineClient)
    output = tmp_path / "pilot"
    summary = import_pilot(output, tmp_path / "cache")
    assert summary["documents"] == summary["unique_source_groups"] == 20
    assert summary["captures"] == {"digital": 10, "photo": 10}
    assert len(load_dataset(output / "manifest.json").samples) == 20
    assert len(load_dataset(output / "manifest-images.json").samples) == 20
    audit = json.loads((output / "audit.json").read_text(encoding="utf-8"))
    assert audit["technical_checks_passed"] and len(audit["pages"]) == 20
    assert all(page["embedded_rgb_exact"] and page["pdf_has_no_text_layer"] for page in audit["pages"])
    assert (output / "contact-sheet.jpg").is_file() and (output / "REVIEW.md").is_file()
    provenance = json.loads((output / "source/provenance.json").read_text(encoding="utf-8"))
    assert provenance["revision"] == REVISION
    assert all(sample["transcription_review"] == "pending" for sample in provenance["samples"])
    with pytest.raises(FileExistsError):
        import_pilot(output, tmp_path / "cache")
