"""Deterministic, source-bound document hierarchy. No model calls or source edits."""
import hashlib
import json
import re
import unicodedata
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.chunk import Chunk
from app.models.document import Document
from app.models.document_tree_node import DocumentTreeNode
from app.models.generated_feature import GeneratedFeature
from app.schemas.document import DocumentPreviewResponse
from app.schemas.hierarchy import DocumentTreeRead, TreeNodeRead

VERSION = "hierarchy-v3"
# Named divisions, outermost first. Each kind present in a document takes the next rank, so "Bài" sits under
# "Chủ đề"/"Chương" when the document has them and is the top level when it does not.
# Legal texts add Mục › Tiểu mục › Điều under Chương; textbooks use Chủ đề › Bài.
PREFIX = re.compile(r"^(phần|chủ đề|chương|tiểu mục|mục|bài|điều)\s+(\d{1,3}|[ivxlcdm]+)(?=[\s.:\-]|$)\s*[.:\-]?\s*(.*)$", re.I)
TIERS = {"phần": 0, "chủ đề": 1, "chương": 1, "mục": 2, "bài": 2, "tiểu mục": 3, "điều": 4}
# "Điều 49 của Luật này…" opens many legal sentences: these words head a division only when the engine saw a heading
# or the line is short and the name after the number starts with a capital.
GUARDED = {"mục", "tiểu mục", "điều"}
ROMAN = re.compile(r"^([IVXLC]{1,6})[.)]\s+(\S.*)$")
NUMBERING = re.compile(r"^(\d{1,3}(?:\.\d{1,3}){0,5})[.)]?\s+(.+)$")
LETTER = re.compile(r"^([a-zđ])\)\s+(\S.*)$")
ELIGIBLE = {"heading", "paragraph", "unknown"}
# Box labels that repeat in every lesson of a textbook. They hold content but are not part of the outline:
# they nest under the current section and never cut across it. Matched on the whole line, ignoring accents.
CALLOUTS = re.compile(r"^(?:hoc xong bai nay,? em se|em co biet|ghi nho|mo dau|kham pha|thao luan|cau hoi"
    r"|ket noi voi [a-z ]{2,30}|(?:tu lieu|vi du|luyen tap|van dung|hoat dong|hd|cau hoi)\s*\d{1,3}(?:[.:)]\s*.*)?)$")
# The practice part that closes a lesson sits beside its numbered sections, not inside the last one.
CLOSING = re.compile(r"^(?:luyen tap va van dung|luyen tap|van dung|bai tap|bai tap cuoi (?:chuong|bai)(?: [a-z0-9]+)?|on tap)$")
CALLOUT_RANK = 99
# Front and back matter sits beside the document's top sections wherever it is printed, whatever its size on the page.
FRAME = re.compile(r"^(?:tai lieu tham khao|tham khao|chu thich|ghi chu|xem them|lien ket ngoai|phu luc(?: [a-z0-9]{1,4})?"
    r"|loi cam on|muc luc|loi noi dau|references|bibliography|acknowledge?ments?|appendix(?: [a-z0-9]{1,4})?)$")


def ordered_blocks(preview):
    return [block for _, block in sorted(enumerate(preview.blocks), key=lambda item: (
        item[1].page_number, item[1].reading_order if item[1].reading_order is not None else float("inf"), item[0]))]


def source_fingerprint(preview: DocumentPreviewResponse):
    data = dict(document_id=preview.document.id, filename=preview.document.filename, output_id=preview.parse_run_id,
        blocks=[b.model_dump(include={"id", "page_number", "reading_order", "text", "block_type", "heading_level",
            "corrected_text", "corrected_block_type", "correction_revision", "source_fingerprint"}) for b in ordered_blocks(preview)])
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def effective_text(block):
    return block.corrected_text if block.corrected_text is not None else block.text or ""


def is_mark(block):
    """A few characters with no letter outside a table or formula: a question icon read as "?", a page number, a
    bullet. It stays in the tree as source but is neither structure nor content worth sending to AI."""
    text = "".join(effective_text(block).split())
    kind = block.corrected_block_type or block.block_type
    return bool(text) and len(text) <= 4 and not any(c.isalpha() for c in text) and kind not in {"table", "equation"}


def plain(text):
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c)).replace("đ", "d").replace("Đ", "D").lower()


def kind_of(block):
    kind = block.corrected_block_type or block.block_type
    return "heading" if kind == "title" else kind


def classify(block, banners=frozenset()):
    """What kind of heading a block is, before ranks are known: (pattern, detail, kind) or None. Never reads levels.
    `banners` are header blocks that open a part or topic: a banner printed once, not a running header."""
    kind = kind_of(block)
    text = " ".join(effective_text(block).split())
    if block.id in banners:
        kind = "heading"
    if kind not in ELIGIBLE or not text or len(text) > 200:
        return None
    # Corrections to a non-heading type override the original heading metadata.
    if block.corrected_block_type is not None and kind != "heading":
        return None
    # A heading has words: "?" from a question icon, a stray page number or a bullet is content, never structure.
    if not any(c.isalpha() for c in text):
        return None
    if kind == "heading":
        label = plain(text).strip(" .:?!")
        if CLOSING.match(label):
            return "closing", None, "section"
        if CALLOUTS.match(label):
            return "callout", None, "section"
    prefix = PREFIX.match(text)
    if prefix:
        word, rest = prefix.group(1).lower(), prefix.group(3)
        if word not in GUARDED or kind == "heading" or (len(text) <= 120 and rest[:1].isupper()):
            return "prefix", TIERS[word], "chapter"
    roman = ROMAN.match(text)
    if roman and (kind == "heading" or (len(text) <= 120 and roman.group(2)[0].isupper())):
        return "roman", None, "section"
    numbered = NUMBERING.match(text)
    if numbered:
        parts, rest = numbered.groups()
        if kind == "heading" or ("." in parts and rest[0].isalpha() and rest[0].isupper()):
            return "numbered", parts.count("."), "section"
    # "a)" opens a sub-point only when the engine itself saw a heading: in exams and outlines it is usually an item.
    if kind == "heading" and LETTER.match(text):
        return "letter", None, "section"
    if kind == "heading":
        return "plain", None, "section"
    return None


class Context:
    """Document-wide facts the ranks depend on. With `pages` ({page_number: page}), headings without a number get
    their level from the layout model (heading_model); without, they all sit at the top section rank."""
    def __init__(self, blocks, pages=None):
        # A topic opener printed in the page banner is read as a page header. It counts as a heading only if its text
        # occurs once: running headers repeat on every page and must never become chapters.
        headers = [b for b in blocks if kind_of(b) == "header" and b.corrected_block_type is None]
        seen = [" ".join(effective_text(b).split()).lower() for b in headers]
        self.banners = frozenset(b.id for b, text in zip(headers, seen) if seen.count(text) == 1
            and (m := PREFIX.match(" ".join(effective_text(b).split()))) and TIERS[m.group(1).lower()] < 2 and m.group(3))
        found = [classify(b, self.banners) for b in blocks]
        self.prefixes = sorted({info[1] for info in found if info and info[0] == "prefix"})
        self.roman = any(info and info[0] == "roman" for info in found)
        # Engines such as MinerU give every title the same level. A level that never varies carries no information,
        # so it must not flatten a numbered outline; levels that vary are the engine's own reading and win.
        # Divisions and box labels have their own ranks, and a lesson name is merged into "Bài N": their levels say
        # nothing about the rest, so only the remaining headings decide whether the engine's levels mean anything.
        named = {after.id for before, info, after in zip(blocks, found, blocks[1:])
                 if bare_prefix(before, info) and after.page_number == before.page_number}
        # The document's own title (one "title" block at level 1) says nothing about how its sections nest either.
        levels = [b.heading_level for b, info in zip(blocks, found) if info and info[0] not in {"callout", "closing", "prefix"}
                  and b.id not in named and (b.corrected_block_type or b.block_type) != "title"
                  and kind_of(b) == "heading" and type(b.heading_level) is int and 1 <= b.heading_level <= 6]
        self.engine_levels = not (len(levels) >= 2 and len(set(levels)) == 1)
        self.top = 1 + len(self.prefixes) + int(self.roman)
        # A figure's caption or the text inside a chart read as a heading: an unnumbered heading between "3.1" and
        # "3.2" cannot open a section, or it would swallow 3.2. It stays content of 3.1.
        self.inline = set()
        if not self.engine_levels:
            numbers = [(i, NUMBERING.match(" ".join(effective_text(b).split())).group(1).rstrip(".").split("."))
                       for i, (b, info) in enumerate(zip(blocks, found)) if info and info[0] == "numbered"]
            for (a, before), (z, after) in zip(numbers, numbers[1:]):
                if continues(before, after):
                    self.inline.update(blocks[i].id for i in range(a + 1, z) if found[i] and found[i][0] == "plain")
        # Levels the engine did not give: the layout model places each unnumbered heading. Numbered and named headings
        # keep their rule ranks, and the model's level counts from the top section rank, so it never cuts above a
        # Chương or Bài. A lesson name merged into "Bài N" is not asked about.
        self.learned, self.frame = {}, set()
        if not self.engine_levels and pages is not None:
            from app.services.heading_model import levels
            plain_ones = [i for i, (b, info) in enumerate(zip(blocks, found))
                          if info and info[0] == "plain" and b.id not in self.inline and b.id not in named]
            self.frame = {blocks[i].id for i in plain_ones
                          if FRAME.match(plain(" ".join(effective_text(blocks[i]).split())).strip(" .:"))}
            self.learned = levels(blocks, pages, [i for i in plain_ones if blocks[i].id not in self.frame])
        # References, appendices…: beside the numbered sections, or beside the model's top sections (below a title).
        numbered_outline = any(info and info[0] == "numbered" for info in found)
        inner = [level for level in self.learned.values() if level >= 2]
        self.frame_rank = self.top if numbered_outline or not inner else self.top + min(inner) - 1

    def rank(self, block, info):
        pattern, detail, kind = info
        if pattern == "callout":
            return CALLOUT_RANK, "callout", "section"
        if pattern == "closing":
            return self.top, "closing", "section"
        if pattern == "prefix":
            rank = 1 + self.prefixes.index(detail)
            return rank, "chapter_prefix", "chapter" if rank == 1 else "section"
        if pattern == "roman":
            return 1 + len(self.prefixes), "roman_prefix", "section"
        level = block.heading_level
        if self.engine_levels and kind_of(block) == "heading" and block.block_type in {"heading", "title"} \
                and type(level) is int and 1 <= level <= 6:
            return level, "engine_level", "section"
        if pattern == "numbered":
            return min(6, self.top + detail), "numbered_prefix", "section"
        if pattern == "letter":
            return min(6, self.top + 1), "letter_prefix", "section"
        if block.id in self.frame:
            return self.frame_rank, "heading_without_level", "section"
        if block.id in self.learned:
            return min(6, self.top + self.learned[block.id] - 1), "layout_model", "section"
        return (self.top if not self.engine_levels else 1), "heading_without_level", "section"


def heading(block, chapter_context):
    """The rank of one block on its own. `chapter_context` says the document has chapter-level divisions."""
    info = classify(block)
    if not info:
        return None
    if info[0] == "prefix":
        return 1, "chapter_prefix", "chapter"
    context = Context([])
    context.prefixes = [1] if chapter_context else []
    context.top = 1 + len(context.prefixes)
    return context.rank(block, info)


def numbered_title(title):
    """"Chủ đề 1 LỊCH SỬ" reads as "Chủ đề 1. LỊCH SỬ"."""
    match = PREFIX.match(title)
    if not match or not match.group(3) or title[match.end(2):].lstrip()[:1] in {".", ":", "-"}:
        return title
    return f"{title[:match.start(3)].rstrip()}. {match.group(3)}"


def foreign(block, stack):
    """True when a dotted number does not continue the numbered section it would fall under."""
    lead = NUMBERING.match(" ".join(effective_text(block).split())).group(1).split(".")[0]
    for _, node in reversed(stack):
        if node.heading_basis == "numbered_prefix":
            own = NUMBERING.match(node.title)
            if own and "." not in own.group(1):
                return own.group(1) != lead
    return False


def continues(before, after):
    """"3.2" after "3.1", "3.1" after "3.": the outline goes on without a break."""
    try:
        before, after = [int(x) for x in before], [int(x) for x in after]
    except ValueError:
        return False
    return after == before + [1] or (len(after) == len(before) and after[:-1] == before[:-1] and after[-1] == before[-1] + 1)


def bare_prefix(block, info):
    """"Bài 1" alone on its line: the lesson title is the next heading."""
    match = PREFIX.match(" ".join(effective_text(block).split()))
    return bool(info and info[0] == "prefix" and match and not match.group(3))


def build_nodes(preview: DocumentPreviewResponse):
    fingerprint = source_fingerprint(preview)
    blocks = ordered_blocks(preview)
    if len({b.id for b in blocks}) != len(blocks):
        raise ValueError("Duplicate source block IDs.")
    def node(key, **fields):
        return DocumentTreeNode(id=str(uuid5(NAMESPACE_URL, json.dumps([VERSION, preview.document.id, fingerprint, key]))),
            document_id=preview.document.id, source_output_id=preview.parse_run_id,
            source_fingerprint=fingerprint, builder_version=VERSION, **fields)
    root = node("root", parent_id=None, node_type="document", title=preview.document.filename[:512],
                content=None, page_start=None, page_end=None, block_ids=[], level=0, order_index=0)
    nodes, stack = [root], [(0, root)]
    context = Context(blocks, {page.page_number: page for page in preview.pages})
    labels = {"image":"Hình ảnh", "table":"Bảng", "equation":"Công thức", "header":"Đầu trang", "footer":"Chân trang"}
    merged = set()
    for index, block in enumerate(blocks, 1):
        if block.id in merged:
            continue
        found = classify(block, context.banners)
        if block.id in context.inline:
            found = None
        info = context.rank(block, found) if found else None
        # "Bài 1" followed by its title on the same page becomes one heading: "Bài 1. Hiện thực lịch sử…".
        partner = blocks[index] if index < len(blocks) else None
        if partner is not None and bare_prefix(block, found) and partner.page_number == block.page_number \
                and (classify(partner, context.banners) or (None,))[0] == "plain":
            merged.add(partner.id)
        # "2.1" right after a box label inside section "1." belongs to the box (the box's own points), not to "1.".
        if info and found[0] == "numbered" and found[1] and stack[-1][0] >= CALLOUT_RANK and foreign(block, stack):
            info = (CALLOUT_RANK + 1, info[1], info[2])
        if info:
            rank, basis, kind = info
            while len(stack) > 1 and stack[-1][0] >= rank:
                stack.pop()
            parent = stack[-1][1]
        else:
            rank, basis, kind = None, None, "block"
            parent = stack[-1][1]
        text = effective_text(block)
        title = " ".join(text.split())
        block_ids = [block.id]
        if found and found[0] == "prefix":
            title = numbered_title(title)
        if partner is not None and partner.id in merged:
            title = f"{title.rstrip(' .:')}. {' '.join(effective_text(partner).split())}"
            text = f"{text}\n{effective_text(partner)}"
            block_ids.append(partner.id)
        if not info:
            title = title[:80] or labels.get(block.corrected_block_type or block.block_type, "Khối nội dung")
        current = node(block.id, parent_id=parent.id, node_type=kind, title=title[:512], content=text,
            page_start=block.page_number, page_end=block.page_number, block_ids=block_ids, level=parent.level+1,
            order_index=index, heading_level=rank if rank is None or rank < CALLOUT_RANK else parent.level + 1, heading_basis=basis)
        nodes.append(current)
        if info:
            stack.append((rank, current))
    indexed = {n.id:n for n in nodes}
    for current in reversed(nodes[1:]):
        parent = indexed[current.parent_id]
        parent.page_start = min(parent.page_start, current.page_start) if parent.page_start is not None else current.page_start
        parent.page_end = max(parent.page_end, current.page_end) if parent.page_end is not None else current.page_end
    return nodes


def stored_nodes(db: Session, document_id):
    return list(db.scalars(select(DocumentTreeNode).where(DocumentTreeNode.document_id == document_id)
                           .order_by(DocumentTreeNode.order_index, DocumentTreeNode.id)).all())


def tree_response(preview, nodes):
    fingerprint = source_fingerprint(preview)
    roots = [n for n in nodes if n.parent_id is None and n.node_type == "document"]
    root = roots[0] if len(roots) == 1 else None
    ready = bool(root and root.source_fingerprint == fingerprint and root.builder_version == VERSION
                 and all(n.source_fingerprint == fingerprint and n.builder_version == VERSION for n in nodes))
    warnings = []
    if ready and not any(n.heading_basis for n in nodes):
        warnings.append("no_headings_detected")
    if ready and any(n.heading_basis and n.heading_basis not in {"engine_level", "manual"} for n in nodes):
        warnings.append("heuristic_heading_levels_need_review")
    return DocumentTreeRead(document_id=preview.document.id, status="ready" if ready else "stale" if nodes else "not_built",
        builder_version=VERSION, source_output_id=preview.parse_run_id, source_fingerprint=fingerprint,
        built_source_fingerprint=root.source_fingerprint if root else None, root_id=root.id if ready else None,
        tree_fingerprint=tree_fingerprint(nodes) if ready else None,
        tree_revision=(root.edit_revision or 0) if root else 0,
        has_manual_edits=bool(root and root.edit_revision),
        block_count=len(preview.blocks), heading_count=sum(bool(n.heading_basis) for n in nodes) if ready else 0,
        nodes=[TreeNodeRead.model_validate(n) for n in nodes] if ready else [], warnings=warnings)


def builder_outdated(preview, nodes):
    """Only the builder moved on: same source and no manual edits, so a rebuild discards nothing the user made."""
    tree = tree_response(preview, nodes)
    return tree.status == "stale" and not tree.has_manual_edits and tree.built_source_fingerprint == tree.source_fingerprint \
        and all(n.source_fingerprint == tree.source_fingerprint for n in nodes)


def tree_fingerprint(nodes):
    fields = ("id", "parent_id", "node_type", "title", "content", "page_start", "page_end", "block_ids",
              "level", "order_index", "heading_level", "heading_basis", "source_fingerprint", "builder_version")
    data = [{**{field:getattr(node, field) for field in fields}, "edit_revision":node.edit_revision or 0}
            for node in sorted(nodes, key=lambda n:n.order_index)]
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def has_dependents(db, document_id):
    from app.services.node_chunks import is_managed_chunk
    from app.services.node_summary import is_managed_summary
    from app.services.node_learning import is_managed_learning
    chunks = db.scalars(select(Chunk).join(DocumentTreeNode, Chunk.node_id == DocumentTreeNode.id)
                       .where(DocumentTreeNode.document_id == document_id)).all()
    features = db.scalars(select(GeneratedFeature).join(DocumentTreeNode, GeneratedFeature.node_id == DocumentTreeNode.id)
        .where(DocumentTreeNode.document_id == document_id)).all()
    return any(not is_managed_chunk(row) for row in chunks) or any(
        not (is_managed_summary(db, row) or is_managed_learning(db, row)) for row in features)


def persist_tree(db: Session, preview, discard_manual_edits=False):
    old = stored_nodes(db, preview.document.id)
    current = tree_response(preview, old)
    if current.status == "ready":
        return old
    if current.has_manual_edits and not discard_manual_edits:
        raise ValueError("Manual tree edits would be replaced. Confirm rebuilding from changed source.")
    # Do not silently destroy the source links of future chunks/generated work.
    if has_dependents(db, preview.document.id):
        raise ValueError("Tree has dependent chunks or generated features; rebuilding requires explicit version handling.")
    nodes = build_nodes(preview)
    # Versioned chunks retain immutable source/citation metadata after the live tree is replaced.
    chunks = db.scalars(select(Chunk).join(DocumentTreeNode, Chunk.node_id == DocumentTreeNode.id)
        .where(DocumentTreeNode.document_id == preview.document.id)).all()
    for chunk in chunks:
        chunk.node_id = None
    features = db.scalars(select(GeneratedFeature).join(DocumentTreeNode, GeneratedFeature.node_id == DocumentTreeNode.id)
        .where(DocumentTreeNode.document_id == preview.document.id)).all()
    for feature in features:
        feature.node_id = None
    db.flush()
    db.execute(delete(DocumentTreeNode).where(DocumentTreeNode.document_id == preview.document.id))
    # Parent-first flush works with immediate FK checks on PostgreSQL and SQLite.
    for depth in sorted({row.level for row in nodes}):
        db.add_all([row for row in nodes if row.level == depth])
        db.flush()
    document = db.get(Document, preview.document.id)
    if document is not None:
        db.expire(document, ["tree_nodes"])
    return nodes


def update_node(db: Session, preview, nodes, node_id, title, parent_id):
    indexed = {node.id:node for node in nodes}
    current = indexed[node_id]
    roots = [node for node in nodes if node.parent_id is None]
    if len(roots) != 1:
        raise ValueError("Tree must have one root.")
    root = roots[0]
    children = {}
    for node in nodes:
        children.setdefault(node.parent_id, []).append(node)
    branch = set()
    pending = [current]
    while pending:
        item = pending.pop()
        if item.id in branch:
            raise ValueError("Tree contains a cycle.")
        branch.add(item.id)
        pending.extend(children.get(item.id, []))
    if current.id == root.id:
        if parent_id is not None:
            raise ValueError("Root cannot be moved.")
        parent = None
    else:
        parent = indexed.get(parent_id)
        if parent is None or parent.node_type == "block":
            raise ValueError("Parent must be a chapter, section or document in this tree.")
        if parent.id in branch:
            raise ValueError("Cannot move a node into itself or a descendant.")
    moved = parent_id != current.parent_id
    delta = (parent.level + 1 - current.level) if parent else 0
    for item in nodes:
        if item.id in branch and item.level + delta > (7 if item.node_type == "block" else 6):
            raise ValueError("Tree supports at most six heading levels and one content level.")
    if title == current.title and not moved:
        return nodes
    if has_dependents(db, preview.document.id):
        raise ValueError("Tree has dependent chunks or generated features; editing requires explicit version handling.")
    current.title = title
    current.parent_id = parent_id
    if moved:
        for item in nodes:
            if item.id in branch:
                item.level += delta
                if item.node_type in {"chapter", "section"}:
                    item.heading_level = item.level
                    item.heading_basis = "manual"
    # Recompute parent-first order, preserving existing sibling order rather than OCR text.
    children = {}
    for item in sorted(nodes, key=lambda n:n.order_index):
        children.setdefault(item.parent_id, []).append(item)
    ordered, pending = [], [root]
    while pending:
        item = pending.pop()
        ordered.append(item)
        pending.extend(reversed(children.get(item.id, [])))
    if len(ordered) != len(nodes):
        raise ValueError("Tree contains unreachable nodes.")
    source = {b.id:b.page_number for b in preview.blocks}
    for index, item in enumerate(ordered):
        item.order_index = index
        pages = [source[bid] for bid in item.block_ids or [] if bid in source]
        item.page_start = min(pages) if pages else None
        item.page_end = max(pages) if pages else None
    for item in reversed(ordered[1:]):
        ancestor = indexed[item.parent_id]
        if item.page_start is not None:
            ancestor.page_start = min(ancestor.page_start, item.page_start) if ancestor.page_start is not None else item.page_start
            ancestor.page_end = max(ancestor.page_end, item.page_end) if ancestor.page_end is not None else item.page_end
    root.edit_revision = (root.edit_revision or 0) + 1
    db.flush()
    return ordered


def node_source_blocks(preview, nodes, node_id):
    if not any(node.id == node_id for node in nodes):
        raise KeyError(node_id)
    descendants = {node_id}
    for node in nodes:
        if node.parent_id in descendants:
            descendants.add(node.id)
    source_ids = {bid for node in nodes if node.id in descendants for bid in node.block_ids or []}
    return [block for block in ordered_blocks(preview) if block.id in source_ids]
