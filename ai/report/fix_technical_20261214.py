"""Correct technical facts in the DACN2 report after checking it against the code (14/12/2026).

Usage: be/.venv/Scripts/python.exe ai/report/fix_technical_20261214.py REPORT.docx
Each fix replaces an exact old string; a fix whose old string is missing is reported and skipped (safe to re-run).
"""
import copy
import sys

import docx

PATH = sys.argv[1]
d = docx.Document(PATH)


def cells():
    for table in d.tables:
        for row in table.rows:
            for cell in row.cells:
                yield from cell.paragraphs


def replace(old, new):
    hits = 0
    for p in list(d.paragraphs) + list(cells()):
        for run in p.runs:
            if old in run.text:
                run.text = run.text.replace(old, new)
                hits += 1
    print(("ok   " if hits else "SKIP ") + old[:70])


def set_cell(cell, text):
    p = cell.paragraphs[0]
    p.runs[0].text = text
    for run in p.runs[1:]:
        run._r.getparent().remove(run._r)


# Bảng 1.3: Vintern chạy trong ai/runtime/vintern-cpu với transformers 4.44.2; 5.23 là bản trong be/.venv.
replace("Transformers 5.23 (Vintern)", "Transformers 4.44.2 (Vintern)")

# File Profiler: handwriting_score chưa được đo; dự phòng tự động chỉ có Chandra → Vintern.
replace("File Profiler đo các đặc trưng của tệp: loại tệp, tỉ lệ trang có lớp chữ, điểm scan, điểm chữ viết tay. "
        "Router chọn engine theo luật trên các số đo này; khi engine được chọn chưa sẵn sàng, hệ thống chuyển sang "
        "engine dự phòng và ghi lại lý do.",
        "File Profiler đo các đặc trưng của tệp: loại tệp, số trang, tỉ lệ trang có lớp chữ và điểm scan (tỉ lệ trang "
        "ảnh không có chữ dùng được). Hồ sơ tệp có sẵn trường điểm chữ viết tay nhưng điểm này chưa được đo tự động, nên "
        "hiện tại tệp chỉ được chuyển sang Chandra khi người dùng chọn nội dung viết tay hoặc hỗn hợp. Router chọn engine "
        "theo luật trên các số đo này. Khi Chandra chưa sẵn sàng, hệ thống tự chuyển sang Vintern và ghi lý do "
        "chandra_unavailable_using_vintern; với các engine khác, tài liệu chờ engine sẵn sàng hoặc chạy engine dự phòng "
        "do người dùng chọn khi tải lên.")

# Bảng 2.1: luật điểm viết tay chưa có số đo; thêm luật mặc định cuối cùng của router.
replace("Người dùng chọn viết tay/hỗn hợp, hoặc điểm viết tay ≥ 0,4",
        "Người dùng chọn viết tay/hỗn hợp (luật điểm viết tay ≥ 0,4 đã có nhưng điểm chưa được đo)")
route = next(t for t in d.tables if t.rows[0].cells[0].text == "Điều kiện")
if not any("pdf_sparse_or_unknown" in r.cells[2].text for r in route.rows):
    route._tbl.append(copy.deepcopy(route.rows[-1]._tr))
    for cell, text in zip(route.rows[-1].cells, ["PDF còn lại (ít chữ hoặc chưa xác định)", "MinerU",
                                                 "pdf_sparse_or_unknown_requires_parser"]):
        set_cell(cell, text)
    print("ok   Bảng 2.1: thêm luật mặc định")

# Bảng 3.4: chỉ 3/20 lượt lỗi API ở lượt 1 có mã json_validate_failed; 17 lượt chưa ghi mã. Khắc phục gồm cả reasoning_effort.
replace("API không trả kết quả (HTTP 400 json_validate_failed)",
        "API không trả kết quả (3 lượt có mã HTTP 400 json_validate_failed, 17 lượt chưa ghi mã lỗi)")
replace("Nâng giới hạn lên 8.000 token; ghi mã lỗi của nhà cung cấp",
        "Nâng giới hạn lên 8.000 token, đặt mức suy luận thấp (reasoning_effort = low); ghi mã lỗi của nhà cung cấp")

# Mục 3.6: số gain và ablation lấy đúng từ ai/heading_levels/results/metrics.json.
replace("Kích thước chữ là đặc trưng quan trọng nhất, chiếm khoảng 35% tổng gain; bỏ nhóm đặc trưng này, tỉ lệ đúng mục "
        "cha giảm từ 0,89 xuống 0,78.",
        "Kích thước chữ là đặc trưng quan trọng nhất: ở mô hình 5 lớp đủ đặc trưng, size chiếm 31% tổng gain (41% nếu "
        "tính cả thứ hạng cỡ chữ size_pct); ở mô hình xếp cấp dùng trong bản tích hợp, size chiếm 61%. Trên tập test cố "
        "định 9 bài, bỏ nhóm đặc trưng cỡ chữ làm tỉ lệ đúng mục cha giảm từ 0,92 xuống 0,78.")

# Bảng 3.6 và Kết luận: số ca kiểm thử chạy lại ngày 14/12/2026 (pytest 532 đạt, Playwright 52 đạt).
tests = next(t for t in d.tables if t.rows[0].cells[0].text == "Nhóm kiểm thử")
for row, count in zip(tests.rows[1:], ["532", "52"]):
    set_cell(row.cells[1], count)
print("ok   Bảng 3.6: 532 / 52")
replace("556 ca kiểm thử tự động đạt", "584 ca kiểm thử tự động đạt")

d.save(PATH)
