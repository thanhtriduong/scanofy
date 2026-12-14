"""Label MinerU blocks with the true heading level from the article HTML, compute features, split by document.

Usage (from ai/, backend venv): python -I -m heading_levels.build DATASET_DIR
Writes blocks.csv (one row per candidate block), split.json, report.json and DATASET.md into DATASET_DIR.

Label: 0 = not a heading, 1 = article title, 2..4 = h2..h4 (h5+ folded into 4). Blocks whose text is a heading glued to
its paragraph are left out (label -1 in report only): their true answer is "split the block", not a level.
"""
import csv
import html as htmllib
import json
import random
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from types import SimpleNamespace

BE = Path(__file__).resolve().parents[2] / "be"
sys.path.insert(0, str(BE))
from app.services import heading_model  # noqa: E402
from app.services.hierarchy import Context, classify, is_mark  # noqa: E402

CANDIDATES = heading_model.CANDIDATES
PATTERNS = [None, "prefix", "roman", "numbered", "letter", "plain", "callout", "closing"]
SPLIT_SEED = 13


def norm(text):
    text = unicodedata.normalize("NFC", text or "").lower()
    text = re.sub(r"\[\s*(?:\d+|sửa|sửa mã nguồn|cần dẫn nguồn)\s*\]", " ", text)
    return " ".join(re.sub(r"[^\w\s]", " ", text).split())


def html_headings(raw, title):
    """Headings in reading order: (level, text). The article title is level 1, h2 is 2, h3 is 3, deeper is 4."""
    body = raw.decode("utf-8")
    body = re.sub(r"<(style|script|sup)\b.*?</\1>", " ", body, flags=re.S | re.I)
    found = [(1, title)]
    for tag, inner in re.findall(r"<h([2-6])\b[^>]*>(.*?)</h\1>", body, flags=re.S | re.I):
        text = " ".join(htmllib.unescape(re.sub(r"<[^>]+>", " ", inner)).split())
        if text:
            found.append((min(int(tag), 4), text))
    return found


def wrap(block, index):
    return SimpleNamespace(**{**block, "id": f"b{index}", "corrected_text": None, "corrected_block_type": None})


def align(blocks, headings):
    """Greedy in-order match of HTML headings to candidate blocks. Returns {block index: level}, merged indexes, stats."""
    labels, merged, pointer, missing = {}, set(), 0, []
    keys = [norm(b.text) for b in blocks]
    for level, text in headings:
        want = norm(text)
        if not want:
            continue
        hit = None
        for i in range(pointer, min(len(blocks), pointer + 80)):
            if blocks[i].block_type not in CANDIDATES or i in labels:
                continue
            got = keys[i]
            if got == want or (abs(len(got) - len(want)) <= max(3, len(want) // 5) and SequenceMatcher(None, got, want).ratio() >= 0.88):
                hit = i; break
            if len(got) > len(want) + 20 and got.startswith(want + " "):
                merged.add(i); hit = i; break
        if hit is None:
            missing.append(text); continue
        if hit not in merged:
            labels[hit] = level
        pointer = hit + 1
    return labels, merged, missing


def features(blocks, pages, labels):
    """The model's features come from the backend (app.services.heading_model), so training and serving read blocks the
    same way. The rule columns are added here: they are the hierarchy-v2 baseline, not model inputs."""
    context = Context(blocks)
    infos = [classify(b, context.banners) for b in blocks]
    layout = heading_model.features(blocks, pages)
    rows = []
    for i, block in enumerate(blocks):
        if i not in layout or is_mark(block):
            continue
        info = infos[i]
        rule = context.rank(block, info) if info else None
        rows.append(dict(idx=i, page=block.page_number, text=" ".join((block.text or "").split())[:200],
                         label=labels.get(i, 0), **layout[i],
                         rule_pattern=PATTERNS.index(info[0]) if info else 0,
                         rule_rank=rule[0] if rule and rule[0] < 99 else (0 if not rule else 9)))
    return rows


def split(manifest):
    """Whole documents per split, every subject in each split: no page of a test article is ever seen in training."""
    rng, out = random.Random(SPLIT_SEED), {"train": [], "val": [], "test": []}
    by_subject = {}
    for doc_id, meta in sorted(manifest.items()):
        by_subject.setdefault(meta["subject"], []).append(doc_id)
    for subject, docs in sorted(by_subject.items()):
        rng.shuffle(docs)
        n_test = max(1, round(len(docs) * 0.15)); n_val = max(1, round(len(docs) * 0.15)) if len(docs) >= 4 else 0
        out["test"] += docs[:n_test]; out["val"] += docs[n_test:n_test + n_val]; out["train"] += docs[n_test + n_val:]
    return out


def main():
    dataset = Path(sys.argv[1]).resolve()
    manifest = json.loads((dataset / "manifest.json").read_text(encoding="utf-8"))
    ready = {d: m for d, m in manifest.items() if (dataset / "docs" / d / "mineru.normalized.json").exists()}
    parts = split(ready)
    which = {doc: name for name, docs in parts.items() for doc in docs}
    report, all_rows = {}, []
    for doc_id, meta in sorted(ready.items()):
        folder = dataset / "docs" / doc_id
        normalized = json.loads((folder / "mineru.normalized.json").read_text(encoding="utf-8"))
        pages = {p["page_number"]: p for p in normalized["pages"]}
        raw = sorted(normalized["blocks"], key=lambda b: (b["page_number"], b["reading_order"]))
        blocks = [wrap(b, i) for i, b in enumerate(raw)]
        headings = html_headings((folder / "source.html").read_bytes(), meta["title"])
        labels, merged, missing = align(blocks, headings)
        # A block that reads exactly like one of the article's headings but was not aligned (a repeated title, a heading
        # the in-order match skipped) is uncertain, not a negative: leave it out rather than teach "this is not a heading".
        heading_keys = {norm(t) for _, t in headings}
        unsure = {i for i, b in enumerate(blocks) if i not in labels and norm(b.text) in heading_keys}
        rows = [r for r in features(blocks, pages, labels) if r["idx"] not in merged | unsure]
        # Headings after the last one found sit on pages cut from the PDF: only gaps before it count as misses.
        found_texts = [norm(blocks[i].text) for i in sorted(labels)]
        reach = max((k for k, (_, t) in enumerate(headings) if norm(t) in found_texts), default=-1)
        missed = [t for _, t in headings[:reach + 1] if t in missing]
        engine_heading = sum(r["block_type"] in (0, 1) for r in rows)
        report[doc_id] = dict(split=which[doc_id], subject=meta["subject"], blocks=len(rows), headings=len(labels),
            merged=len(merged), unsure=len(unsure), missed_in_range=len(missed), missed=missed[:10], engine_said_heading=engine_heading,
            levels={lvl: sum(v == lvl for v in labels.values()) for lvl in (1, 2, 3, 4)})
        for row in rows:
            all_rows.append(dict(doc_id=doc_id, subject=meta["subject"], split=which[doc_id], **row))
    columns = list(all_rows[0].keys())
    with open(dataset / "blocks.csv", "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns); writer.writeheader(); writer.writerows(all_rows)
    (dataset / "split.json").write_text(json.dumps(parts, ensure_ascii=False, indent=1), encoding="utf-8")
    (dataset / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    write_card(dataset, all_rows, report, parts)


def write_card(dataset, rows, report, parts):
    def count(split_name, label=None):
        return sum(r["split"] == split_name and (label is None or r["label"] == label) for r in rows)
    lines = ["# heading-levels-v1", "",
             "Khối MinerU từ bài Wikipedia tiếng Việt (CC BY-SA 4.0), nhãn cấp tiêu đề lấy tự động từ HTML cùng phiên bản.",
             "Chia theo tài liệu (seed %d), mỗi môn có mặt ở mọi tập." % SPLIT_SEED, "",
             "| Tập | Tài liệu | Khối | Không phải tiêu đề | Cấp 1 | Cấp 2 | Cấp 3 | Cấp 4 |", "|---|---|---|---|---|---|---|---|"]
    for name in ("train", "val", "test"):
        lines.append(f"| {name} | {len(parts[name])} | {count(name)} | " + " | ".join(str(count(name, l)) for l in range(5)) + " |")
    found = sum(r["headings"] for r in report.values()); missed = sum(r["missed_in_range"] for r in report.values())
    merged = sum(r["merged"] for r in report.values()); unsure = sum(r["unsure"] for r in report.values())
    engine_ok = sum(1 for r in rows if r["label"] > 0 and r["block_type"] in (0, 1))
    lines += ["", f"- Tiêu đề HTML khớp được: {found}; bỏ sót trong vùng trang đã cắt: {missed}; dính vào đoạn văn (loại khỏi tập): {merged}; trùng chữ tiêu đề nhưng không khớp được (loại): {unsure}.",
              f"- MinerU gắn đúng loại heading/title cho {engine_ok}/{sum(r['label'] > 0 for r in rows)} tiêu đề thật.",
              "- Cột `rule_*` là đầu ra của luật hierarchy-v2, dùng làm đặc trưng và làm baseline.", ""]
    (dataset / "DATASET.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
