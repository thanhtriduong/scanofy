"""Private browser-test backend. Importing this module has no side effects."""

def main():
    import os
    from pathlib import Path
    import shutil
    import sys
    from uuid import uuid4

    root = Path(__file__).resolve().parents[2]
    runtime = root / "tmp" / f"viewer-browser-{uuid4()}"
    runtime.mkdir(parents=True)
    os.environ["DATABASE_URL"] = f"sqlite:///{(runtime / 'test.db').as_posix()}"
    os.environ["CHANDRA_ENABLED"] = "false"
    os.environ["VINTERN_ENABLED"] = "false"
    os.environ["SUMMARY_ENABLED"] = "true"
    os.environ["SUMMARY_MODEL"] = "fixture-text-model"
    os.environ["SUMMARY_API_KEY"] = "browser-fixture-key"
    os.environ["SUMMARY_BASE_URL"] = "https://summary-fixture.invalid/v1"
    # Browser fixtures hold one-line sections; the minimum-text guard has its own backend tests.
    os.environ["SUMMARY_MIN_SOURCE_CHARS"] = "1"
    os.environ["SUMMARY_MIN_SELECTION_CHARS"] = "1"
    os.environ["SUMMARY_IPV4_ONLY"] = "false"  # the fixture supplies its own mock transport
    os.environ["WORKER_LOCK_DIR"] = str(runtime / "locks")
    sys.path.insert(0, str(root / "be"))

    import app.models  # noqa: E402,F401
    from app.db.session import Base, SessionLocal, engine  # noqa: E402
    from app.models.document import Document  # noqa: E402
    from app.models.ocr_output import OCROutput  # noqa: E402
    from app.models.block import Block  # noqa: E402
    from app.models.page import Page  # noqa: E402
    from app.main import app  # noqa: E402
    import uvicorn  # noqa: E402

    # Private fake provider for browser tests only; no outbound model requests.
    import httpx
    from app.services import text_generation
    import json
    real_client = httpx.Client
    def provider(request):
        payload = json.loads(request.content)
        sources = json.loads(payload["input"])["sources"]
        if any("viewer-summary-error" in item["block_id"] for item in sources):
            return httpx.Response(503, text="private-provider-error")
        source = next((item for item in sources if item["block_id"].endswith("-body")), sources[-1])
        draft = {"points":[{"text":"Mục này trình bày nội dung khái niệm.", "evidence":[{
            "chunk_id":source["chunk_id"], "block_id":source["block_id"], "quote":source["text"]}]}]}
        if payload["text"]["format"]["name"] == "node_learning":
            if any("viewer-learning-error" in item["block_id"] for item in sources):
                return httpx.Response(429, text="private-provider-error")
            import re
            instruction = payload["instructions"]
            translation = instruction.startswith("Dịch")
            mcq = instruction.startswith("Sinh đúng") and "trắc nghiệm" in instruction.split(".")[0]
            count = re.match(r"Sinh đúng (\d+)", instruction)
            refs = sources if translation else [source] * (int(count.group(1)) if count else 1)
            answer = "Bản dịch có nguồn." if translation else "Giải thích và đáp án dựa trên nội dung nguồn."
            draft = {"items": [dict(prompt=f"Nội dung học tập {i+1}",
                answer=answer,
                options=["Phương án một", "Phương án hai", "Phương án ba", "Phương án bốn"] if mcq else [],
                correct_option=1 if mcq else None,
                evidence=[dict(chunk_id=ref["chunk_id"], block_id=ref["block_id"], quote=ref["text"][:100])]) for i, ref in enumerate(refs)]}
            if instruction.startswith("Sinh đúng") and "tự luận" in instruction.split(".")[0]:
                draft = {'items':[dict(prompt=item['prompt'],suggested_answer='Giải thích và đáp án dựa trên nội dung nguồn.',
                    grading_criteria=['Nêu đúng nội dung nguồn.'],source_limits=['scope_only'],evidence=item['evidence']) for item in draft['items']]}
            elif instruction.startswith("Giải thích"):
                draft = {'items':[dict(prompt=item['prompt'],source_explanation='Giải thích và đáp án dựa trên nội dung nguồn.',
                    formula_and_symbols='Nguồn chưa nêu.',source_limits=['no_formula'],evidence=item['evidence']) for item in draft['items'][:1]]}
        return httpx.Response(200, json={"id":"fixture-response", "model":"fixture-text-model", "status":"completed",
            "output":[{"type":"message", "role":"assistant", "status":"completed", "content":[{
                "type":"output_text", "text":json.dumps(draft)}]}], "usage":{"input_tokens":120,"output_tokens":60}})
    text_generation.httpx.Client = lambda **kwargs: real_client(transport=httpx.MockTransport(provider), **kwargs)

    assert engine.url.drivername == "sqlite"
    assert Path(engine.url.database).resolve() == (runtime / "test.db").resolve()
    Base.metadata.create_all(engine)
    source = runtime / "geometry.png"
    shutil.copyfile(root / "fe/tests/fixtures/geometry.png", source)
    with SessionLocal() as db:
        document = Document(id="viewer-live", filename="geometry.png", file_type="png",
            storage_url=str(source), status="parsed")
        db.add(document)
        db.flush()
        output = OCROutput(document_id=document.id, engine="paddleocr", raw_output={
            "schema": "scanofy.paddleocr.v1", "pages": [{"page_number": 1, "width": 400, "height": 300,
                "result": {"rec_texts": ["Bản OCR gốc"], "rec_scores": [0.9],
                    "rec_polys": [[[40, 60], [120, 60], [120, 120], [40, 120]]]}}]})
        db.add(output)
        db.flush()
        document.router_decision = {"published_output_id": output.id}
        import json
        geometry = json.loads((root / "fe/tests/fixtures/geometry.json").read_text(encoding="utf-8"))
        pdf = runtime / "tree.pdf"
        shutil.copyfile(root / "fe/tests/fixtures/geometry.pdf", pdf)
        for name in ("viewer-tree-ui", "viewer-tree-race", "viewer-tree-build-conflict",
                     "viewer-tree-edit", "viewer-tree-edit-conflict", "viewer-tree-edit-source",
                     "viewer-chunks-ui", "viewer-chunks-stale", "viewer-summary-ui", "viewer-summary-stale",
                     "viewer-summary-error", "viewer-summary-mobile", "viewer-summary-unconfigured",
                     "viewer-learning-ui", "viewer-learning-mobile", "viewer-learning-history", "viewer-learning-error",
                     "viewer-learning-policy", "viewer-canvas-ui", "viewer-canvas-ai", "viewer-canvas-mobile",
                     "viewer-canvas-draft", "viewer-canvas-stale", "viewer-canvas-map", "viewer-canvas-task", "viewer-workspace-scope", "viewer-workspace-drag", "viewer-canvas-exercise", "viewer-study",
                     "viewer-tree-draft-ui"):
            tree_doc = Document(id=name, filename="Giáo trình cây.pdf", file_type="pdf", storage_url=str(pdf), status="parsed")
            db.add(tree_doc)
            db.flush()
            for number in range(1, 5):
                db.add(Page(document_id=name, page_number=number))
            for suffix, page, order, kind, text, level, bbox in (
                ("chapter", 1, 0, "heading", "Chương I. Cơ sở", 1, geometry["pdf"][0]),
                ("section", 3, 0, "heading", "1.1 Khái niệm", 2, geometry["pdf"][2]),
                ("body", 3, 1, "paragraph", "Nội dung mục khái niệm", None, [0.1,0.5,0.4,0.6]),
                ("no-box", 3, 2, "paragraph", "Đoạn chưa có tọa độ", None, None),
                ("chapter2", 4, 0, "heading", "Chương II. Vận dụng", 1, geometry["pdf"][3]),
            ):
                db.add(Block(id=f"{name}-{suffix}", document_id=name, page_number=page, reading_order=order,
                    block_type=kind, text=text, heading_level=level, bbox=bbox,
                    coordinate_system="normalized_0_1" if bbox else None,
                    raw_json={"coordinate_system":"normalized_0_1" if bbox else None}))
            if name == "viewer-canvas-exercise":
                # A figure inside 1.1 and its caption: the canvas shows it as a crop of page 3.
                for suffix, order, kind, text, bbox in (("figure", 3, "image", None, [0.1,0.62,0.6,0.85]),
                                                        ("caption", 4, "caption", "Hình 1. Sơ đồ khái niệm", [0.1,0.86,0.6,0.9])):
                    db.add(Block(id=f"{name}-{suffix}", document_id=name, page_number=3, reading_order=order, block_type=kind,
                        text=text, bbox=bbox, coordinate_system="normalized_0_1", raw_json={"coordinate_system":"normalized_0_1"}))
            if name == "viewer-canvas-map":
                # A textbook box label: it stays in the outline but the map must not draw it.
                db.add(Block(id=f"{name}-box", document_id=name, page_number=3, reading_order=3, block_type="heading",
                    text="Em có biết?", heading_level=2, bbox=None, coordinate_system=None, raw_json={}))
        # AI on selected blocks: two paragraphs, a figure without text and its caption, all on page 1.
        db.add(Document(id="viewer-selection-ai", filename="Quang hợp.pdf", file_type="pdf", storage_url=str(pdf), status="parsed"))
        db.flush()
        for number in range(1, 5):
            db.add(Page(document_id="viewer-selection-ai", page_number=number))
        for order, (suffix, kind, text, bbox) in enumerate((
            ("first", "paragraph", "Quang hợp biến năng lượng ánh sáng thành năng lượng hóa học trong lục lạp.", [0.1,0.15,0.9,0.25]),
            ("figure", "image", None, [0.1,0.3,0.6,0.55]),
            ("caption", "caption", "Hình 1. Cấu tạo lục lạp", [0.1,0.56,0.6,0.6]),
            ("second", "paragraph", "Pha sáng diễn ra ở màng thylakoid và tạo ra ATP cùng NADPH.", [0.1,0.65,0.9,0.75]),
        )):
            db.add(Block(id=f"viewer-selection-ai-{suffix}", document_id="viewer-selection-ai", page_number=1, reading_order=order,
                block_type=kind, text=text, bbox=bbox, coordinate_system="normalized_0_1", raw_json={"coordinate_system":"normalized_0_1"}))
        db.add(Document(id="viewer-tree-flat", filename="Nội dung ảnh.png", file_type="png", storage_url=str(source), status="parsed"))
        db.flush()
        db.add(Page(document_id="viewer-tree-flat", page_number=1, width=400, height=300))
        db.add(Block(id="viewer-flat-body", document_id="viewer-tree-flat", page_number=1, reading_order=0,
            block_type="paragraph", text="Đoạn văn trong cây phẳng", bbox=[0.1,0.2,0.3,0.4],
            coordinate_system="normalized_0_1", raw_json={"coordinate_system":"normalized_0_1"}))
        db.add(Document(id="viewer-chunks-empty", filename="Ảnh không có chữ.png", file_type="png", storage_url=str(source), status="parsed"))
        db.flush()
        db.add(Page(document_id="viewer-chunks-empty", page_number=1, width=400, height=300))
        db.add(Block(id="viewer-empty-image", document_id="viewer-chunks-empty", page_number=1, reading_order=0,
            block_type="image", text=None, bbox=[0.1,0.2,0.3,0.4], coordinate_system="normalized_0_1",
            raw_json={"coordinate_system":"normalized_0_1"}))
        db.commit()

    uvicorn.run(app, host="127.0.0.1", port=8314, log_level="warning")


if __name__ == "__main__":
    main()
