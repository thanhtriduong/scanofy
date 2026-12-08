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
        db.commit()

    uvicorn.run(app, host="127.0.0.1", port=8314, log_level="warning")


if __name__ == "__main__":
    main()
