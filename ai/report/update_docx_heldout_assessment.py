"""Add the disclosed assistant-reviewed held-out assessment to a new r4 report.

Only document/settings XML are patched; all source r3 package parts are retained.
The source remains unchanged. A native editor may subsequently refresh fields.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as E

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'outputs/BaoCaoDACN2_23AI049_23AI034.r3-minh-hoa.docx'
TARGET=ROOT/'outputs/BaoCaoDACN2_23AI049_23AI034.r4-danh-gia-nguon-moi.docx'
STUDY=ROOT/'ai/evaluation_runs/heading-v2-heldout-agent-review-r1'
TMP=ROOT/'tmp/report-heldout-r4'
NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
def q(s):return '{'+NS['w']+'}'+s
def node(name,**attrs):
    n=E.Element(q(name))
    for k,v in attrs.items():n.set(q(k),str(v))
    return n
def text(n):return ''.join(n.xpath('.//w:t/text()',namespaces=NS))
def replace(n,value):
    ts=n.findall('.//w:t',NS)
    if not ts:raise ValueError('Expected text pattern')
    ts[0].text=value
    ts[0].set('{http://www.w3.org/XML/1998/namespace}space','preserve')
    for t in ts[1:]:t.text=''
def clean(n):
    for t in n.iter():
        for k in list(t.attrib):
            if E.QName(k).localname in {'paraId','textId','rsidR','rsidP','rsidRPr','rsidRDefault'}:del t.attrib[k]
    for b in n.xpath('.//w:bookmarkStart|.//w:bookmarkEnd',namespaces=NS):b.getparent().remove(b)
    return n
def number(n):return f'{n:.3f}'.replace('.',',')

def build():
    if TARGET.exists():raise ValueError('r4 already exists; preserve it')
    result=json.loads((STUDY/'assessment.json').read_text(encoding='utf-8'))
    records=json.loads((STUDY/'records.json').read_text(encoding='utf-8'))
    before_hash=sha256(SOURCE.read_bytes()).hexdigest()
    with ZipFile(SOURCE) as z:parts={n:z.read(n) for n in z.namelist()}
    doc=E.fromstring(parts['word/document.xml']);body=doc.find('w:body',NS)
    ps=body.findall('w:p',NS)
    find=lambda prefix:next(p for p in reversed(ps) if text(p).startswith(prefix))
    anchor=find('KẾT LUẬN')
    templates=dict(h2=find('Thực nghiệm LightGBM v2 trên pilot'),h3=find('Câu hỏi nghiên cứu và phạm vi'),
                   body=find('Đối với RQ1'),caption=find('Bảng 3.13:'),reference=find('[8]'))
    tbase=next(t for t in body.findall('w:tbl',NS) if [text(c) for c in t.find('w:tr',NS).findall('w:tc',NS)]==['Biến thể','Engine','F1','Đúng cấp','Đúng cha'])
    def para(value,role='body'):
        p=clean(deepcopy(templates[role]));replace(p,value)
        if role in {'h2','h3','caption'}:
            pr=p.find('w:pPr',NS)
            if pr is None:pr=node('pPr');p.insert(0,pr)
            if pr.find('w:keepNext',NS) is None:pr.append(node('keepNext'))
        anchor.addprevious(p)
        return p
    def table(headers,rows,widths):
        t=node('tbl');pr=deepcopy(tbase.find('w:tblPr',NS));t.append(pr)
        for name in ('tblW','tblLayout'):
            e=pr.find('w:'+name,NS)
            if e is None:e=node(name);pr.append(e)
            if name=='tblW':e.set(q('w'),str(sum(widths)));e.set(q('type'),'dxa')
            else:e.set(q('type'),'fixed')
        grid=node('tblGrid');t.append(grid)
        for width in widths:grid.append(node('gridCol',w=width))
        templates_rows=tbase.findall('w:tr',NS)
        for i,values in enumerate([headers]+rows):
            original=templates_rows[0 if i==0 else 1]
            cells=original.findall('w:tc',NS)
            tr=node('tr');rp=node('trPr');rp.append(node('cantSplit'))
            if i==0:rp.append(node('tblHeader'))
            tr.append(rp)
            for j,value in enumerate(values):
                c=clean(deepcopy(cells[min(j,len(cells)-1)]));replace(c,str(value))
                cp=c.find('w:tcPr',NS)
                if cp is None:cp=node('tcPr');c.insert(0,cp)
                cw=cp.find('w:tcW',NS)
                if cw is None:cw=node('tcW');cp.append(cw)
                cw.set(q('w'),str(widths[j]));cw.set(q('type'),'dxa')
                for extra in cp.findall('w:gridSpan',NS)+cp.findall('w:vMerge',NS):cp.remove(extra)
                for p in c.findall('w:p',NS):
                    pp=p.find('w:pPr',NS)
                    if pp is None:pp=node('pPr');p.insert(0,pp)
                    for keep in pp.findall('w:keepNext',NS):pp.remove(keep)
                    if i==0:pp.append(node('keepNext'))
                tr.append(c)
            t.append(tr)
        anchor.addprevious(t)

    # Correct historical tense and avoid retaining a "no new source" claim.
    old=find('Trước khi có nguồn kiểm thử mới, cấu hình hybrid_r1')
    replace(old,'Trước khi thu thập năm nguồn mới, cấu hình hybrid_r1, v2, B0–B2 và hai mô hình đơn giản đã được đóng băng bằng hash model, adapter, luật ghép và mã chấm điểm (heading-v2-freeze-r1). Tiêu chí đặt trước: hybrid_r1 có độ đúng cha cao hơn B2 ít nhất 0,05 trên PaddleOCR, không thấp hơn B2 quá 0,02 trên MinerU và F1 MinerU không giảm quá 0,01. Hình 3.7 mô tả quy trình tại thời điểm thiết lập protocol. Kết quả trên nguồn giữ ngoài với nhãn do trợ lý AI tự kiểm được trình bày ở mục tiếp theo; đây chưa phải kiểm định có nhãn duyệt độc lập.')
    old=find('Riêng phần nâng cấp heading v2 đã chạy thêm nhóm kiểm thử liên quan:')
    replace(old,'Nhóm kiểm thử liên quan đến heading/hierarchy/engine có 127 ca đạt trong vòng hoàn thiện này, gồm các ca dữ liệu, alignment, đối chứng, ghép fragment, receipt người duyệt và tách đánh giá tự kiểm khỏi test chính thức. Đây là số ca trong nhóm regression được chạy, có thể chồng với bộ backend lịch sử ở Bảng 3.6; không cộng trực tiếp thành tổng kiểm thử ứng dụng.')
    old=find('-  Xây dựng Interactive Workspace có Canvas')
    replace(old,'-  Xây dựng Interactive Workspace có Canvas và truy nguyên nguồn. Nhóm regression liên quan đến v2 đạt 127 ca; kết quả kiểm thử ứng dụng lịch sử ở Bảng 3.6 được giữ riêng để tránh cộng trùng.')

    para('Đánh giá model đã đóng băng trên năm nguồn mới','h2')
    para('Nguồn dữ liệu, nhãn và giới hạn độc lập','h3')
    para('Sau giai đoạn development, nhóm bổ sung năm nguồn chưa dùng huấn luyện gồm hai văn bản pháp luật scan, hai bài báo hai cột và một báo cáo. Mỗi nguồn có năm trang, tổng 25 trang và năm family; MinerU/PaddleOCR hoàn tất đủ 10 lượt. Quy tắc chọn nguồn và cấu hình model đã có trước khi chấm. Bộ này không có sách giáo khoa và chưa có heading cấp 4, nên không đại diện toàn bộ miền tài liệu của hệ thống [12].')
    para('Nhãn cuối gồm 104 node, trong đó 55 heading cấu trúc; phần còn lại phân biệt tên tài liệu, header/footer, caption, nhãn khung và body. Nhãn và alignment được trợ lý AI đối chiếu ảnh gốc và tự kiểm. Một lượt duyệt của người dùng trên Thông tư 32 được giữ trong lịch sử, nhưng chưa có hai người kiểm tra toàn bộ bản nhãn cuối. Vì vậy, kết quả được gọi là đánh giá trên nguồn giữ ngoài với nhãn tự kiểm, không phải benchmark có ground truth độc lập.')
    para('Bảng 3.14: Phạm vi nguồn giữ ngoài và heading đã tự kiểm','caption')
    names=[('legal-tt32-2020-dieu-le-truong','Thông tư 32','Pháp luật, scan',12),('legal-nd81-2021-hoc-phi','Nghị định 81','Pháp luật, scan',10),('paper-ctu-7031','Bài báo Cần Thơ','Bài báo, hai cột',10),('paper-udjst-9661','Bài báo Đà Nẵng','Bài báo, hai cột',17),('report-unesco-srgbv-vn-2016','Báo cáo UNESCO','Báo cáo, số',6)]
    table(['Nguồn','Bố cục','Số trang','Heading nguồn'],[(name,layout,'5',str(h)) for _,name,layout,h in names],[2700,2500,1300,2000])
    para('Trước prediction, toàn bộ nhãn, alignment, output OCR và record được lưu snapshot/hash. Khôi phục Điều 4 bị thiếu và vùng Điều 6 của Thông tư 32; sửa các liên kết heading nhiều dòng bị lẫn thân bài ở cột đối diện. Những sửa này dựa trên ảnh/text/bbox và thực hiện trước khi mở điểm model, không điều chỉnh GT theo kết quả dự đoán. Hợp đồng feature, trọng số, adapter, routing và luật ghép vẫn đúng freeze-r1; không huấn luyện lại hoặc đổi ngưỡng.')
    para('Kết quả theo engine và đối chứng','h3')
    para('Bảng 3.15 dùng cùng phép chấm node nguồn như development: F1 phát hiện heading, đúng depth và đúng cha end-to-end, macro theo family. Heading bị mất hoặc bị gộp vào body vẫn nằm trong mẫu số. Candidate v2 là mixed_bbox_dropout; bản “+ ghép” dùng bộ ghép đã khóa; hybrid_r1 dùng luật khi engine có nhãn heading và dùng candidate sau ghép trong trường hợp còn lại. Điểm dưới đây lấy từ một lượt suy luận đã lưu, không chọn lần chạy tốt nhất [12].')
    para('Bảng 3.15: Kết quả trên nguồn giữ ngoài với nhãn do trợ lý tự kiểm','caption')
    labels={'B0_engine':'B0 cấp engine','B1_rules':'B1 luật','B2_v1_integrated':'B2 luật + LightGBM v1','candidate_v2':'Candidate LightGBM v2','candidate_v2_merged':'Candidate v2 + ghép','hybrid_r1':'Hybrid đã đóng băng','logistic':'Hồi quy logistic','random_forest':'Random forest'}
    rows=[]
    for key,stats in result['summary'].items():
        for engine,values in stats['per_engine'].items():
            rows.append((labels[key],'MinerU' if engine=='mineru' else 'PaddleOCR',number(values['f1']),number(values['level_accuracy']),number(values['parent_accuracy'])))
    table(['Phương pháp','Engine','F1','Đúng cấp','Đúng cha'],rows,[3150,1350,1300,1300,1400])
    para('Nguồn: assessment.json và records.json của heading-v2-heldout-agent-review-r1 [12]. Nhãn/đối sánh tự kiểm, chỉ năm family; không diễn giải điểm là kết quả nghiệm thu độc lập.')
    para('Trên MinerU, hybrid giữ F1 0,945 và đúng cha 0,960, bằng B2 vì nhánh routing chọn bộ luật. LightGBM v2 đơn lẻ đạt F1 tương đương theo macro nhưng đúng cha chỉ 0,725; không có cơ sở thay toàn bộ v1 bằng classifier. Trên PaddleOCR, hybrid tăng F1 từ 0,440 lên 0,804 và đúng cha từ 0,071 lên 0,275. So candidate chưa ghép, bản ghép tăng F1 từ 0,759 lên 0,804 và đúng cha từ 0,189 lên 0,275; việc bổ sung heading không bảo đảm khôi phục đủ quan hệ cây.')
    para('Các tiêu chí số học đặt trước đều được đáp ứng trên bản nhãn này. Tuy nhiên, chênh lệch đúng cha hybrid−B2 trên PaddleOCR là +0,205 với khoảng bootstrap percentile 95% [−0,031; +0,441]; chênh lệch F1 +0,365 có khoảng [−0,004; +0,734]. Hai khoảng đều chứa 0 và chỉ dựa trên năm family. Không kết luận cải thiện có ý nghĩa thống kê, không suy ra đạt yêu cầu học phần từ các ngưỡng nghiên cứu.')
    para('Phân tích lỗi và khả năng khôi phục cây','h3')
    para('Bảng 3.16: Kết quả từng nguồn trên PaddleOCR (nhãn tự kiểm)','caption')
    rows=[]
    for key,name,_,_ in names:
        b=next(r for r in records if r['source_id']==key and r['engine']=='paddleocr' and r['variant']=='B2_v1_integrated')
        h=next(r for r in records if r['source_id']==key and r['engine']=='paddleocr' and r['variant']=='hybrid_r1')
        rows.append((name,number(b['f1']),number(h['f1']),number(b['parent_accuracy']),number(h['parent_accuracy'])))
    table(['Nguồn','B2 F1','Hybrid F1','B2 đúng cha','Hybrid đúng cha'],rows,[3000,1300,1400,1400,1400])
    para('Nghị định 81 cho thấy rõ giới hạn của độ đo phát hiện: hybrid có F1 0,824 nhưng đúng cha bằng 0 vì không phát hiện được các heading chương cần làm cha. Với Thông tư 32, F1 0,957 nhưng đúng cha chỉ 0,333; việc bỏ Chương I làm nhiều Điều bị gắn vào gốc tài liệu. Vì vậy hướng cải tiến quan trọng là bảo toàn heading tổ tiên và quan hệ chuỗi, không chỉ nhận đúng từng dòng có chữ “Điều”.')
    para('Hai bài báo hai cột làm lộ vấn đề thứ tự đọc: các dòng liên tiếp trong một heading có thể bị xen một dòng body ở cột khác. Alignment đã được sửa theo nguồn, nhưng bộ ghép suy luận vẫn giữ nguyên luật đã khóa nên chưa giải quyết hết trường hợp này. Hai nhãn Tóm tắt/Abstract của bài Đà Nẵng bị gộp với nội dung trong cả hai engine; chúng vẫn bị phạt như lỗi segmentation, không loại khỏi mẫu số để tăng điểm.')
    para('Hybrid còn 24 lỗi sai cha, 17 lượt bỏ heading có alignment thuần/tách, 4 sai cấp, 5 dự đoán thừa và 4 ca segmentation. Các nhóm có thể chồng lấp; tất cả 24 lỗi sai cha thuộc PaddleOCR. Trên MinerU, các khoản “d)”, “đ)” hoặc số “2.”, “3.” trong Điều luật có thể bị nâng nhầm thành mục. Đây là các lỗi cấu trúc có thể quan sát trong demo đối chiếu, không phải bằng chứng rằng OCR đã mất toàn bộ văn bản.')
    para('Hồi quy logistic cạnh tranh ở development nhưng trên hai bài báo PaddleOCR sinh 84 và 152 dự đoán heading, so với 10 và 17 heading nguồn; F1 tương ứng chỉ 0,191 và 0,178. Điều này cho thấy cần đối chứng trên nguồn mới, không chọn thuật toán chỉ từ pilot. Dù hybrid đạt điểm trung bình cao hơn trong đợt này, không thay đổi candidate/routing hoặc thông số theo các lỗi vừa thấy rồi báo lại cùng bộ như test mới.')
    para('Phạm vi sử dụng kết quả và khả năng tái lập','h3')
    para('Artifact lưu assessment-lock.json, snapshot nguồn/nhãn/alignment, 80 bộ prediction của tám phương pháp trên 10 output, records.json, errors.json và demo HTML. Metadata ghi formal_test=false, independent_labels=false, models_retuned=false và deployment_approved=false. Đã kiểm hash đầu/cuối và không thay artifact ứng dụng. Các nguồn đã được mở điểm được đánh dấu exposure; nếu dùng chúng để sửa thuật toán, lần xác nhận sau cần nguồn khác.')
    para('Đồ án đã có một vòng nghiên cứu tái lập từ nguồn, nhãn và OCR đến đối chứng, ablation, đánh giá giữ ngoài và phân tích lỗi. Giới hạn còn lại là nhãn chưa được duyệt độc lập, chỉ năm family, thiếu SGK/cấp 4 trong bộ mới và chưa có cohort Vintern/Chandra. Kết quả phù hợp để trình bày như thực nghiệm có giới hạn; không thay thế benchmark độc lập hoặc chứng minh hệ thống hiểu đầy đủ ngữ nghĩa tài liệu.')

    conclusion=find('-  Giữ bản tích hợp luật + LightGBM v1')
    replace(conclusion,text(conclusion)+' Trên năm nguồn mới với nhãn do trợ lý AI tự kiểm, hybrid đã khóa giữ F1/đúng cha MinerU 0,945/0,960 và đạt PaddleOCR 0,804/0,275, so với 0,440/0,071 của B2. Đây chưa là kiểm định có nhãn duyệt độc lập và chưa triển khai thay model ứng dụng.')
    limits=next(p for p in ps if text(p).startswith('Đóng góp hiện tại là tổ chức cấu trúc'))
    replace(limits,'Đóng góp hiện tại là tổ chức cấu trúc và khai thác nội dung có truy nguyên. Pilot đã dùng để thiết kế feature; bộ giữ ngoài năm nguồn mới chỉ có pháp luật, bài báo và báo cáo, chưa có SGK hoặc cấp 4. Nhãn và alignment do trợ lý AI tự kiểm, chưa có hai người duyệt độc lập; độ đúng cha PaddleOCR còn thấp dù F1 tăng. Chưa có cohort v2 đầy đủ cho Vintern/Chandra, chất lượng LLM chưa được chấm rubric đủ bộ và chưa có đánh giá người dùng. Cần nguồn/template mới, duyệt độc lập và protocol khóa trước để xác nhận các cải tiến tiếp theo.')
    cursor=templates['reference']
    for value in [
        '[9] LightGBM contributors, “Features: histogram-based learning and leaf-wise tree growth,” LightGBM Documentation, https://lightgbm.readthedocs.io/en/stable/Features.html, truy cập ngày 17/12/2026.',
        '[10] LightGBM contributors, “Parameters,” LightGBM Documentation, https://lightgbm.readthedocs.io/en/stable/Parameters.html, truy cập ngày 17/12/2026.',
        '[11] Nhóm phát triển Scanofy, “LightGBM v2 — nhãn pilot và phân tích chuyển miền giữa các engine,” báo cáo nội bộ, 17/12/2026. Tệp docs/HEADING_LEVELS_V2_PILOT_TRAINING.md; study ai/evaluation_runs/heading-v2-pilot-final02.',
        '[12] Nhóm phát triển Scanofy, “Đánh giá LightGBM v2 trên năm nguồn giữ ngoài với nhãn do trợ lý AI tự kiểm,” báo cáo thực nghiệm nội bộ, 17/12/2026. Study: ai/evaluation_runs/heading-v2-heldout-agent-review-r1; các tệp assessment-lock.json, assessment.json, records.json và errors.json.']:
        ref=clean(deepcopy(templates['reference']));replace(ref,value);cursor.addnext(ref);cursor=ref
    for f in doc.findall('.//w:fldChar',NS):
        if f.get(q('fldCharType'))=='begin':f.set(q('dirty'),'true')
    settings=E.fromstring(parts['word/settings.xml']);update=settings.find('w:updateFields',NS)
    if update is None:update=node('updateFields');settings.append(update)
    update.set(q('val'),'true')
    patches={'word/document.xml':E.tostring(doc,xml_declaration=True,encoding='UTF-8',standalone=True),
             'word/settings.xml':E.tostring(settings,xml_declaration=True,encoding='UTF-8',standalone=True)}
    with ZipFile(SOURCE) as zin,ZipFile(TARGET,'w',ZIP_DEFLATED) as zout:
        for info in zin.infolist():zout.writestr(info,patches.get(info.filename,parts[info.filename]))
    with ZipFile(TARGET) as z:
        assert set(z.namelist())==set(parts)
        changed=[n for n,v in parts.items() if z.read(n)!=v]
    assert set(changed)==set(patches)
    assert sha256(SOURCE.read_bytes()).hexdigest()==before_hash
    TMP.mkdir(exist_ok=True)
    audit=dict(source=str(SOURCE),source_sha256=before_hash,output=str(TARGET),patched_parts=changed,
               preserved_parts=len(parts)-2,added_tables=3,study=str(STUDY),independent_labels=False)
    (TMP/'package-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    (TMP/'artifact.md').write_text('''# Scoped r4 assessment supplement
Reference: outputs/BaoCaoDACN2_23AI049_23AI034.r3-minh-hoa.docx; hash in package-audit.json.
Preserve all cover pages, existing images (17 inline drawings), styles, numbering, sections and page geometry.
Edit scope: historical no-new-test sentence, test-count summaries, new section 3.8 before conclusion, conclusions/limitations, bibliography [12].
New tables clone existing blue-header, 11pt table design; total width 8500twips, header repeated, rows kept intact.
Only document.xml/settings.xml patched before native field refresh; all other ZIP members byte-identical.
Results from immutable assistant-reviewed held-out assessment; do not claim independent human validation or deployment.
Native rendering and field refresh tracked separately after this build.
''',encoding='utf-8')
    print(json.dumps(audit,ensure_ascii=False,indent=2))

if __name__=='__main__':build()
