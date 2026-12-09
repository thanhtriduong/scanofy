"""Read explicit HTML cell structure; never infer a grid from OCR lines."""
from html.parser import HTMLParser
import json
from pathlib import Path
import re

from .tables import validate_grid


class UnsupportedTable(ValueError):
    pass


class GridParser(HTMLParser):
    def __init__(self, allow_images=False):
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
        self.allow_images = allow_images
        self.images = []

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
        elif tag == "img" and self.in_table and self.allow_images:
            if self.cell is None or len(self.images) >= 10000:
                raise UnsupportedTable("Image must belong to a cell and fit image-count limits.")
            properties = dict(attrs)
            if len(properties) != len(attrs) or any(v is not None and len(v) > 4096 for _, v in attrs):
                raise UnsupportedTable("Invalid or oversized image attributes.")
            self.parts.append("\ufffc")
            self.images.append({"row":self.cell["row"], "column":self.cell["column"],
                                "src":properties.get("src"), "alt":properties.get("alt")})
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


def html_grid(html, *, document_id, page_number, table_id, allow_images=False):
    if not isinstance(html, str) or len(html) > 2_000_000:
        raise UnsupportedTable("HTML must be a bounded string.")
    parser = GridParser(allow_images=allow_images)
    parser.feed(html)
    parser.close()
    if parser.table_count != 1 or parser.in_table or parser.in_row or parser.cell is not None or parser.ignored:
        raise UnsupportedTable("Incomplete HTML table.")
    columns = max((c["column"]+c["colspan"] for c in parser.cells), default=0)
    table = {"document_id":document_id,"page_number":page_number,"table_id":table_id,
        "rows":parser.row+1,"columns":columns,"cells":parser.cells}
    if allow_images:
        table["cell_images"] = parser.images
    try:
        return validate_grid(table)
    except ValueError as exc:
        raise UnsupportedTable(str(exc)) from exc


def _mineru_candidates(raw, page_number, single=False):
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
    _candidate_count(tables, single)
    candidates = []
    for index, block in tables:
        content = block.get("content")
        if not isinstance(content,list):
            raise UnsupportedTable("Table block has no explicit HTML content.")
        html = [c["content"] for c in content if isinstance(c,dict) and isinstance(c.get("content"),str)
                and re.search(r"<table(?:\s|>)",c["content"],re.I)]
        if len(html) != 1:
            raise UnsupportedTable("Expected exactly one HTML grid in table block.")
        candidates.append((html[0], {"raw_block_position":index,"raw_block_bbox":block.get("bbox")}))
    return candidates


def _paddle_candidates(raw, page_number, single=False):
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
    _candidate_count(tables, single)
    candidates = []
    for index, table in enumerate(tables):
        if not isinstance(table,dict) or not isinstance(table.get("pred_html"),str):
            raise UnsupportedTable("Native table HTML missing; OCR lines are not a cell grid.")
        candidates.append((table["pred_html"], {"raw_table_position":index,"raw_table_bbox":table.get("table_box")}))
    return candidates


def _single_table(raw, engine, document_id, page_number, table_id):
    candidates = _candidates(raw, engine, page_number, single=True)
    if len(candidates) > 1:
        raise UnsupportedTable("Multiple detected tables require explicit region registration; none discarded.")
    observation = {"registration":"single_table_scope", "detected_table_blocks":len(candidates)}
    if not candidates:
        return [], observation
    html, native = candidates[0]
    observation.update(native)
    return [html_grid(html, document_id=document_id, page_number=page_number, table_id=table_id)], observation


def mineru_table(raw, *, document_id, page_number, table_id):
    return _single_table(raw, "mineru", document_id, page_number, table_id)


def paddle_table(raw, *, document_id, page_number, table_id):
    return _single_table(raw, "paddleocr", document_id, page_number, table_id)


def import_mineru_files(reference_path, raw_paths, output, registration_path=None, serialization="plain-html-v1"):
    return _import_files(reference_path,raw_paths,output,"mineru",registration_path,serialization)


def import_paddle_files(reference_path, raw_paths, output, registration_path=None, serialization="plain-html-v1"):
    return _import_files(reference_path,raw_paths,output,"paddleocr",registration_path,serialization)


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


def _chandra_candidates(raw, page_number, single=False):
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
            return []
        raise UnsupportedTable("No explicit native HTML grid; no cells inferred from prose.")
    _candidate_count(parser.tables, single)
    return [(html, {"raw_html_table_position":index}) for index, html in enumerate(parser.tables)]


def chandra_table(raw, *, document_id, page_number, table_id):
    return _single_table(raw, "chandra", document_id, page_number, table_id)


def _candidate_count(tables, single):
    if single and len(tables) > 1:
        raise UnsupportedTable("Multiple detected tables require explicit region registration; none discarded.")
    if len(tables) > 100:
        raise UnsupportedTable("At most 100 native tables per registered page.")


def _candidates(raw, engine, page_number, single=False):
    if engine == "vintern":
        from .table_serialization import vintern_candidates
        return vintern_candidates(raw, page_number)
    return {"mineru":_mineru_candidates,"paddleocr":_paddle_candidates,"chandra":_chandra_candidates}[engine](raw, page_number, single)


def import_chandra_files(reference_path, raw_paths, output, registration_path=None, serialization="plain-html-v1"):
    return _import_files(reference_path,raw_paths,output,"chandra",registration_path,serialization)


def import_vintern_files(reference_path, raw_paths, output, registration_path):
    return _import_files(reference_path,raw_paths,output,"vintern",registration_path,"markdown-pipe-literal-v1")


def _load_registration(path, reference_path, engine):
    from .dataset import sha256
    data = json.loads(path.read_text(encoding="utf-8"))
    fields = {"version", "reference_sha256", "engine", "evidence_kind", "review_status", "human_review", "raw_files"}
    if not isinstance(data, dict) or set(data) != fields or data["version"] != "scanofy.table-registration.v1":
        raise ValueError("Unsupported table registration contract.")
    if data["reference_sha256"] != sha256(reference_path) or data["engine"] != engine:
        raise ValueError("Registration reference hash/engine differs.")
    if data["evidence_kind"] not in ("synthetic", "recorded") or data["review_status"] not in ("assistant_visual", "independently_verified") or data["human_review"] not in ("pending", "complete"):
        raise ValueError("Registration requires explicit evidence and review status.")
    entries = data["raw_files"]
    if not isinstance(entries, list) or not 1 <= len(entries) <= 100:
        raise ValueError("Registration requires 1..100 raw files.")
    indexed = {}
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"raw_sha256", "source_sha256", "pages"}:
            raise ValueError("Invalid registration raw-file entry.")
        for field in ("raw_sha256", "source_sha256"):
            if not isinstance(entry[field], str) or not re.fullmatch(r"[0-9a-f]{64}", entry[field]):
                raise ValueError("Registration requires SHA-256 fingerprints.")
        if entry["raw_sha256"] in indexed:
            raise ValueError("Duplicate registered raw fingerprint.")
        if not isinstance(entry["pages"], list) or not 1 <= len(entry["pages"]) <= 100:
            raise ValueError("Registration requires explicit pages.")
        indexed[entry["raw_sha256"]] = entry
    return data, indexed


def _registered_tables(raw, engine, reference_tables, registration, serialization="plain-html-v1"):
    """Exhaustive source-region pairing; no matching by GT text or topology."""
    import hashlib
    from .dataset import identifier
    expected_pages = {}
    for table in reference_tables:
        expected_pages.setdefault(table["page_number"], {})[table["table_id"]] = table
    seen_pages, grids, observations = set(), [], []
    document_id = reference_tables[0]["document_id"]
    for page in registration["pages"]:
        if not isinstance(page, dict) or set(page) != {"page_number", "matches", "missing_reference_table_ids"}:
            raise ValueError("Invalid registration page fields.")
        number = page["page_number"]
        if type(number) is not int or number not in expected_pages or number in seen_pages:
            raise ValueError("Registration pages must cover the reference pages exactly once.")
        seen_pages.add(number)
        matches, missing = page["matches"], page["missing_reference_table_ids"]
        if not isinstance(matches, list) or len(matches) > 100 or not isinstance(missing, list) or len(missing) > 100:
            raise ValueError("Registration matches/missing tables must be bounded lists.")
        targets, positions, assignments = set(), set(), []
        for target in missing:
            identifier(target)
            if target not in expected_pages[number] or target in targets:
                raise ValueError("Missing table IDs must be unique reference IDs.")
            targets.add(target)
        for match in matches:
            if not isinstance(match, dict) or set(match) != {"native_table_index", "reference_table_id", "notes"}:
                raise ValueError("Invalid registered table match.")
            index, target = match["native_table_index"], match["reference_table_id"]
            if type(index) is not int or not 0 <= index < 100 or index in positions:
                raise ValueError("Native table index must be unique, 0-based and bounded.")
            if not isinstance(match["notes"], str) or not match["notes"].strip() or len(match["notes"]) > 1000:
                raise ValueError("Every pairing/extra needs a short visual registration note.")
            positions.add(index)
            if target is not None:
                identifier(target)
                if target not in expected_pages[number] or target in targets:
                    raise ValueError("Matched table IDs must be unique reference IDs, disjoint from missing IDs.")
                targets.add(target)
            else:
                target = f"native-extra-{index:03d}"
                if target in expected_pages[number]:
                    raise ValueError("Generated extra ID conflicts with reference; rename reserved reference ID.")
            assignments.append((index, target, match["notes"]))
        if targets != set(expected_pages[number]):
            raise ValueError("Declare every reference table matched or missing; no silent omissions.")
        candidates = _candidates(raw, engine, number)
        if positions != set(range(len(candidates))):
            raise ValueError("Register every native table exactly once, including extras; indices differ from raw.")
        page_observation = {"page_number":number, "detected_table_blocks":len(candidates),
                            "missing_reference_table_ids":missing, "matches":[]}
        for index, target, notes in sorted(assignments):
            html, native = candidates[index]
            identity = dict(document_id=document_id, page_number=number, table_id=target)
            if engine == "vintern":
                from .table_serialization import markdown_grid
                grids.append(markdown_grid(html, **identity))
            else:
                grids.append(html_grid(html, **identity, allow_images=serialization == "html-image-cells-v1"))
            page_observation["matches"].append({"native_table_index":index, "table_id":target, "notes":notes,
                "native_markdown_sha256" if engine == "vintern" else "native_html_sha256":hashlib.sha256(html.encode("utf-8")).hexdigest(), **native})
        observations.append(page_observation)
    if seen_pages != set(expected_pages):
        raise ValueError("Registration omits a reference page.")
    return grids, {"registration":"explicit_native_index_v1", "pages":observations}


def _import_files(reference_path, raw_paths, output, engine, registration_path=None, serialization="plain-html-v1"):
    """Bind saved raw output to sources using the adapter's captured fingerprint."""
    from .dataset import sha256
    from .tables import load_reference
    from .table_comparison import compare_files, ENGINES
    allowed = ("markdown-pipe-literal-v1",) if engine == "vintern" else ("plain-html-v1", "html-image-cells-v1")
    if serialization not in allowed or (serialization != "plain-html-v1" and registration_path is None):
        raise ValueError("Serialization requires a supported engine and explicit registration.")
    reference = load_reference(reference_path)
    sources = {}
    bindings = {}
    for table in reference["tables"]:
        digest = table["source_sha256"]
        if table["document_id"] in bindings and bindings[table["document_id"]] != digest:
            raise ValueError("Reference document has conflicting source hashes.")
        if digest in sources and (registration_path is None or sources[digest][0]["document_id"] != table["document_id"]):
            raise ValueError("Multiple reference tables per source require explicit registration and a single document ID.")
        sources.setdefault(digest, []).append(table)
        bindings[table["document_id"]] = digest
    registration, registered = _load_registration(registration_path, reference_path, engine) if registration_path else (None, {})
    seen_raw = set()
    tables, observations, seen = [], [], set()
    status = "completed"
    for path in raw_paths:
        raw = json.loads(path.read_text(encoding="utf-8"))
        metadata = raw.get("_scanofy") if isinstance(raw, dict) and engine in ("mineru","chandra","vintern") else None
        if engine == "vintern":
            from .table_serialization import validate_vintern_raw
            validate_vintern_raw(raw)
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
        table = sources[digest][0]
        raw_hash = sha256(path)
        if registration:
            if raw_hash not in registered or registered[raw_hash]["source_sha256"] != digest:
                raise ValueError("Registration raw/source fingerprint differs.")
            seen_raw.add(raw_hash)
        observation = {"document_id":table["document_id"],"raw_file":path.resolve().as_posix(),
            "raw_sha256":raw_hash,"source_sha256":digest,"source_version":metadata.get("source_version")}
        try:
            if registration:
                grids, pairing = _registered_tables(raw,engine,sources[digest],registered[raw_hash],serialization)
            else:
                converter={"mineru":mineru_table,"paddleocr":paddle_table,"chandra":chandra_table}[engine]
                grids, pairing = converter(raw,document_id=table["document_id"],
                    page_number=table["page_number"],table_id=table["table_id"])
            tables.extend(grids)
            observation.update(converted=True,registration=pairing)
        except UnsupportedTable as exc:
            status = "unsupported_structure"
            observation.update(converted=False,reason=str(exc))
        observations.append(observation)
    if seen != set(sources):
        raise ValueError("Supply raw output for every reference source; omitted files are not detection misses.")
    if registration and seen_raw != set(registered):
        raise ValueError("Registration contains raw files outside supplied scope.")
    if len(tables) > 100:
        raise ValueError("Imported prediction exceeds the scoring limit of 100 tables.")
    provenance = {"registration_sha256":sha256(registration_path),
                  "registration_review":{"status":registration["review_status"],"human_review":registration["human_review"]}} if registration else {}
    provenance["serialization"] = serialization
    if engine == "vintern":
        provenance["serialization_source_sha256"] = sha256(Path(__file__).with_name("table_serialization.py"))
    output.mkdir(parents=True,exist_ok=False)
    (output/"import-report.json").write_bytes(json.dumps({"status":status,"observations":observations,
        "reference_sha256":sha256(reference_path),"converter_sha256":sha256(Path(__file__)), **provenance},ensure_ascii=False,indent=2).encode())
    entry = {"engine":engine,"status":status}
    if status == "completed":
        prediction_path = output/"predictions.json"
        variant={"mineru":"mineru_html_v1","paddleocr":"paddleocr_table_v1","chandra":"chandra_ocr2_q4_k_m_cpu", "vintern":"vintern_markdown_pipe_literal_v1"}[engine]
        if serialization == "html-image-cells-v1":
            variant += "_image_cells_v1"
        prediction_path.write_bytes(json.dumps({"version":"scanofy.table-predictions.v1","engine":engine,
            "variant":variant,"tables":tables, **({"serialization":serialization} if serialization != "plain-html-v1" else {})},ensure_ascii=False,indent=2).encode())
        entry.update(predictions_file=prediction_path.name,predictions_sha256=sha256(prediction_path),source_bindings=bindings)
    else:
        entry["reason"] = "Raw evidence cannot be converted without unsupported structure or ambiguous registration; inspect import-report.json."
    ledger = {"version":"scanofy.table-runs.v1","run_kind":registration["evidence_kind"] if registration else "recorded","reference_sha256":sha256(reference_path),
        **provenance,
        "engines":[entry]+[{"engine":other,"status":"not_run","reason":"No structured-table trial supplied on this scope."}
                          for other in ENGINES if other!=engine]}
    ledger_path = output/"runs.json"
    ledger_path.write_bytes(json.dumps(ledger,ensure_ascii=False,indent=2).encode())
    return compare_files(reference_path,ledger_path,output/"comparison")
