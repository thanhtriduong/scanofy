"""Explicit paid API smoke with synthetic Vietnamese content and isolated SQLite.

Run as a script, never during pytest collection. Does not access the app database.
"""


def main():
    import asyncio
    import json
    import os
    from pathlib import Path
    import sys
    from uuid import uuid4

    root = Path(__file__).resolve().parents[2]
    runtime = root / "tmp" / f"summary-live-{uuid4()}"
    runtime.mkdir(parents=True)
    os.environ["DATABASE_URL"] = f"sqlite:///{(runtime / 'smoke.db').as_posix()}"
    os.environ["WORKER_LOCK_DIR"] = str(runtime / "locks")
    sys.path.insert(0, str(root / "be"))

    import httpx
    import app.models  # noqa: F401
    from app.core.config import get_settings
    from app.db.session import Base, SessionLocal, engine
    from app.main import app
    from app.models.document import Document
    from app.models.page import Page
    from app.models.block import Block
    from app.services import text_generation

    settings = get_settings()
    report = {"configured":text_generation.configured(settings), "requested_model":settings.summary_model,
              "source_kind":"synthetic_vietnamese_educational_text", "provider_calls":0}
    if not report["configured"]:
        print(json.dumps(report, ensure_ascii=False))
        return 1
    assert engine.url.drivername == "sqlite" and Path(engine.url.database).resolve() == (runtime / "smoke.db").resolve()
    Base.metadata.create_all(engine)
    texts = ["1.1 Quang hợp ở thực vật",
        "Quang hợp là quá trình thực vật sử dụng năng lượng ánh sáng để tổng hợp chất hữu cơ từ carbon dioxide và nước. "
        "Quá trình này diễn ra chủ yếu ở lục lạp và giải phóng oxygen.",
        "Diệp lục hấp thụ ánh sáng cần cho quang hợp. Cường độ ánh sáng, nồng độ carbon dioxide và nhiệt độ ảnh hưởng "
        "đến tốc độ quang hợp. Nhiệt độ quá cao có thể làm giảm hoạt động của enzyme tham gia quá trình này."]
    with SessionLocal() as db:
        db.add(Document(id="summary-live-smoke", filename="Quang hợp - kiểm thử.txt", file_type="txt",
                        storage_url=str(runtime / "unused.txt"), status="parsed"))
        db.flush()
        db.add(Page(document_id="summary-live-smoke", page_number=1))
        for index, text in enumerate(texts):
            db.add(Block(id=f"smoke-block-{index}", document_id="summary-live-smoke", page_number=1,
                reading_order=index, text=text, block_type="heading" if index == 0 else "paragraph",
                heading_level=2 if index == 0 else None))
        db.commit()

    # Record only safe provider status/error codes, never headers or provider messages.
    real_client = httpx.Client
    def observed(response):
        report["provider_calls"] += 1
        report["provider_http_status"] = response.status_code
        if response.status_code != 200:
            body = bytearray()
            for part in response.iter_bytes():
                body.extend(part)
                if len(body) > 16000:
                    break
            try:
                error = json.loads(body).get("error", {})
                code = error.get("code")
                if code in {"insufficient_quota", "invalid_api_key", "model_not_found", "rate_limit_exceeded",
                            "unsupported_parameter", "invalid_json_schema"}:
                    report["provider_error_code"] = code
            except (ValueError, AttributeError):
                pass
    text_generation.httpx.Client = lambda **kwargs: real_client(event_hooks={"response":[observed]}, **kwargs)

    async def run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://smoke") as client:
            base = "/documents/summary-live-smoke"
            tree_response = await client.post(base+"/tree/build", json={})
            assert tree_response.status_code == 200
            tree = tree_response.json()
            node = next(node for node in tree["nodes"] if node["node_type"] == "section")
            scope = base+f"/tree/nodes/{node['id']}"
            tokens = {"expected_source_fingerprint":tree["source_fingerprint"], "expected_tree_fingerprint":tree["tree_fingerprint"]}
            chunk_response = await client.post(scope+"/chunks/build", json=tokens)
            assert chunk_response.status_code == 200
            chunks = chunk_response.json()
            report["source_chars"] = sum(len(text) for text in texts)
            payload = {**tokens, "expected_chunk_set_id":chunks["set_id"]}
            result = await client.post(scope+"/summaries/build", json=payload)
            report["api_status"] = result.status_code
            if result.status_code != 200:
                report["saved"] = False
                return 1
            data = result.json()
            assert data["is_current"]
            citations = [citation for point in data["points"] for citation in point["citations"]]
            indexed = {f"smoke-block-{index}":text for index, text in enumerate(texts)}
            assert all(indexed[c["block_id"]][c["quote_block_start"]:c["quote_block_end"]] == c["quote"] for c in citations)
            calls_before = report["provider_calls"]
            cached = await client.post(scope+"/summaries/build", json=payload)
            assert cached.status_code == 200 and cached.json() == data
            assert report["provider_calls"] == calls_before
            reloaded = await client.get(scope+"/summaries")
            assert reloaded.status_code == 200 and reloaded.json()["summaries"][0] == data
            history = await client.get(base+f"/summaries/{data['id']}")
            assert history.status_code == 200 and history.json() == data
            report.update(saved=True, response_model=data["response_model"], points=len(data["points"]),
                citations=len(citations), input_tokens=data["input_tokens"], output_tokens=data["output_tokens"],
                exact_quotes_verified=True, cache_without_new_call=True)
            (runtime / "summary.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            return 0
    try:
        code = asyncio.run(run())
    except Exception as exc:
        # Exception type only: exceptions from libraries may contain secrets/URLs.
        report["unexpected_error_type"] = type(exc).__name__
        code = 1
    finally:
        engine.dispose()
    (runtime / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({**report,"artifact_dir":str(runtime.relative_to(root))}, ensure_ascii=False))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
