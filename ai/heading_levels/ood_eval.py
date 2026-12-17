"""Out-of-domain check: the heading tree on real documents the model never saw (textbook, journal article, law,
a Wikipedia article outside the training set), against a reference outline labelled by hand.

Usage (from ai/, backend venv): python -I -X utf8 -m heading_levels.ood_eval DATASET_DIR OOD_DIR
DATASET_DIR is heading-levels-v1 (to fit the one-tier model); OOD_DIR holds <doc>.preview.json (the app's preview
response, read-only from the database) and reference.json ({doc: {levels: {block index: level}, merged: [...]}}).
Writes results/ood_metrics.json and prints a Markdown table.

Four methods, all scored the same way on the same OCR blocks:
- engine: the engine's own type and level;
- rules v2: hierarchy-v3 builder with the layout model switched off;
- LightGBM one tier: the 5-class model (no rule features) decides what is a heading and its level;
- two tiers: the app's builder (rules find and place numbered headings, LightGBM levels the plain ones).
A "Bài N" line and the lesson title after it count as one heading (the builder merges them): the title block is
left out for every method. Metrics: heading precision/recall/F1, parent accuracy (true headings under the right
parent heading), depth accuracy (right number of heading ancestors). Parent and depth ignore absolute level numbers.
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "be"))
from app.schemas.document import DocumentPreviewResponse  # noqa: E402
from app.services import hierarchy  # noqa: E402
from app.services.heading_model import features as layout_features  # noqa: E402
from heading_levels.train import GROUPS, FEATURES, SEED, fit, load, parents  # noqa: E402

NO_RULES = [f for f in FEATURES if f not in GROUPS["luật v2"]]
PARAMS = json.loads((HERE / "model" / "features.json").read_text(encoding="utf-8"))["params"]


def tree_headings(nodes, blocks, skip):
    """{block index: (parent block index or None, depth)} for heading nodes of a built tree."""
    index = {b.id: i for i, b in enumerate(blocks)}
    by_id = {n.id: n for n in nodes}
    out = {}
    for n in nodes:
        if n.node_type in ("document", "block"):
            continue
        key = index[n.block_ids[0]]
        if key in skip:
            continue
        parent, depth, up = None, 1, by_id.get(n.parent_id)
        while up is not None and up.node_type != "document":
            if parent is None:
                parent = index[up.block_ids[0]]
            depth += 1
            up = by_id.get(up.parent_id)
        out[key] = (parent, depth)
    return out


def sequence_headings(levels, skip):
    """levels: {block index: level > 0} in reading order -> {index: (parent, depth)}."""
    seq = sorted((i, l) for i, l in levels.items() if i not in skip and l > 0)
    parent = parents(seq)
    out = {}
    for i, _ in seq:
        depth, up = 1, parent[i]
        while up is not None:
            depth, up = depth + 1, parent[up]
        out[i] = (parent[i], depth)
    return out


def score(truth, guess):
    tp = len(truth.keys() & guess.keys())
    p = tp / len(guess) if guess else 0.0
    r = tp / len(truth) if truth else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    parent = sum(k in guess and guess[k][0] == truth[k][0] for k in truth) / len(truth)
    depth = sum(k in guess and guess[k][1] == truth[k][1] for k in truth) / len(truth)
    return dict(headings=len(truth), predicted=len(guess), precision=round(p, 3), recall=round(r, 3), f1=round(f, 3),
                parent_accuracy=round(parent, 3), depth_accuracy=round(depth, 3))


def main():
    dataset, ood = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    rows = load(dataset)
    split = {name: [r for r in rows if r["split"] == name] for name in ("train", "val")}
    one_tier = fit(split["train"], split["val"], NO_RULES, PARAMS)
    reference = json.loads((ood / "reference.json").read_text(encoding="utf-8"))
    results = {}
    for doc, ref in reference.items():
        preview = DocumentPreviewResponse.model_validate_json((ood / f"{doc}.preview.json").read_text(encoding="utf-8"))
        blocks = hierarchy.ordered_blocks(preview)
        pages = {p.page_number: p for p in preview.pages}
        skip = set(ref["merged"])
        truth = sequence_headings({int(k): v for k, v in ref["levels"].items()}, skip)

        engine = {i: (1 if b.block_type == "title" else min(6, b.heading_level or 2))
                  for i, b in enumerate(blocks) if b.block_type in ("heading", "title")}
        rows_ = layout_features(blocks, pages)
        keys = sorted(rows_)
        x = np.array([[float(rows_[i][f]) for f in NO_RULES] for i in keys], dtype=float)
        lgbm = dict(zip(keys, (int(v) for v in one_tier.predict(x)))) if keys else {}

        original = hierarchy.Context.__init__
        def rules_only(self, blocks_, pages_=None):
            original(self, blocks_, None)
        hierarchy.Context.__init__ = rules_only
        try:
            v2 = hierarchy.build_nodes(preview)
        finally:
            hierarchy.Context.__init__ = original
        v3 = hierarchy.build_nodes(preview)

        results[doc] = {
            "Cấp gốc của engine": score(truth, sequence_headings(engine, skip)),
            "Luật (hierarchy-v2)": score(truth, tree_headings(v2, blocks, skip)),
            "LightGBM một tầng": score(truth, sequence_headings(lgbm, skip)),
            "Hai tầng (hierarchy-v3, app)": score(truth, tree_headings(v3, blocks, skip)),
        }
    (HERE / "results" / "ood_metrics.json").write_text(json.dumps(dict(seed=SEED, params=PARAMS, results=results),
        ensure_ascii=False, indent=1), encoding="utf-8")
    print("| Tài liệu | Cách | Tiêu đề thật | P | R | F1 | Đúng mục cha | Đúng độ sâu |")
    print("|---|---|---|---|---|---|---|---|")
    for doc, methods in results.items():
        for name, m in methods.items():
            print(f"| {doc} | {name} | {m['headings']} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} | "
                  f"{m['parent_accuracy']:.3f} | {m['depth_accuracy']:.3f} |")


if __name__ == "__main__":
    main()
