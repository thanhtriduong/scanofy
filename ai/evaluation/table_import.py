"""Read explicit HTML cell structure; never infer a grid from OCR lines."""
from html.parser import HTMLParser
import json
from pathlib import Path
import re

from .tables import validate_grid


class UnsupportedTable(ValueError):
    pass


class GridParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.table_count = 0
        self.in_table = self.in_row = False
        self.row = -1
        self.cell = None
        self.cell_tag = None
        self.parts = []
        self.cells = []
        self.occupied = set()
        self.ignored = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.ignored += 1
            return
        if self.ignored:
            return
        if tag == "table":
            if self.in_table or self.table_count:
                raise UnsupportedTable("Expected one non-nested HTML table.")
            self.in_table = True
            self.table_count += 1
        elif tag == "tr" and self.in_table:
            if self.in_row or self.cell is not None:
                raise UnsupportedTable("Unclosed HTML row/cell.")
            self.in_row = True
            self.row += 1
            if self.row >= 200:
                raise UnsupportedTable("Too many HTML rows.")
        elif tag in {"td", "th"} and self.in_table:
            if not self.in_row or self.cell is not None:
                raise UnsupportedTable("Cell must belong to one explicit row.")
            properties = dict(attrs)
            if len(properties) != len(attrs):
                raise UnsupportedTable("Duplicate HTML attributes.")
            spans = []
            for name in ("rowspan", "colspan"):
                value = properties.get(name, "1")
                if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,3}", value) or not 1 <= int(value) <= 200:
                    raise UnsupportedTable("Invalid HTML cell span.")
                spans.append(int(value))
            column = 0
            while (self.row, column) in self.occupied:
                column += 1
            height, width = spans
            region = {(r,c) for r in range(self.row, self.row+height) for c in range(column,column+width)}
            if self.occupied & region or column + width > 200 or len(self.cells) >= 10000:
                raise UnsupportedTable("Invalid overlapping/oversized HTML grid.")
            self.occupied.update(region)
            self.cell = {"row": self.row, "column": column, "rowspan": height, "colspan": width, "text": ""}
            self.cell_tag = tag
            self.parts = []
        elif tag in {"sup", "sub", "math", "img", "svg"} and self.in_table:
            raise UnsupportedTable("Non-plain cell content requires a separate serialization convention.")
        elif tag in {"br", "p", "div"} and self.cell is not None:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self.ignored:
            self.ignored -= 1
            return
        if self.ignored:
            return
        if tag in {"td", "th"} and self.in_table:
            if self.cell is None or self.cell_tag != tag:
                raise UnsupportedTable("Unexpected HTML cell close.")
            self.cell["text"] = "".join(self.parts).strip()
            self.cells.append(self.cell)
            self.cell = None
            self.cell_tag = None
        elif tag == "tr" and self.in_table:
            if not self.in_row or self.cell is not None:
                raise UnsupportedTable("Unexpected/unclosed HTML row.")
            self.in_row = False
        elif tag == "table":
            if not self.in_table or self.in_row or self.cell is not None:
                raise UnsupportedTable("Unexpected/unclosed HTML table.")
            self.in_table = False
        elif tag in {"p", "div"} and self.cell is not None:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.in_table and self.cell is None and not self.ignored and data.strip():
            raise UnsupportedTable("Visible text outside cells needs separate registration, not silent removal.")
        if self.cell is not None and not self.ignored:
            if sum(map(len, self.parts)) + len(data) > 4096:
                raise UnsupportedTable("Cell text exceeds limit.")
            self.parts.append(data)


def html_grid(html, *, document_id, page_number, table_id):
    if not isinstance(html, str) or len(html) > 2_000_000:
        raise UnsupportedTable("HTML must be a bounded string.")
    parser = GridParser()
    parser.feed(html)
    parser.close()
    if parser.table_count != 1 or parser.in_table or parser.in_row or parser.cell is not None or parser.ignored:
        raise UnsupportedTable("Incomplete HTML table.")
    columns = max((c["column"]+c["colspan"] for c in parser.cells), default=0)
    table = {"document_id":document_id,"page_number":page_number,"table_id":table_id,
        "rows":parser.row+1,"columns":columns,"cells":parser.cells}
    try:
        return validate_grid(table)
    except ValueError as exc:
        raise UnsupportedTable(str(exc)) from exc


def mineru_table(raw, *, document_id, page_number, table_id):
    """Single-reference-table scope; ambiguous multi-table pages need registration."""
    if not isinstance(raw, dict) or raw.get("schema") != "docvortex.middle" or raw.get("schema_version") != "2.0":
        raise UnsupportedTable("Unsupported MinerU raw schema.")
    pages = raw.get("pages")
    if not isinstance(pages, list):
        raise UnsupportedTable("MinerU pages missing.")
    matches = [p for p in pages if isinstance(p, dict) and p.get("page_idx") == page_number-1]
    if len(matches) != 1 or not isinstance(matches[0].get("blocks"),list):
        raise UnsupportedTable("MinerU source page missing or duplicate.")
    blocks = matches[0]["blocks"]
    if any(not isinstance(b,dict) for b in blocks):
        raise UnsupportedTable("Invalid MinerU block.")
    tables = [(i,b) for i,b in enumerate(blocks) if b.get("type") == "table"]
    if not tables:
        return [], {"registration":"single_table_scope","detected_table_blocks":0}
    if len(tables) != 1:
        raise UnsupportedTable("Multiple detected tables require explicit region registration; none discarded.")
    index, block = tables[0]
    content = block.get("content")
    if not isinstance(content,list):
        raise UnsupportedTable("Table block has no explicit HTML content.")
    html = [c["content"] for c in content if isinstance(c,dict) and isinstance(c.get("content"),str)
            and re.search(r"<table(?:\s|>)",c["content"],re.I)]
    if len(html) != 1:
        raise UnsupportedTable("Expected exactly one HTML grid in table block.")
    grid = html_grid(html[0],document_id=document_id,page_number=page_number,table_id=table_id)
    return [grid], {"registration":"single_table_scope","detected_table_blocks":1,
        "raw_block_position":index,"raw_block_bbox":block.get("bbox")}


def paddle_table(raw, *, document_id, page_number, table_id):
    if not isinstance(raw,dict) or raw.get("schema")!="scanofy.paddle-table.v1" or raw.get("engine")!="paddleocr":
        raise UnsupportedTable("Unsupported PaddleOCR table schema.")
    pages=raw.get("pages")
    if not isinstance(pages,list):
        raise UnsupportedTable("PaddleOCR table pages missing.")
    matches=[p for p in pages if isinstance(p,dict) and p.get("page_number")==page_number]
    if len(matches)!=1 or not isinstance(matches[0].get("result"),dict):
        raise UnsupportedTable("PaddleOCR source page missing or duplicate.")
    tables=matches[0]["result"].get("table_res_list")
    if not isinstance(tables,list):
        raise UnsupportedTable("Native table result list missing.")
    if not tables:
        return [],{"registration":"single_table_scope","detected_table_blocks":0}
    if len(tables)!=1:
        raise UnsupportedTable("Multiple PaddleOCR tables require explicit region registration; none discarded.")
    if not isinstance(tables[0],dict) or not isinstance(tables[0].get("pred_html"),str):
        raise UnsupportedTable("Native table HTML missing; OCR lines are not a cell grid.")
    grid=html_grid(tables[0]["pred_html"],document_id=document_id,page_number=page_number,table_id=table_id)
    return [grid],{"registration":"single_table_scope","detected_table_blocks":1,
        "raw_table_position":0,"raw_table_bbox":tables[0].get("table_box")}


def import_mineru_files(reference_path, raw_paths, output):
    return _import_files(reference_path,raw_paths,output,"mineru")


def import_paddle_files(reference_path, raw_paths, output):
    return _import_files(reference_path,raw_paths,output,"paddleocr")


class LayoutTables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.tables=[]
        self.parts=None
        self.has_layout=False
        self.has_table_label=False

    def handle_starttag(self,tag,attrs):
        if tag in {"div","p","h1","h2"}:
            self.has_layout=True
        if tag=="div" and (dict(attrs).get("data-label") or "").strip().casefold()=="table":
            self.has_table_label=True
        if tag=="table":
            if self.parts is not None:
                raise UnsupportedTable("Nested Chandra tables require separate handling.")
            self.parts=[]
        if self.parts is not None:
            self.parts.append(self.get_starttag_text())

    def handle_endtag(self,tag):
        if self.parts is not None:
            self.parts.append('</'+tag+'>')
            if tag=="table":
                self.tables.append(''.join(self.parts))
                self.parts=None

    def handle_data(self,data):
        if self.parts is not None:
            self.parts.append(data)

    def handle_entityref(self,name):
        self.handle_data('&'+name+';')

    def handle_charref(self,name):
        self.handle_data('&#'+name+';')


def chandra_table(raw, *, document_id, page_number, table_id):
    if not isinstance(raw,dict) or raw.get("schema")!="scanofy.vision.v1" or raw.get("engine")!="chandra":
        raise UnsupportedTable("Unsupported Chandra raw schema.")
    pages=raw.get("pages")
    if not isinstance(pages,list):
        raise UnsupportedTable("Chandra pages missing.")
    matches=[p for p in pages if isinstance(p,dict) and p.get("page_number")==page_number]
    if len(matches)!=1 or not isinstance(matches[0].get("response_text"),str):
        raise UnsupportedTable("Chandra complete response missing or duplicate.")
    text=matches[0]["response_text"]
    if len(text)>2_000_000:
        raise UnsupportedTable("Chandra HTML exceeds bound.")
    parser=LayoutTables()
    parser.feed(text)
    parser.close()
    if parser.parts is not None:
        raise UnsupportedTable("Incomplete Chandra table markup.")
    if not parser.tables:
        if parser.has_layout and not parser.has_table_label:
            return [],{"registration":"single_table_scope","detected_table_blocks":0}
        raise UnsupportedTable("No explicit native HTML grid; no cells inferred from prose.")
    if len(parser.tables)!=1:
        raise UnsupportedTable("Multiple Chandra tables require region registration; none discarded.")
    grid=html_grid(parser.tables[0],document_id=document_id,page_number=page_number,table_id=table_id)
    return [grid],{"registration":"single_table_scope","detected_table_blocks":1,"raw_html_table_position":0}


def import_chandra_files(reference_path, raw_paths, output):
    return _import_files(reference_path,raw_paths,output,"chandra")


def _import_files(reference_path, raw_paths, output, engine):
    """Bind saved raw output to sources using the adapter's captured fingerprint."""
    from .dataset import sha256
    from .tables import load_reference
    from .table_comparison import compare_files, ENGINES
    reference = load_reference(reference_path)
    sources = {}
    bindings = {}
    for table in reference["tables"]:
        digest = table["source_sha256"]
        if digest in sources:
            raise ValueError("Importer currently requires one reference table per distinct source PDF.")
        sources[digest] = table
        bindings[table["document_id"]] = digest
    tables, observations, seen = [], [], set()
    status = "completed"
    for path in raw_paths:
        raw = json.loads(path.read_text(encoding="utf-8"))
        metadata = raw.get("_scanofy") if isinstance(raw, dict) and engine in ("mineru","chandra") else None
        if engine=="chandra" and isinstance(raw,dict):
            details=raw.get("metadata")
            if not isinstance(details,dict) or details.get("model")!="chandra-ocr-2-q4-k-m":
                raise ValueError("This Chandra importer variant requires the explicit Q4 served-model alias.")
        if isinstance(raw,dict) and engine=="paddleocr":
            details=raw.get("metadata")
            if not isinstance(details,dict) or not isinstance(details.get("packages"),dict):
                raise ValueError("PaddleOCR raw metadata/packages missing.")
            metadata={"source_engine":raw.get("engine"),"source_sha256":raw.get("source_sha256"),
                "source_version":details["packages"].get("paddleocr")}
        if not isinstance(metadata, dict) or metadata.get("source_engine") != engine:
            raise ValueError("Raw file lacks captured engine/input provenance.")
        digest = metadata.get("source_sha256")
        if not isinstance(digest,str) or digest not in sources or digest in seen:
            raise ValueError("Raw source fingerprint missing, duplicated or outside reference scope.")
        seen.add(digest)
        table = sources[digest]
        observation = {"document_id":table["document_id"],"raw_file":path.resolve().as_posix(),
            "raw_sha256":sha256(path),"source_sha256":digest,"source_version":metadata.get("source_version")}
        try:
            converter={"mineru":mineru_table,"paddleocr":paddle_table,"chandra":chandra_table}[engine]
            grids, registration = converter(raw,document_id=table["document_id"],
                page_number=table["page_number"],table_id=table["table_id"])
            tables.extend(grids)
            observation.update(converted=True,registration=registration)
        except UnsupportedTable as exc:
            status = "unsupported_structure"
            observation.update(converted=False,reason=str(exc))
        observations.append(observation)
    if seen != set(sources):
        raise ValueError("Supply raw output for every reference source; omitted files are not detection misses.")
    output.mkdir(parents=True,exist_ok=False)
    (output/"import-report.json").write_bytes(json.dumps({"status":status,"observations":observations,
        "reference_sha256":sha256(reference_path),"converter_sha256":sha256(Path(__file__))},ensure_ascii=False,indent=2).encode())
    entry = {"engine":engine,"status":status}
    if status == "completed":
        prediction_path = output/"predictions.json"
        variant={"mineru":"mineru_html_v1","paddleocr":"paddleocr_table_v1","chandra":"chandra_ocr2_q4_k_m_cpu"}[engine]
        prediction_path.write_bytes(json.dumps({"version":"scanofy.table-predictions.v1","engine":engine,
            "variant":variant,"tables":tables},ensure_ascii=False,indent=2).encode())
        entry.update(predictions_file=prediction_path.name,predictions_sha256=sha256(prediction_path),source_bindings=bindings)
    else:
        entry["reason"] = "Raw evidence cannot be converted without unsupported structure or ambiguous registration; inspect import-report.json."
    ledger = {"version":"scanofy.table-runs.v1","run_kind":"recorded","reference_sha256":sha256(reference_path),
        "engines":[entry]+[{"engine":other,"status":"not_run","reason":"No structured-table trial supplied on this scope."}
                          for other in ENGINES if other!=engine]}
    ledger_path = output/"runs.json"
    ledger_path.write_bytes(json.dumps(ledger,ensure_ascii=False,indent=2).encode())
    return compare_files(reference_path,ledger_path,output/"comparison")
