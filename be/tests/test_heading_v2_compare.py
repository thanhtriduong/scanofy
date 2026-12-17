"""Baseline adapter, fragment merging, nested decoder study helpers, test lock and second-review tooling (heading v2)."""
import csv
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ai"))
from heading_levels.v2.compare import engine_unified, v1_unified
from heading_levels.v2.data import VERSION, file_hash, write
from heading_levels.v2.final_test import check_test_revision, lock_state
from heading_levels.v2.fragments import expand, merge, merge_quality
from heading_levels.v2.pipeline import score_source
from heading_levels.v2.review_queue import agreement, audit_annotation, kappa
from heading_levels.v2.structure_study import node_outcomes


def block(key, text, y, x0=0.1, x1=0.6, kind="paragraph", level=None, page=1, h=0.02):
    return dict(id=key, page_number=page, reading_order=int(y * 1000), block_type=kind, text=text, heading_level=level,
                bbox=[x0, y, x1, y + h], coordinate_system="normalized_0_1")


def document(*blocks):
    return dict(pages=[dict(page_number=1, width=600, height=800)], blocks=list(blocks))


def test_bare_lesson_prefix_merges_with_side_title_and_counts_once():
    doc = document(block("t1", "HIEN THUC LICH SU", 0.138, 0.24, 0.53, h=0.025),
                   block("p", "Bai 1", 0.15, 0.09, 0.18, h=0.034),
                   block("t2", "VA LICH SU DUOC CON NGUOI NHAN THUC", 0.171, 0.24, 0.88),
                   block("body", "Học xong bài này, em sẽ nêu được khái niệm hiện thực lịch sử và nhận thức lịch sử.", 0.3, 0.1, 0.9))
    merged, mapping = merge(doc)
    assert mapping == {"p": ["t1", "p", "t2"]}
    unit = next(b for b in merged["blocks"] if b["id"] == "p")
    assert unit["text"].startswith("Bai 1 ")
    levels = {p["block_id"]: p["level"] for p in expand([dict(block_id="p", level=2)], mapping, doc)}
    assert levels == {"t1": 0, "p": 2, "t2": 0, "body": 0}
    annotation = dict(nodes=[dict(id="lesson", role="section_heading", depth=2, parent_id=None, text="Bài 1 ...",
                                  regions=[dict(page=1, bbox=[0.09, 0.13, 0.9, 0.2])])])
    alignment = dict(links=[dict(node_id="lesson", block_ids=["t1", "p", "t2"], relation="split")])
    assert merge_quality(mapping, alignment, annotation)["section_splits_recovered"] == 1
    assert score_source(annotation, alignment, [(k, v) for k, v in levels.items()])["precision"] == 1.0


def test_numbers_in_tables_are_not_numbered_headings():
    doc = document(block("n", "0,995", 0.40, 0.1, 0.9), block("c", "Thanh phan HCI 2: Trinh do giao duc", 0.42, 0.1, 0.5))
    assert merge(doc)[1] == {}


def test_wrapped_numbered_heading_joins_short_continuation_but_not_a_new_item():
    doc = document(block("h", "2.2. Thuc trang phat trien doi ngu giao vien mam non dap ung chuan nghe", 0.26, 0.18, 0.9),
                   block("c", "tai thanh pho Bao Loc, tinh Lam Dong", 0.282, 0.13, 0.47),
                   block("n", "2.2.1. Thuc trang cong tac quy hoach phat trien doi ngu giao vien mam", 0.305, 0.18, 0.9),
                   block("b", "Bảng 1 trình bày kết quả khảo sát chi tiết về công tác quy hoạch đội ngũ.", 0.33, 0.13, 0.9))
    assert merge(doc)[1] == {"h": ["h", "c"]}


def test_engine_levels_are_dense_ranked_and_titles_are_documents():
    doc = document(block("t", "Tên bài báo", 0.05, kind="title", level=1), block("a", "1. Mở đầu", 0.2, kind="heading", level=2),
                   block("b", "1.1. Bối cảnh", 0.3, kind="heading", level=3))
    assert [p["level"] for p in engine_unified(doc)] == [0, 1, 2]


def test_v1_adapter_scores_one_node_once_and_keeps_document_title_out_of_outline():
    doc = document(block("title", "Luật Giáo dục đại học", 0.05, kind="title", level=1),
                   block("ch", "Chương I", 0.10, kind="heading", level=2),
                   block("name", "NHỮNG QUY ĐỊNH CHUNG", 0.13, kind="heading", level=2),
                   block("a1", "Điều 1. Phạm vi điều chỉnh", 0.2, kind="heading", level=2),
                   block("body", "Luật này quy định về tổ chức và hoạt động của cơ sở giáo dục đại học.", 0.25, 0.1, 0.9),
                   block("a2", "Điều 2. Đối tượng áp dụng", 0.3, kind="heading", level=2))
    levels = {p["block_id"]: p["level"] for p in v1_unified(doc, rules_only=True)}
    assert levels["title"] == 0 and levels["body"] == 0
    assert levels["ch"] == 1 and levels["name"] == 0  # "Chương I" + its name are one v1 node, scored once
    assert levels["a1"] == levels["a2"] == 2


def test_node_outcomes_agree_with_source_metrics():
    annotation = dict(nodes=[dict(id="c", role="section_heading", depth=1, parent_id=None, text="Chương"),
                             dict(id="a", role="section_heading", depth=2, parent_id="c", text="Điều 1"),
                             dict(id="m", role="section_heading", depth=2, parent_id="c", text="Điều 2")])
    alignment = dict(links=[dict(node_id="c", block_ids=["b1"], relation="one_to_one"),
                            dict(node_id="a", block_ids=["b2"], relation="one_to_one"),
                            dict(node_id="m", block_ids=["b3"], relation="one_to_one")])
    predicted = [("b1", 1), ("b2", 2), ("b3", 1)]
    outcome, score = node_outcomes(annotation, alignment, predicted), score_source(annotation, alignment, predicted)
    assert sum(o["hit"] for o in outcome.values()) == score["true_positive"] == 3
    assert sum(o["parent"] for o in outcome.values()) / 3 == pytest.approx(score["parent_accuracy"])
    assert not outcome["m"]["parent"] and not outcome["m"]["level"]


def label(key, depth=None, parent=None, text="Mục", role="section_heading", page=1):
    return dict(id=key, text=text, role=role, depth=depth, parent_id=parent, regions=[dict(page=page, bbox=[.1, .1, .5, .12])])


def test_label_audit_flags_inconsistent_depth_and_numbering_without_fixing():
    annotation = dict(source_id="s", nodes=[label("p", 1, text="2. Nội dung"), label("c", 3, "p", text="3.1. Sai cha"),
                                            label("x", None, "p", role="caption", text="Hình 1")])
    kinds = {f["kind"] for f in audit_annotation(annotation, [1])}
    assert kinds == {"depth_parent_mismatch", "numbering_not_under_parent", "non_section_has_structure"}
    assert annotation["nodes"][1]["depth"] == 3


def test_agreement_requires_a_named_human_second_reviewer(tmp_path):
    write(tmp_path / "queue.json", dict(cases=[
        dict(case_id="L001", source_id="s", node_id="a", first_role="section_heading", first_depth=1, first_parent=None),
        dict(case_id="L002", source_id="s", node_id="b", first_role="caption", first_depth=None, first_parent=None)]))
    def decisions(name, role_b="caption"):
        path = tmp_path / f"{name or 'blank'}.csv"
        with open(path, "w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(["case_id", "source_id", "node_id", "reviewer_role", "reviewer_depth", "reviewer_parent_id",
                             "confidence", "note", "reviewer_name"])
            writer.writerow(["L001", "s", "a", "section_heading", "1", "", "", "", name])
            writer.writerow(["L002", "s", "b", role_b, "", "", "", "", name])
        return path
    for name in ("", "Claude self-review", "Codex-source-review"):
        with pytest.raises(ValueError):
            agreement(tmp_path, decisions(name), ["Codex-source-review"])
    result = agreement(tmp_path, decisions("Nguyen Van B", role_b="section_heading"))
    assert result["role_agreement"] == 0.5 and result["parent_agreement"] == 1.0 and not result["adjudicated"]
    assert kappa([("a", "a"), ("b", "b")]) == 1.0


def test_test_revision_refuses_development_families_drafts_and_changes_after_lock(tmp_path):
    (tmp_path / "sources").mkdir()
    (tmp_path / "sources/new.pdf").write_bytes(b"%PDF-1.4 test")
    sha = file_hash(tmp_path / "sources/new.pdf")
    source = dict(source_id="new", family_id="new-family", sha256=sha, pages=[1], domain="textbook", layout="x",
                  file="sources/new.pdf", annotation="annotations/new.json")
    write(tmp_path / "manifest.json", dict(version=VERSION, dataset_id="test-r1", sources=[source]))
    write(tmp_path / "split.json", dict(version=VERSION, assignments={"new": "test"}))
    write(tmp_path / "annotations/new.json", dict(version=VERSION, source_id="new", source_sha256=sha,
        status="reviewed", complete=True, annotator="A", reviewer="B", nodes=[label("h", 1)]))
    record = dict(excluded=dict(families=["lich-su-10"], parent_sha256=["a" * 64]))
    locked = dict(state=lock_state(tmp_path))
    check_test_revision(tmp_path, record, locked)
    with pytest.raises(ValueError, match="development family"):
        check_test_revision(tmp_path, dict(excluded=dict(families=["new-family"], parent_sha256=[])), locked)
    write(tmp_path / "annotations/new.json", dict(version=VERSION, source_id="new", source_sha256=sha,
        status="draft", complete=False, annotator="A", reviewer=None, nodes=[label("h", 1)]))
    with pytest.raises(ValueError, match="incomplete or draft.*changed since lock"):
        check_test_revision(tmp_path, record, locked)
