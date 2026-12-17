"""Second-reviewer packet for source labels and alignments, plus agreement measurement.

The packet is blind by default: the reviewer sees the page, the highlighted region and the text, then records role,
depth and parent without seeing the first annotation. Agreement is measured before any adjudication. Nothing here
edits annotations, marks a label as independently reviewed, or fills in a reviewer name.
"""
from collections import Counter, defaultdict
import csv
import html
import json
import os
from pathlib import Path
import random
import re
import unicodedata

from .data import digest, load_manifest, read, write

QUEUE_VERSION = "second-review-v1"
AGENT_NAMES = re.compile(r"codex|claude|gpt|agent|self-review|assistant", re.I)
NUMBER = re.compile(r"^\s*(\d{1,3}(?:\.\d{1,3})*)\.?\s")


def fold(text):
    text = unicodedata.normalize("NFD", (text or "").casefold().replace("đ", "d"))
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())


def audit_annotation(annotation, reviewed_pages):
    """Structural checks that need no OCR output. Each flag is a question for the reviewer, never an auto-fix."""
    nodes = {n["id"]: n for n in annotation["nodes"]}
    flags = []
    def flag(node, kind, detail):
        flags.append(dict(source_id=annotation["source_id"], node_id=node["id"], kind=kind, detail=detail))
    for node in annotation["nodes"]:
        pages = [r["page"] for r in node.get("regions", [])]
        if not node.get("context_only") and not pages:
            flag(node, "no_region", "observed node without a region")
        if any(p not in reviewed_pages for p in pages):
            flag(node, "region_outside_reviewed_pages", str(pages))
        if node["role"] != "section_heading":
            if node.get("depth") is not None or node.get("parent_id"):
                flag(node, "non_section_has_structure", f"depth={node.get('depth')} parent={node.get('parent_id')}")
            continue
        parent = nodes.get(node.get("parent_id")) if node.get("parent_id") else None
        expected = 1 if parent is None else (parent.get("depth") or 0) + 1
        if node.get("depth") != expected:
            flag(node, "depth_parent_mismatch", f"depth={node.get('depth')} expected={expected}")
        own = NUMBER.match(node["text"])
        if own and parent is not None:
            above = NUMBER.match(parent["text"])
            if above and not own.group(1).startswith(above.group(1).rstrip(".") + "."):
                flag(node, "numbering_not_under_parent", f"{own.group(1)} under {above.group(1)}")
        if own and parent is None and own.group(1).count(".") > 0:
            flag(node, "dotted_number_at_root", own.group(1))
    # Numbered siblings in reading order: 1, 2, 3 (gaps hint at a missed heading or a wrong parent).
    siblings = defaultdict(list)
    for node in annotation["nodes"]:
        if node["role"] == "section_heading" and (m := NUMBER.match(node["text"])):
            siblings[node.get("parent_id")].append((min((r["page"], r["bbox"][1]) for r in node["regions"])
                                                    if node.get("regions") else (0, 0), m.group(1), node))
    for group in siblings.values():
        group.sort(key=lambda item: item[0])
        last = [int(x) for x in group[0][1].split(".")]
        for _, number, node in group[1:]:
            parts = [int(x) for x in number.split(".")]
            if len(parts) == len(last) and parts[:-1] == last[:-1] and parts[-1] != last[-1] + 1:
                flag(node, "numbering_gap", f"{'.'.join(map(str, last))} -> {number}")
            last = parts
    return flags


def build_queue(root, coverage, sample_rate=0.2, seed=13):
    """Cases for a second person: every textbook node, every depth >= 3, every heading-like non-section role,
    context ancestors, flagged nodes, uncertain alignments, and a stratified sample of the remaining sections."""
    root = Path(root)
    manifest = load_manifest(root)
    sources = {s["source_id"]: s for s in manifest["sources"]}
    cases, flags, alignment_cases, rest = [], [], [], defaultdict(list)
    for source in manifest["sources"]:
        annotation = read(root / source["annotation"])
        pages = annotation.get("reviewed_pages") or source.get("pages", [])
        found = audit_annotation(annotation, pages)
        flags.extend(found)
        flagged = {f["node_id"] for f in found}
        seen_text = set()
        for node in annotation["nodes"]:
            if node["role"] == "body":
                continue
            reasons = []
            if source["domain"] == "textbook":
                reasons.append("textbook")
            if node["role"] == "section_heading" and (node.get("depth") or 0) >= 3:
                reasons.append("depth_3_plus")
            if node.get("context_only"):
                reasons.append("context_ancestor")
            if node["role"] in {"uncertain"}:
                reasons.append("uncertain")
            if node["role"] not in {"section_heading", "uncertain"}:
                key = (node["role"], fold(re.sub(r"\d+", "#", node["text"])))
                if key in seen_text and not reasons:
                    continue  # one running header per template, not one per page
                seen_text.add(key)
                reasons.append("hard_negative_role")
            if node["id"] in flagged:
                reasons.append("audit_flag")
            if reasons:
                cases.append(dict(source_id=source["source_id"], node_id=node["id"], reasons=reasons))
            elif node["role"] == "section_heading":
                rest[(source["domain"], node.get("depth"))].append(dict(source_id=source["source_id"],
                                                                         node_id=node["id"], reasons=["random_sample"]))
    rng = random.Random(seed)
    for key in sorted(rest, key=str):
        group = rest[key]
        take = max(1, round(len(group) * sample_rate))
        cases.extend(rng.sample(group, take))
    for cohort in coverage:
        path = root / "alignments" / cohort["source_id"] / f"{cohort['run_id']}.json"
        if not path.exists():
            continue
        alignment = read(path)
        annotation = read(root / sources[cohort["source_id"]]["annotation"])
        roles = {n["id"]: n["role"] for n in annotation["nodes"]}
        for link in alignment["links"]:
            if roles.get(link["node_id"]) not in {"section_heading", "uncertain"}:
                continue
            if link["relation"] != "one_to_one" or (link.get("score") or 0) < 0.9 or link["status"] != "reviewed":
                if link["relation"] == "one_to_one" and (link.get("score") or 0) >= 0.9:
                    continue  # high-score 1-1 proposals: sampled, not exhaustive
                alignment_cases.append(dict(source_id=cohort["source_id"], engine=cohort["engine"],
                    run_id=cohort["run_id"], node_id=link["node_id"], relation=link["relation"],
                    block_ids=link["block_ids"], score=link.get("score")))
    for i, case in enumerate(cases):
        case["case_id"] = f"L{i + 1:03d}"
    for i, case in enumerate(alignment_cases):
        case["case_id"] = f"A{i + 1:03d}"
    return cases, alignment_cases, flags


def write_packet(root, output, coverage):
    root, output = Path(root), Path(output)
    if output.exists():
        raise ValueError("Review packet exists; keep it and choose a new directory")
    manifest = load_manifest(root)
    sources = {s["source_id"]: s for s in manifest["sources"]}
    cases, alignment_cases, flags = build_queue(root, coverage)
    annotations = {s: read(root / sources[s]["annotation"]) for s in sources}
    hidden = []
    for case in cases:
        nodes = {n["id"]: n for n in annotations[case["source_id"]]["nodes"]}
        node = nodes[case["node_id"]]
        hidden.append({**case, "first_role": node["role"], "first_depth": node.get("depth"),
                       "first_parent": node.get("parent_id"), "text": node["text"], "regions": node.get("regions", []),
                       "context_only": bool(node.get("context_only"))})
    output.mkdir(parents=True)
    write(output / "queue.json", dict(version=QUEUE_VERSION, blind=True,
        annotation_hashes={s: digest(a) for s, a in annotations.items()},
        cases=hidden, alignment_cases=alignment_cases, audit_flags=flags,
        counts=dict(label_cases=len(hidden), alignment_cases=len(alignment_cases),
                    reasons=dict(Counter(r for c in hidden for r in c["reasons"])),
                    alignment_relations=dict(Counter(c["relation"] for c in alignment_cases)),
                    audit_flags=dict(Counter(f["kind"] for f in flags))),
        rules="Reviewer must be a person other than the annotator. Record decisions before seeing first labels."))
    with open(output / "decisions-template.csv", "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["case_id", "source_id", "node_id", "reviewer_role", "reviewer_depth", "reviewer_parent_id",
                         "confidence", "note", "reviewer_name"])
        for case in hidden:
            writer.writerow([case["case_id"], case["source_id"], case["node_id"], "", "", "", "", "", ""])
    with open(output / "alignment-decisions-template.csv", "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(["case_id", "source_id", "engine", "node_id", "relation", "decision", "correct_block_ids",
                         "note", "reviewer_name"])
        for case in alignment_cases:
            writer.writerow([case["case_id"], case["source_id"], case["engine"], case["node_id"], case["relation"],
                             "", "", "", ""])
    (output / "index.html").write_text(render(root, output, hidden, annotations, alignment_cases), encoding="utf-8")
    return dict(label_cases=len(hidden), alignment_cases=len(alignment_cases), audit_flags=len(flags))


def render(root, output, cases, annotations, alignment_cases):
    """Blind form: shows the page crop and the candidates for parent, never the first role/depth/parent."""
    rows = []
    for case in cases:
        options = [n for n in annotations[case["source_id"]]["nodes"] if n["role"] != "body" and n["id"] != case["node_id"]]
        parent_options = "".join(f'<option value="{html.escape(n["id"])}">{html.escape(n["text"][:90])}</option>'
                                 for n in options)
        crops = []
        for region in case["regions"][:2]:
            image = (root / "review" / case["source_id"] / f"page-{region['page']}.png")
            rel = Path(os.path.relpath(image, output)).as_posix()
            x0, y0, x1, y1 = region["bbox"]
            crops.append(f'<div class="page"><img src="{html.escape(rel)}" loading="lazy">'
                         f'<div class="box" style="left:{x0*100:.2f}%;top:{y0*100:.2f}%;width:{(x1-x0)*100:.2f}%;'
                         f'height:{(y1-y0)*100:.2f}%"></div><span>trang {region["page"]}</span></div>')
        if case["context_only"]:
            crops.append('<p class="note">Nút ngữ cảnh: không nằm trong các trang trích; xác nhận có tồn tại ở tài liệu gốc.</p>')
        rows.append(f'''<section data-case="{case['case_id']}" data-source="{case['source_id']}" data-node="{case['node_id']}">
<h3>{case['case_id']} · {html.escape(case['source_id'])}</h3><p class="text">{html.escape(case['text'])}</p>
<div class="crops">{''.join(crops)}</div>
<label>Role <select name="role"><option></option>{''.join(f'<option>{r}</option>' for r in ("section_heading","document_title","callout_title","caption","running_header","toc_entry","body","other","uncertain"))}</select></label>
<label>Depth <input name="depth" type="number" min="1" max="8"></label>
<label>Mục cha <select name="parent"><option value="">(gốc tài liệu)</option>{parent_options}</select></label>
<label>Chắc chắn <select name="confidence"><option></option><option>cao</option><option>vừa</option><option>thấp</option></select></label>
<label>Ghi chú <input name="note" size="40"></label></section>''')
    return f'''<!doctype html><html lang="vi"><meta charset="utf-8"><title>Duyệt nhãn heading v2 — người thứ hai</title>
<style>body{{font:14px system-ui;margin:24px;max-width:1100px}}section{{border-top:1px solid #ccc;padding:12px 0}}
.crops{{display:flex;gap:12px;flex-wrap:wrap}}.page{{position:relative;width:420px}}.page img{{width:100%;display:block;border:1px solid #ddd}}
.box{{position:absolute;outline:3px solid #d33;background:rgba(220,50,50,.08)}}.page span{{font-size:12px;color:#555}}
label{{margin-right:14px;display:inline-block;margin-top:6px}}.text{{font-weight:600}}.note{{color:#a50}}
header{{position:sticky;top:0;background:#fff;padding:8px 0;border-bottom:2px solid #333}}</style>
<header><b>Duyệt mù {len(cases)} ca nhãn nguồn.</b> Nhãn của người gán đầu tiên bị ẩn. Ghi quyết định trước khi phân xử.
Tên người duyệt: <input id="who" size="24"> <button onclick="save()">Xuất CSV</button>
<p>Quy ước: xem <code>ai/heading_levels/v2/ANNOTATION_GUIDE.md</code>. Depth chỉ điền cho section_heading; tên tài liệu không là mục cha.
Danh sách {len(alignment_cases)} ca alignment nằm ở <code>alignment-decisions-template.csv</code> (không mù, kiểm đề xuất khớp).</p></header>
{''.join(rows)}
<script>
function save(){{const who=document.getElementById('who').value.trim();if(!who){{alert('Nhập tên người duyệt');return}}
const out=[["case_id","source_id","node_id","reviewer_role","reviewer_depth","reviewer_parent_id","confidence","note","reviewer_name"]];
document.querySelectorAll('section').forEach(s=>{{const v=n=>s.querySelector(`[name=${{n}}]`).value;
out.push([s.dataset.case,s.dataset.source,s.dataset.node,v('role'),v('depth'),v('parent'),v('confidence'),v('note'),who])}});
const csv=out.map(r=>r.map(x=>'"'+String(x).replace(/"/g,'""')+'"').join(',')).join('\\n');
const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\\ufeff'+csv],{{type:'text/csv'}}));
a.download='decisions.csv';a.click()}}
</script></html>'''


def kappa(pairs):
    pairs = list(pairs)
    if not pairs:
        return None
    observed = sum(a == b for a, b in pairs) / len(pairs)
    left, right = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    expected = sum(left[k] * right[k] for k in left) / len(pairs) ** 2
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def agreement(packet, decisions_csv, annotator_names=()):
    """Pre-adjudication agreement between the first labels and a second person's blind decisions."""
    packet = Path(packet)
    queue = read(packet / "queue.json")
    cases = {c["case_id"]: c for c in queue["cases"]}
    with open(decisions_csv, encoding="utf-8-sig") as handle:
        decisions = [row for row in csv.DictReader(handle) if row.get("reviewer_role")]
    names = {row["reviewer_name"].strip() for row in decisions}
    if not decisions:
        raise ValueError("No filled decisions")
    if len(names) != 1 or "" in names:
        raise ValueError("Exactly one named reviewer per decisions file")
    reviewer = names.pop()
    if AGENT_NAMES.search(reviewer) or reviewer in set(annotator_names):
        raise ValueError("The second reviewer must be a person other than the annotator, not an AI agent")
    roles, depths, parents, disagreements = [], [], [], []
    for row in decisions:
        case = cases[row["case_id"]]
        if case["source_id"] != row["source_id"] or case["node_id"] != row["node_id"]:
            raise ValueError(f"Decision does not match packet case {row['case_id']}")
        roles.append((case["first_role"], row["reviewer_role"]))
        if case["first_role"] == "section_heading" and row["reviewer_role"] == "section_heading":
            depths.append((case["first_depth"], int(row["reviewer_depth"]) if row["reviewer_depth"] else None))
            annotation_parent = case["first_parent"]
            parents.append((annotation_parent, row["reviewer_parent_id"] or None))
        if case["first_role"] != row["reviewer_role"] or (depths and case["first_role"] == "section_heading"
                                                          and depths[-1][0] != depths[-1][1]):
            disagreements.append(dict(case_id=row["case_id"], source_id=row["source_id"], node_id=row["node_id"],
                first=dict(role=case["first_role"], depth=case["first_depth"], parent=case["first_parent"]),
                second=dict(role=row["reviewer_role"], depth=row["reviewer_depth"], parent=row["reviewer_parent_id"]),
                note=row.get("note")))
    result = dict(reviewer=reviewer, decided=len(decisions), cases=len(cases),
        role_agreement=sum(a == b for a, b in roles) / len(roles), role_kappa=kappa(roles),
        depth_agreement=sum(a == b for a, b in depths) / len(depths) if depths else None,
        depth_kappa=kappa(depths) if depths else None, parent_pairs=len(parents),
        parent_agreement=sum(a == b for a, b in parents) / len(parents) if parents else None,
        disagreements=disagreements, adjudicated=False)
    write(packet / f"agreement-{digest(reviewer)[:8]}.json", {**result, "parents": parents})
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    make = sub.add_parser("packet")
    make.add_argument("root", type=Path)
    make.add_argument("output", type=Path)
    make.add_argument("--study", type=Path, required=True, help="study whose protocol.json lists the selected runs")
    score = sub.add_parser("agreement")
    score.add_argument("packet", type=Path)
    score.add_argument("decisions", type=Path)
    score.add_argument("--annotator", nargs="*", default=["Codex-source-review", "Codex-self-review"])
    args = parser.parse_args()
    if args.command == "packet":
        coverage = read(args.study / "protocol.json")["coverage"]
        print(json.dumps(write_packet(args.root, args.output, coverage), indent=2))
    else:
        print(json.dumps(agreement(args.packet, args.decisions, args.annotator), ensure_ascii=False, indent=2))
