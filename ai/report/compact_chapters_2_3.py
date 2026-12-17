"""Produce r5 from the user's saved r4; scope is chapters 2/3 and their references.

Keep covers, current chapter 1, conclusion wording, styles, geometry and media.
Only document/settings XML change before the native field-refresh pass.
"""
from copy import deepcopy
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as E

ROOT=Path(__file__).resolve().parents[2]
TMP=ROOT/'tmp/report-r5'
SOURCE=ROOT/'outputs/BaoCaoDACN2_23AI049_23AI034.r4-danh-gia-nguon-moi.docx'
TARGET=ROOT/'outputs/BaoCaoDACN2_23AI049_23AI034.r5-trong-tam-chuong-2-3.docx'
EVIDENCE=ROOT/'outputs/bang-chung-bao-cao-r5'
NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
def q(name):return '{'+NS['w']+'}'+name
def tag(name,**attrs):
    e=E.Element(q(name))
    for k,v in attrs.items():e.set(q(k),str(v))
    return e
def text(e):return ''.join(e.xpath('.//w:t/text()',namespaces=NS))
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def num(x):return f'{x:.3f}'.replace('.',',')
def clean(e):
    for b in e.xpath('.//w:bookmarkStart|.//w:bookmarkEnd',namespaces=NS):b.getparent().remove(b)
    return e
def replace(e,value):
    ts=e.findall('.//w:t',NS)
    if not ts:raise ValueError('No text slot')
    ts[0].text=value;ts[0].set('{http://www.w3.org/XML/1998/namespace}space','preserve')
    for t in ts[1:]:t.text=''
def plain(p,value):
    """Clone the paragraph/run formatting; replace prose without stale fields."""
    p=clean(deepcopy(p));r=deepcopy(p.find('w:r',NS))
    if r is None:r=tag('r')
    for c in list(r):
        if c.tag!=q('rPr'):r.remove(c)
    t=tag('t');t.text=value;t.set('{http://www.w3.org/XML/1998/namespace}space','preserve');r.append(t)
    for c in list(p):
        if c.tag!=q('pPr'):p.remove(c)
    p.append(r)
    return p
def prop(p,name,value=None):
    pr=p.find('w:pPr',NS)
    if pr is None:pr=tag('pPr');p.insert(0,pr)
    for old in pr.findall('w:'+name,NS):pr.remove(old)
    pr.append(tag(name,**({'val':value} if value is not None else {})))

def build():
    TMP.mkdir(exist_ok=True,parents=True)
    if TARGET.exists():raise ValueError('Preserve existing r5 output')
    source_bytes=SOURCE.read_bytes()
    snapshot=TMP/'source-snapshot.docx'
    # The extraction snapshot records the user's chapter-1 changes, not the older r4.
    if snapshot.exists() and snapshot.read_bytes()!=source_bytes:
        raise ValueError('Source changed during the edit; refresh the snapshot explicitly')
    snapshot.write_bytes(source_bytes)
    with ZipFile(snapshot) as z:parts={n:z.read(n) for n in z.namelist()}
    doc=E.fromstring(parts['word/document.xml']);body=doc.find('w:body',NS)
    old=list(body)
    def find(s):return next(e for e in old if text(e)==s)
    start=find('THIẾT KẾ VÀ XÂY DỰNG HỆ THỐNG');chapter3=find('THỰC NGHIỆM VÀ ĐÁNH GIÁ');end=find('KẾT LUẬN')
    i0,i1,i2=map(old.index,(start,chapter3,end))
    before_words=sum(len(text(e).split()) for e in old[i0:i2])
    # Templates use the user's own style IDs, numbering and direct formatting.
    templates={
        'body':next(e for e in old if text(e).startswith('Hệ thống gồm frontend Next.js')),
        'h2':find('Kiến trúc tổng quan'),
        'h3':find('Nhãn nguồn và quy ước cây chuẩn'),
        'figure':next(e for e in reversed(old) if text(e).startswith('Hình 2.1:')),
        'caption':next(e for e in reversed(old) if text(e).startswith('Bảng 2.1:')),
        'reference':next(e for e in old if text(e).startswith('[12]')),
    }
    base_table=next(e for e in old if e.tag==q('tbl') and text(e).startswith('Tham sốGiá trịVai trò'))
    source_tables={}
    for caption in old:
        t=text(caption)
        if t.startswith('Bảng '):
            j=old.index(caption)
            candidates=[e for e in old[max(0,j-2):j+3] if e.tag==q('tbl')]
            if candidates:source_tables[t.split(':')[0]]=candidates[0]
    figures={}
    for i,e in enumerate(old):
        if text(e).startswith('Hình ') and e.find('.//w:drawing',NS) is None:
            if i and old[i-1].find('.//w:drawing',NS) is not None:
                figures[text(e).split(':')[0]]=old[i-1]
    new=[];table_no=Counter();fig_no=Counter();chapter=2
    def p(value,kind='body'):
        e=plain(templates[kind],value)
        if kind in ('h2','h3','caption'):prop(e,'keepNext')
        elif kind=='figure':prop(e,'keepNext','0')
        new.append(e);return e
    def h(value):return p(value,'h2')
    def sh(value):return p(value,'h3')
    def figure(key,label,max_width=None):
        image=deepcopy(figures[key]);new.append(image)
        prop(image,'keepNext')
        # Image dimensions follow the original; only cap oversized portrait illustrations.
        if max_width:
            nsd={'wp':'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing','a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
            ext=image.find('.//wp:extent',nsd)
            if ext is not None and int(ext.get('cx'))>max_width:
                ratio=max_width/int(ext.get('cx'));cy=round(int(ext.get('cy'))*ratio)
                ext.set('cx',str(max_width));ext.set('cy',str(cy))
                for e in image.findall('.//a:xfrm/a:ext',nsd):e.set('cx',str(max_width));e.set('cy',str(cy))
        fig_no[chapter]+=1;p(f'Hình {chapter}.{fig_no[chapter]}: {label}','figure')
    def table(label,headers,rows,widths):
        table_no[chapter]+=1
        p(f'Bảng {chapter}.{table_no[chapter]}: {label}','caption')
        t=tag('tbl');pr=deepcopy(base_table.find('w:tblPr',NS));t.append(pr)
        for name in ('tblW','tblLayout'):
            e=pr.find('w:'+name,NS)
            if e is None:e=tag(name);pr.append(e)
            if name=='tblW':e.set(q('w'),str(sum(widths)));e.set(q('type'),'dxa')
            else:e.set(q('type'),'fixed')
        grid=tag('tblGrid');t.append(grid)
        for width in widths:grid.append(tag('gridCol',w=width))
        base_rows=base_table.findall('w:tr',NS)
        for i,values in enumerate([headers]+list(rows)):
            tr=tag('tr');rp=tag('trPr');rp.append(tag('cantSplit'))
            if i==0:rp.append(tag('tblHeader'))
            tr.append(rp);base_cells=base_rows[0 if i==0 else 1].findall('w:tc',NS)
            for j,value in enumerate(values):
                c=clean(deepcopy(base_cells[min(j,len(base_cells)-1)]))
                cp=c.find('w:tcPr',NS)
                for name in ('gridSpan','vMerge'):
                    for e in cp.findall('w:'+name,NS):cp.remove(e)
                cw=cp.find('w:tcW',NS)
                if cw is None:cw=tag('tcW');cp.append(cw)
                cw.set(q('w'),str(widths[j]));cw.set(q('type'),'dxa')
                ps=c.findall('w:p',NS);slot=ps[0]
                for extra in ps[1:]:c.remove(extra)
                replacement=plain(slot,str(value));c.replace(slot,replacement)
                pp=replacement.find('w:pPr',NS)
                if pp is not None:
                    for keep in pp.findall('w:keepNext',NS):pp.remove(keep)
                keep_table=(chapter==2 and table_no[chapter]==4) or (chapter==3 and table_no[chapter] in (8,10))
                if i==0 or (keep_table and i<len(rows)):prop(replacement,'keepNext')
                tr.append(c)
            t.append(tr)
        new.append(t)

    # CHAPTER 2: implemented design, no repeated theory or experimental discussion.
    new.append(deepcopy(start));h('Kiến trúc tổng quan')
    p('Scanofy gồm frontend Next.js, backend FastAPI và các tiến trình OCR chạy nền trên CPU. Sau khi tải lên, tài liệu được phân tích đặc điểm, chọn engine, nhận dạng, chuẩn hóa và kiểm tra chất lượng. Khi người dùng mở tài liệu, hệ thống dựng cây nội dung, hiển thị nguồn và thực hiện tác vụ AI theo mục (Hình 2.1).')
    p('Ứng dụng hiện sử dụng luật kết hợp LightGBM v1 để dựng cây. LightGBM v2 được triển khai thành pipeline nghiên cứu riêng, có dữ liệu, huấn luyện và đánh giá; chưa thay mô hình trong ứng dụng.')
    figure('Hình 2.1','Luồng vận hành hiện tại của Scanofy',4114800)

    h('Nhận dạng, chuẩn hóa và kiểm tra chất lượng')
    p('File Profiler xác định loại tệp, số trang, tỉ lệ trang có lớp chữ và điểm scan. Router chọn engine theo các điều kiện ở Bảng 2.1; ảnh và PDF scan ưu tiên MinerU, dùng PaddleOCR khi cần dự phòng. Nhánh chữ viết tay dựa vào lựa chọn của người dùng hoặc tín hiệu được cung cấp, chưa có mô hình tự phát hiện chữ viết tay trong File Profiler.')
    table('Luật chọn engine trong mã nguồn hiện tại',['Điều kiện','Engine chính','Dự phòng'],[
        ('DOCX; PDF số hoặc PDF hỗn hợp','MinerU','Theo trạng thái engine'),
        ('Ảnh JPG/PNG/WEBP','MinerU','PaddleOCR'),
        ('PDF scan, điểm scan ≥ 0,5','MinerU','PaddleOCR'),
        ('Người dùng chọn viết tay/hỗn hợp hoặc handwriting_score ≥ 0,4','Chandra','Theo trạng thái engine')],[4800,1900,1800])
    p('Mỗi engine có adapter và normalizer riêng. Adapter thực thi với giới hạn thời gian; normalizer đưa đầu ra về Page/Block/Span. Tọa độ được chuẩn hóa về khoảng 0–1; các trường không có dữ liệu được để trống. Kết quả gốc được giữ để đối chiếu khi người dùng chỉnh sửa.')
    table('Dữ liệu chuẩn hóa dùng chung',['Thực thể','Thông tin lưu'],[
        ('Page','Số trang, kích thước, ảnh nguồn, góc xoay nếu có.'),
        ('Block','Văn bản, loại khối, bbox, thứ tự đọc, engine và độ tin cậy nếu có.'),
        ('Span','Văn bản và vị trí chi tiết bên trong khối.')],[1900,6600])
    p('Quality Gate phát hiện thiếu trang, thiếu chữ ở trang nguồn có văn bản, vùng thiếu tọa độ và độ tin cậy nhận dạng thấp của PaddleOCR. Kết quả gồm accept, review hoặc reject kèm lý do. Đây là kiểm tra chất lượng đầu ra quan sát được, không phải ước lượng độ chính xác OCR.')

    h('Dựng cây nội dung trong ứng dụng')
    p('Bộ dựng cây ưu tiên luật với các tiền tố Chương/Bài/Điều và hệ đánh số mục. Khi engine trả cấp đồng nhất, LightGBM v1 bổ sung cấp cho các tiêu đề không đánh số có bbox; khi engine có hệ cấp phân biệt, bộ dựng cây sử dụng tín hiệu đó. Phạm vi áp dụng mô hình được minh họa ở Hình 2.2.')
    p('Sau khi xác định cấp, thuật toán duyệt tiêu đề theo thứ tự đọc bằng ngăn xếp: bỏ các mục đang mở có cấp lớn hơn hoặc bằng cấp hiện tại, rồi chọn mục còn lại gần nhất làm cha. Mỗi nút giữ block nguồn và dải trang. Người dùng có thể đổi tên, sửa mục cha và dựng lại cây.')
    figure('Hình 2.2','Xác định cấp tiêu đề và dựng cây bằng ngăn xếp')

    h('Xây dựng mô hình LightGBM v2')
    p('V2 học nhãn 0–4 từ nhiều bố cục và hai engine MinerU/PaddleOCR. Pipeline gồm gán nhãn trên nguồn, đối sánh block, trích đặc trưng, huấn luyện theo family và đánh giá ngoài fold. Hình 2.3 trình bày cách chia fold và huấn luyện [11].')
    figure('Hình 2.5','Chia fold theo family và huấn luyện LightGBM v2')
    sh('Dữ liệu nguồn và đối sánh')
    p('Mỗi node nguồn lưu văn bản, vai trò, depth, parent_id và vùng trang. Tiêu đề cấu trúc được phân biệt với tên tài liệu, caption, header/footer, nhãn khung và body; node cha nằm ngoài đoạn trích chỉ dùng làm ngữ cảnh. Nhãn được đối chiếu với ảnh trang và lưu lịch sử sửa đổi.')
    p('Bộ đối sánh sử dụng chữ và vùng trang, xét từ một đến bốn block liên tiếp. Điểm đề xuất kết hợp 0,75 độ tương tự văn bản và 0,25 chồng lấp vùng, trừ 0,025 cho mỗi block bổ sung. Các quan hệ một–một, tách, gộp và chưa khớp được giữ riêng; vùng có khả năng chứa heading chưa khớp không bị gán thành mẫu âm. Nhãn pilot tự kiểm và alignment proposal chưa được coi là nhãn duyệt độc lập.')
    sh('Đặc trưng và cách huấn luyện')
    p('Bộ heading-context-v2.3 có 55 đặc trưng: 29 đặc trưng nền, 12 ngữ cảnh và 14 đặc trưng bổ sung chịu lỗi OCR/cấu trúc. Feature chỉ lấy từ đầu ra OCR của tài liệu đang xử lý, không sử dụng nhãn chuẩn khi suy luận.')
    table('Các nhóm đặc trưng của LightGBM v2',['Nhóm','Đặc trưng tiêu biểu'],[
        ('Hình học tương đối','Cỡ chữ ước lượng so với thân bài, thụt lề, độ rộng, khoảng cách trước/sau.'),
        ('Văn bản và đánh số','Độ dài, tỉ lệ hoa, tiền tố và độ sâu đánh số chịu lỗi mất dấu/khoảng trắng.'),
        ('Ngữ cảnh','Loại khối lân cận, tỉ số cỡ chữ, đánh số cùng mức, vị trí gần hình/bảng.'),
        ('Cấu trúc','structural_rank_hint, tín hiệu Chương/Bài/Điều, bài tập và nhãn khung.'),
        ('Engine và dữ liệu thiếu','block_type, engine_level, prev_type, next_type, bbox_missing.')],[2500,6000])
    p('Cỡ chữ được ước lượng từ bbox và nội dung, không phải font metadata chính xác. Khi thiếu bbox, extractor dùng cờ dữ liệu thiếu và các giá trị quy ước. structural_rank_hint chỉ là đặc trưng đầu vào; quyết định cuối do mô hình học từ dữ liệu.')
    p('Huấn luyện dùng trọng số nghịch đảo số mẫu của family kết hợp nghịch đảo căn bậc hai tần suất lớp, sau đó chuẩn hóa tổng trọng số. Cấu hình mixed_bbox_dropout tạo hai biểu diễn cho mỗi mẫu train: bản gốc có trọng số 0,75 và bản trích lại sau khi bỏ bbox có trọng số 0,25. Validation giữ nguyên đầu ra OCR thật; tăng cường không làm tăng số nguồn độc lập.')
    table('Cấu hình huấn luyện LightGBM v2',['Tham số','Giá trị','Mục đích'],[
        ('Mục tiêu','Đa lớp 0–4','Nhận diện heading và dự đoán cấp.'),
        ('n_estimators / learning_rate','180 / 0,04','Số vòng boosting và tốc độ học.'),
        ('num_leaves / min_child_samples','7 / 3','Giới hạn độ phức tạp cây.'),
        ('reg_lambda','2,0','Điều chuẩn L2.'),
        ('random_state / n_jobs','17 / 4','Tái lập và giới hạn luồng CPU.'),
        ('Categorical','block_type, prev_type, next_type','Dùng khi có trong biến thể.')],[3000,2200,3300])
    p('Ba fold được chia theo 11 family; mọi trang và output engine cùng family đi cùng fold. Mỗi vòng chỉ fit trên hai fold, dự đoán fold còn lại rồi ghép kết quả ngoài fold để chấm. Tham số giữ cố định giữa các biến thể. Sau đánh giá, mô hình cuối được fit trên toàn pilot để tạo artifact suy luận [11].')
    sh('Ghép tiêu đề và cấu hình kết hợp')
    p('Bộ ghép fragment nối tiền tố với tên mục, tiêu đề in hoa nhiều dòng và tiêu đề đánh số bị xuống dòng bằng chữ OCR, bbox và thứ tự đọc. Mỗi nhóm giữ các block nguồn nhưng chỉ tạo một dự đoán tiêu đề. Cấu hình hybrid_r1 dùng nhánh luật khi output có ít nhất hai block heading/title; trường hợp còn lại dùng v2 sau ghép.')
    p('Bộ giải mã chuỗi có phạt nhảy cấp đã được thử nhưng không cải thiện nên không bật trong cấu hình cuối. Model, feature, adapter và luật ghép được khóa bằng hash trước khi đánh giá năm nguồn mới; v2 chưa tích hợp thay v1 [12].')

    h('Tác vụ AI theo mục tài liệu')
    p('Hệ thống lấy nội dung của mục đang chọn và mục con, chia đoạn tối đa 2.400 ký tự, giữ mã block và vị trí ký tự để truy nguyên. LLM có sẵn nhận nguồn cùng chỉ dẫn và JSON schema. Kết quả được lưu theo nguồn, tác vụ, tùy chọn và mô hình để mở lại khi yêu cầu trùng.')
    table('Sáu tác vụ đã triển khai',['Tác vụ','Đầu ra'],[
        ('Tóm tắt','Các ý chính kèm trích dẫn nguồn.'),('Dịch','Bản dịch Anh ↔ Việt theo đoạn.'),
        ('Trắc nghiệm','Câu hỏi, bốn lựa chọn, đáp án và giải thích.'),('Tự luận','Câu hỏi, gợi ý đáp án và tiêu chí chấm.'),
        ('Giải thích','Diễn giải nội dung, công thức và ký hiệu.'),('Flashcards','Thẻ hai mặt có nguồn.')],[2300,6200])
    p('Backend kiểm tra ba điều kiện: JSON đúng schema, mã đoạn thuộc nguồn đã gửi và câu trích tồn tại trong đoạn. So khớp bỏ qua khác biệt định dạng nhưng lưu lại văn bản nguồn. Kết quả không hợp lệ bị từ chối. Kiểm tra này xác nhận khả năng truy nguyên, chưa đánh giá độ đúng về nghĩa.')

    h('Giao diện và truy nguyên nguồn')
    p('Interactive Workspace gồm mục lục bên trái, tài liệu gốc hoặc Canvas ở giữa và bảng AI bên phải (Hình 2.4). Người dùng chọn mục để đọc, tạo tác vụ AI hoặc đưa nội dung lên Canvas. Nút “Xem nguồn” mở đúng trang, khoanh vùng block và tô câu trích.')
    p('Canvas hỗ trợ kéo thả mục, đoạn trích, hình và kết quả AI; có nút bấm thay thế thao tác kéo thả. Trắc nghiệm và flashcards có thể đưa vào phiên ôn tập theo hộp Leitner. Tiến độ đọc và lịch ôn được lưu trên trình duyệt; màn hình hẹp sử dụng ngăn kéo cho hai bảng bên.')
    figure('Hình 2.7','Giao diện đọc tài liệu, Canvas và bảng AI',4754880)

    # CHAPTER 3: measured cohorts stay separate; numeric rows read from artifacts.
    chapter=3;new.append(deepcopy(chapter3));h('Dữ liệu và thiết lập đánh giá')
    p('Thực nghiệm tách ba nội dung: nhận dạng văn bản, khôi phục cấu trúc và tác vụ LLM. Các bộ dữ liệu ở Bảng 3.1 được chấm riêng; không gộp CER với F1 cấu trúc hoặc coi các output engine của cùng nguồn là mẫu độc lập.')
    table('Các bộ dữ liệu đã sử dụng',['Nội dung','Quy mô','Phạm vi'],[
        ('OCR','8 trang văn bản trong pilot MDPBench 20 trang','4 loại tài liệu; 5 trang có output chấm được của cả bốn engine.'),
        ('LightGBM v1','54 bài Wikipedia; 4.142 block, 732 heading','6-fold theo bài; bổ sung 4 tài liệu ngoài miền với 194 heading.'),
        ('LightGBM v2 – development','12 nguồn, 59 trang, 11 family','3 SGK, 3 bài báo, 3 báo cáo, 3 pháp luật; 24 output hai engine.'),
        ('V2 – nguồn giữ ngoài','5 nguồn, 25 trang, 5 family','2 pháp luật scan, 2 bài báo hai cột, 1 báo cáo; 10 output.'),
        ('Tác vụ LLM','10 mục thuộc 5 tài liệu','6 tác vụ, tổng 60 cặp mục–tác vụ ở lượt gốc.')],[2200,3000,3300])
    p('Các lượt OCR được thực hiện trên CPU Ryzen 7 5800H, không dùng CUDA. MinerU 4.2.3 và PaddleOCR 3.3.2 chạy trực tiếp; Vintern-1B-v3.5 dùng hai tile, tối đa 2.048 token; Chandra OCR 2 Q4_K_M chạy qua llama.cpp, tối đa 4.096 token. Nhãn OCR và v2 do trợ lý đối chiếu nguồn, chưa duyệt độc lập; kết quả được trình bày như thực nghiệm có giới hạn [11–13].')

    h('Kết quả nhận dạng văn bản')
    p('Tám trang dùng để chấm CER/WER đã khóa nguồn, văn bản chuẩn và quy ước chấm. Mỗi engine chạy một lượt. Điểm tính gộp trên các trang có output chấm được; số trang được ghi kèm để tránh so sánh các phạm vi khác nhau [13].')
    table('Kết quả OCR trên bộ tám trang đã khóa',['Engine','Trang','CER','WER','Lỗi dấu','Mất hết dấu'],[
        ('MinerU','8/8','18,5%','20,2%','5,7%','0,7%'),
        ('Chandra Q4','7/8','33,7%','30,4%','2,0%','0,4%'),
        ('PaddleOCR v3','8/8','56,9%','92,0%','98,2%','85,6%'),
        ('PaddleOCR v5 mobile','8/8','55,0%','86,7%','79,9%','53,2%'),
        ('Vintern-1B','6/8','94,4%','109,5%','10,3%','1,2%')],[2350,900,1150,1150,1400,1550])
    p('MinerU có đủ 8/8 trang chấm được và CER 18,5%. Trên năm trang chung của cả bốn engine, CER Chandra là 21,4%, MinerU 28,1%, PaddleOCR v3 61,3% và Vintern 126,4%; CER có thể vượt 100% khi sinh thêm hoặc lặp chữ. Các điểm này chỉ áp dụng cho cấu hình CPU và bộ trang đã đo.')
    p('PaddleOCR còn yếu về dấu tiếng Việt: PP-OCRv5 mobile giảm tỉ lệ mất hết dấu từ 85,6% xuống 53,2% nhưng lỗi dấu vẫn 79,9%. Chandra có trường hợp tự thêm mô tả hình và bị cắt ở giới hạn token; Vintern bị cắt ở hai trang, đồng thời lặp chữ trên trang đề thi. Đây là các dạng đầu vào nhiễu cần tính đến khi khôi phục cấu trúc.')
    figure('Hình 3.1','CER và lỗi dấu trên các trang có output chấm được')

    h('Kết quả nền của LightGBM v1')
    p('V1 học 29 đặc trưng từ các bài Wikipedia được in thành PDF và xử lý bằng MinerU. Nhãn tiêu đề lấy từ cấu trúc bài gốc rồi đối sánh với block OCR. Bảng 3.3 trình bày trung bình kiểm định chéo sáu fold theo bài và đánh giá riêng trên bốn tài liệu ngoài miền; hai bộ có quy ước và phạm vi riêng [14].')
    table('V1 trên Wikipedia và bốn tài liệu ngoài miền',['Phương pháp','Wikipedia\nF1 / đúng cha','Ngoài miền\nF1 / đúng cha'],[
        ('Cấp engine','0,966 / 0,114','0,879 / 0,199'),
        ('Luật phiên bản đầu','0,967 / 0,097','0,917 / 0,546'),
        ('LightGBM đơn lẻ','0,984 / 0,900','0,615 / 0,309'),
        ('Luật + LightGBM v1','0,967 / 0,884','0,917 / 0,687')],[3300,2600,2600])
    p('LightGBM đơn lẻ giảm F1 từ 0,984 trên Wikipedia xuống 0,615 trên bộ ngoài miền, trong đó không phát hiện được heading của bài báo. Bản kết hợp giữ F1 0,917 và đúng cha 0,687 trên bộ bốn tài liệu. Kết quả cho thấy cần bổ sung bố cục và đầu ra engine khác; chưa đủ để khẳng định tổng quát hóa vì bộ ngoài miền nhỏ và chưa có người duyệt thứ hai.')

    h('Thực nghiệm LightGBM v2 trên development')
    sh('Dữ liệu và chia fold')
    p('Pilot có 176 node: 101 heading quan sát, một heading cha ngoài đoạn trích và các vai trò khác. Heading quan sát ở cấp 1/2/3/4 lần lượt là 25/58/12/6. Có 3.559 block thuần để huấn luyện, trong đó 183 mẫu heading trên hai engine; đây không phải 183 heading nguồn độc lập [11].')
    p('Ba fold giữ ngoài lần lượt 4, 5 và 3 tài liệu, tương ứng 4, 4 và 3 family. Toàn bộ điểm dưới đây lấy từ prediction ngoài fold, macro theo family. Do pilot đã được dùng để phân tích lỗi và phát triển đặc trưng, kết quả là bằng chứng development.')
    sh('Đóng góp của dữ liệu và đặc trưng')
    pilot=read(ROOT/'ai/evaluation_runs/heading-v2-pilot-final02/summary.json')['variants']
    variants=[('mineru_only','Chỉ học MinerU'),('paddle_only','Chỉ học PaddleOCR'),('mixed_baseline','Hai engine, đặc trưng nền'),('mixed_full','Thêm đặc trưng cấu trúc/OCR'),('mixed_neutral','Bỏ tín hiệu engine trực tiếp'),('mixed_bbox_dropout','Thêm tăng cường thiếu bbox'),('mixed_no_rank_dropout','Bỏ nhóm rank/ngữ cảnh cấu trúc')]
    def pair(stats,engine):
        v=stats['per_engine'][engine];return num(v['f1'])+' / '+num(v['parent_accuracy'])
    table('Thí nghiệm v2 cùng fold và tham số',['Biến thể','MinerU\nF1 / đúng cha','PaddleOCR\nF1 / đúng cha'],[(label,pair(pilot[k],'mineru'),pair(pilot[k],'paddleocr')) for k,label in variants],[3600,2450,2450])
    p('Mô hình chỉ học MinerU đạt F1 0,754 trên MinerU nhưng chỉ 0,065 trên PaddleOCR. Học hai engine nâng F1 PaddleOCR lên 0,512; bổ sung đặc trưng nâng lên 0,717. Tăng cường thiếu bbox đưa cấu hình mixed_bbox_dropout lên F1 0,838/0,729 và đúng cha 0,718/0,340 trên MinerU/PaddleOCR.')
    p('Khi bỏ nhóm rank và ngữ cảnh cấu trúc, đúng cha giảm còn 0,412/0,188. Loại bỏ tín hiệu engine trực tiếp cũng không giúp cả hai engine cùng tốt hơn. Các thí nghiệm này cho thấy đóng góp của dữ liệu đa engine và đặc trưng cấu trúc trong phạm vi pilot.')
    sh('Đối chứng và ghép tiêu đề nhiều dòng')
    compare=read(ROOT/'ai/evaluation_runs/heading-v2-pilot-compare03/summary.json')['variants']
    structure=read(ROOT/'ai/evaluation_runs/heading-v2-pilot-structure05/summary.json')['variants']
    methods=[('Cấp engine',compare['B0_engine']),('Luật',compare['B1_rules']),('Luật + v1',compare['B2_v1_integrated']),('Hồi quy logistic',compare['logistic']),('Random forest',compare['random_forest']),('LightGBM v2',pilot['mixed_bbox_dropout']),('V2 + ghép',structure['candidate|merged|cost=0']),('Hybrid',structure['route_candidate|merged'])]
    table('Đối chứng cùng protocol trên development',['Phương pháp','MinerU\nF1 / đúng cha','PaddleOCR\nF1 / đúng cha'],[(name,pair(s,'mineru'),pair(s,'paddleocr')) for name,s in methods],[3600,2450,2450])
    p('Trên MinerU, luật + v1 đạt đúng cha 0,750, cao hơn v2 đơn lẻ 0,718. Trên PaddleOCR, v2 đạt 0,340 so với 0,079 của luật + v1; logistic đạt 0,411, cho thấy LightGBM chưa vượt mọi đối chứng. Sau ghép, đúng cha v2 trên PaddleOCR tăng từ 0,340 lên 0,376.')
    p('Bộ ghép khôi phục 15/15 heading tách dòng của PaddleOCR và 4/4 của MinerU trong pilot; có ba nhóm ghép sai không chạm heading nguồn. Luật ghép được phát triển khi đã xem pilot nên kết quả này thuộc development. Bộ giải mã phạt nhảy cấp giảm đúng cha MinerU từ 0,718 xuống 0,706 và không cải thiện PaddleOCR, vì vậy không được chọn.')
    figure('Hình 3.5','Ví dụ ghép tiêu đề từ đầu ra PaddleOCR thực tế')
    sh('Các lỗi còn lại')
    p('Với v2 đơn lẻ, MinerU còn 13 heading bị bỏ sót và 8 sai cha; PaddleOCR còn 28 heading bỏ sót và 30 sai cha. Các lỗi chính là nhầm số bài tập/nhãn khung thành mục, tiêu đề nhiều dòng và mất heading cha. Sách giáo khoa là nhóm yếu nhất: F1 0,543, đúng cha 0,313 khi gộp hai engine [11].')
    figure('Hình 3.3','Sơ đồ minh họa các dạng lỗi cấu trúc trong pilot')

    h('Đánh giá cấu hình đóng băng trên năm nguồn mới')
    p('Trước khi chấm nguồn mới, nhóm khóa model, đặc trưng, adapter, luật ghép và tiêu chí trong freeze-r1. Bộ giữ ngoài có 104 node, gồm 55 heading; tất cả 10 lượt OCR hoàn tất. Nhãn cuối và alignment được trợ lý đối chiếu ảnh nguồn, chưa có hai người duyệt độc lập [12].')
    table('Năm nguồn giữ ngoài đã đánh giá',['Nguồn','Bố cục','Trang','Heading'],[
        ('Thông tư 32','Pháp luật, scan','5','12'),('Nghị định 81','Pháp luật, scan','5','10'),
        ('Bài báo Cần Thơ','Bài báo, hai cột','5','10'),('Bài báo Đà Nẵng','Bài báo, hai cột','5','17'),('UNESCO','Báo cáo, số','5','6')],[2700,3000,1300,1500])
    p('Nhãn, alignment và input được khóa snapshot trước prediction; tám phương pháp được chạy một lần, lưu 80 bộ prediction. B2 là bản tích hợp luật + LightGBM v1. Không huấn luyện lại hay điều chỉnh ngưỡng sau khi xem điểm. Các chỉ số đúng cấp/cha vẫn tính heading bị bỏ sót là sai.')
    held=read(ROOT/'ai/evaluation_runs/heading-v2-heldout-agent-review-r1/assessment.json')
    labels=[('B0_engine','Cấp engine'),('B1_rules','Luật'),('B2_v1_integrated','Luật + LightGBM v1'),('candidate_v2','LightGBM v2'),('candidate_v2_merged','V2 + ghép'),('hybrid_r1','Hybrid đóng băng'),('logistic','Hồi quy logistic'),('random_forest','Random forest')]
    def triple(s,engine):
        v=s['per_engine'][engine];return ' / '.join(num(v[k]) for k in ('f1','level_accuracy','parent_accuracy'))
    table('Kết quả nguồn giữ ngoài, macro theo family',['Phương pháp','MinerU\nF1 / cấp / cha','PaddleOCR\nF1 / cấp / cha'],[(label,triple(held['summary'][key],'mineru'),triple(held['summary'][key],'paddleocr')) for key,label in labels],[2900,2800,2800])
    p('Trên PaddleOCR, hybrid tăng F1 từ 0,440 lên 0,804 và đúng cha từ 0,071 lên 0,275. Ghép dòng đóng góp thêm so với v2 đơn lẻ: F1 0,759 → 0,804, đúng cha 0,189 → 0,275. Trên MinerU, hybrid giữ F1 0,945 và đúng cha 0,960 nhờ nhánh luật; v2 đơn lẻ chỉ đạt đúng cha 0,725.')
    records=read(ROOT/'ai/evaluation_runs/heading-v2-heldout-agent-review-r1/records.json')
    by={(r['source_id'],r['engine'],r['variant']):r for r in records}
    sources=[('legal-tt32-2020-dieu-le-truong','Thông tư 32'),('legal-nd81-2021-hoc-phi','Nghị định 81'),('paper-ctu-7031','Bài báo Cần Thơ'),('paper-udjst-9661','Bài báo Đà Nẵng'),('report-unesco-srgbv-vn-2016','UNESCO')]
    def recvalue(source,method,key):
        r=by[(source,'paddleocr',method)]
        return num(r.get('metrics',r.get('score',r))[key])
    rows=[]
    for sid,name in sources:
        rows.append((name,*[recvalue(sid,m,k) for m,k in [('B2_v1_integrated','f1'),('hybrid_r1','f1'),('B2_v1_integrated','parent_accuracy'),('hybrid_r1','parent_accuracy')]]))
    table('Kết quả từng nguồn trên PaddleOCR',['Nguồn','B2 F1','Hybrid F1','B2 cha','Hybrid cha'],rows,[2900,1350,1450,1350,1450])
    p('Nghị định 81 có F1 0,824 nhưng đúng cha bằng 0 do bỏ sót heading Chương. Thông tư 32 có F1 0,957 nhưng đúng cha chỉ 0,333 vì mất Chương I. Trên bài báo Đà Nẵng, hybrid kém B2: thứ tự đọc hai cột và heading bị gộp body còn gây lỗi. Vì vậy, tăng phát hiện tiêu đề chưa bảo đảm khôi phục đúng cây.')
    table('Nhóm lỗi của hybrid trên nguồn giữ ngoài',['Nhóm lỗi','MinerU','PaddleOCR'],[
        ('Bỏ heading có alignment thuần/tách','1','16'),('Sai cấp','0','4'),('Sai mục cha','0','24'),('Dự đoán thừa','4','1'),('Heading gộp body / segmentation','2','2')],[5000,1750,1750])
    p('Các nhóm lỗi có thể chồng lấp. Sai cha tập trung ở PaddleOCR; trên MinerU, một số khoản d)/đ) và số 2./3. bị nhầm thành mục. Logistic sinh 84 và 152 heading trên hai bài báo PaddleOCR có 10 và 17 heading nguồn, nên F1 chỉ 0,191 và 0,178. Kết quả trên nguồn mới cho thấy cần giữ đối chứng và báo riêng từng loại tài liệu.')
    p('Chênh lệch đúng cha so với B2 trên PaddleOCR là +0,205 với khoảng bootstrap percentile 95% [−0,031; +0,441]; chênh lệch F1 là +0,365 với khoảng [−0,004; +0,734]. Cả hai chứa 0. Chỉ có năm family, chưa có SGK/cấp 4 và nhãn chưa độc lập, nên chưa kết luận cải thiện có ý nghĩa thống kê. Model ứng dụng vẫn giữ v1.')
    p('Minh chứng được lưu trong assessment-lock.json, assessment.json, records.json, errors.json và demo index.html của lượt đánh giá [12]. Các nguồn đã mở điểm được đánh dấu; nếu dùng lỗi này để cải tiến, cần nguồn khác cho lần xác nhận sau.')

    h('Kết quả các tác vụ LLM')
    prop(p('Lượt gốc chạy sáu tác vụ trên 10 mục thuộc năm tài liệu, tổng 60 lượt gọi openai/gpt-oss-120b qua Groq. Có 24/60 kết quả hợp lệ về kỹ thuật (40%). Bảng 3.10 lấy từ nhật ký real-v1 [15].'),'keepNext')
    table('Kết quả kỹ thuật của lượt LLM gốc',['Tác vụ','Hợp lệ','Thời gian TB (s)'],[
        ('Tóm tắt','3/10','7,3'),('Dịch','3/10','4,9'),('Trắc nghiệm','3/10','3,8'),('Tự luận','6/10','6,2'),('Giải thích','4/10','5,4'),('Flashcards','5/10','5,5')],[3900,2000,2600])
    p('Trong 36 lượt không hợp lệ có 20 lỗi API, 13 trích dẫn không khớp, hai yêu cầu dịch quá dài và một nội dung bị cắt. Hệ thống đã bổ sung xử lý ngân sách token, báo lỗi nhà cung cấp và so khớp trích dẫn có chuẩn hóa định dạng. Nhật ký real-v2 có 11 lượt, real-v3 có 25 lượt; chưa đủ vòng chạy lại 60 cặp cùng protocol để báo tỉ lệ sau sửa hoặc điểm chất lượng theo rubric.')

    h('Kiểm chứng phần mềm và khả năng tái lập')
    p('Nhóm kiểm thử liên quan được chạy lại khi hoàn thiện báo cáo; toàn bộ 127 ca đạt, không có lỗi hoặc ca bỏ qua. Kết quả JUnit và kiểm tra demo được lưu trong gói bằng chứng [16].')
    table('Các kiểm tra có nhật ký đối chiếu',['Nhóm','Phạm vi','Kết quả'],[
        ('Dữ liệu và mô hình v2','Nhãn, chia family, alignment, đối chứng, review và assessment','62/62 ca đạt'),
        ('Cây và đa engine','Dựng cây, độ đo, điều phối và chuẩn hóa engine','65/65 ca đạt'),
        ('Demo nguồn giữ ngoài','10 phần đối chiếu; 50 liên kết ảnh; desktop và mobile','Đủ liên kết, không có lỗi JavaScript')],[2400,3900,2200])
    # The assessment limits are already stated in 3.5/3.6; avoid another repeated closing paragraph.

    # Validate table references in prose while replacing the scope.
    assert table_no[2]==5 and table_no[3]==11
    assert fig_no[2]==4 and fig_no[3]==3
    for e in old[i0:i2]:body.remove(e)
    pos=list(body).index(end)
    for e in new:body.insert(pos,e);pos+=1
    # Only fix external cross references invalidated by the new table order.
    for e in list(body)[pos:]:
        if e.tag==q('p') and 'Bảng 3.6' in text(e):
            replace(e,text(e).replace('Bảng 3.6','mục 3.7'))
        if e.tag==q('p') and text(e).startswith('-  Xây dựng Interactive Workspace có Canvas'):
            replace(e,'-  Xây dựng Interactive Workspace có Canvas và truy nguyên nguồn. Nhóm kiểm thử liên quan đạt 127 ca; nhật ký và phạm vi kiểm tra được trình bày tại mục 3.7.')
    references=[
        '[13] Nhóm phát triển Scanofy, “So sánh OCR trên tám trang đã khóa,” 14/12/2026. Báo cáo: docs/TEXT8_FOUR_ENGINE_COMPARISON.md; kết quả tại ai/evaluation_runs/.',
        '[14] Nhóm phát triển Scanofy, “Kết quả LightGBM v1 và đánh giá ngoài miền,” 15/12/2026. Báo cáo và số liệu: ai/heading_levels/results/.',
        '[15] Nhóm phát triển Scanofy, “Đánh giá tác vụ LLM trên tài liệu thật.” Nhật ký: ai/llm_evaluation/runs/real-v1, real-v2 và real-v3.',
        '[16] Nhóm phát triển Scanofy, “Gói kiểm chứng báo cáo r5,” 17/12/2026. Nhật ký và danh mục bằng chứng: outputs/bang-chung-bao-cao-r5/.',
    ]
    ref_anchor=next(e for e in body if text(e).startswith('[12]'))
    for value in references:
        e=plain(templates['reference'],value);ref_anchor.addnext(e);ref_anchor=e
    parts['word/document.xml']=E.tostring(doc,encoding='UTF-8',xml_declaration=True,standalone=True)
    settings=E.fromstring(parts['word/settings.xml']);update=settings.find('w:updateFields',NS)
    if update is None:update=tag('updateFields');settings.append(update)
    update.set(q('val'),'true');parts['word/settings.xml']=E.tostring(settings,encoding='UTF-8',xml_declaration=True,standalone=True)
    with ZipFile(TARGET,'w',ZIP_DEFLATED) as z:
        for name,data in parts.items():z.writestr(name,data)
    after_words=sum(len(text(e).split()) for e in new)
    EVIDENCE.mkdir(exist_ok=True)
    (EVIDENCE/'regression.xml').write_bytes((TMP/'regression.xml').read_bytes())
    (EVIDENCE/'demo-browser-audit.json').write_bytes((ROOT/'tmp/report-heldout-r4/demo-browser-audit.json').read_bytes())
    tests=E.parse(str(TMP/'regression.xml'))
    assert len(tests.findall('.//testcase'))==127 and not tests.findall('.//failure') and not tests.findall('.//error') and not tests.findall('.//skipped')
    evidence_paths=[ROOT/'be/app/services/router.py',ROOT/'be/app/services/file_profiler.py',ROOT/'be/app/services/quality_gate.py',ROOT/'be/app/services/hierarchy.py',ROOT/'ai/heading_levels/results/metrics.json',ROOT/'ai/heading_levels/results/ood_metrics.json']+[ROOT/'ai/evaluation_runs'/d/'summary.json' for d in ('heading-v2-pilot-final02','heading-v2-pilot-compare03','heading-v2-pilot-structure05')]+[ROOT/'ai/evaluation_runs/heading-v2-heldout-agent-review-r1/assessment.json']
    audit=dict(source=str(SOURCE),source_sha256=sha256(source_bytes).hexdigest(),output=str(TARGET),chapters_2_3_words_before=before_words,chapters_2_3_words_after=after_words,reduction_pct=round((1-after_words/before_words)*100,1),tables=dict(table_no),figures=dict(fig_no),current_chapter_1_preserved=True,source_preserved=True,scope='Chapters 2/3; refreshed TOCs; four evidence bibliography entries and conclusion cross references only.',evidence_sha256={p.relative_to(ROOT).as_posix():sha256(p.read_bytes()).hexdigest() for p in evidence_paths},tests=127)
    (EVIDENCE/'evidence-index.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    (TMP/'build-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in audit.items() if k!='evidence_sha256'},ensure_ascii=False,indent=2))

if __name__=='__main__':build()
