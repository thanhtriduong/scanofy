"""Chot ban nop DACN2 (17/12/2026).

- Dua chu thich bang (style "table of figures") xuong duoi bang.
- Bo trich dan dang [n] trong than bai va bang.
- Thay tai lieu tham khao bang bai bao/dataset (bo muc "Nhom phat trien", tai lieu web).
- Sua mo ta luong he thong cho khop ma nguon (router, quality gate, hierarchy) va thay Hinh 2.2.

Chay: be/.venv/Scripts/python.exe -X utf8 ai/report/chot_ban_nop_20261217.py <vao.docx> <ra.docx>
"""
import copy
import re
import sys
from pathlib import Path

import docx
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.table import Table
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
FIG_2_2 = ROOT / 'outputs/hinh-bao-cao-chot/hinh-2-2-xac-dinh-cap-va-ngan-xep.png'
CITE = re.compile(r'\s?\[\d+(?:\s*[,–\-]\s*\d+)*\]')

REFERENCES = [
    'C. Cui et al., “PaddleOCR 3.0 Technical Report,” arXiv:2507.05595, 2025.',
    'K. T. Doan et al., “Vintern-1B: An Efficient Multimodal Large Language Model for Vietnamese,” '
    'arXiv:2408.12480, 2024.',
    'G. Ke et al., “LightGBM: A Highly Efficient Gradient Boosting Decision Tree,” in Advances in Neural '
    'Information Processing Systems 30 (NeurIPS), 2017.',
    'V. I. Levenshtein, “Binary codes capable of correcting deletions, insertions, and reversals,” '
    'Soviet Physics Doklady, vol. 10, no. 8, pp. 707–710, 1966.',
    'Z. Li et al., “MDPBench: A Benchmark for Multilingual Document Parsing in Real-World Scenarios,” '
    'NeurIPS 2026 Evaluations and Datasets Track, arXiv:2603.28130, 2026. Bộ dữ liệu: '
    'https://huggingface.co/datasets/Delores-Lin/MDPBench.',
    'J. Ma et al., “HRDoc: Dataset and Baseline Method toward Hierarchical Reconstruction of Document '
    'Structures,” in Proc. AAAI Conference on Artificial Intelligence, vol. 37, no. 2, pp. 1870–1877, 2023.',
    'OpenAI, “gpt-oss-120b & gpt-oss-20b Model Card,” arXiv:2508.10925, 2025.',
    'B. Pfitzmann, C. Auer, M. Dolfi, A. S. Nassar and P. Staar, “DocLayNet: A Large Human-Annotated Dataset '
    'for Document-Layout Segmentation,” in Proc. 28th ACM SIGKDD Conference on Knowledge Discovery and Data '
    'Mining (KDD), 2022, doi:10.1145/3534678.3539043.',
    'B. Wang et al., “MinerU: An Open-Source Solution for Precise Document Content Extraction,” '
    'arXiv:2409.18839, 2024.',
]

TEXT_FIXES = {
    'File Profiler xác định loại tệp': (
        'File Profiler xác định loại tệp, số trang, tỉ lệ trang có lớp chữ và điểm scan. Router chọn engine '
        'theo các điều kiện ở Bảng 2.1; ảnh và PDF scan ưu tiên MinerU, chuyển sang PaddleOCR khi MinerU không '
        'sẵn sàng. Nhánh chữ viết tay dựa vào lựa chọn của người dùng hoặc tín hiệu được cung cấp, dùng Chandra '
        'và chuyển sang Vintern khi Chandra không sẵn sàng; File Profiler chưa có mô hình tự phát hiện chữ viết tay.'),
    'Quality Gate phát hiện thiếu trang': (
        'Quality Gate phát hiện thiếu trang, thiếu chữ ở trang nguồn có văn bản, vùng thiếu tọa độ, khối chưa rõ '
        'loại và độ tin cậy nhận dạng thấp của PaddleOCR. Kết quả gồm accept, review hoặc reject kèm lý do. Khi '
        'engine lỗi hoặc kết quả bị reject và người dùng đã chọn engine dự phòng, hệ thống chạy engine đó và đánh dấu các trang '
        'có văn bản khác với lần trước. Đây là kiểm tra chất lượng đầu ra quan sát được, không phải ước lượng độ '
        'chính xác OCR.'),
    'Bộ dựng cây ưu tiên luật': (
        'Bộ dựng cây xét cấp theo thứ tự: tiền tố tên gọi (Phần, Chủ đề, Chương, Bài, Mục, Điều) và số La Mã; '
        'cấp do engine trả về nếu các tiêu đề có ít nhất hai cấp khác nhau; hệ đánh số mục 1., 1.2., a). Khi '
        'engine trả cấp đồng nhất, LightGBM v1 dự đoán cấp cho các tiêu đề không đánh số có bbox. Thứ tự này '
        'được minh họa ở Hình 2.2.'),
}

TABLE_2_1 = [
    ['Điều kiện', 'Engine chính', 'Dự phòng'],
    ['DOCX; PDF số, PDF hỗn hợp hoặc chưa xác định', 'MinerU', 'Không có'],
    ['Ảnh JPG/PNG/WEBP', 'MinerU', 'PaddleOCR'],
    ['PDF scan, điểm scan ≥ 0,5', 'MinerU', 'PaddleOCR'],
    ['Người dùng chọn viết tay/hỗn hợp hoặc handwriting_score ≥ 0,4', 'Chandra', 'Vintern'],
]


def texts(p):
    return list(p.iter(qn('w:t')))


def remove_spans(p_el, pattern):
    """Delete regex matches from a paragraph whose text may be split over runs."""
    nodes = texts(p_el)
    full = ''.join(n.text or '' for n in nodes)
    spans = [m.span() for m in pattern.finditer(full)]
    if not spans:
        return 0
    pos = 0
    for n in nodes:
        t = n.text or ''
        keep = ''.join(ch for k, ch in enumerate(t, start=pos) if not any(a <= k < b for a, b in spans))
        pos += len(t)
        n.text = keep
        n.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
    return len(spans)


def set_text(p_el, value):
    nodes = texts(p_el)
    nodes[0].text = value
    for n in nodes[1:]:
        n.text = ''


def set_ppr(p_el, keep_next=None, before=None, after=None):
    ppr = p_el.get_or_add_pPr()
    if keep_next is not None:
        ppr._remove_keepNext()
        if keep_next:
            ppr.get_or_add_keepNext()
    if before is not None or after is not None:
        sp = ppr.get_or_add_spacing()
        if before is not None:
            sp.set(qn('w:before'), str(before))
        if after is not None:
            sp.set(qn('w:after'), str(after))


def main(src, dst):
    d = docx.Document(src)
    body = d.element.body
    log = {'captions_moved': 0, 'citations_removed': 0, 'text_fixes': 0}

    # 1. Table captions below their tables.
    for p_el in list(body.iterchildren(qn('w:p'))):
        p = Paragraph(p_el, d)
        nxt = p_el.getnext()
        if p.style.name == 'table of figures' and nxt is not None and nxt.tag == qn('w:tbl'):
            nxt.addnext(p_el)
            set_ppr(p_el, keep_next=False, before=120, after=240)
            for cell_p in nxt.iter(qn('w:p')):
                set_ppr(cell_p, keep_next=True)
            log['captions_moved'] += 1

    # 2. References: locate the heading, replace every entry after it.
    heading = next(p for p in d.paragraphs if p.style.name.startswith('Heading 1')
                   and p.text.strip().upper() == 'TÀI LIỆU THAM KHẢO')
    entries = []
    el = heading._p.getnext()
    while el is not None and el.tag == qn('w:p'):
        entries.append(el)
        el = el.getnext()
    assert entries and Paragraph(entries[0], d).text.startswith('[1]'), 'unexpected reference list'
    template = copy.deepcopy(entries[0])
    for e in entries:
        body.remove(e)
    anchor = heading._p
    for ref in REFERENCES:
        new = copy.deepcopy(template)
        set_text(new, ref)
        anchor.addnext(new)
        anchor = new

    # 3. Remove [n] citations everywhere else.
    for p_el in body.iter(qn('w:p')):
        log['citations_removed'] += remove_spans(p_el, CITE)

    # 4. System-flow text fixes.
    for p in d.paragraphs:
        for start, value in TEXT_FIXES.items():
            if p.text.startswith(start):
                set_text(p._p, value)
                log['text_fixes'] += 1
    table = next(Table(t, d) for t in body.iterchildren(qn('w:tbl'))
                 if Table(t, d).rows[0].cells[0].text.strip() == 'Điều kiện')
    for row, values in zip(table.rows, TABLE_2_1):
        for cell, value in zip(row.cells, values):
            set_text(cell.paragraphs[0]._p, value)

    # 5. Figure 2.2 image.
    cap = next(p for p in d.paragraphs if p.style.name == 'Caption' and p.text.startswith('Hình 2.2'))
    pic_p = cap._p.getprevious()
    blip = next(pic_p.iter('{http://schemas.openxmlformats.org/drawingml/2006/main}blip'))
    part = d.part.related_parts[blip.get(qn('r:embed'))]
    part._blob = FIG_2_2.read_bytes()
    w, h = Image.open(FIG_2_2).size
    # Keep the old printed height so Hình 2.3 stays on the same page; the new drawing is narrower instead.
    for ext in list(pic_p.iter(qn('wp:extent'))) + list(pic_p.iter('{http://schemas.openxmlformats.org/drawingml/2006/main}ext')):
        cy = int(ext.get('cy'))
        ext.set('cx', str(round(cy * w / h)))

    d.save(dst)
    print(log)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
