"""Shorten only the r5 conclusion; retain the user's current chapters."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as E

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'outputs/BaoCaoDACN2_23AI049_23AI034.r5-trong-tam-chuong-2-3.docx'
TARGET=ROOT/'outputs/BaoCaoDACN2_23AI049_23AI034.r6-ket-luan-ngan-gon.docx'
TMP=ROOT/'tmp/report-r6'
NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
def q(s):return '{'+NS['w']+'}'+s
def text(e):return ''.join(e.xpath('.//w:t/text()',namespaces=NS))

def paragraph(template,value,heading=False):
    p=deepcopy(template)
    # Reuse the source paragraph/run appearance, without stale bookmarks.
    for b in p.xpath('.//w:bookmarkStart|.//w:bookmarkEnd',namespaces=NS):b.getparent().remove(b)
    r=deepcopy(p.find('w:r',NS))
    for c in list(r):
        if c.tag!=q('rPr'):r.remove(c)
    t=E.SubElement(r,q('t'));t.text=value;t.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
    for c in list(p):
        if c.tag!=q('pPr'):p.remove(c)
    p.append(r)
    if heading:
        pr=p.find('w:pPr',NS)
        if pr.find('w:keepNext',NS) is None:E.SubElement(pr,q('keepNext'))
    return p

def build():
    if TARGET.exists():raise ValueError('Preserve existing r6')
    TMP.mkdir(parents=True,exist_ok=True)
    raw=SOURCE.read_bytes();(TMP/'source-snapshot.docx').write_bytes(raw)
    with ZipFile(SOURCE) as z:parts={p:z.read(p) for p in z.namelist()}
    doc=E.fromstring(parts['word/document.xml']);body=doc.find('w:body',NS);seq=list(body)
    first=next(i for i,p in enumerate(seq) if text(p)=='KẾT LUẬN')
    last=next(i for i,p in enumerate(seq) if text(p)=='TÀI LIỆU THAM KHẢO')
    heading=next(p for p in seq[first:last] if text(p)=='1 Kết quả')
    prose=next(p for p in seq[first:last] if text(p).startswith('Đóng góp hiện tại là'))
    content=[
        (True,'1 Kết quả thực tế'),
        (False,'Scanofy đã tích hợp bốn engine OCR, chuẩn hóa đầu ra và dựng cây nội dung bằng luật kết hợp LightGBM v1. Hệ thống có không gian đọc tài liệu, Canvas, sáu tác vụ LLM và liên kết truy nguyên về nguồn.'),
        (False,'Trên bộ tám trang đã khóa, MinerU đạt CER 18,5%. Nhóm kiểm thử liên quan đạt 127 ca. Lượt đánh giá LLM gốc có 24/60 kết quả hợp lệ về kỹ thuật; chưa có kết quả đánh giá lại đầy đủ sau sửa lỗi.'),
        (True,'2 Đóng góp của phần AI'),
        (False,'Đề tài xây dựng pipeline LightGBM v2 từ nhãn nguồn đa bố cục, đối sánh đầu ra engine đến huấn luyện và đánh giá theo family. Bộ pilot gồm 12 nguồn, 59 trang; mô hình sử dụng 55 đặc trưng, tăng cường thiếu bbox và ghép tiêu đề nhiều dòng. Các đối chứng và thí nghiệm loại bỏ làm rõ đóng góp của dữ liệu đa engine và tín hiệu cấu trúc.'),
        (False,'Trên năm nguồn mới, hybrid đã đóng băng nâng F1 tiêu đề PaddleOCR từ 0,440 lên 0,804 và độ đúng mục cha từ 0,071 lên 0,275. Trên MinerU, hybrid giữ F1 0,945 và đúng cha 0,960 nhờ nhánh luật. Kết quả cho thấy lợi ích trên đầu ra OCR khó, đồng thời cho thấy nhận đúng tiêu đề chưa bảo đảm dựng đúng cây.'),
        (True,'3 Hạn chế còn lại'),
        (False,'Nhãn và alignment v2 do trợ lý AI tự kiểm, chưa được duyệt độc lập. Bộ giữ ngoài chỉ có năm family, thiếu sách giáo khoa và tiêu đề cấp 4; chưa có cohort v2 đầy đủ cho Vintern/Chandra. Độ đúng mục cha trên PaddleOCR còn thấp, còn v2 đơn lẻ chưa tốt hơn v1 trên MinerU; mô hình ứng dụng vẫn giữ v1.'),
        (False,'Các tác vụ LLM chưa được chấm đầy đủ về độ đúng, mức bám nguồn và tính hữu ích; chưa có đánh giá với người dùng. Vì vậy, kết quả hiện tại chứng minh khả năng tổ chức cấu trúc và truy nguyên nội dung trong phạm vi thực nghiệm, chưa đủ để khẳng định tổng quát hóa hoặc hiệu quả học tập.'),
    ]
    replacements=[paragraph(heading if is_heading else prose,value,is_heading) for is_heading,value in content]
    old_words=sum(len(text(p).split()) for p in seq[first+1:last])
    # Keep the conclusion chapter heading, replace its body and remove the long roadmap table.
    for p in seq[first+1:last]:body.remove(p)
    anchor=seq[last]
    for p in replacements:anchor.addprevious(p)
    assert [E.tostring(p) for p in list(body)[:first+1]]==[E.tostring(p) for p in seq[:first+1]]
    parts['word/document.xml']=E.tostring(doc,encoding='UTF-8',xml_declaration=True,standalone=True)
    settings=E.fromstring(parts['word/settings.xml']);update=settings.find('w:updateFields',NS)
    if update is None:update=E.SubElement(settings,q('updateFields'))
    update.set(q('val'),'true');parts['word/settings.xml']=E.tostring(settings,encoding='UTF-8',xml_declaration=True,standalone=True)
    with ZipFile(TARGET,'w',ZIP_DEFLATED) as z:
        for name,data in parts.items():z.writestr(name,data)
    words=sum(len(value.split()) for _,value in content)
    audit=dict(source=str(SOURCE),source_sha256=sha256(raw).hexdigest(),output=str(TARGET),scope='Conclusion body only; refresh TOCs to remove roadmap table entry.',conclusion_words_before=old_words,conclusion_words_after=words,reduction_pct=round(100*(1-words/old_words),1),chapters_1_2_3_unchanged_before_native_refresh=True)
    (TMP/'build-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    (TMP/'artifact.md').write_text('Scoped conclusion rewrite from current r5; preserve chapters 1–3, covers, bibliography, styles and geometry. Three short sections: measured results, AI contribution, remaining limitations. Remove roadmap table, refresh TOC/figure-table lists. No new experiments or model changes. Export native PDF and inspect every page.',encoding='utf-8')
    render=(ROOT/'tmp/render-report-r5-wps.ps1').read_text(encoding='utf-8-sig').replace('r5-trong-tam-chuong-2-3','r6-ket-luan-ngan-gon').replace('tmp\\report-r5','tmp\\report-r6')
    (ROOT/'tmp/render-report-r6-wps.ps1').write_text(render,encoding='utf-8-sig')
    print(json.dumps(audit,ensure_ascii=False,indent=2))

if __name__=='__main__':build()
