"""Pinned, stratified Vietnamese pilot import; never execute dataset content."""
from collections import Counter, defaultdict
from contextlib import closing
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
from urllib.parse import quote
import zlib

from .dataset import VERSION, load_dataset, sha256

REPOSITORY = "Delores-Lin/MDPBench"
REVISION = "252df132fe1b418dbd5830515ef4b5a06fa7164f"
CATEGORIES = ("textbook", "academicpaper", "exampaper", "slide")
TYPE_MAP = {"text_block": "paragraph", "title": "heading", "header": "header", "footer": "footer",
            "table": "table", "equation_isolated": "equation", "figure_caption": "caption",
            "table_caption": "caption", "equation_caption": "caption"}


def _rank(seed: str, name: str) -> str:
    return hashlib.sha256(f"{seed}:{name}".encode()).hexdigest()


def image_identity(record: dict) -> tuple[str, str, bool, str]:
    info = record.get("page_info", {})
    name = info.get("image_path", "")
    match = re.fullmatch(r"(vi_([a-z]+)_\d+)(_[A-Za-z0-9_-]+)?\.(?:jpg|jpeg|png)", name, flags=re.IGNORECASE)
    if info.get("page_attribute", {}).get("language") != "Vietnamese" or not match:
        raise ValueError("Expected a Vietnamese MDPBench image with a safe basename.")
    return match[1], match[2], match[3] is not None, name


def select_records(records: list[dict], seed: str = "scanofy-20261205", per_category: int = 5) -> list[dict]:
    groups = defaultdict(list)
    for record in records:
        if record.get("page_info", {}).get("page_attribute", {}).get("language") != "Vietnamese":
            continue
        base, category, photo, name = image_identity(record)
        if category in CATEGORIES:
            groups[(category, base)].append(record)
    result = []
    for category_index, category in enumerate(CATEGORIES):
        candidates = []
        for (kind, base), variants in groups.items():
            digital = [record for record in variants if not image_identity(record)[2]]
            photos = [record for record in variants if image_identity(record)[2]]
            # Avoid sparsely labelled slides where most visible text is inside a figure.
            text_length = sum(len(block.get("text") or block.get("latex") or block.get("html") or "")
                              for block in digital[0]["layout_dets"]) if digital else 0
            if kind == category and len(digital) == 1 and photos and text_length >= 150:
                candidates.append((base, digital[0], photos))
        candidates.sort(key=lambda item: _rank(seed, item[0]))
        if len(candidates) < per_category:
            raise ValueError(f"Not enough distinct labelled pages in {category}.")
        for index, (base, digital, photos) in enumerate(candidates[:per_category]):
            photo = (category_index + index) % 2 == 1
            selected = min(photos, key=lambda record: _rank(seed, image_identity(record)[3])) if photo else digital
            result.append(selected)
    return result


def download_file(client, url: str, target: Path, limit: int) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_file():
        if target.stat().st_size > limit:
            raise ValueError("Cached dataset file exceeds size limit.")
        return
    temporary = target.with_suffix(target.suffix + ".part")
    with client.stream("GET", url) as response:
        response.raise_for_status()
        received = 0
        with temporary.open("wb") as output:
            for chunk in response.iter_bytes(1024 * 1024):
                received += len(chunk)
                if received > limit:
                    raise ValueError("Dataset download exceeds size limit.")
                output.write(chunk)
    temporary.replace(target)


def annotation_text(block: dict) -> str | None:
    if block.get("category_type") == "figure":
        return None  # Upstream does not supply exhaustive transcription inside figures.
    keys = ("text", "html", "latex") if block.get("category_type") == "table" else ("text", "latex", "html")
    return next((block[key] for key in keys if isinstance(block.get(key), str) and block[key].strip()), None)


def _position(block: dict) -> tuple[float, float]:
    poly = block.get("poly", [])
    if not isinstance(poly, list) or len(poly) != 8 or any(type(n) not in (int, float) or not math.isfinite(n) for n in poly):
        return (float("inf"), float("inf"))
    return min(poly[1::2]), min(poly[::2])


def convert_blocks(record: dict, size: tuple[int, int], photo: bool) -> tuple[list[dict], list[str]]:
    items, orders, issues = [], set(), []
    for block in record["layout_dets"]:
        text = annotation_text(block)
        if text is None:
            continue
        order = block.get("order")
        if type(order) is int and order >= 0:
            if order in orders:
                raise ValueError("Duplicate upstream text reading order.")
            orders.add(order)
            key = (1, order, 0)
        elif block["category_type"] in {"header", "footer"}:
            position = _position(block)
            if not all(math.isfinite(value) for value in position):
                raise ValueError("Header/footer lacks both reading order and valid source position.")
            key = (0 if block["category_type"] == "header" else 2, *position)
            issues.append("header_footer_order_inferred")
        else:
            raise ValueError("Text-bearing annotation lacks an explicit reading order.")
        items.append((key, block, text))
    items.sort(key=lambda item: item[0])
    result = []
    for _, block, text in items:
        box = None
        if not photo:
            y, x = _position(block)
            if math.isfinite(x) and math.isfinite(y):
                poly = block["poly"]
                candidate = [x / size[0], y / size[1], max(poly[::2]) / size[0], max(poly[1::2]) / size[1]]
                if 0 <= candidate[0] < candidate[2] <= 1 and 0 <= candidate[1] < candidate[3] <= 1:
                    box = candidate
            if box is None:
                issues.append("digital_bbox_invalid")
        if "$" in text or block.get("category_type") in {"table", "equation_isolated"}:
            issues.append("reference_contains_markup")
        result.append({"reading_order": len(result), "block_type": TYPE_MAP.get(block["category_type"], "unknown"),
                       "text": text, "bbox": box, "source_anno_id": block.get("anno_id"),
                       "source_order": block.get("order"), "source_category": block["category_type"]})
    if photo:
        issues.append("photo_bbox_not_transferred_from_canonical_page")
    if any(block["category_type"] == "figure" for block in record["layout_dets"]):
        issues.append("figure_text_not_exhaustively_annotated")
    if record.get("extra", {}).get("relation"):
        issues.append("source_relations_preserved_not_merged")
    if not result:
        raise ValueError("Selected page has no transcribed text.")
    return result, sorted(set(issues))


def lossless_image_pdf(image, target: Path, dpi: int = 144) -> None:
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, EncodedStreamObject, NameObject, NumberObject
    rgb = image.convert("RGB")
    writer = PdfWriter()
    width, height = rgb.width * 72 / dpi, rgb.height * 72 / dpi
    page = writer.add_blank_page(width=width, height=height)
    stream = EncodedStreamObject()
    stream._data = zlib.compress(rgb.tobytes())
    stream.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Image"),
        NameObject("/Width"): NumberObject(rgb.width), NameObject("/Height"): NumberObject(rgb.height),
        NameObject("/ColorSpace"): NameObject("/DeviceRGB"), NameObject("/BitsPerComponent"): NumberObject(8),
        NameObject("/Filter"): NameObject("/FlateDecode")})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/XObject"): DictionaryObject({NameObject("/Im0"): writer._add_object(stream)})})
    content = DecodedStreamObject()
    content.set_data(f"q {width:.10f} 0 0 {height:.10f} 0 0 cm /Im0 Do Q".encode("ascii"))
    page[NameObject("/Contents")] = writer._add_object(content)
    writer.write(target)


def audit_pilot(output: Path) -> dict:
    """Verify local bytes/geometry and produce a review index, without OCR."""
    output = output.resolve()
    from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps, ImageStat
    from pypdf import PdfReader
    import pypdfium2 as pdfium
    dataset = load_dataset(output / "manifest.json")
    load_dataset(output / "manifest-images.json")
    provenance = json.loads((output / "source/provenance.json").read_text(encoding="utf-8"))
    pages, flags = [], Counter()
    sheet = Image.new("RGB", (1600, 5 * 370), "#eeeeee")
    drawing = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=15)
    review = ["# MDPBench Vietnamese pilot — review index", "",
        "20 distinct upstream pages; annotations imported unchanged in source/selected_annotations.json.",
        "Transcription has NOT been independently human-reviewed. Do not treat this index as gold approval.",
        "PDFs are lossless RGB image wrappers, not the original digital PDFs. Photo bbox remains null.", "",
        "| Sample | Capture | Image | PDF | Ground truth | Review flags |",
        "| --- | --- | --- | --- | --- | --- |"]
    for index, (sample, item) in enumerate(zip(dataset.samples, provenance["samples"], strict=True)):
        if sample.id != item["id"]:
            raise ValueError("Provenance/sample order mismatch.")
        path = output / "images" / item["filename"]
        with Image.open(path) as opened:
            image = ImageOps.exif_transpose(opened).convert("RGB")
        page = PdfReader(sample.source).pages[0]
        embedded = page["/Resources"]["/XObject"]["/Im0"]
        exact = embedded.get_data() == image.tobytes()
        no_text = page.extract_text() == ""
        with pdfium.PdfDocument(sample.source) as pdf:
            with closing(pdf[0]) as pdf_page:
                bitmap = pdf_page.render(scale=2)
                try:
                    rendered = bitmap.to_pil().convert("RGB")
                finally:
                    bitmap.close()
        same_size = rendered.size == image.size
        error = max(ImageStat.Stat(ImageChops.difference(image, rendered)).mean) if same_size else None
        verified = (exact and no_text and same_size and error <= 1 and sha256(path) == item["image_sha256"]
                    and sha256(sample.source) == item["pdf_sha256"] and sample.pages[0].text_sha256 == item["truth_sha256"])
        if not verified:
            raise ValueError(f"Image/PDF/hash audit failed for {sample.id}.")
        flags.update(item["review_flags"])
        pages.append({"id": sample.id, "passed": verified, "embedded_rgb_exact": exact,
                      "render_dimensions_match": same_size, "render_max_channel_mean_error": error,
                      "pdf_has_no_text_layer": no_text, "transcription_review": "pending"})
        column, row = index % 4, index // 4
        thumb = image.copy()
        thumb.thumbnail((380, 320))
        sheet.paste(thumb, (column * 400 + (400 - thumb.width) // 2, row * 370 + (325 - thumb.height) // 2))
        drawing.text((column * 400 + 8, row * 370 + 330), sample.id, fill="black", font=font)
        review.append(f"| {sample.id} | {item['capture']} | [image](images/{item['filename']}) | [PDF]({sample.source.relative_to(output).as_posix()}) | [text](truth/{sample.id}.txt) | {', '.join(item['review_flags'])} |")
    report = {"technical_checks_passed": True, "pages": pages, "documents": len(pages),
              "unique_source_groups": len({item["source_group"] for item in provenance["samples"]}),
              "unique_image_hashes": len({item["image_sha256"] for item in provenance["samples"]}),
              "review_flag_counts": dict(flags), "human_transcription_review": "pending"}
    (output / "audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "REVIEW.md").write_text("\n".join(review) + "\n", encoding="utf-8")
    sheet.save(output / "contact-sheet.jpg", quality=90)
    return report


def import_pilot(output: Path, cache: Path, revision: str = REVISION, seed: str = "scanofy-20261205") -> dict:
    import httpx
    from PIL import Image, ImageOps
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Use a full pinned 40-character repository revision.")
    if output.exists():
        raise FileExistsError("Dataset output must be new; existing files are not overwritten.")
    cache = cache.resolve() / revision
    base_url = f"https://huggingface.co/datasets/{REPOSITORY}/resolve/{revision}"
    with httpx.Client(follow_redirects=True, timeout=90) as client:
        metadata = cache / "MDPBench_public.json"
        download_file(client, f"{base_url}/MDPBench_public.json", metadata, 128 * 1024 * 1024)
        selected = select_records(json.loads(metadata.read_text(encoding="utf-8")), seed)
        output.mkdir(parents=True, exist_ok=False)
        for name in ("images", "pdf", "truth", "source"):
            (output / name).mkdir()
        documents, image_documents, inventory = [], [], []
        for record in selected:
            base, category, photo, filename = image_identity(record)
            name = f"{base}_{'photo' if photo else 'digital'}"
            url = f"{base_url}/MDPBench_img_public/{quote(filename)}"
            cached_image = cache / "images" / filename
            download_file(client, url, cached_image, 32 * 1024 * 1024)
            target = output / "images" / filename
            shutil.copyfile(cached_image, target)
            with Image.open(target) as check:
                check.verify()
            with Image.open(target) as opened:
                image = ImageOps.exif_transpose(opened).convert("RGB")
            blocks, issues = convert_blocks(record, image.size, photo)
            pdf = output / "pdf" / f"{name}.pdf"
            lossless_image_pdf(image, pdf)
            text_path = output / "truth" / f"{name}.txt"
            text_path.write_text("\n\n".join(block["text"] for block in blocks) + "\n", encoding="utf-8")
            page = {"page_number": 1, "text_file": text_path.relative_to(output).as_posix(), "blocks": blocks}
            document = {"id": name, "file": pdf.relative_to(output).as_posix(), "category": f"{category}_{'photo' if photo else 'digital'}",
                        "source_group": base, "annotation_status": "upstream_pending_transcription_review", "review_flags": issues,
                        "pages": [page]}
            documents.append(document)
            image_documents.append({**document, "file": target.relative_to(output).as_posix()})
            inventory.append({"id": name, "source_group": base, "category": category, "capture": "photo" if photo else "digital",
                "filename": filename, "image_url": url, "image_sha256": sha256(target), "pdf_sha256": sha256(pdf),
                "truth_sha256": sha256(text_path), "source_dimensions": list(image.size),
                "text_chars": len(text_path.read_text(encoding="utf-8")), "review_flags": issues,
                "transcription_review": "pending"})
            print(f"Imported {len(documents)}/20: {name}", flush=True)
    source = {"repository": REPOSITORY, "revision": revision, "metadata_sha256": sha256(metadata),
        "dataset_url": f"https://huggingface.co/datasets/{REPOSITORY}", "license_declared_by_source": "apache-2.0",
        "selection": {"seed": seed, "per_category": 5, "distinct_source_pages": 20,
                      "digital": 10, "photo": 10, "policy": "sha256-stratified-v1; no OCR score used in selection"},
        "annotation_policy": "source text, then latex/html; missing header/footer order uses canonical vertical position; photo bbox null",
        "pdf_policy": "Lossless RGB image wrapper at 144 DPI, no text layer, not original digital PDF.",
        "review_status": "upstream_annotations_imported; human transcription review pending", "samples": inventory}
    (output / "source/selected_annotations.json").write_text(json.dumps(selected, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "source/provenance.json").write_text(json.dumps(source, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest = {"version": VERSION, "dataset_id": "mdpbench-vi20-v1", "synthetic": False,
        "source": {"repository": REPOSITORY, "revision": revision, "provenance_file": "source/provenance.json"},
        "ground_truth_status": "upstream_pending_transcription_review", "documents": documents}
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (output / "manifest-images.json").write_text(json.dumps({**manifest, "dataset_id": "mdpbench-vi20-images-v1", "documents": image_documents}, ensure_ascii=False, indent=2), encoding="utf-8")
    dataset = load_dataset(output / "manifest.json")
    load_dataset(output / "manifest-images.json")
    summary = {"documents": len(dataset.samples), "unique_source_groups": len({item["source_group"] for item in inventory}),
               "categories": dict(Counter(item["category"] for item in inventory)),
               "captures": dict(Counter(item["capture"] for item in inventory)), "revision": revision,
               "ground_truth_status": manifest["ground_truth_status"]}
    (output / "import-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    audit_pilot(output)
    return summary
