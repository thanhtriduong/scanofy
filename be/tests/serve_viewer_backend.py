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
    sys.path.insert(0, str(root / "be"))

    import app.models  # noqa: E402,F401
    from app.db.session import Base, SessionLocal, engine  # noqa: E402
    from app.models.document import Document  # noqa: E402
    from app.models.ocr_output import OCROutput  # noqa: E402
    from app.models.block import Block  # noqa: E402
    from app.models.page import Page  # noqa: E402
    from app.main import app  # noqa: E402
    import uvicorn  # noqa: E402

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
                     "viewer-chunks-ui", "viewer-chunks-stale"):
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
