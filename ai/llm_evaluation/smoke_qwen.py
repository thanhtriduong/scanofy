"""Six live task checks on synthetic text; no application DB or old scores are changed.

Run from the repository root with be/.venv/Scripts/python.exe -m ai.llm_evaluation.smoke_qwen.
This is a transport/schema/citation smoke check, not the original 60-case evaluation.
"""
import argparse
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "be"))

from app.core.config import get_settings
from app.services.node_learning import generate
from app.services.node_summary import locate_quote
from app.services.text_generation import generate_summary, GenerationError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="ai/llm_evaluation/runs/qwen-smoke-20261217")
    parser.add_argument("--pace", type=float, default=60, help="Seconds between calls, to respect a small free-tier budget.")
    parser.add_argument("--tasks", nargs="+", choices=("summary", "translation", "multiple_choice", "essay", "explanation", "flashcards"),
                        default=["summary", "translation", "multiple_choice", "essay", "explanation", "flashcards"])
    args = parser.parse_args()
    # Self-authored public-knowledge fixture, never read a user's document or DB.
    row = {"document": "synthetic-photosynthesis", "node_title": "Quang hợp", "source": (
        "Quang hợp là quá trình thực vật sử dụng năng lượng ánh sáng để tổng hợp chất hữu cơ. "
        "Lục lạp là bào quan thực hiện quang hợp ở thực vật. Diệp lục hấp thụ năng lượng ánh sáng. "
        "Lá cây có các khí khổng, qua đó khí carbon dioxide đi vào lá. Nước được rễ hấp thụ và vận chuyển lên lá. "
        "Quá trình quang hợp sử dụng nước và carbon dioxide, tạo ra chất hữu cơ và giải phóng oxygen. "
        "Pha sáng diễn ra ở màng thylakoid của lục lạp. Chu trình Calvin diễn ra trong chất nền của lục lạp. "
        "Cường độ ánh sáng, lượng nước và nồng độ carbon dioxide có ảnh hưởng đến quá trình quang hợp. "
        "Đoạn văn này không cung cấp công thức hoặc ngưỡng tối ưu của các yếu tố trên."
    )}
    sources = [dict(chunk_id="qwen-smoke-chunk", block_id="qwen-smoke-block", text=row["source"])]
    settings = get_settings()
    output = ROOT / args.output
    output.mkdir(parents=True, exist_ok=True)
    records = []
    for kind in args.tasks:
        if records:
            print(json.dumps({"waiting_seconds": args.pace, "next_task": kind}), flush=True)
            remaining = max(0, args.pace)
            while remaining:
                pause = min(30, remaining)
                time.sleep(pause)
                remaining -= pause
        started = time.perf_counter()
        result = {"task": kind, "document": row["document"], "node_title": row["node_title"],
                  "source_chars": len(row["source"]), "requested_model": settings.summary_model,
                  "reasoning_effort": settings.summary_reasoning_effort, "cached": False}
        try:
            if kind == "summary":
                draft, metadata = generate_summary(settings, sources)
            else:
                request = SimpleNamespace(kind=kind, target_language="vi", item_count=3)
                draft, metadata = generate(settings, sources, request)
            # Only synthetic text is used; retain rejected drafts for diagnosis too.
            result.update(metadata=metadata, draft=draft.model_dump())
            evidence = [e for point in draft.points for e in point.evidence]
            for e in evidence:
                if e.chunk_id != sources[0]["chunk_id"] or e.block_id != sources[0]["block_id"]:
                    raise ValueError("Trích dẫn không thuộc nguồn smoke.")
                if not locate_quote(row["source"], e.quote):
                    raise ValueError("Trích dẫn không khớp nguồn smoke.")
            result.update(ok=True, evidence_count=len(evidence), metadata=metadata, draft=draft.model_dump())
        except (GenerationError, ValueError) as error:
            result.update(ok=False, error=str(error))
        result["seconds"] = round(time.perf_counter() - started, 2)
        records.append(result)
        (output / "results.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({k: v for k, v in result.items() if k != "draft"}, ensure_ascii=False), flush=True)
        # Stop after a provider failure rather than consume quota on five more calls.
        if not result["ok"] and isinstance(result.get("error"), str) and "429" in result["error"]:
            break
    summary = {"scope": "one self-authored synthetic source; uncached service calls; schema and quote validation only",
               "database_writes": False, "passed": sum(r["ok"] for r in records), "attempted": len(records),
               "model": settings.summary_model, "reasoning_effort": settings.summary_reasoning_effort}
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if len(records) == len(args.tasks) and all(r["ok"] for r in records) else 1


if __name__ == "__main__":
    raise SystemExit(main())
