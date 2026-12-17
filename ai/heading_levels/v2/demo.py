"""Research demo: ground-truth outline beside B2 (v1 integrated), the v2 candidate and hybrid_r1 for every pilot
source and engine, with links to the source pages. Predictions are out-of-fold (development); nothing is deployed."""
import html
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "be"))

from .alignment import ordered
from .compare import FoldBooster, load_reference, v1_unified
from .data import load_manifest, read
from .final_test import Hybrid
from .pipeline import score_source
from .structure_study import CANDIDATE, node_outcomes


def outline(annotation):
    nodes = [n for n in annotation["nodes"] if n["role"] == "section_heading"]
    order = sorted(nodes, key=lambda n: min(((r["page"], r["bbox"][1]) for r in n.get("regions", [])), default=(0, 0)))
    return "".join(f'<li style="margin-left:{(n["depth"] - 1) * 18}px">{"(ngữ cảnh) " if n.get("context_only") else ""}'
                   f'{html.escape(n["text"][:90])}</li>' for n in order)


def predicted_tree(normalized, sequence, annotation, alignment):
    owner = {b: l["node_id"] for l in alignment["links"] if l["relation"] in {"one_to_one", "split"} for b in l["block_ids"]}
    outcome = node_outcomes(annotation, alignment, sequence)
    text = {b["id"]: " ".join((b.get("text") or "").split()) for b in normalized["blocks"]}
    items, seen = [], set()
    for block, level in sequence:
        if level <= 0:
            continue
        nid = owner.get(block)
        if nid in outcome and nid not in seen:
            seen.add(nid)
            o = outcome[nid]
            mark, cls = ("✓", "ok") if o["parent"] and o["level"] else ("≈ sai cha" if not o["parent"] else "≈ sai cấp", "partial")
        else:
            mark, cls = ("✗ thừa", "bad")
        items.append(f'<li class="{cls}" style="margin-left:{(level - 1) * 18}px"><b>{level}</b> {html.escape(text[block][:90])} '
                     f'<small>{mark}</small></li>')
    missed = [n for n, o in outcome.items() if not o["hit"]]
    nodes = {n["id"]: n for n in annotation["nodes"]}
    if missed:
        items.append('<li class="bad"><small>Bỏ sót: ' + "; ".join(html.escape(nodes[n]["text"][:60]) for n in missed) + "</small></li>")
    return "".join(items)


def build(root, reference, output):
    root, reference, output = Path(root), Path(reference), Path(output)
    protocol, _ = load_reference(reference)
    sources = {s["source_id"]: s for s in load_manifest(root)["sources"]}
    folds = protocol["family_folds"]
    sections = []
    for cohort in sorted(protocol["coverage"], key=lambda c: (sources[c["source_id"]]["domain"], c["source_id"], c["engine"])):
        source = sources[cohort["source_id"]]
        annotation = read(root / source["annotation"])
        normalized = read(root / "runs" / source["source_id"] / cohort["engine"] / cohort["run_id"] / "normalized.json")
        alignment = read(root / "alignments" / source["source_id"] / f"{cohort['run_id']}.json")
        model = FoldBooster(reference / f"fold-{folds[source['family_id']]}" / CANDIDATE)
        order = {b["id"]: i for i, b in enumerate(ordered(normalized))}
        columns = []
        for name, predict in (("B2 v1 tích hợp", lambda n: v1_unified(n, rules_only=False)), ("Candidate v2", model.predict),
                              ("hybrid_r1", Hybrid(model).predict)):
            sequence = sorted(((p["block_id"], p["level"]) for p in predict(normalized)), key=lambda x: order[x[0]])
            score = score_source(annotation, alignment, sequence)
            columns.append(f'<div><h4>{name}</h4><p class="m">F1 {score["f1"]:.2f} · đúng cha '
                           f'{(score["parent_accuracy"] or 0):.2f} · đúng cấp {(score["level_accuracy"] or 0):.2f}</p>'
                           f'<ul>{predicted_tree(normalized, sequence, annotation, alignment)}</ul></div>')
        pages = "".join(f'<a href="{Path(os.path.relpath(root / "review" / source["source_id"] / f"page-{p}.png", output)).as_posix()}">'
                        f'trang {p}</a> ' for p in source["pages"])
        sections.append(f'<section><h3>{html.escape(source["source_id"])} · {cohort["engine"]} '
                        f'<small>({source["domain"]}, fold {folds[source["family_id"]]})</small></h3><p>Trang nguồn: {pages}</p>'
                        f'<div class="cols"><div><h4>Nhãn nguồn (GT)</h4><ul>{outline(annotation)}</ul></div>{"".join(columns)}</div></section>')
    output.mkdir(parents=True, exist_ok=True)
    (output / "index.html").write_text(f'''<!doctype html><html lang="vi"><meta charset="utf-8">
<title>Demo cây heading v2 — development OOF</title><style>body{{font:13px system-ui;margin:20px}}
.cols{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}}ul{{list-style:none;padding:0;margin:0}}li{{margin:2px 0}}
.ok{{color:#176c2f}}.partial{{color:#9a6200}}.bad{{color:#b3261e}}.m{{color:#555;margin:0 0 6px}}section{{border-top:1px solid #ccc;margin-top:14px}}
h4{{margin:6px 0}}</style>
<h2>Cây heading: GT, B2, candidate v2, hybrid_r1</h2>
<p><b>Development, out-of-fold:</b> mỗi tài liệu chấm bằng model không học family đó. Nhãn tự kiểm, chưa duyệt độc lập.
Luật ghép fragment và routing được chọn trên chính bộ này, nên đây không phải kết quả test. Số trước mỗi dòng là cấp dự đoán.
✓ đúng cấp và cha · ≈ phát hiện được nhưng sai · ✗ không phải heading trong GT.</p>{"".join(sections)}</html>''', encoding="utf-8")
    return output / "index.html"


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(build(args.root, args.reference, args.output))
