"""Source PDF text-line evidence for annotation, independent of OCR engine outputs."""
from pathlib import Path

from .data import file_hash, read, write


def extract_source_lines(pdf):
    import pypdfium2 as pdfium
    document = pdfium.PdfDocument(str(pdf))
    rows = []
    try:
        for number in range(len(document)):
            page = document[number]
            width, height = page.get_size()
            textpage = page.get_textpage()
            buffer, boxes = [], []
            line_number = 0
            def flush():
                nonlocal line_number
                text = "".join(buffer).strip()
                if text and boxes:
                    line_number += 1
                    rows.append(dict(id=f"p{number + 1}l{line_number:03d}", page=number + 1, text=text,
                        bbox=[max(0, min(b[0] for b in boxes) / width),
                              max(0, 1 - max(b[3] for b in boxes) / height),
                              min(1, max(b[2] for b in boxes) / width),
                              min(1, 1 - min(b[1] for b in boxes) / height)]))
                buffer.clear()
                boxes.clear()
            for i in range(textpage.count_chars()):
                char = textpage.get_text_range(i, 1)
                if char in {"\r", "\n"}:
                    flush()
                    continue
                buffer.append(char)
                if char.strip():
                    try:
                        box = textpage.get_charbox(i)
                        if box[2] > box[0] and box[3] > box[1]:
                            boxes.append(box)
                    except Exception:
                        pass  # Evidence absent: do not invent source coordinates.
            flush()
            textpage.close()
            page.close()
    finally:
        document.close()
    return dict(source_sha256=file_hash(pdf), evidence="embedded_source_pdf_text_not_OCR_ground_truth", lines=rows)


def export(root):
    root = Path(root)
    result = []
    for source in read(root / "manifest.json")["sources"]:
        evidence = extract_source_lines(root / source["file"])
        write(root / "evidence" / f"{source['source_id']}.source-lines.json", evidence)
        target = root / "evidence" / f"{source['source_id']}.lines.tsv"
        target.write_text("\n".join(f"{r['id']}\t{r['text']}" for r in evidence["lines"]), encoding="utf-8")
        result.append(dict(source=source["source_id"], lines=len(evidence["lines"])))
    return result


if __name__ == "__main__":
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(json.dumps(export(parser.parse_args().root)))
