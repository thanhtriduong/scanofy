"""Download Vietnamese Wikipedia articles as PDF (what the OCR engine reads) and HTML (where the true heading levels are).

Usage: python -I -m heading_levels.fetch OUT_DIR [--pages 8]   (run from ai/)
Wikipedia text is CC BY-SA 4.0: the dataset stays local and every document keeps its source URL and revision.
"""
import argparse
import io
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from heading_levels.candidates import SUBJECTS

UA = {"User-Agent": "course-project-dataset/1.0 (heading level research)"}
REST = "https://vi.wikipedia.org/api/rest_v1/page"


def get(url, tries=6):
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as response:
                return response.read(), dict(response.headers)
        except urllib.error.HTTPError as error:
            if error.code not in {429, 502, 503} or attempt == tries - 1:
                raise
            time.sleep(6 * (attempt + 1))


def sections(title):
    query = urllib.parse.urlencode({"action": "parse", "page": title, "prop": "sections|revid", "redirects": 1, "format": "json"})
    data = json.loads(get(f"https://vi.wikipedia.org/w/api.php?{query}")[0])
    return data["parse"]


def slug(title):
    import unicodedata
    plain = "".join(c for c in unicodedata.normalize("NFD", title) if not unicodedata.combining(c)).replace("đ", "d").replace("Đ", "D")
    return "-".join("".join(c if c.isalnum() else " " for c in plain.lower()).split())


def first_pages(pdf_bytes, pages):
    import pypdf
    reader, writer = pypdf.PdfReader(io.BytesIO(pdf_bytes)), pypdf.PdfWriter()
    for page in reader.pages[:pages]:
        writer.add_page(page)
    out = io.BytesIO(); writer.write(out)
    return out.getvalue(), len(reader.pages)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--pages", type=int, default=8)
    parser.add_argument("--min-sections", type=int, default=8)
    args = parser.parse_args()
    manifest_path = args.out / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    for subject, titles in SUBJECTS.items():
        for wanted in titles:
            try:
                info = sections(wanted)
            except Exception as error:  # noqa: BLE001 - a missing article is reported, not fatal
                print("skip", wanted, error, file=sys.stderr); continue
            title, revid = info["title"], info["revid"]
            if len(info["sections"]) < args.min_sections:
                print("skip (few sections)", title); continue
            doc_id = slug(title)
            folder = args.out / "docs" / doc_id
            if (folder / "source.pdf").exists() and manifest.get(doc_id, {}).get("revid") == revid:
                continue
            folder.mkdir(parents=True, exist_ok=True)
            # Fetch both at the same revision so the PDF and the heading levels describe the same text.
            path = urllib.parse.quote(title.replace(" ", "_"), safe="")
            html, _ = get(f"{REST}/html/{path}/{revid}")
            pdf, _ = get(f"{REST}/pdf/{path}")
            cut, total = first_pages(pdf, args.pages)
            (folder / "source.html").write_bytes(html)
            (folder / "source.pdf").write_bytes(cut)
            manifest[doc_id] = dict(title=title, subject=subject, revid=revid, pages=min(total, args.pages), total_pages=total,
                url=f"https://vi.wikipedia.org/w/index.php?oldid={revid}", license="CC BY-SA 4.0")
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"{subject:5} {title} ({min(total, args.pages)}/{total} trang)")
            time.sleep(2)


if __name__ == "__main__":
    main()
