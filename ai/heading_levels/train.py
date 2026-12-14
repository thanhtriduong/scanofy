"""Train LightGBM to predict heading levels and compare it with the engine's own levels and the hierarchy-v2 rules.

Usage (from ai/, backend venv): python -I -m heading_levels.train DATASET_DIR
Writes model/heading-levels-v1.txt, model/features.json, results/metrics.json and results/RESULTS.md (all small, kept in Git).

Metrics on whole held-out documents:
- heading detection: precision / recall / F1 of "is a heading";
- level accuracy: true headings given exactly the right level (missing a heading counts as wrong);
- parent accuracy: true headings attached under the right parent heading. It ignores a constant offset in levels,
  so the rules (which count from 1 inside each document) are judged fairly;
- macro F1 over the five classes (0 = not a heading, 1–4 = levels).
"""
import csv
import itertools
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import lightgbm as lgb
import numpy as np
from sklearn.metrics import f1_score, precision_recall_fscore_support

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "be"))
from app.services.hierarchy import FRAME, plain  # noqa: E402
from heading_levels.build import PATTERNS  # noqa: E402
GROUPS = {
    "cỡ chữ (size)": ["size", "size_pct", "est_lines"],
    "hình học": ["x0", "width", "indent", "centered", "y0", "gap_before", "gap_after", "first_on_page", "page_pos"],
    "văn bản": ["n_chars", "n_words", "upper_ratio", "title_ratio", "ends_period", "ends_colon", "ends_question",
                "commas", "has_digit", "numbering_depth", "roman", "letter", "prefix_tier"],
    "engine": ["block_type", "engine_level", "prev_type", "next_type"],
    "luật v2": ["rule_pattern", "rule_rank"],
}
FEATURES = [f for group in GROUPS.values() for f in group]
CATEGORICAL = ["block_type", "prev_type", "next_type", "rule_pattern"]
SEED = 13


def load(dataset):
    rows = list(csv.DictReader(open(dataset / "blocks.csv", encoding="utf-8")))
    for row in rows:
        for key in FEATURES + ["label", "idx"]:
            row[key] = float(row[key]) if key not in {"label", "idx"} else int(row[key])
    return rows


def matrix(rows, features):
    return np.array([[r[f] for f in features] for r in rows], dtype=float), np.array([r["label"] for r in rows])


def parents(sequence):
    """sequence: [(key, level>0 or 0)] in reading order -> {key: parent key or None} for headings."""
    stack, out = [], {}
    for key, level in sequence:
        if level <= 0:
            continue
        while stack and stack[-1][1] >= level:
            stack.pop()
        out[key] = stack[-1][0] if stack else None
        stack.append((key, level))
    return out


def evaluate(rows, predicted):
    truth = np.array([r["label"] for r in rows]); predicted = np.asarray(predicted)
    p, r, f, _ = precision_recall_fscore_support(truth > 0, predicted > 0, average="binary", zero_division=0)
    headings = truth > 0
    by_doc = defaultdict(list)
    for row, guess in zip(rows, predicted):
        by_doc[row["doc_id"]].append((row["idx"], row["label"], int(guess)))
    right = total = 0
    for items in by_doc.values():
        items.sort()
        true_parent = parents([(i, t) for i, t, _ in items])
        guess_parent = parents([(i, g) for i, _, g in items])
        for key, parent in true_parent.items():
            total += 1
            right += key in guess_parent and guess_parent[key] == parent
    return dict(precision=round(p, 3), recall=round(r, 3), f1=round(f, 3),
                level_accuracy=round(float((predicted[headings] == truth[headings]).mean()), 3),
                parent_accuracy=round(right / total, 3) if total else 0.0,
                macro_f1=round(f1_score(truth, predicted, average="macro", labels=[0, 1, 2, 3, 4], zero_division=0), 3))


def engine_baseline(rows):
    # What the app gets without rules: the engine's own type and level.
    return [min(4, int(r["engine_level"]) or 2) if int(r["block_type"]) in (0, 1) else 0 for r in rows]


def rules_baseline(rows):
    # hierarchy-v2: rank 1 is the top of the document's own outline; 9 marks a box label (kept as a heading).
    return [0 if int(r["rule_pattern"]) == 0 else min(4, int(r["rule_rank"])) for r in rows]


def weights(labels, balanced):
    if not balanced:
        return None
    counts = Counter(labels)
    return np.array([len(labels) / (len(counts) * counts[y]) for y in labels])


def fit(train, val, features, params, levels_only=False):
    """levels_only: learn the level of blocks already known to be headings (classes 1–4 shifted to 0–3)."""
    if levels_only:
        train, val = [r for r in train if r["label"] > 0], [r for r in val if r["label"] > 0]
    x, y = matrix(train, features); vx, vy = matrix(val, features)
    if levels_only:
        y, vy = y - 1, vy - 1
    cats = [f for f in features if f in CATEGORICAL]
    model = lgb.LGBMClassifier(objective="multiclass", num_class=4 if levels_only else 5, n_estimators=2000, learning_rate=params["lr"],
        num_leaves=params["leaves"], min_child_samples=params["min_child"], subsample=0.9, subsample_freq=1,
        colsample_bytree=0.9, reg_lambda=1.0, random_state=SEED, deterministic=True, force_col_wise=True, verbose=-1)
    model.fit(x, y, sample_weight=weights(list(y), params["balanced"]), eval_set=[(vx, vy)],
              feature_name=features, categorical_feature=cats,
              callbacks=[lgb.early_stopping(100, verbose=False)])
    return model


def predict(model, rows, features):
    return model.predict(matrix(rows, features)[0])


PLAIN = PATTERNS.index("plain")  # a heading the rules can find but cannot place


def two_stage(level_model, rows, features):
    """Tier 1, the rules (engine type + v2 patterns), decide what is a heading and place everything they are sure of:
    Chương/Bài/Điều, I., 1.1, a), box labels. Tier 2, LightGBM, only gives a level to the plain headings. Same as
    app.services.hierarchy.Context: references and the like sit beside the top sections and are not asked about."""
    levels = level_model.predict(matrix(rows, features)[0]) + 1
    frame = [int(r["rule_pattern"]) == PLAIN and bool(FRAME.match(plain(r["text"]).strip(" .:"))) for r in rows]
    inner, numbered = defaultdict(list), set()
    for row, level, is_frame in zip(rows, levels, frame):
        if int(row["rule_pattern"]) == PLAIN and not is_frame and level >= 2:
            inner[row["doc_id"]].append(int(level))
        if int(row["rule_pattern"]) == PATTERNS.index("numbered"):
            numbered.add(row["doc_id"])
    out = []
    for row, level, is_frame in zip(rows, levels, frame):
        pattern, doc = int(row["rule_pattern"]), row["doc_id"]
        if pattern == 0:
            out.append(0)
        elif is_frame:
            out.append(1 if doc in numbered or not inner[doc] else min(inner[doc]))
        elif pattern == PLAIN:
            out.append(int(level))
        else:
            out.append(min(4, int(row["rule_rank"])))
    return out


def cross_validate(rows, params, no_rules, folds=6):
    """Every document is tested exactly once: documents are dealt into folds subject by subject (seeded), so each fold
    mixes subjects. Training uses the other folds; early stopping uses one of them, never the tested fold."""
    import random
    docs_by_subject = defaultdict(list)
    for doc in sorted({(r["subject"], r["doc_id"]) for r in rows}):
        docs_by_subject[doc[0]].append(doc[1])
    rng, fold_of, k = random.Random(SEED), {}, 0
    for subject in sorted(docs_by_subject):
        docs = docs_by_subject[subject]; rng.shuffle(docs)
        for doc in docs:
            fold_of[doc] = k % folds; k += 1
    methods = defaultdict(list)
    for fold in range(folds):
        test = [r for r in rows if fold_of[r["doc_id"]] == fold]
        stop = [r for r in rows if fold_of[r["doc_id"]] == (fold + 1) % folds]
        train = [r for r in rows if fold_of[r["doc_id"]] not in {fold, (fold + 1) % folds}]
        methods["Cấp gốc của engine (MinerU)"].append(evaluate(test, engine_baseline(test)))
        methods["Luật hierarchy-v2"].append(evaluate(test, rules_baseline(test)))
        methods["LightGBM, bỏ đặc trưng luật"].append(evaluate(test, predict(fit(train, stop, no_rules, params), test, no_rules)))
        methods["LightGBM, đủ đặc trưng"].append(evaluate(test, predict(fit(train, stop, FEATURES, params), test, FEATURES)))
        methods["Hai tầng: luật phát hiện + LightGBM xếp cấp"].append(
            evaluate(test, two_stage(fit(train, stop, no_rules, params, levels_only=True), test, no_rules)))
        print("fold", fold, {m: v[-1]["parent_accuracy"] for m, v in methods.items()}, flush=True)
    return {m: {key: [round(float(np.mean([s[key] for s in scores])), 3), round(float(np.std([s[key] for s in scores])), 3)]
                for key in scores[0]} for m, scores in methods.items()}


def main():
    dataset = Path(sys.argv[1]).resolve()
    rows = load(dataset)
    split = {name: [r for r in rows if r["split"] == name] for name in ("train", "val", "test")}

    # Small grid, chosen on validation macro F1 only. The test documents are read once, at the end.
    search = []
    for leaves, lr, min_child, balanced in itertools.product([15, 31], [0.03, 0.08], [10, 25], [False, True]):
        params = dict(leaves=leaves, lr=lr, min_child=min_child, balanced=balanced)
        model = fit(split["train"], split["val"], FEATURES, params)
        score = evaluate(split["val"], predict(model, split["val"], FEATURES))
        search.append(dict(params=params, iterations=model.best_iteration_, **score))
        print(params, model.best_iteration_, score["macro_f1"], score["parent_accuracy"], flush=True)
    best = max(search, key=lambda s: (s["macro_f1"], s["parent_accuracy"]))
    params = best["params"]
    no_rules = [f for f in FEATURES if f not in GROUPS["luật v2"]]
    final = fit(split["train"], split["val"], FEATURES, params)
    plain_model = fit(split["train"], split["val"], no_rules, params)

    test = split["test"]
    final_pred = predict(final, test, FEATURES)
    level_model = fit(split["train"], split["val"], no_rules, params, levels_only=True)
    comparison = {
        "Cấp gốc của engine (MinerU)": evaluate(test, engine_baseline(test)),
        "Luật hierarchy-v2": evaluate(test, rules_baseline(test)),
        "LightGBM, bỏ đặc trưng luật": evaluate(test, predict(plain_model, test, no_rules)),
        "LightGBM, đủ đặc trưng": evaluate(test, final_pred),
        "Hai tầng: luật phát hiện + LightGBM xếp cấp": evaluate(test, two_stage(level_model, test, no_rules)),
    }
    ablation = {"đầy đủ": comparison["LightGBM, đủ đặc trưng"]}
    for group, names in GROUPS.items():
        kept = [f for f in FEATURES if f not in names]
        model = fit(split["train"], split["val"], kept, params)
        ablation[f"bỏ {group}"] = evaluate(test, predict(model, test, kept))
    gain = final.booster_.feature_importance(importance_type="gain")
    importance = sorted(((f, round(float(g) / float(gain.sum()), 4)) for f, g in zip(FEATURES, gain)), key=lambda x: -x[1])
    truth = [r["label"] for r in test]
    confusion = [[int(sum(1 for t, p in zip(truth, final_pred) if t == a and p == b)) for b in range(5)] for a in range(5)]
    per_subject = {}
    for subject in sorted({r["subject"] for r in test}):
        picked = [i for i, r in enumerate(test) if r["subject"] == subject]
        per_subject[subject] = evaluate([test[i] for i in picked], final_pred[picked])

    (HERE / "model").mkdir(exist_ok=True); (HERE / "results").mkdir(exist_ok=True)
    final.booster_.save_model(str(HERE / "model" / "heading-levels-v1.txt"))
    level_model.booster_.save_model(str(HERE / "model" / "heading-levels-v1-levels.txt"))
    (HERE / "model" / "features.json").write_text(json.dumps(dict(features=FEATURES, categorical=CATEGORICAL,
        classes={0: "không phải tiêu đề", 1: "tên tài liệu", 2: "cấp 2", 3: "cấp 3", 4: "cấp 4+"},
        level_features=no_rules, level_classes={0: "cấp 1", 1: "cấp 2", 2: "cấp 3", 3: "cấp 4+"},
        params=params, best_iteration=final.best_iteration_, dataset="heading-levels-v1", seed=SEED),
        ensure_ascii=False, indent=1), encoding="utf-8")
    cv = cross_validate(rows, params, no_rules)
    metrics = dict(cv=cv, sizes={k: len(v) for k, v in split.items()}, docs={k: len({r["doc_id"] for r in v}) for k, v in split.items()},
                   search=search, best=best, validation=evaluate(split["val"], predict(final, split["val"], FEATURES)),
                   test=comparison, ablation=ablation, importance=importance, confusion=confusion, per_subject=per_subject)
    (HERE / "results" / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=1), encoding="utf-8")
    write_report(metrics)


def write_report(m):
    def table(rows):
        out = ["| | Phát hiện tiêu đề F1 | Precision | Recall | Đúng cấp | Đúng mục cha | Macro F1 |", "|---|---|---|---|---|---|---|"]
        out += [f"| {name} | {s['f1']:.3f} | {s['precision']:.3f} | {s['recall']:.3f} | {s['level_accuracy']:.3f} | "
                f"{s['parent_accuracy']:.3f} | {s['macro_f1']:.3f} |" for name, s in rows.items()]
        return out
    names = ["Không", "Cấp 1", "Cấp 2", "Cấp 3", "Cấp 4"]
    lines = ["# Kết quả LightGBM dự đoán cấp tiêu đề (heading-levels-v1)", "",
             f"Tập dữ liệu: {m['docs']['train']}/{m['docs']['val']}/{m['docs']['test']} bài (train/val/test), "
             f"{m['sizes']['train']}/{m['sizes']['val']}/{m['sizes']['test']} khối. Tham số chọn trên val: `{m['best']['params']}`, "
             f"{m['best']['iterations']} vòng.", "",
             "## Cross-validation 6 fold theo tài liệu (54 bài, trung bình ± độ lệch chuẩn)", "",
             "| | Phát hiện tiêu đề F1 | Đúng cấp | Đúng mục cha | Macro F1 |", "|---|---|---|---|---|"] + [
             f"| {name} | " + " | ".join(f"{v[k][0]:.3f} ± {v[k][1]:.3f}" for k in ("f1", "level_accuracy", "parent_accuracy", "macro_f1")) + " |"
             for name, v in m["cv"].items()] + ["", "## So sánh trên tập test cố định (9 bài)", ""] + table(m["test"]) + [
             "", "## Ablation (bỏ từng nhóm đặc trưng, cùng tham số)", ""] + table(m["ablation"]) + [
             "", "## Đặc trưng quan trọng nhất (gain)", "", "| Đặc trưng | Tỉ lệ gain |", "|---|---|"] + [
             f"| `{f}` | {g:.1%} |" for f, g in m["importance"][:12]] + [
             "", "## Ma trận nhầm lẫn trên test (hàng = thật, cột = dự đoán)", "", "| | " + " | ".join(names) + " |",
             "|---" * 6 + "|"] + [f"| {names[i]} | " + " | ".join(map(str, row)) + " |" for i, row in enumerate(m["confusion"])] + [
             "", "## Theo môn (test)", "", "| Môn | F1 | Đúng cấp | Đúng mục cha |", "|---|---|---|---|"] + [
             f"| {s} | {v['f1']:.3f} | {v['level_accuracy']:.3f} | {v['parent_accuracy']:.3f} |" for s, v in m["per_subject"].items()] + [
             "", "Mỗi môn chỉ có 1–2 bài test: bảng theo môn để tham khảo, không đủ để kết luận riêng từng môn."]
    (HERE / "results" / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
