"""Evidence-based editorial review of r6. No experiment/model changes."""
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from lxml import etree as E

ROOT=Path(__file__).resolve().parents[2];TMP=ROOT/'tmp/report-final-review'
SOURCE=ROOT/'outputs/BaoCaoDACN2_23AI049_23AI034.r6-ket-luan-ngan-gon.docx'
TARGET=ROOT/'outputs/BaoCaoDACN2_23AI049_23AI034.ban-nop.docx'
N={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main','m':'http://schemas.openxmlformats.org/officeDocument/2006/math'}
def q(n):return '{'+N['w']+'}'+n
def text(e):return ''.join(e.xpath('.//w:t/text()',namespaces=N))
def replace(e,value):
 ts=e.findall('.//w:t',N)
 if not ts:raise ValueError('No prose slot')
 ts[0].text=value;ts[0].set('{http://www.w3.org/XML/1998/namespace}space','preserve')
 for t in ts[1:]:t.text=''
def keep(e):
 p=e.find('w:pPr',N)
 if p is None:p=E.Element(q('pPr'));e.insert(0,p)
 k=p.find('w:keepNext',N)
 if k is None:k=E.SubElement(p,q('keepNext'))
 k.set(q('val'),'1')

def build():
 if TARGET.exists():raise ValueError('Preserve existing submission output')
 raw=SOURCE.read_bytes();snapshot=TMP/'source-snapshot.docx'
 if snapshot.read_bytes()!=raw:raise ValueError('r6 changed during review; refresh evidence first')
 audit=json.loads((TMP/'number-audit.json').read_text(encoding='utf-8'));assert audit['total']==147 and not audit['failures']
 with ZipFile(SOURCE) as z:parts={n:z.read(n) for n in z.namelist()}
 doc=E.fromstring(parts['word/document.xml']);body=doc.find('w:body',N);seq=list(body);changes=[]
 # Find actual body paragraphs rather than cached table-of-contents entries.
 def find(prefix):return next(e for e in reversed(list(body)) if e.tag==q('p') and text(e).startswith(prefix))
 def edit(prefix,value):
  e=find(prefix);changes.append(dict(before=text(e),after=value));replace(e,value);return e
 before=sum(len(text(e).split()) for e in seq)
 edit('Trong thời đại chuyển đổi số, tài liệu học tập',
      'Đầu ra OCR có thể đọc được chữ nhưng vẫn thiếu cây chương–mục đúng. Tiêu đề bị tách dòng, nhận sai cấp hoặc nhầm với bài tập khiến người dùng khó điều hướng tài liệu và chọn ngữ cảnh cho các tác vụ AI.')
 edit('Scanofy được phát triển nhằm',
      'Scanofy tổ chức nội dung OCR thành cây mục có liên kết về nguồn và hỗ trợ các tác vụ học tập theo mục. Hệ thống tích hợp bốn engine nhận dạng; nghiên cứu LightGBM v2 tập trung vào dự đoán cấp tiêu đề trên dữ liệu đa bố cục của MinerU và PaddleOCR.')
 goals=[
  ('-  Tích hợp, chuẩn hóa và so sánh bốn engine OCR','-  Tích hợp và chuẩn hóa bốn engine OCR; đánh giá văn bản tiếng Việt bằng CER/WER và các chỉ số lỗi dấu.'),
  ('-  Xây dựng Hierarchy Builder gắn','-  Dựng cây nội dung bằng luật kết hợp LightGBM v1, gắn các nút với khối nguồn để điều hướng và chỉnh sửa.'),
  ('-  Xây dựng Interactive Workspace với','-  Xây dựng không gian đọc tài liệu, Canvas và sáu tác vụ LLM có đối chiếu trích dẫn với nguồn.'),
  ('-  Huấn luyện LightGBM dự đoán','-  Nghiên cứu LightGBM v2 trên nhãn nguồn đa bố cục, đa engine; so sánh đối chứng và phân tích lỗi cấp, mục cha.'),
 ]
 for a,b in goals:edit(a,b)
 body.remove(find('-  Đánh giá OCR bằng CER/WER'))
 # The former plan duplicates the objectives and chapters 2/3.
 start=find('3 Nội dung và kế hoạch thực hiện');stop=find('4 Bố cục báo cáo')
 elems=list(body);i,j=elems.index(start),elems.index(stop)
 for e in elems[i:j]:body.remove(e)
 edit('4 Bố cục báo cáo','3 Bố cục báo cáo')
 edit('Scanofy tích hợp 4 engine','Scanofy tích hợp bốn engine cho các hướng tiếp cận này:')
 body.remove(find('Đây là mô hình học có giám sát trên các đặc trưng được trích xuất'))
 edit('Vì vậy, đề tài sử dụng nhãn chung',
      'Đề tài sử dụng nhãn chung trên tài liệu nguồn để đối sánh với từng engine. Dữ liệu được chia theo nhóm nguồn hoặc mẫu trình bày liên quan (family); mọi trang và đầu ra engine của cùng nhóm nằm trong cùng phần chia dữ liệu (fold) nhằm hạn chế rò rỉ.')
 edit('Scanofy sử dụng mô hình ngôn ngữ lớn',
      'Scanofy sử dụng mô hình ngôn ngữ lớn (LLM) có sẵn để sinh nội dung học tập từ mục tài liệu người dùng chọn [5]. Đầu ra được ràng buộc theo cấu trúc quy định và kèm trích dẫn để truy nguyên về nguồn.')
 metric_p=edit('với  lần lượt là số tiêu đề',
      'với TP, FP, FN lần lượt là số tiêu đề phát hiện đúng, dự đoán thừa và bỏ sót. Độ đúng cấp và mục cha tính trên tiêu đề nguồn đủ điều kiện đánh giá, kể cả tiêu đề bị bỏ sót. Trong v2, các chỉ số được lấy trung bình theo family và báo riêng từng engine.')
 for inline_math in metric_p.findall('.//m:oMath',N):inline_math.getparent().remove(inline_math)
 # Preserve OMML formula structures; remove accidental pasted display delimiters only.
 for m in doc.findall('.//m:oMath',N):
  mt=m.findall('.//m:t',N);joined=''.join(t.text or '' for t in mt)
  if joined.startswith('[p(') and joined.endswith('.]'):
   mt[0].text=(mt[0].text or '').lstrip('[')
   mt[-1].text=(mt[-1].text or '').removesuffix(']')
 edit('Bộ đối sánh sử dụng chữ và vùng trang',
      'Đối sánh tự động xét từ một đến bốn block liên tiếp, kết hợp nội dung chữ và vùng trang, có phạt khi ghép nhiều block. Các quan hệ một–một, tách, gộp và chưa khớp được lưu riêng; vùng có khả năng chứa tiêu đề chưa khớp không bị gán thành mẫu âm. Đối sánh pilot chủ yếu là đề xuất tự động, chưa được duyệt độc lập.')
 edit('Bộ heading-context-v2.3 có 55 đặc trưng',
      'Bộ heading-context-v2.3 có 55 đặc trưng: 29 đặc trưng nền, 12 ngữ cảnh và 14 đặc trưng bổ sung chịu lỗi OCR/cấu trúc. Đặc trưng chỉ lấy từ đầu ra OCR của tài liệu đang xử lý, không sử dụng nhãn chuẩn khi suy luận.')
 edit('Cỡ chữ được ước lượng từ bbox và nội dung',
      'Cỡ chữ được ước lượng từ khung bao (bbox) và nội dung, không phải thông tin phông chữ gốc. Khi thiếu bbox, bộ trích đặc trưng dùng cờ dữ liệu thiếu và các giá trị quy ước. structural_rank_hint là đặc trưng đầu vào; quyết định cuối do mô hình học từ dữ liệu.')
 edit('Huấn luyện dùng trọng số nghịch đảo',
      'Huấn luyện cân bằng ảnh hưởng của family và lớp bằng trọng số mẫu. Cấu hình mixed_bbox_dropout tạo hai biểu diễn cho mỗi mẫu: bản gốc nhận 75% khối lượng mẫu, bản bỏ bbox nhận 25%, sau đó chuẩn hóa trọng số. Tập đánh giá giữ nguyên đầu ra OCR thật; tăng cường không làm tăng số nguồn độc lập.')
 edit('Ba fold được chia theo 11 family',
      'Ba fold được chia theo 11 family; mọi trang và đầu ra engine cùng family đi cùng fold. Mỗi vòng huấn luyện trên hai fold, dự đoán fold còn lại rồi ghép kết quả ngoài fold để chấm. Tham số giữ cố định giữa các biến thể [10,11]. Sau đánh giá, mô hình cuối được huấn luyện lại trên toàn pilot để tạo tệp suy luận.')
 edit('Bộ ghép fragment nối tiền tố',
      'Bộ ghép nối tiền tố với tên mục, tiêu đề in hoa nhiều dòng và tiêu đề đánh số bị xuống dòng bằng chữ OCR, bbox và thứ tự đọc. Mỗi nhóm giữ các block nguồn nhưng chỉ tạo một dự đoán tiêu đề. Sau ghép, hybrid_r1 chọn nhánh luật nếu đầu ra gốc có ít nhất hai block heading/title; trường hợp còn lại dùng v2.')
 edit('Bộ giải mã chuỗi có phạt nhảy cấp đã được thử',
      'Bộ giải mã chuỗi có phạt nhảy cấp đã được thử nhưng không cải thiện độ đúng mục cha nên không được chọn. Mô hình, đặc trưng, bộ quy đổi và luật ghép được khóa bằng mã băm trước đánh giá nguồn mới; v2 chưa thay v1 [12].')
 edit('Thực nghiệm tách ba nội dung',
      'Thực nghiệm tách ba nội dung: nhận dạng văn bản, khôi phục cấu trúc và tác vụ LLM. Các bộ ở Bảng 3.1 được chấm riêng. F1, độ đúng cấp và mục cha được trình bày theo tỉ lệ 0–1; CER/WER và lỗi dấu theo phần trăm.')
 edit('Tám trang dùng để chấm CER/WER',
      'Tám trang văn bản trích từ MDPBench [8] đã khóa nguồn, nhãn và quy ước chấm. Mỗi engine chạy một lượt với cấu hình đã nêu. CER/WER tính gộp trên các trang chấm được. Hai cột về dấu dùng các cặp khớp chữ cái gốc có dấu ở ít nhất một phía làm mẫu số [13].')
 edit('V1 học 29 đặc trưng',
      'V1 sử dụng các đặc trưng hình học, văn bản và đầu ra engine từ PDF Wikipedia chạy qua MinerU. Nhãn lấy từ cấu trúc bài gốc rồi đối sánh block OCR. Bảng 3.3 báo trung bình sáu fold theo bài và trung bình bốn tài liệu ngoài miền; đây là các bộ đánh giá riêng của v1 [14].')
 edit('Pilot có 176 node:',
      'Pilot có 176 nút nhãn: 101 tiêu đề quan sát, một tiêu đề cha ngoài đoạn trích và các vai trò khác. Số tiêu đề cấp 1/2/3/4 là 25/58/12/6. Sau đối sánh hai engine, có 3.559 block thuần để huấn luyện, trong đó 183 mẫu tiêu đề; các mẫu lặp theo engine không phải nguồn độc lập [11].')
 edit('Ba fold giữ ngoài lần lượt',
      'Ba fold giữ ngoài lần lượt 4, 5 và 3 tài liệu, tương ứng 4, 4 và 3 family. Điểm lấy từ dự đoán ngoài fold, trung bình theo family. Pilot đã được dùng để phát triển đặc trưng nên đây là kết quả trên tập phát triển (development).')
 edit('Trên MinerU, luật + v1 đạt đúng cha 0,750,',
      'Đầu ra v1 được quy về cùng nhãn nguồn: mỗi mục chỉ tính một lần, bỏ nhãn khung và tên tài liệu, lấy độ sâu từ cây mục. Bộ quy đổi được cố định trước chấm; không thay model v1. Bảng 3.5 dùng cùng fold và phép chấm cho mọi phương pháp, khác bộ v1 ở Bảng 3.3. Trên MinerU, v1 đạt đúng cha 0,750 so với 0,718 của v2; trên PaddleOCR, v2 đạt 0,340, v1 0,079 và logistic 0,411. Ghép dòng nâng đúng cha v2 lên 0,376.')
 edit('Lượt gốc chạy sáu tác vụ trên 10 mục',
      'Lượt gốc chạy sáu tác vụ trên 10 mục thuộc năm tài liệu, tổng 60 yêu cầu tới openai/gpt-oss-120b qua Groq. Có 24/60 kết quả hợp lệ về kỹ thuật (40%). Thời gian ở Bảng 3.10 chỉ tính các lượt thành công, không gồm lượt mở lại kết quả đã lưu [15].')
 edit('Trên năm nguồn mới, hybrid đã đóng băng',
      'Trên năm nguồn mới với nhãn tự kiểm, hybrid đã đóng băng nâng F1 tiêu đề PaddleOCR từ 0,440 lên 0,804 và độ đúng mục cha từ 0,071 lên 0,275. Trên MinerU, hybrid giữ F1 0,945 và đúng cha 0,960 nhờ nhánh luật. Kết quả cho thấy lợi ích trên đầu ra OCR khó; nhận đúng tiêu đề chưa bảo đảm dựng đúng cây.')
 edit('Nhãn và alignment v2 do trợ lý AI tự kiểm,',
      'Nhãn nguồn do trợ lý AI tự kiểm; nhãn và đối sánh chưa được duyệt độc lập. Bộ giữ ngoài chỉ có năm family, thiếu sách giáo khoa và tiêu đề cấp 4; chưa có bộ đánh giá v2 đầy đủ cho Vintern/Chandra. Độ đúng mục cha PaddleOCR còn thấp, còn v2 đơn lẻ chưa tốt hơn v1 trên MinerU; ứng dụng vẫn giữ v1.')
 # Correct a date not established by the model card; retain access date instead.
 edit('[4] Datalab,','[4] Datalab, “Chandra OCR 2,” thẻ mô hình. https://huggingface.co/datalab-to/chandra-ocr-2, truy cập ngày 17/12/2026.')
 edit('[8] Delores-Lin,','[8] Delores-Lin, “MDPBench,” bộ dữ liệu. https://huggingface.co/datasets/Delores-Lin/MDPBench, truy cập ngày 17/12/2026.')
 edit('[9] LightGBM contributors,','[9] LightGBM contributors, “Features,” LightGBM 4.7.0 Documentation. https://lightgbm.readthedocs.io/en/stable/Features.html, truy cập ngày 17/12/2026.')
 edit('[11] Nhóm phát triển Scanofy,','[11] Nhóm phát triển Scanofy, “Thực nghiệm LightGBM v2 trên pilot,” 17/12/2026. Báo cáo: docs/HEADING_LEVELS_V2_PILOT_TRAINING.md; kết quả: ai/evaluation_runs/heading-v2-pilot-final02/.')
 edit('[12] Nhóm phát triển Scanofy,','[12] Nhóm phát triển Scanofy, “Đánh giá nguồn giữ ngoài với nhãn tự kiểm,” 17/12/2026. Báo cáo và số liệu: ai/evaluation_runs/heading-v2-heldout-agent-review-r1/.')
 # Normalize captions: tables above, figures below. Keep headings with their next paragraph.
 moved=[]
 for e in list(body):
  if e.tag!=q('p'):continue
  st=e.find('w:pPr/w:pStyle',N);style=st.get(q('val')) if st is not None else None
  if style in ('2','3','4'):keep(e)
  if style=='24' and text(e).startswith('Bảng '):
   prev=e.getprevious()
   if prev is not None and prev.tag==q('tbl'):
    body.remove(e);prev.addprevious(e);moved.append(text(e))
   keep(e)
 # Keep the short metric definitions with their displayed formulas.
 metric_start=find('Các độ đo đánh giá');metric_stop=find('THIẾT KẾ VÀ XÂY DỰNG HỆ THỐNG')
 metric_nodes=list(body);mi,mj=metric_nodes.index(metric_start),metric_nodes.index(metric_stop)
 for e in metric_nodes[mi:mj-1]:
  if e.tag==q('p'):keep(e)
 # Add the missing 29-feature specification only where it can be stated precisely.
 # Table 3.3's single-model row is the saved no-rule-features variant, not every v1 model.
 e=find('V1 sử dụng các đặc trưng hình học');replace(e,text(e)+' Dòng LightGBM đơn lẻ sử dụng biến thể 29 đặc trưng, bỏ hai đặc trưng luật.')
 parts['word/document.xml']=E.tostring(doc,encoding='UTF-8',xml_declaration=True,standalone=True)
 settings=E.fromstring(parts['word/settings.xml']);u=settings.find('w:updateFields',N)
 if u is None:u=E.SubElement(settings,q('updateFields'))
 u.set(q('val'),'true');parts['word/settings.xml']=E.tostring(settings,encoding='UTF-8',xml_declaration=True,standalone=True)
 with ZipFile(TARGET,'w',ZIP_DEFLATED) as z:
  for name,data in parts.items():z.writestr(name,data)
 record=dict(source=str(SOURCE),source_sha256=sha256(raw).hexdigest(),output=str(TARGET),numeric_checks=147,numeric_mismatches=0,numerical_results_changed=False,paragraph_edits=changes,table_captions_moved_above=moved,math_change='Removed pasted square brackets from softmax display only.',total_words_before=before,total_words_after=sum(len(text(e).split()) for e in body))
 (TMP/'editorial-audit.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
 (TMP/'artifact.md').write_text('Final review of r6. Preserve report design, equations, empirical tables, covers and source. Remove duplicate plan/objectives, clarify evidence boundaries, v1 adapter, LLM successful-only timing, mean aggregation, hybrid merge order and diacritic denominator; correct captions/heading pagination. 147 read-only numeric checks passed. No model, code-inference, OCR or data-label changes.',encoding='utf-8')
 render=(ROOT/'tmp/render-report-r6-wps.ps1').read_text(encoding='utf-8-sig').replace('r6-ket-luan-ngan-gon','ban-nop').replace('tmp\\report-r6','tmp\\report-final-review')
 (ROOT/'tmp/render-report-submission-wps.ps1').write_text(render,encoding='utf-8-sig')
 print(json.dumps({k:v for k,v in record.items() if k not in ('paragraph_edits','table_captions_moved_above')},ensure_ascii=False,indent=2))

if __name__=='__main__':build()
