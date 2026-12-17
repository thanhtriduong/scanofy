"""One-shot: copy the AI supplement report to a new r2 file and add the same-protocol baselines, fragment merging,
decoder and freeze results (development, out-of-fold). The input file and the original report are not modified."""
import copy
from pathlib import Path
import sys

import docx

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "outputs/BaoCaoDACN2_23AI049_23AI034.bo-sung-ky-thuat-AI.docx"
TARGET = ROOT / "outputs/BaoCaoDACN2_23AI049_23AI034.bo-sung-ky-thuat-AI.r2-doi-chung.docx"

ROWS = [  # method, engine, F1, level, parent — compare03 / structure05 summaries
    ("B0 cấp engine", "mineru", "0,846", "0,203", "0,203"), ("B0 cấp engine", "paddleocr", "0,000", "0,000", "0,000"),
    ("B1 luật", "mineru", "0,917", "0,757", "0,750"), ("B1 luật", "paddleocr", "0,203", "0,073", "0,079"),
    ("B2 luật + LightGBM v1", "mineru", "0,917", "0,734", "0,750"), ("B2 luật + LightGBM v1", "paddleocr", "0,203", "0,073", "0,079"),
    ("Hồi quy logistic", "mineru", "0,957", "0,795", "0,664"), ("Hồi quy logistic", "paddleocr", "0,733", "0,653", "0,411"),
    ("Random forest", "mineru", "0,883", "0,768", "0,749"), ("Random forest", "paddleocr", "0,622", "0,483", "0,181"),
    ("mixed_bbox_dropout", "mineru", "0,838", "0,753", "0,718"), ("mixed_bbox_dropout", "paddleocr", "0,729", "0,556", "0,340"),
    ("mixed_bbox_dropout + ghép", "paddleocr", "0,743", "0,569", "0,376"),
    ("hybrid_r1", "mineru", "0,920", "0,757", "0,750"), ("hybrid_r1", "paddleocr", "0,743", "0,569", "0,376")]

PARAGRAPHS_BEFORE = [
    "Để trả lời câu hỏi v2 có tốt hơn hệ đang tích hợp hay không, các baseline được chấm lại trên đúng ba fold, nhãn "
    "nguồn, alignment và hàm chấm của study pilot. B0 dùng cấp do engine trả về; B1 dùng luật của bộ dựng cây; B2 là "
    "bản tích hợp luật + LightGBM v1 đóng băng. Vì v1 và v2 khác quy ước, một adapter đánh giá công khai được cố định "
    "trước khi chấm: mỗi node v1 chỉ tính một lần tại block đầu, nhãn khung không là mục, block title mà luật coi là "
    "chữ thường được xem là tên tài liệu, còn depth bằng số tổ tiên mục trong cây v1 cộng một. Không thay trọng số v1 "
    "hay nhãn nguồn. Hai đối chứng học máy đơn giản (hồi quy logistic, random forest) được fit trên đúng fold train, "
    "cùng trọng số và augmentation; one-hot và chuẩn hóa chỉ fit trên train, tham số cố định, không tinh chỉnh.",
]
CAPTION = "Bảng 3.13: Đối chứng cùng protocol trên development (ngoài fold, macro theo family)"
NOTE = ("Nguồn: summary.json của heading-v2-pilot-compare03 và heading-v2-pilot-structure05. Nạp lại fold model của "
        "final02 cho lại đúng điểm ngoài fold của bảng 3.10. “+ ghép” chỉ đổi kết quả PaddleOCR; trên MinerU giữ nguyên.")
PARAGRAPHS_AFTER = [
    "Kết quả làm rõ phạm vi của cải thiện. Trên MinerU, luật v1 không thấp hơn cấu hình v2 được chọn: đúng cha 0,750 "
    "so với 0,718 và F1 0,917 so với 0,838. Lợi thế của v2 nằm ở PaddleOCR, nơi engine không gắn loại heading nên luật "
    "chỉ đạt F1 0,203. LightGBM v1 không làm thay đổi cây so với luật thuần trên pilot. Hồi quy logistic chưa tinh chỉnh "
    "cạnh tranh với LightGBM: trên PaddleOCR đúng cha 0,411 so với 0,340; trên sách giáo khoa gộp hai engine đúng cha "
    "0,485 so với 0,313. Với 11 family, chưa thể kết luận LightGBM là lựa chọn mô hình tốt hơn.",
    "Bộ ghép fragment chỉ dùng chữ OCR, hộp bao và thứ tự đọc để nối tiền tố “Bài 1/Chương 4” với dòng tên bên cạnh, "
    "tiêu đề chữ hoa nhiều dòng và heading đánh số xuống dòng. Nó khôi phục 15/15 heading bị tách trên PaddleOCR và "
    "4/4 trên MinerU, không có ca ghép sai nào chạm mục nội dung. Với cấu hình v2, đúng cha PaddleOCR tăng từ 0,340 "
    "lên 0,376, sửa 3 cha và không làm sai ca nào; riêng sách giáo khoa PaddleOCR tăng từ 0,247 lên 0,379. Luật ghép "
    "được viết khi đã xem các ca tách của chính bộ này nên vẫn là bằng chứng phát triển.",
    "Decoder beam được thử trên cùng xác suất, chi phí nhảy cấp chọn lồng nhau theo fold. Với cấu hình v2, decoder "
    "giảm đúng cha MinerU từ 0,718 xuống 0,706 và không đổi PaddleOCR, nên không được bật. Cấu hình hybrid_r1 dùng luật "
    "khi engine gắn từ hai block heading trở lên và dùng v2 sau ghép fragment trong trường hợp còn lại. Trên development "
    "nó bằng B2 trên MinerU và cao hơn B2 0,297 điểm đúng cha trên PaddleOCR (khoảng bootstrap theo family "
    "[−0,018; 0,548]). Quy tắc định tuyến được chọn sau khi xem kết quả đối chứng nên là giả thuyết cần kiểm định.",
    "Trước khi có nguồn kiểm thử mới, cấu hình hybrid_r1, v2, B0–B2 và hai mô hình đơn giản được đóng băng bằng hash "
    "model, adapter, luật ghép và mã chấm điểm (heading-v2-freeze-r1). Tiêu chí đặt trước: hybrid_r1 được xem là ủng "
    "hộ nếu đúng cha cao hơn B2 ít nhất 0,05 trên PaddleOCR, không thấp hơn B2 quá 0,02 trên MinerU và F1 MinerU không "
    "giảm quá 0,01. Công cụ kiểm thử từ chối nguồn trùng family hoặc PDF gốc của pilot, nhãn chưa hoàn tất và mọi thay "
    "đổi sau khi khóa; mỗi lần đóng băng chỉ được chấm test một lần. Tại thời điểm viết, chưa có nguồn test mới, chưa có "
    "người duyệt thứ hai, nên chưa có kết quả kiểm định.",
]
CONCLUSION_ADD = (" Đối chứng cùng protocol cho thấy trên MinerU luật v1 không thấp hơn v2 (đúng cha 0,750 so với 0,718); "
                  "v2 có lợi thế trên PaddleOCR, và ghép fragment nâng đúng cha PaddleOCR lên 0,376. Cấu hình kết hợp đã "
                  "được đóng băng để kiểm định trên nguồn mới.")


def main():
    if TARGET.exists():
        sys.exit(f"{TARGET} exists; not overwritten")
    document = docx.Document(SOURCE)
    paragraphs = document.paragraphs
    anchor = next(p for p in paragraphs if p.style.name == "Heading 3" and p.text.startswith("Tính tái lập"))
    heading_template = anchor
    normal_template = next(p for p in paragraphs if p.text.startswith("Đối với RQ1"))
    caption_template = next(p for p in paragraphs if p.text.startswith("Bảng 3.10"))
    note_template = next(p for p in paragraphs if p.text.startswith("Nguồn: summary.json của heading-v2-pilot-final02"))
    table_template = next(t for t in document.tables if [c.text for c in t.rows[0].cells] ==
                          ["Biến thể", "Engine", "F1", "Đúng cấp", "Đúng cha"])

    def clone(template, text):
        element = copy.deepcopy(template._element)
        anchor._element.addprevious(element)
        paragraph = docx.text.paragraph.Paragraph(element, anchor._parent)
        runs = paragraph.runs
        runs[0].text = text
        for run in runs[1:]:
            run._element.getparent().remove(run._element)
        return paragraph

    clone(heading_template, "Đối chứng cùng protocol, ghép fragment và cấu hình đóng băng")
    for text in PARAGRAPHS_BEFORE:
        clone(normal_template, text)
    clone(caption_template, CAPTION)
    table = copy.deepcopy(table_template._tbl)
    anchor._element.addprevious(table)
    rows = table.findall(docx.oxml.ns.qn("w:tr"))
    data_template = rows[1]
    for row in rows[1:]:
        table.remove(row)
    for values in ROWS:
        row = copy.deepcopy(data_template)
        for cell, value in zip(row.findall(docx.oxml.ns.qn("w:tc")), values):
            texts = [t for t in cell.iter(docx.oxml.ns.qn("w:t"))]
            texts[0].text = value
            for extra in texts[1:]:
                extra.text = ""
        table.append(row)
    clone(note_template, NOTE)
    for text in PARAGRAPHS_AFTER:
        clone(normal_template, text)
    result = next(p for p in document.paragraphs if p.text.startswith("-  Giữ bản tích hợp luật + LightGBM v1"))
    result.runs[-1].text = result.runs[-1].text + CONCLUSION_ADD
    tests = next(p for p in document.paragraphs if p.text.startswith("-  Xây dựng Interactive Workspace có Canvas"))
    run = next(r for r in tests.runs if "nhóm 93 ca liên quan" in r.text)
    run.text = run.text.replace(
        "vòng nâng cấp v2 đã kiểm tra thêm nhóm 93 ca liên quan",
        "vòng nâng cấp v2 đã kiểm tra thêm nhóm 102 ca liên quan (93 ca trước và 9 ca cho đối chứng, ghép fragment, khóa test)")
    document.save(TARGET)
    print(TARGET)


if __name__ == "__main__":
    main()
