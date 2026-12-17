"""Materialize the 12-source acquisition pilot, without inventing reviewed labels."""
from pathlib import Path

from .data import read, write
from .register import register


def prepare(root, local):
    root, local = Path(root).resolve(), Path(local).resolve()
    selected = []
    existing = [
        ("textbook-history", "lich-su-10", "sgk10/lich-su-10-chu-de-1-2.pdf", "textbook", "callouts", "raster_published", 5),
        ("textbook-geography", "dia-li-10", "sgk10/dia-li-10-bai-9-khi-quyen.pdf", "textbook", "callouts", "raster_published", 4),
        ("textbook-math", "toan-10", "sgk10/toan-10-bai-5-luong-giac.pdf", "textbook", "formulas_callouts", "raster_published", 5),
        ("paper-tcgd", "bao-tcgd", "digital/bao-tcgd-ai-robotics-2026.pdf", "paper", "mixed_columns", "digital", 5),
        ("legal-education-2019", "luat-giao-duc", "digital/luat-giao-duc-2019.pdf", "legal", "numbered_single_column", "digital", 5),
    ]
    for key, family, relative, domain, layout, kind, count in existing:
        original = local / relative
        candidates = [original.with_suffix(original.suffix + ".source.json"), original.with_suffix(".source.json")]
        provenance = next((read(p) for p in candidates if p.exists()), {"origin": relative})
        selected.append(dict(source_id=key, family_id=family, path=str(original), pages=list(range(1, count + 1)),
            domain=domain, layout=layout, input_kind=kind, provenance=provenance, development_only=True))
    ranges = {"report-unicef-child-poverty": [8, 9, 10, 11, 12],
              "report-unicef-vietnam2045": [9, 10, 11, 12, 13],
              "report-wb-human-capital": [8, 9, 10, 11, 12]}
    names = ["paper-dthu-2790", "paper-dthu-2823", "report-wb-human-capital", "report-unicef-child-poverty",
             "report-unicef-vietnam2045", "legal-higher-education-2025", "legal-teachers-2025"]
    for key in names:
        inbox = local / "heading-v2-public-inbox"
        provenance = read(inbox / f"{key}.source.json")
        selected.append(dict(source_id=key, family_id="dthu-2025-05s-layout" if key.startswith("paper-dthu") else key,
            path=str(inbox / f"{key}.pdf"), pages=ranges.get(key, [1, 2, 3, 4, 5]), domain=provenance["domain"],
            layout="numbered_single_column" if key.startswith("legal") else "report_layout_pending_review" if key.startswith("report") else "journal_layout_pending_review",
            input_kind="raster_published" if key.startswith("legal") else "digital", provenance=provenance,
            development_only=True))
    selection = root.parent / f"{root.name}.selection.json"
    write(selection, dict(dataset_id=root.name, sources=selected))
    result = register(root, selection)
    # Transfer source-checked first-page examples as partial labels; remaining pages are unlabelled.
    manifest = read(root / "manifest.json")
    for sample_id, pilot_id in (("paper-page1", "paper-tcgd"), ("textbook-page1", "textbook-history")):
        previous = local / "heading-v2-source-samples/annotations" / f"{sample_id}.json"
        if not previous.exists():
            continue
        annotation = read(previous)
        source = next(s for s in manifest["sources"] if s["source_id"] == pilot_id)
        annotation.update(source_id=pilot_id, source_sha256=source["sha256"], status="draft", complete=False,
            reviewer=None, basis="First-page source-checked examples transferred; remaining pilot pages still require annotation.")
        write(root / source["annotation"], annotation)
    result.update(pages=sum(len(s["pages"]) for s in manifest["sources"]), families=len({s["family_id"] for s in manifest["sources"]}),
                  annotation_ready=False, blind_test=False)
    write(root / "reports/acquisition.json", result)
    return result
