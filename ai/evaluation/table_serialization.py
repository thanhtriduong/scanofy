"""Conservative literal pipe-table conversion; no GT, Markdown renderer or inference."""
import re

from .table_import import UnsupportedTable
from .tables import validate_grid

VINTERN_REVISION = "ec2e328c74b76d17e8ba6abbc1a4308d0a07962b"


def _pipe_row(line):
    line = line.strip()
    if not line.startswith("|") or not line.endswith("|"):
        raise UnsupportedTable("Literal Markdown rows need explicit leading/trailing pipes.")
    cells, parts = [], []
    body = line[1:-1]
    i = 0
    while i < len(body):
        char = body[i]
        if char == "\\" and i + 1 < len(body) and body[i+1] in ("|", "\\"):
            parts.append(body[i+1])
            i += 2
            continue
        if char == "|":
            cells.append("".join(parts).strip())
            parts = []
        else:
            parts.append(char)
        i += 1
    # A final escaped pipe is content, not an outer delimiter.
    trailing_slashes = len(line[:-1]) - len(line[:-1].rstrip("\\"))
    if trailing_slashes % 2:
        raise UnsupportedTable("Markdown row has no unescaped trailing delimiter.")
    cells.append("".join(parts).strip())
    if len(cells) > 200 or any(len(cell) > 4096 for cell in cells):
        raise UnsupportedTable("Markdown cell/column limits exceeded.")
    if any("`" in cell or re.search(r"</?[a-zA-Z]", cell) for cell in cells):
        raise UnsupportedTable("Inline code/HTML needs a separate Markdown serialization convention.")
    return cells


def _separator(cells):
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells)


def markdown_grid(markup, *, document_id, page_number, table_id):
    if not isinstance(markup, str) or len(markup) > 2_000_000:
        raise UnsupportedTable("Markdown must be a bounded string.")
    lines = markup.strip().splitlines()
    if not 2 <= len(lines) <= 201:
        raise UnsupportedTable("Markdown requires one header/separator and at most 200 rows.")
    rows = [_pipe_row(line) for line in lines]
    columns = len(rows[0])
    if not _separator(rows[1]) or any(len(row) != columns for row in rows):
        raise UnsupportedTable("Markdown table needs a rectangular explicit header/separator/grid.")
    rows.pop(1)
    if any(_separator(row) for row in rows):
        raise UnsupportedTable("Multiple separators cannot be silently merged into one table.")
    if len(rows) * columns > 10000:
        raise UnsupportedTable("Markdown grid exceeds 10000 cells.")
    table = dict(document_id=document_id, page_number=page_number, table_id=table_id, rows=len(rows), columns=columns,
        cells=[dict(row=r, column=c, rowspan=1, colspan=1, text=text)
               for r, row in enumerate(rows) for c, text in enumerate(row)])
    try:
        return validate_grid(table)
    except ValueError as exc:
        raise UnsupportedTable(str(exc)) from exc


def markdown_candidates(text):
    if not isinstance(text, str) or len(text) > 2_000_000:
        raise UnsupportedTable("Markdown response must be a bounded string.")
    candidates, group = [], []
    fence = None
    start_line = None
    def finish():
        if group:
            markup = "\n".join(group)
            markdown_grid(markup, document_id="unregistered", page_number=1, table_id="native")
            candidates.append((markup, {"raw_markdown_start_line":start_line, "native_format":"markdown_pipe_literal_v1"}))
            group.clear()
            if len(candidates) > 100:
                raise UnsupportedTable("At most 100 Markdown tables per page.")
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        marker = re.match(r"(`{3,}|~{3,})", stripped)
        if marker:
            finish()
            token = marker.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
            continue
        if fence is not None:
            if stripped.startswith("|"):
                raise UnsupportedTable("Pipe tables inside code fences require separate handling.")
            continue
        if stripped.startswith("|"):
            if not group:
                start_line = number
            group.append(line)
            if len(group) > 201:
                raise UnsupportedTable("Too many Markdown rows.")
        else:
            finish()
            if "|" in stripped and re.fullmatch(r"[\s|:\-]+", stripped) and "---" in stripped:
                raise UnsupportedTable("Borderless pipe syntax is outside the explicit-pipe convention.")
    finish()
    return candidates


def validate_vintern_raw(raw):
    if not isinstance(raw, dict) or raw.get("schema") != "scanofy.vision.v1" or raw.get("engine") != "vintern":
        raise UnsupportedTable("Unsupported Vintern raw schema.")
    metadata = raw.get("metadata")
    if not isinstance(metadata, dict) or metadata.get("model_revision") != VINTERN_REVISION or metadata.get("model") != "vintern":
        raise UnsupportedTable("Vintern Markdown variant requires the pinned revision/model alias.")


def vintern_candidates(raw, page_number):
    validate_vintern_raw(raw)
    pages = raw.get("pages")
    if not isinstance(pages, list):
        raise UnsupportedTable("Vintern pages missing.")
    matches = [p for p in pages if isinstance(p, dict) and p.get("page_number") == page_number]
    if len(matches) != 1 or not isinstance(matches[0].get("response_text"), str):
        raise UnsupportedTable("Vintern complete native page missing or duplicate.")
    if matches[0].get("finish_reason") not in (None, "stop"):
        raise UnsupportedTable("Incomplete Vintern response is not a table prediction.")
    candidates = markdown_candidates(matches[0]["response_text"])
    if not candidates:
        raise UnsupportedTable("No explicit supported Markdown grid; do not infer cells from prose.")
    return candidates
