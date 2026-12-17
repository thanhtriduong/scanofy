"""Bounded downloads of explicitly selected public research PDFs; no account/browser state."""
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
import ssl
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

from .data import digest, file_hash, identifier, read, write


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pdfs = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "meta" and attributes.get("name", "").lower() == "citation_pdf_url":
            self.pdfs.insert(0, attributes.get("content", ""))
        if tag in {"a", "iframe", "embed"}:
            value = attributes.get("href") or attributes.get("src") or ""
            if ".pdf" in value.lower() or "/article/download/" in value:
                self.pdfs.append(value)


def fetch(selection, output):
    selection, output = Path(selection), Path(output)
    spec = read(selection)
    output.mkdir(parents=True, exist_ok=True)
    ledger = output / "fetch-ledger.json"
    if ledger.exists():
        previous_ledger = read(ledger)
        write(output / f"fetch-history-{digest(previous_ledger)[:12]}.json", previous_ledger)
    try:
        import certifi
        tls_context = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        tls_context = ssl.create_default_context()
    records = []
    for item in spec["sources"]:
        identifier(item["source_id"])
        target = output / f"{item['source_id']}.pdf"
        url = item["url"]
        if urlparse(url).scheme != "https":
            raise ValueError("Only explicit HTTPS public source URLs are supported")
        try:
            if target.exists():
                if not target.read_bytes().startswith(b"%PDF-"):
                    raise ValueError("Existing target is not a PDF")
                previous = read(output / f"{item['source_id']}.source.json")
                if previous["url"] != item["url"] or previous["sha256"] != file_hash(target):
                    raise ValueError("Cached source URL/hash mismatch")
                record = {**previous, **item, "status": "cached", "file": str(target.resolve()), "sha256": file_hash(target)}
            else:
                visited = set()
                for _ in range(3):
                    if url in visited:
                        raise ValueError("PDF resolution loop")
                    visited.add(url)
                    request = Request(url, headers={"User-Agent": "Scanofy-Research/2.0 (public document retrieval)"})
                    with urlopen(request, timeout=45, context=tls_context) as response:
                        if urlparse(response.url).scheme != "https":
                            raise ValueError("Refuse insecure redirect")
                        data = response.read(40 * 1024 * 1024 + 1)
                        resolved = response.url
                    if len(data) > 40 * 1024 * 1024:
                        raise ValueError("Source exceeds 40 MiB budget")
                    if data.startswith(b"%PDF-"):
                        target.write_bytes(data)
                        record = {**item, "status": "downloaded", "resolved_url": resolved,
                                  "utc_retrieved": datetime.now(timezone.utc).isoformat(),
                                  "file": str(target.resolve()), "sha256": file_hash(target)}
                        break
                    parser = Links()
                    parser.feed(data.decode("utf-8", errors="replace"))
                    options = [urljoin(resolved, value) for value in parser.pdfs]
                    options = [value for value in options if urlparse(value).scheme == "https" and value not in visited]
                    if not options:
                        raise ValueError("No public PDF link found; do not bypass access controls")
                    url = options[0]
                else:
                    raise ValueError("PDF resolution depth exceeded")
            write(output / f"{item['source_id']}.source.json", record)
        except Exception as error:
            record = {**item, "status": "failed", "error_type": type(error).__name__, "error": str(error)}
        records.append(record)
        write(output / "fetch-ledger.json", records)
        print(item["source_id"], record["status"], flush=True)
    return records
