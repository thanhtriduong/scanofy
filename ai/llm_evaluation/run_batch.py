"""Run the six node AI tasks on real documents through the running backend and export a rubric sheet.

Every call goes through the backend's own endpoints, so results are validated, cited and saved exactly as in
the app. The backend returns a saved result instead of calling the model again when the same chunks/options
already have one, so re-running this script is free for nodes that already succeeded.

Usage (backend on :8000):
    be/.venv/Scripts/python.exe -m ai.llm_evaluation.run_batch --output ai/llm_evaluation/runs/real-v1
"""
import argparse
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

TASKS = [("summary", None), ("learning", "translation"), ("learning", "multiple_choice"),
         ("learning", "essay"), ("learning", "explanation"), ("learning", "flashcards")]
VI = re.compile(r"[ăâđêôơưàảãáạằẳẵắặầẩẫấậèẻẽéẹềểễếệìỉĩíịòỏõóọồổỗốộờởỡớợùủũúụừửữứựỳỷỹýỵ]", re.I)


def call(base, method, path, body=None, timeout=420):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(base + path, data=data, method=method, headers={"Content-Type": "application/json"})
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, json.loads(response.read()), time.perf_counter() - started
    except urllib.error.HTTPError as error:
        return error.code, {"detail": error.read().decode("utf-8", "replace")[:500]}, time.perf_counter() - started
    except OSError as error:  # Record and move on; one slow call must not stop the batch.
        return 0, {"detail": f"client timeout/connection error: {error}"}, time.perf_counter() - started


def ready_tree(base, document_id):
    status, tree, _ = call(base, "GET", f"/documents/{document_id}/tree")
    if status == 200 and tree["status"] != "ready":
        status, tree, _ = call(base, "POST", f"/documents/{document_id}/tree/build",
                               {"expected_source_fingerprint": tree["source_fingerprint"]})
    if status != 200 or tree.get("status") != "ready":
        raise RuntimeError(f"Tree for {document_id} is not usable: {status} {tree}")
    return tree


def pick_nodes(base, tree, quota, max_chars):
    """Evenly spaced heading nodes whose prepared source fits one request (1–8 chunks, enough text)."""
    usable = []
    for node in tree["nodes"]:
        if node["node_type"] == "block" or node["id"] == tree["root_id"]:
            continue
        status, chunks, _ = call(base, "POST", f"/documents/{tree['document_id']}/tree/nodes/{node['id']}/chunks/build", {
            "expected_source_fingerprint": tree["source_fingerprint"],
            "expected_tree_fingerprint": tree["tree_fingerprint"], "max_chars": max_chars})
        if status != 200 or chunks["status"] != "ready":
            continue
        size = sum(chunk["char_count"] for chunk in chunks["chunks"])
        # Up to three chunks keeps every task, translation included, inside one request.
        if 1 <= len(chunks["chunks"]) <= 3 and size >= 400:
            usable.append((node, chunks, size))
    if not usable:  # Small documents: the whole document is the only sensible scope.
        root = next(n for n in tree["nodes"] if n["id"] == tree["root_id"])
        status, chunks, _ = call(base, "POST", f"/documents/{tree['document_id']}/tree/nodes/{root['id']}/chunks/build", {
            "expected_source_fingerprint": tree["source_fingerprint"],
            "expected_tree_fingerprint": tree["tree_fingerprint"], "max_chars": max_chars})
        if status == 200 and chunks["status"] == "ready" and len(chunks["chunks"]) <= 8:
            usable.append((root, chunks, sum(c["char_count"] for c in chunks["chunks"])))
    step = max(1, len(usable) // quota)
    return usable[::step][:quota]


def result_text(kind, data):
    """Readable text of a result for the human rubric sheet."""
    if kind == "summary":
        return "\n".join(f"- {p['text']}" for p in data["points"])
    lines = []
    for number, item in enumerate(data["items"], 1):
        lines.append(f"{number}. {item['prompt']}")
        for index, option in enumerate(item.get("options") or []):
            mark = "*" if item.get("correct_option") == index else " "
            lines.append(f"   [{mark}] {chr(65 + index)}. {option}")
        lines.append(f"   → {item['answer']}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--output", required=True)
    parser.add_argument("--plan", default=str(Path(__file__).with_name("plan.json")))
    parser.add_argument("--item-count", type=int, default=3)
    parser.add_argument("--pace", type=float, default=12, help="Seconds to wait after each real model call.")
    parser.add_argument("--backoff", type=float, default=65, help="Seconds to wait after a 429 before retrying.")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    records = []
    for entry in plan["documents"]:
        tree = ready_tree(args.base, entry["id"])
        for node, chunks, size in pick_nodes(args.base, tree, entry["nodes"], plan.get("max_chars", 2400)):
            source = "\n".join(chunk["text"] for chunk in chunks["chunks"])
            language = "en" if len(VI.findall(source)) > len(source) * 0.01 else "vi"
            for family, kind in TASKS:
                body = {"expected_source_fingerprint": tree["source_fingerprint"],
                        "expected_tree_fingerprint": tree["tree_fingerprint"],
                        "max_chars": chunks["max_chars"], "expected_chunk_set_id": chunks["set_id"]}
                if family == "learning":
                    body |= {"kind": kind, "target_language": language, "item_count": args.item_count}
                path = f"/documents/{entry['id']}/tree/nodes/{node['id']}/{'summaries' if family == 'summary' else 'learning'}/build"
                for attempt in range(6):
                    status, data, seconds = call(args.base, "POST", path, body)
                    if not (status == 502 and "429" in str(data.get("detail"))):
                        break
                    print(f"  rate limited, waiting {args.backoff}s (attempt {attempt + 1})", flush=True)
                    time.sleep(args.backoff)
                if seconds > 1.5:  # A real model call: pace the next one to stay under the provider's token rate.
                    time.sleep(args.pace)
                task = kind or "summary"
                record = {"document": entry["label"], "document_id": entry["id"], "node_id": node["id"],
                          "node_title": node["title"], "pages": f"{node['page_start']}–{node['page_end']}",
                          "source_chars": size, "chunks": len(chunks["chunks"]), "task": task,
                          "target_language": language if task == "translation" else None,
                          "http_status": status, "seconds": round(seconds, 2)}
                if status == 200:
                    citations = [c for p in data["points"] for c in p["citations"]]
                    record |= {"result_id": data["id"], "model": data["response_model"],
                               "input_tokens": data["input_tokens"], "output_tokens": data["output_tokens"],
                               "points": len(data["points"]), "citations": len(citations),
                               "cited_blocks": len({c["block_id"] for c in citations}),
                               "text": result_text(task, data), "source": source}
                else:
                    record |= {"error": data.get("detail")}
                records.append(record)
                print(f"[{status}] {entry['label']} · {node['title'][:40]} · {task} · {seconds:.1f}s", flush=True)
                (output / "results.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n", encoding="utf-8")
    write_rubric(output, records)
    write_summary(output, records)


def write_rubric(output, records):
    columns = ["id", "document", "node_title", "pages", "task", "http_status", "text",
               "bam_nguon_1_5", "dung_1_5", "huu_ich_1_5", "ghi_chu"]
    with (output / "rubric.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, columns, extrasaction="ignore")
        writer.writeheader()
        for number, record in enumerate(records, 1):
            writer.writerow({"id": number, **record, "text": record.get("text") or record.get("error")})


def write_summary(output, records):
    ok = [r for r in records if r["http_status"] == 200]
    lines = ["# LLM batch trên tài liệu thật", "",
             f"- Lượt gọi: {len(records)}, thành công: {len(ok)} ({len(ok) / max(len(records), 1):.0%})",
             f"- Model: {', '.join(sorted({r['model'] for r in ok})) or '—'}",
             f"- Mục: {len({r['node_id'] for r in records})} trên {len({r['document_id'] for r in records})} tài liệu", "",
             "| Tác vụ | Thành công | Thời gian TB (s) | Token vào TB | Token ra TB | Trích dẫn TB / kết quả |",
             "|---|---:|---:|---:|---:|---:|"]
    for _, kind in TASKS:
        task = kind or "summary"
        rows = [r for r in records if r["task"] == task]
        good = [r for r in rows if r["http_status"] == 200]
        mean = lambda key: sum(r[key] or 0 for r in good) / len(good) if good else 0
        lines.append(f"| {task} | {len(good)}/{len(rows)} | {mean('seconds'):.1f} | {mean('input_tokens'):.0f} | "
                     f"{mean('output_tokens'):.0f} | {mean('citations'):.1f} |")
    errors = [r for r in records if r["http_status"] != 200]
    if errors:
        lines += ["", "## Lỗi", ""] + [f"- {r['document']} · {r['node_title']} · {r['task']}: {r['http_status']} {r['error']}" for r in errors]
    lines += ["", "Lượt trả về kết quả đã lưu (không gọi model) có thời gian rất ngắn; xem `results.jsonl`.",
              "Chấm tay trong `rubric.csv`: bám nguồn, đúng, hữu ích theo thang 1–5."]
    (output / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
