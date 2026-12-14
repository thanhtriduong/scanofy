"""Hierarchy v2: Vietnamese textbook patterns, without changing how papers, outlines and exams are read."""
from tests.test_hierarchy import block, preview
from app.services.hierarchy import build_nodes, heading


def tree(blocks):
    nodes = build_nodes(preview(blocks))
    by_block = {bid: n for n in nodes for bid in n.block_ids}
    parent = {n.id: n for n in nodes}
    def up(block_id):
        node = parent.get(by_block[block_id].parent_id)
        return None if node is None or node.node_type == "document" else node.title
    return nodes, by_block, up


def h(id, text, page=1, order=0, level=2):
    """A MinerU heading: every title comes back at level 2."""
    return block(id, text, "heading", page=page, order=order, level=level)


def test_textbook_from_mineru_builds_topic_lesson_sections_and_keeps_boxes_inside():
    nodes, by, up = tree([
        h("topic", "Chủ đề 1 LỊCH SỬ VÀ SỬ HỌC", order=0),
        h("lesson", "Bài 1", order=1),
        h("title", "HIỆN THỰC LỊCH SỬ VÀ LỊCH SỬ ĐƯỢC CON NGƯỜI NHẬN THỨC", order=2),
        h("goals", "Học xong bài này, em sẽ:", order=3),
        block("goal", "Trình bày được khái niệm lịch sử.", order=4),
        block("pageno", "6", "page_number", order=5),
        h("s1", "1. Lịch sử là gì?", page=2, order=0),
        block("p1", "Lịch sử là những gì đã diễn ra trong quá khứ.", page=2, order=1),
        h("doc1", "TƯ LIỆU 1. Một số hiện vật lịch sử", page=2, order=2),
        h("link", "KẾT NÓI VỚI VĂN HỌC", page=2, order=3),
        h("doc2", "TƯ LIỆU 2.", page=3, order=0),
        h("p21", "2.1. Về La-pu-la-pu", page=3, order=1),
        h("p22", "2.2. Về Ma-gien-lăng", page=3, order=2),
        h("icon", "?", page=3, order=3),
        block("q", "1. Trình bày khái niệm lịch sử.", page=3, order=2),
        h("s2", "2. Sử học là gì?", page=3, order=3),
        h("a", "a) Khái niệm Sử học, đối tượng nghiên cứu của Sử học", page=3, order=4),
        h("b", "b) Chức năng, nhiệm vụ của Sử học", page=4, order=0),
        h("icon2", "?", page=4, order=1),
        h("practice", "LUYỆN TẬP VÀ VẬN DỤNG", page=5, order=0),
        h("lesson2", "Bài 2", page=6, order=0),
        h("title2", "TRI THỨC LỊCH SỬ VÀ CUỘC SỐNG", page=6, order=1),
        h("topic2", "Chủ đề 2 VAI TRÒ CỦA SỬ HỌC", page=11, order=0),
        h("lesson3", "Bài 3", page=11, order=1),
        h("title3", "VAI TRÒ CỦA SỬ HỌC", page=11, order=2),
    ])
    lesson = by["lesson"]
    assert lesson is by["title"] and lesson.block_ids == ["lesson", "title"]
    assert lesson.title == "Bài 1. HIỆN THỰC LỊCH SỬ VÀ LỊCH SỬ ĐƯỢC CON NGƯỜI NHẬN THỨC"
    assert by["topic"].node_type == "chapter" and up("topic") is None and up("topic2") is None
    assert up("lesson") == up("lesson2") == "Chủ đề 1. LỊCH SỬ VÀ SỬ HỌC" and up("lesson3") == "Chủ đề 2. VAI TRÒ CỦA SỬ HỌC"
    assert up("s1") == up("s2") == up("practice") == lesson.title
    assert up("a") == up("b") == "2. Sử học là gì?"
    # Box labels nest under the section they appear in and never take its place.
    assert up("goals") == lesson.title and up("doc1") == up("link") == up("doc2") == "1. Lịch sử là gì?"
    assert up("goal") == "Học xong bài này, em sẽ:" and by["doc1"].heading_basis == "callout"
    # "2.1", "2.2" inside section "1." are the box's own points; real sub-sections still nest normally.
    assert up("p21") == up("p22") == "TƯ LIỆU 2." and by["doc2"].heading_level == by["s1"].level + 1
    # A question icon and a numbered question are content.
    assert by["icon"].node_type == by["icon2"].node_type == by["q"].node_type == "block"
    assert [n.heading_level for n in (by["topic"], lesson, by["s1"], by["a"])] == [1, 2, 3, 4]
    # Every block still has exactly one place in the tree.
    assert sorted(bid for n in nodes for bid in n.block_ids) == sorted(by)


def test_paper_with_flat_engine_levels_is_nested_by_numbering():
    _, by, up = tree([h("abs", "Tóm tắt", order=0, level=1), h("i", "1. Giới thiệu", order=1, level=1),
        h("m", "2. Phương pháp", order=2, level=1), h("d", "2.1 Dữ liệu", order=3, level=1),
        block("body", "Chúng tôi dùng 20 trang.", order=4), h("r", "3. Kết quả", order=5, level=1),
        h("ref", "Tài liệu tham khảo", order=6, level=1)])
    assert up("abs") is up("i") is up("m") is up("r") is up("ref") is None
    assert up("d") == "2. Phương pháp" and up("body") == "2.1 Dữ liệu"


def test_engine_levels_that_vary_are_still_the_engines_reading():
    _, by, up = tree([h("a", "Giới thiệu", order=0, level=1), h("b", "Bối cảnh", order=1, level=2),
        h("c", "3. Kết luận", order=2, level=1)])
    assert by["a"].heading_basis == by["b"].heading_basis == by["c"].heading_basis == "engine_level"
    assert up("b") == "Giới thiệu" and up("c") is None


def test_outline_with_roman_numerals_from_plain_text_ocr():
    _, by, up = tree([block("t", "ĐỀ CƯƠNG HỌC PHẦN", order=0), block("I", "I. MỤC TIÊU HỌC PHẦN", order=1),
        block("k", "1.1. Kiến thức", order=2), block("item", "1. Hiểu được khái niệm cơ bản.", order=3),
        block("II", "II. NỘI DUNG", order=4), block("c1", "2.1. Chương mở đầu", order=5)])
    assert by["I"].heading_basis == by["II"].heading_basis == "roman_prefix"
    assert up("I") is None and up("II") is None and up("k") == "I. MỤC TIÊU HỌC PHẦN" and up("c1") == "II. NỘI DUNG"
    assert by["item"].node_type == by["t"].node_type == "block"


def test_exam_items_stay_content_and_bare_lessons_are_top_level():
    _, by, up = tree([h("e", "ĐỀ KIỂM TRA GIỮA KÌ", order=0), block("a", "a) Tính giá trị biểu thức.", order=1),
        block("b", "b) Giải phương trình.", order=2), block("l", "Bài 1. (2 điểm) Cho hàm số y = x²", order=3),
        block("x", "a) Khảo sát hàm số.", order=4)])
    assert by["a"].node_type == by["b"].node_type == by["x"].node_type == "block"
    assert by["l"].heading_level == 1 and up("x") == "Bài 1. (2 điểm) Cho hàm số y = x²"


def test_textbook_practice_and_box_labels_match_the_whole_line_only():
    assert heading(block("x", "Luyện tập và vận dụng", "heading", level=2), False)[1] == "closing"
    assert heading(block("y", "Luyện tập vận dụng kiến thức về hàm số bậc hai", "heading", level=2), False)[1] != "callout"
    assert heading(block("z", "Em có biết?", "heading", level=2), False)[1] == "callout"
    assert heading(block("w", "?", "heading", level=2), False) is None
    assert heading(block("v", "Chủ đề 3 Một số nền văn minh", "paragraph"), False)[0] == 1


def test_title_blocks_and_a_one_off_topic_banner_count_but_running_headers_do_not():
    _, by, up = tree([block("banner", "Chủ đề 2 VAI TRÒ CỦA SỬ HỌC", "header", order=0),
        h("lesson", "Bài 3", order=1), block("name", "VAI TRÒ CỦA SỬ HỌC", "title", order=2, level=1),
        block("run1", "Chương 3 Hàm số", "header", page=2, order=0), h("s", "1. Khái niệm", page=2, order=1),
        block("run2", "Chương 3 Hàm số", "header", page=3, order=0)])
    assert by["banner"].node_type == "chapter" and by["lesson"].title == "Bài 3. VAI TRÒ CỦA SỬ HỌC"
    assert up("lesson") == "Chủ đề 2. VAI TRÒ CỦA SỬ HỌC"
    assert by["run1"].node_type == by["run2"].node_type == "block"


def test_a_lesson_name_at_another_level_does_not_make_flat_levels_look_meaningful():
    _, by, up = tree([h("lesson", "Bài 2", order=0), block("name", "TRI THỨC LỊCH SỬ", "title", order=1, level=1),
        h("s1", "1. Sự cần thiết", order=2), h("s2", "2. Kết nối", order=3)])
    assert up("s1") == up("s2") == "Bài 2. TRI THỨC LỊCH SỬ"


def test_marks_are_left_out_of_what_ai_reads_but_tables_of_numbers_stay():
    from app.services.hierarchy import is_mark
    assert is_mark(block("q", "?", "heading")) and is_mark(block("n", "8", "page_number")) and is_mark(block("b", "•"))
    assert not is_mark(block("t", "12 34", "table")) and not is_mark(block("e", "1/2", "equation"))
    assert not is_mark(block("w", "Ví dụ")) and not is_mark(block("y", "1999 2000"))


def test_legal_text_nests_chuong_muc_tieu_muc_dieu_and_keeps_references_to_articles_as_content():
    nodes, by, up = tree([
        block("name", "Luật Giáo dục 2019", "title", order=0, level=1),
        h("c1", "Chương I: Những quy định chung", order=1),
        h("d1", "Điều 1: Phạm vi điều chỉnh", order=2),
        block("k1", "1. Luật này quy định về hệ thống giáo dục quốc dân.", order=3),
        h("c2", "Chương II: Hệ thống giáo dục quốc dân", page=2, order=0),
        h("m1", "Mục 1: Các cấp học và trình độ đào tạo", page=2, order=1),
        h("t1", "Tiểu mục 1: Giáo dục mầm non", page=2, order=2),
        h("d23", "Điều 23: Vị trí, vai trò của giáo dục mầm non", page=2, order=3),
        block("ref", "Điều 49 của Luật này quy định điều kiện thành lập trường.", page=2, order=4),
        block("goal", "Mục tiêu giáo dục mầm non là giúp trẻ em phát triển.", page=2, order=5),
        h("m2", "Mục 2. Giáo dục thường xuyên", page=3, order=0),
        h("d41", "Điều 41. Mục tiêu của giáo dục thường xuyên", page=3, order=1),
    ])
    assert up("d1") == "Chương I: Những quy định chung" and up("m1") == "Chương II: Hệ thống giáo dục quốc dân"
    assert up("t1") == "Mục 1: Các cấp học và trình độ đào tạo" and up("d23") == "Tiểu mục 1: Giáo dục mầm non"
    assert up("d41") == "Mục 2. Giáo dục thường xuyên"
    # A sentence that cites an article, a paragraph that starts with "Mục tiêu", a numbered clause: all content.
    assert {by[i].node_type for i in ("ref", "goal", "k1")} == {"block"} and up("ref") == up("goal") == "Điều 23: Vị trí, vai trò của giáo dục mầm non"


def test_paper_title_does_not_make_flat_levels_meaningful_and_figure_text_stays_in_its_section():
    nodes, by, up = tree([
        block("name", "QUẢN LÍ GIÁO DỤC AI VÀ ROBOTICS", "title", order=0, level=1),
        h("abs", "ABSTRACT", order=1),
        h("s3", "3. Kết quả nghiên cứu", page=2, order=0),
        h("s31", "3.1. Cơ sở lí luận", page=2, order=1),
        h("fig", "QUẢN LÝ GIÁO DỤC AI THEO MÔ HÌNH XÃ HỘI HÓA", page=3, order=0),
        h("s32", "3.2. Khung lí luận", page=3, order=1),
        h("s4", "4. Kết luận", page=4, order=0),
        h("refs", "Tài liệu tham khảo", page=4, order=1),
    ])
    assert up("s31") == up("s32") == "3. Kết quả nghiên cứu"
    assert by["fig"].node_type == "block" and up("fig") == "3.1. Cơ sở lí luận"
    assert up("s4") is None and up("refs") is None and by["refs"].node_type == "section"


BODY = 0.0212  # line-height proxy of a body paragraph (see heading_model.features)


def laid_out(id, text, kind, y, size, order, level=None):
    """A block whose box makes its text `size` times the body text height, on a normalized page."""
    line = BODY * size
    tall = line if kind != "paragraph" else 0.06
    wide = min(0.8, line * line * 0.5 * len(text) / (1.41 * tall))
    return block(id, text, kind, order=order, level=level).model_copy(
        update=dict(bbox=[0.1, y, 0.1 + wide, y + tall], coordinate_system="normalized_0_1"))


def photosynthesis_page():
    para = "Quang hợp là quá trình thu nhận và chuyển hóa năng lượng ánh sáng của sinh vật, " * 4
    return [laid_out("t", "Quang hợp", "title", 0.05, 1.9, 0, level=1), laid_out("p0", para, "paragraph", 0.10, 1, 1),
        laid_out("a", "Lục lạp", "heading", 0.20, 1.4, 2, level=2), laid_out("p1", para, "paragraph", 0.25, 1, 3),
        laid_out("a1", "Cấu tạo của lục lạp", "heading", 0.35, 1.2, 4, level=2), laid_out("p2", para, "paragraph", 0.40, 1, 5),
        laid_out("a2", "Sắc tố quang hợp", "heading", 0.50, 1.2, 6, level=2), laid_out("p3", para, "paragraph", 0.55, 1, 7),
        laid_out("b", "Pha sáng", "heading", 0.65, 1.4, 8, level=2), laid_out("p4", para, "paragraph", 0.70, 1, 9),
        laid_out("r", "Tham khảo", "heading", 0.80, 1.4, 10, level=2)]


def test_unnumbered_headings_get_levels_from_layout_and_references_stay_beside_top_sections():
    nodes, by, up = tree(photosynthesis_page())
    assert by["a"].heading_basis == by["a1"].heading_basis == "layout_model"
    assert up("a") == up("b") == up("r") == "Quang hợp"
    assert up("a1") == up("a2") == "Lục lạp" and up("p2") == "Cấu tạo của lục lạp"
    # Same source, same tree: ids and levels do not change between builds.
    assert [(n.id, n.heading_level) for n in nodes] == [(n.id, n.heading_level) for n in tree(photosynthesis_page())[0]]


def test_layout_model_is_not_asked_when_the_engine_levels_vary():
    blocks = [b.model_copy(update=dict(heading_level={"a1": 3, "a2": 3}.get(b.id, b.heading_level))) for b in photosynthesis_page()]
    _, by, up = tree(blocks)
    assert by["a"].heading_basis == by["a1"].heading_basis == "engine_level" and up("a1") == "Lục lạp"


def test_layout_size_rank_matches_its_definition_on_ties_and_scales_to_long_documents():
    from app.services import heading_model
    page = photosynthesis_page()
    # Several pages of the same layout: equal line heights are ties, and the rank must count every one of them.
    blocks = [b.model_copy(update=dict(id=f"{n}-{b.id}", page_number=n + 1)) for n in range(150) for b in page]
    rows = heading_model.features(blocks, {})
    ranked = sorted(r["size"] for r in rows.values())
    for row in list(rows.values())[:40]:
        assert row["size_pct"] == sum(s <= row["size"] for s in ranked) / len(ranked)
