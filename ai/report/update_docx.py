"""Update the DACN2 Word report with the four-engine OCR results and the LightGBM heading model (14/12/2026)."""
import copy, json, sys
import docx

PATH = sys.argv[1]
PAGES = r"D:\EduScan\ai\evaluation_runs\text8-vision-cpu-v1\vietnamese\vietnamese-pages.json"
d = docx.Document(PATH)
P, T = d.paragraphs, d.tables


def put(paragraph, text, template=None):
    runs = paragraph.runs
    if not runs:
        if template is None:
            paragraph.add_run(text)
            return
        paragraph._p.append(copy.deepcopy(template._r))
        runs = paragraph.runs
    runs[0].text = text
    for run in runs[1:]:
        run._r.getparent().remove(run._r)


def clone_after(paragraph, text):
    new = copy.deepcopy(paragraph._p)
    paragraph._p.addnext(new)
    p = docx.text.paragraph.Paragraph(new, paragraph._parent)
    put(p, text)
    return p


def fill(table, rows):
    while len(table.rows) - 1 < len(rows):
        table._tbl.append(copy.deepcopy(table.rows[-1]._tr))
    while len(table.rows) - 1 > len(rows):
        table._tbl.remove(table.rows[-1]._tr)
    for row, values in zip(table.rows[1:], rows):
        template = None
        for cell, value in zip(row.cells, values):
            put(cell.paragraphs[0], value, template)
            template = cell.paragraphs[0].runs[0] if cell.paragraphs[0].runs else template


def find(start):
    return next(p for p in P if p.text.startswith(start))


# Expected anchors; stop if the document has changed shape.
assert P[143].text.startswith("Phiên bản hiện tại dùng luật") and P[177].text.startswith("Hướng mở rộng")
assert T[9].rows[0].cells[0].text == "Engine" and len(T[10].columns) == 5

# Mở đầu
put(P[97], "-  Huấn luyện mô hình học máy (LightGBM) dự đoán cấp cho các tiêu đề không đánh số, kết hợp với luật khi dựng cây.")
for run in P[80].runs:
    run.text = run.text.replace("Kết quả OCR sơ bộ trên 5 trang chẩn đoán", "Kết quả OCR trên 8 trang đã khóa")

# Hierarchy Builder
put(P[143], "Cây được dựng theo hai tầng. Tầng thứ nhất là luật xác định: quyết định khối nào là tiêu đề và đặt cấp cho "
    "tiêu đề có đánh số hoặc tiền tố (Chương, Phần, Bài, Mục, Điều, kiểu đánh số \"1.2.3\"); nếu engine trả các cấp tiêu đề "
    "khác nhau (1–6) thì dùng cấp của engine. Tầng thứ hai là mô hình LightGBM, chỉ dùng khi engine trả cùng một cấp cho "
    "mọi tiêu đề: mô hình dự đoán cấp cho các tiêu đề không đánh số có tọa độ trên trang, dựa trên kích thước chữ, vị trí "
    "và nội dung khối (mục 3.6). Các mục phụ như \"Tài liệu tham khảo\", \"Phụ lục\" được đặt ngang cấp các mục lớn nhất. "
    "Cây được lưu cùng dấu vân tay (fingerprint) của nguồn; khi nguồn thay đổi, cây được đánh dấu cũ và người dùng chủ "
    "động dựng lại. Người dùng có thể đổi tên và chuyển mục cha ngay trên cây.")
put(P[144], "Phiên bản đầu chỉ dùng luật: khi engine trả cùng cấp 1 cho mọi tiêu đề, các mục \"5\" và \"5.1\" bị xếp ngang "
    "hàng, còn tiêu đề không đánh số không có cách nào xác định cấp. Tầng LightGBM được thêm vào để xử lý trường hợp này.")

# Dữ liệu và thiết lập
fill(T[8], [["Trang pilot MDPBench tiếng Việt", "20", "4 loại tài liệu, bản số và ảnh chụp"],
            ["Trang văn bản đã khóa để chấm", "8", "Dùng cho kết quả OCR của đề tài"],
            ["Trang cả bốn engine đều chấm được", "5", "Dùng để so sánh công bằng giữa các engine"],
            ["Trang chữ viết tay", "0", "Cần bổ sung để đánh giá Chandra"]])
put(P[160], "Toàn bộ engine chạy trên CPU (Ryzen 7 5800H, không có GPU CUDA), mỗi lần một trang để không tranh tài nguyên. "
    "MinerU 4.2.3 và PaddleOCR 3.3.2 chạy trực tiếp; Vintern-1B-v3.5 chạy qua server CPU với 2 tile ảnh, giới hạn sinh "
    "2.048 token; Chandra OCR 2 dùng bản lượng tử hóa Q4_K_M chạy bằng llama.cpp, giới hạn 4.096 token. PaddleOCR được đo "
    "với hai phiên bản mô hình PP-OCRv3 và PP-OCRv5. Mỗi engine chạy một lượt, không chạy lại để chọn lượt tốt nhất. Thời "
    "gian ghi nhận gồm cả nạp mô hình, không phải độ trễ suy luận thuần.")

# Kết quả OCR
put(P[162], "Bảng 3.2 là kết quả trên 8 trang đã khóa. CER/WER tính gộp theo ký tự/từ trên các trang chấm được và có thể vượt "
    "100% khi engine sinh thêm chữ không có trong văn bản chuẩn. CER bỏ dấu là CER tính lại sau khi xóa mọi dấu; lỗi dấu là "
    "tỉ lệ ký tự có dấu đã đọc đúng chữ cái gốc nhưng sai dấu; mất hết dấu là trường hợp chữ gốc có dấu nhưng kết quả không "
    "còn dấu nào.")
fill(T[9], [["MinerU", "8/8", "18,5%", "20,2%", "17,5%", "5,7%", "0,7%"],
            ["Chandra OCR 2 (Q4)", "7/8", "33,7%", "30,4%", "33,3%", "2,0%", "0,4%"],
            ["PaddleOCR (PP-OCRv3)", "8/8", "56,9%", "92,0%", "47,9%", "98,2%", "85,6%"],
            ["Vintern-1B (2.048 token)", "6/8", "94,4%", "109,5%", "91,7%", "10,3%", "1,2%"],
            ["PaddleOCR (PP-OCRv5)", "[đang chạy]", "", "", "", "", ""]])
put(P[163], "Bảng 3.2: Kết quả OCR trên 8 trang đã khóa")

rows = json.load(open(PAGES, encoding="utf-8"))
cell = {}
for r in rows:
    if r["scored"]:
        dia = r["any"] / r["marked_aligned"] if r["marked_aligned"] else None
        cell[(r["document_id"], r["variant"])] = f"{r['cer']*100:.1f}% / {dia*100:.1f}%".replace(".", ",")
    else:
        cell[(r["document_id"], r["variant"])] = "bị cắt"
names = [("vi_textbook_42_photo", "SGK (ảnh)"), ("vi_textbook_41_digital", "SGK (số)"),
         ("vi_academicpaper_21_photo", "Bài báo (ảnh)"), ("vi_academicpaper_19_digital", "Bài báo (số)"),
         ("vi_exampaper_0_photo", "Đề thi (ảnh)"), ("vi_slide_11_digital", "Slide 11 (số)"),
         ("vi_slide_10_photo", "Slide 10 (ảnh)"), ("vi_slide_9_digital", "Slide 9 (số)")]
order = ["mineru", "chandra", "paddleocr_deskew_off", "vintern"]
for c, title in zip(T[10].rows[0].cells, ["Trang", "MinerU", "Chandra (Q4)", "PaddleOCR (v3)", "Vintern-1B"]):
    put(c.paragraphs[0], title)
fill(T[10], [[name] + [cell.get((doc, v), "—") for v in order] for doc, name in names])
put(P[164], "Bảng 3.3: CER / tỉ lệ lỗi dấu theo từng trang")

put(P[165], "Nhận xét:")
put(P[166], "-  MinerU ổn định nhất: chấm được đủ 8/8 trang, CER tổng thấp nhất (18,5%), lỗi dấu 5,7%.")
put(P[167], "-  Chandra chính xác nhất trên trang toàn chữ (đề thi 0,8%, slide 0,9%, bài báo bản số 5,8%) và ít lỗi dấu nhất "
    "(2,0%). Trên 5 trang cả bốn engine đều chấm được, Chandra có CER thấp nhất (21,4%, MinerU 28,1%). Trên slide có hình, "
    "mô hình tự viết thêm đoạn mô tả hình bằng tiếng Anh không có trong văn bản chuẩn nên CER vượt 100%; trang SGK bản số "
    "sinh quá 4.096 token và bị cắt.")
put(P[168], "-  PaddleOCR với PP-OCRv3 làm mất hết dấu ở 85,6% ký tự có dấu: CER bỏ dấu (47,9%) thấp hơn nhiều so với CER "
    "(56,9%) và WER lên tới 92%. Phần lớn lỗi của PaddleOCR đến từ dấu tiếng Việt.")
b4 = clone_after(P[168], "-  Vintern-1B không phù hợp với trang A4 nhiều chữ khi chạy trên CPU: ở trang đề thi, mô hình lặp "
    "một câu vô nghĩa (CER gần 400%), hai trang bị cắt ở 2.048 token; mô hình chỉ đọc tốt trang ít chữ.")
clone_after(b4, "-  Với MinerU, Chandra và Vintern, CER bỏ dấu gần bằng CER: lỗi chủ yếu là thiếu, thừa hoặc sai thứ tự chữ, "
    "không phải lỗi dấu.")
put(find("Kết quả trên 8 trang đã khóa với đủ"), "Văn bản chuẩn của 8 trang chưa được người thứ ba duyệt độc lập, nên kết quả "
    "dùng để so sánh xu hướng giữa các engine, chưa đủ để kết luận thứ hạng. Phần mô tả hình của Chandra được tính là lỗi theo "
    "đúng quy ước chấm đã khóa trước khi chạy; không chấm lại sau khi xem kết quả.")

# Mô hình dự đoán cấp tiêu đề
h = find("Hướng mở rộng: mô hình dự đoán cấp tiêu đề")
put(h, "Mô hình dự đoán cấp tiêu đề")
body = find("Giai đoạn tiếp theo thay luật heuristic")
put(body, "Mô hình LightGBM phân loại mỗi khối thành nội dung thường hoặc tiêu đề cấp 1–4. Bộ dữ liệu gồm 54 bài Wikipedia "
    "tiếng Việt (giấy phép CC BY-SA) được in ra PDF và chạy qua MinerU; nhãn cấp lấy từ cấu trúc tiêu đề của bài gốc rồi "
    "khớp với khối OCR theo nội dung, được 4.142 khối trong đó có 732 tiêu đề. Mô hình dùng 29 đặc trưng: kích thước chữ "
    "ước lượng so với đoạn văn thân bài, vị trí và kích thước khối, kiểu đánh số, độ dài, tỉ lệ chữ hoa và loại khối do "
    "engine trả. Đánh giá bằng kiểm định chéo 6 phần chia theo bài, để một bài không nằm ở cả tập huấn luyện lẫn tập kiểm "
    "tra. Bảng 3.7 so sánh với cấp do engine trả và với luật phiên bản đầu.")
new_tbl = copy.deepcopy(T[13]._tbl)
body._p.addnext(new_tbl)
tbl = docx.table.Table(new_tbl, body._parent)
for row in tbl.rows:  # 3 columns -> 4
    row._tr.append(copy.deepcopy(row.cells[-1]._tc))
grid = new_tbl.tblGrid
grid.append(copy.deepcopy(grid.gridCol_lst[-1]))
for c, title in zip(tbl.rows[0].cells, ["Phương pháp", "F1 nhận tiêu đề", "Đúng cấp", "Đúng mục cha"]):
    put(c.paragraphs[0], title)
fill(tbl, [["Cấp do engine (MinerU) trả", "0,966", "0,356", "0,114"],
           ["Luật phiên bản đầu", "0,967", "0,069", "0,097"],
           ["LightGBM đơn lẻ", "0,984", "0,941", "0,900"],
           ["Hai tầng: luật + LightGBM (bản tích hợp)", "0,967", "0,942", "0,884"]])
cap = clone_after(body, "Bảng 3.7: Kết quả dựng cây trên 54 bài Wikipedia (kiểm định chéo 6 phần)")
new_tbl.addnext(cap._p)
cap._p.getparent().remove(cap._p); new_tbl.addnext(cap._p)
cap_src = next(p for p in P if p.text.startswith("Bảng 3.6") and p.style.name == "table of figures")
cap._p.remove(cap._p.pPr) if cap._p.pPr is not None else None
cap._p.insert(0, copy.deepcopy(cap_src._p.pPr))
note = clone_after(cap, "Kích thước chữ là đặc trưng quan trọng nhất, chiếm khoảng 35% tổng gain; bỏ nhóm đặc trưng này, tỉ "
    "lệ đúng mục cha giảm từ 0,89 xuống 0,78. Bản tích hợp dùng hai tầng thay vì mô hình đơn lẻ: khi thử trên tài liệu ngoài "
    "miền huấn luyện (sách giáo khoa, bài báo khoa học), mô hình đơn lẻ xếp sai cấp các tiêu đề có đánh số, còn luật giữ "
    "đúng các trường hợp này. Kiểm tra bằng mắt trên bốn tài liệu ngoài miền, cây của bản hai tầng đúng ở sách giáo khoa và "
    "bài báo; hai bài Wikipedia ngoài tập huấn luyện mỗi bài còn một tiêu đề xếp sai cấp. Chưa có nhãn cây cho sách giáo "
    "khoa và bài báo nên chưa đo được bằng số trên các loại tài liệu này.")
note._p.remove(note._p.pPr); note._p.insert(0, copy.deepcopy(body._p.pPr))

# Kết luận
k = find("-  Dựng cây nội dung phân cấp gắn với khối nguồn")
put(k, "-  Dựng cây nội dung phân cấp hai tầng (luật và LightGBM) gắn với khối nguồn, cho phép chỉnh sửa và điều hướng chính xác về trang gốc.")
clone_after(k, "-  Huấn luyện mô hình LightGBM dự đoán cấp tiêu đề; trên 54 bài Wikipedia, tỉ lệ đặt đúng mục cha tăng từ 0,10 "
    "(luật phiên bản đầu) lên 0,88.")
put(find("-  Xây dựng bộ công cụ đánh giá OCR"), "-  Xây dựng bộ công cụ đánh giá OCR có khóa phiên bản dữ liệu và chỉ số lỗi "
    "dấu tiếng Việt; trên 8 trang đã khóa, MinerU ổn định nhất (CER 18,5%), Chandra chính xác nhất trên trang toàn chữ và ít "
    "lỗi dấu nhất, PaddleOCR PP-OCRv3 mất dấu nghiêm trọng.")
put(find("Bộ dữ liệu đánh giá còn nhỏ"), "Bộ dữ liệu đánh giá OCR còn nhỏ (8 trang đã khóa) và văn bản chuẩn chưa được duyệt "
    "độc lập; chưa có trang chữ viết tay; mô hình cấp tiêu đề mới được đo bằng số trên Wikipedia; chưa thử nghiệm với người "
    "dùng thật. Bảng 4.1 liệt kê các hướng phát triển.")
put(T[14].rows[1].cells[1].paragraphs[0], "Gán nhãn cây cho sách giáo khoa, bài báo để huấn luyện thêm và đo trên tài liệu thật; thử CRF hoặc PhoBERT")
put(T[14].rows[2].cells[1].paragraphs[0], "100–200 trang có văn bản chuẩn được duyệt độc lập, bổ sung chữ viết tay và cây chuẩn")

d.save(PATH)
print("saved")
