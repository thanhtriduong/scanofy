"""Human review and release gate around the unchanged frozen test implementation.

This module never trains a model or fabricates a reviewer. `packet` prepares local
forms; `accept` imports decisions explicitly exported by people; `finish` refuses
to open scores before complete source and alignment receipts have been supplied.
"""
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import html
import json
import os
from pathlib import Path
import re

from .alignment import bbox, propose, validate_alignment
from .data import digest, file_hash, load_manifest, read, validate_annotation, validate_split, write

REPO = Path(__file__).resolve().parents[3]
AGENT = re.compile(r'codex|claude|chatgpt|assistant|agent|self.review|gpt', re.I)


@contextmanager
def inference_directory():
    """The already frozen metadata contains paths relative to ai/."""
    previous = Path.cwd()
    try:
        os.chdir(REPO / 'ai')
        yield
    finally:
        os.chdir(previous)


def human_name(name):
    return isinstance(name, str) and len(name.strip()) >= 3 and not AGENT.search(name)


def source_receipts(annotation, source, require_two=True):
    events = annotation.get('review_events', [])
    valid = [e for e in events if e.get('kind') == 'human_source_review'
             and human_name(e.get('reviewer_name')) and e.get('human_declared') is True
             and e.get('source_sha256') == source['sha256'] and e.get('pages') == source['pages']]
    required = 2 if require_two else 1
    if len({e['reviewer_name'].strip().casefold() for e in valid}) < required:
        raise ValueError(f'{source["source_id"]}: needs {required} distinct actual human source reviews')
    if not valid or events[-1] != valid[-1] or valid[-1].get('nodes_sha256') != digest(annotation['nodes']):
        raise ValueError('Source review receipt does not cover the current nodes')
    if annotation.get('reviewed_pages') != source['pages'] or not annotation.get('complete'):
        raise ValueError('Source pages have not all been confirmed')
    if annotation['status'] not in {'reviewed', 'independent_review'}:
        raise ValueError('Source annotation is still draft')
    if require_two and (annotation['status'] != 'independent_review' or not annotation.get('independent_review')):
        raise ValueError('Independent source review has not been declared')
    if annotation.get('reviewer') != valid[-1]['reviewer_name'] or annotation.get('annotator') != valid[0]['reviewer_name']:
        raise ValueError('Named source reviewers do not match their receipts')
    return valid


def alignment_receipt(alignment, source):
    if not alignment.get('negatives_reviewed') or any(l['status'] != 'reviewed' for l in alignment['links']):
        raise ValueError('Alignment links and negative pages still need human review')
    if any(l['relation'] == 'ambiguous' for l in alignment['links']):
        raise ValueError('Resolve ambiguous links before formal scoring')
    receipt = alignment.get('review_receipt', {})
    if (receipt.get('kind') != 'human_alignment_review' or not human_name(receipt.get('reviewer_name'))
            or receipt.get('human_declared') is not True or receipt.get('pages') != source['pages']
            or receipt.get('links_sha256') != digest(alignment['links'])
            or receipt.get('annotation_sha256') != alignment['annotation_sha256']
            or receipt.get('normalized_sha256') != alignment['normalized_sha256']):
        raise ValueError('Alignment receipt missing or stale')
    return receipt


def latest_runs(root, source, engines=('mineru', 'paddleocr')):
    for engine in engines:
        paths = list((root / 'runs' / source['source_id'] / engine).glob('*/record.json'))
        if not paths:
            yield engine, None, None
            continue
        path = max(paths, key=lambda p: (read(p).get('provenance', {}).get('utc_started_at', ''), read(p)['run_id']))
        yield engine, path, read(path)


def normalized_run(root, source, path, record):
    if record.get('source_sha256') != source['sha256']:
        raise ValueError('OCR source hash mismatch')
    normalized_path = path.parent / 'normalized.json'
    normalized = read(normalized_path)
    if record.get('normalized_sha256') != digest(normalized):
        raise ValueError('Normalized OCR content hash mismatch')
    if record.get('normalized_file_sha256') and record['normalized_file_sha256'] != file_hash(normalized_path):
        raise ValueError('Normalized OCR file hash mismatch')
    return normalized


def audit(root, freeze_dir):
    from .final_test import verify_freeze
    root, freeze_dir = Path(root).resolve(), Path(freeze_dir).resolve()
    manifest = load_manifest(root)
    split = validate_split(manifest, read(root / 'split.json'))
    with inference_directory():
        frozen = verify_freeze(freeze_dir)
    blockers, sources, coverage = [], [], []
    exposure = root / 'reports/assessment-exposure.json'
    exposed = exposure.exists() and bool(read(exposure).get('scores_opened'))
    if exposed:
        blockers.append('Assistant assessment already opened: these sources are not a fresh blind test; keep the disclosed assessment protocol')
    if set(split['assignments']) != {s['source_id'] for s in manifest['sources']} or set(split['assignments'].values()) != {'test'}:
        blockers.append('Every and only manifest source must belong to test')
    for source in manifest['sources']:
        key = source['source_id']
        if (source['family_id'] in frozen['excluded']['families']
                or (source.get('parent_sha256') or source['sha256']) in frozen['excluded']['parent_sha256']
                or source.get('development_only')):
            blockers.append(f'{key}: excluded/development source')
        annotation = validate_annotation(read(root / source['annotation']), source)
        try:
            source_receipts(annotation, source)
        except ValueError as exc:
            blockers.append(f'{key}: {exc}')
        sources.append(dict(source_id=key, family_id=source['family_id'], pages=source['pages'],
            status=annotation['status'], headings=sum(n['role'] == 'section_heading' and not n.get('context_only') for n in annotation['nodes']),
            annotation_sha256=digest(annotation)))
        for engine, path, record in latest_runs(root, source):
            item = dict(source_id=key, engine=engine, status=record['status'] if record else 'not_run')
            if record and record['status'] == 'completed':
                normalized = normalized_run(root, source, path, record)
                item.update(run_id=record['run_id'], normalized_sha256=digest(normalized), blocks=len(normalized['blocks']))
                target = root / 'alignments' / key / f'{record["run_id"]}.json'
                if not target.exists():
                    blockers.append(f'{key}/{engine}: alignment missing')
                else:
                    try:
                        alignment = validate_alignment(read(target), annotation, normalized)
                        item['relations'] = dict(Counter(l['relation'] for l in alignment['links']))
                        alignment_receipt(alignment, source)
                    except ValueError as exc:
                        blockers.append(f'{key}/{engine}: {exc}')
            # Failed scheduled runs remain explicit and are scored as missing by final_test.
            coverage.append(item)
    result = dict(created_utc=datetime.now(timezone.utc).isoformat(), freeze_verified=True,
        freeze_sha256=digest(frozen), formal_ready=not blockers, blockers=blockers,
        sources=sources, coverage=coverage, scores_opened=exposed, deployment_approved=False)
    write(root / 'reports/release-readiness.json', result)
    return result


CANONICAL_JS = r'''
function canonical(v){if(Array.isArray(v))return v.map(canonical);if(v&&typeof v==='object')return Object.fromEntries(Object.keys(v).sort().map(k=>[k,canonical(v[k])]));return v}
async function hash(v){return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(canonical(v)))))).map(x=>x.toString(16).padStart(2,'0')).join('')}
function who(){const n=document.getElementById('human').value.trim();if(n.length<3||/codex|claude|chatgpt|assistant|agent|gpt/i.test(n))throw Error('Nhập tên người đã thực sự kiểm tra, không dùng tên agent.');return n}
function downloadJSON(v,name){const u=URL.createObjectURL(new Blob([JSON.stringify(v,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)}
'''


def source_form(root, source):
    """Extend the existing editor without changing frozen inference code or trusting a visited page."""
    from .review import render
    path = render(root, source)
    extra = r'''
<script>
__CANONICAL__
const bar=document.createElement('div');bar.style='background:#fff9db;border:2px solid #927000;padding:12px;margin:12px 0';
bar.innerHTML='<b>Duyệt test bởi con người — chưa chấm điểm</b><p>Người 1 kiểm tra và xuất JSON. Người 2 nạp file đó, kiểm tra lại đủ trang, sửa nếu cần và xuất bản tiếp theo. Đây là duyệt có xem nhãn đề xuất, không phải gán nhãn mù.</p><label>Nạp bản người trước đã duyệt: <input id="load-reviewed" type="file" accept=".json"></label><label>Tên người đang kiểm tra: <input id="human"></label><label><input style="width:auto" type="checkbox" id="edit-region"> Sửa khung của node đang chọn: bật rồi bấm góc trên trái và góc dưới phải. Mặc định bấm ảnh không đổi khung.</label><div id="page-checks"></div><label><input style="width:auto" id="attest" type="checkbox">Tôi thực sự đã kiểm tra cả heading bị thiếu, role, depth, cha–con và vùng trên từng trang; không chỉ xác nhận các node có sẵn.</label><button id="export-human">Xuất bản đã kiểm tra</button><p id="review-status"></p>';
document.getElementById('download').before(bar);
const editRegion=document.getElementById('edit-region');editRegion.onchange=()=>{corner=null};
document.querySelectorAll('.page').forEach(p=>p.addEventListener('click',e=>{if(!editRegion.checked){e.stopImmediatePropagation();return}setTimeout(()=>{if(corner===null)editRegion.checked=false},0)},true));
pages.forEach(p=>{const l=document.createElement('label');l.innerHTML=`<input style="width:auto" type="checkbox" data-page="${p}"> Đã kiểm tra toàn bộ trang ${p}, kể cả vùng không có heading`;document.getElementById('page-checks').append(l)});
document.getElementById('load-reviewed').onchange=async e=>{try{const v=JSON.parse(await e.target.files[0].text());if(v.source_id!==data.source_id||v.source_sha256!==data.source_sha256)throw Error('Sai tài liệu/phiên bản');Object.keys(data).forEach(k=>delete data[k]);Object.assign(data,v);selected=null;draw();document.querySelectorAll('[data-page],#attest').forEach(x=>x.checked=false);document.getElementById('review-status').textContent='Đã nạp. Cần kiểm tra lại từng trang trước khi xuất.'}catch(e){alert(e.message)}};
document.getElementById('export-human').onclick=async()=>{try{
 const name=who();if(!document.getElementById('attest').checked||[...document.querySelectorAll('[data-page]')].some(x=>!x.checked))throw Error('Cần kiểm tra và đánh dấu đủ trang.');
 const history=JSON.parse(JSON.stringify((data.review_events||[]).filter(e=>e.kind==='human_source_review'&&e.human_declared===true)));const sameFirst=history.length===1&&history[0].reviewer_name.trim().toLowerCase()===name.toLowerCase();if(!sameFirst&&history.some(e=>e.reviewer_name?.trim().toLowerCase()===name.toLowerCase()))throw Error('Lượt kế tiếp cần người khác.');
 for(const n of data.nodes){if(!n.text?.trim()||(!n.context_only&&!n.regions?.length)||n.role==='uncertain')throw Error('Giải quyết text/vùng/nhãn uncertain trước khi xuất.');if(n.role==='section_heading'&&(!Number.isInteger(n.depth)||n.depth<1))throw Error('Depth không hợp lệ.');}
 const v=JSON.parse(JSON.stringify(data));v.proposed_by=v.proposed_by||v.annotator;v.reviewed_pages=[...pages];v.complete=true;
 const previousHash=sameFirst?history.pop().nodes_sha256:null;history.push({kind:'human_source_review',reviewer_name:name,human_declared:true,pages:[...pages],source_sha256:v.source_sha256,nodes_sha256:await hash(v.nodes),created_utc:new Date().toISOString(),blind:false,...(previousHash?{supersedes_nodes_sha256:previousHash}:{})});
 v.review_events=history;v.annotator=history[0].reviewer_name;v.reviewer=name;v.independent_review=new Set(history.map(e=>e.reviewer_name.trim().toLowerCase())).size>=2;v.status=v.independent_review?'independent_review':'reviewed';
 downloadJSON(v,v.source_id+'.human-reviewed.json');document.getElementById('review-status').textContent='Đã xuất '+history.length+' lượt người kiểm tra. Tệp chưa tự ghi lên dataset; cần import và validate.';
}catch(e){alert(e.message)}};
</script>'''.replace('__CANONICAL__', CANONICAL_JS)
    exposure = root / 'reports/assessment-exposure.json'
    if exposure.exists() and read(exposure).get('scores_opened'):
        extra = extra.replace('Duyệt test bởi con người — chưa chấm điểm', 'Duyệt nhãn nguồn — đã có đánh giá tự kiểm, chưa nghiệm thu độc lập')
    path.write_text(path.read_text(encoding='utf-8').replace('</html>', extra+'</html>'), encoding='utf-8')
    return path


def alignment_form(root, source, path, record, normalized):
    annotation = read(root / source['annotation'])
    target = root / 'alignments' / source['source_id'] / f'{record["run_id"]}.json'
    if not target.exists():
        write(target, propose(annotation, normalized, record['run_id']))
    alignment = validate_alignment(read(target), annotation, normalized)
    pages = {p['page_number']: p for p in normalized['pages']}
    blocks = {b['id']: dict(text=b.get('text') or '', page=b['page_number'], bbox=bbox(b, pages)) for b in normalized['blocks']}
    payload = json.dumps(dict(annotation=annotation, alignment=alignment, blocks=blocks, pages=source['pages']), ensure_ascii=False).replace('<', '\\u003c')
    output = root / 'review' / source['source_id'] / f'alignment-{record["engine"]}.html'
    page = r'''<!doctype html><html lang="vi"><meta charset="utf-8"><title>Duyệt alignment test</title>
<style>body{font:15px system-ui;margin:20px}main{display:grid;grid-template-columns:minmax(420px,1fr) 650px;gap:20px}.viewer{position:sticky;top:0;align-self:start}.page{position:relative}.page img{width:100%;display:block}.box{position:absolute;pointer-events:none;border:2px solid #d22;box-sizing:border-box}.block{border-color:#1682c0}section{border:1px solid #ccc;padding:10px;margin:10px 0}textarea{width:96%;min-height:40px}pre{white-space:pre-wrap;font-size:13px}button{padding:8px}label{display:block;margin:7px 0}.selected{background:#eef6ff}</style>
<h1>Duyệt liên kết node nguồn — OCR</h1><p>Trang này không hiển thị dự đoán model. Đỏ: vùng node nguồn. Xanh: các block được chọn. Xem cả vùng không có heading, số bài tập/khoản luật và lỗi tách/gộp.</p>
<label>Tên người đã kiểm tra: <input id="human"></label><div id="negative-pages"></div><button id="save">Xuất alignment đã duyệt</button>
<main><div class="viewer"><label>Trang <select id="page"></select></label><div class="page" id="picture"><img id="image"></div><label>Tìm block theo chữ hoặc ID: <input id="search"></label><pre id="found"></pre></div><div id="links"></div></main>
<script>const pack=__PAYLOAD__;const a=pack.alignment, nodes=Object.fromEntries(pack.annotation.nodes.map(n=>[n.id,n]));let active=null;
__CANONICAL__
function show(){const p=Number(document.getElementById('page').value);document.getElementById('image').src='page-'+p+'.png';document.querySelectorAll('.box').forEach(x=>x.remove());if(!active)return;const l=a.links[Number(active.dataset.index)];const regions=(nodes[l.node_id].regions||[]).filter(r=>r.page===p).map(r=>({...r,kind:'source'}));l.block_ids.forEach(id=>{const b=pack.blocks[id];if(b&&b.page===p&&b.bbox)regions.push({bbox:b.bbox,kind:'block'})});regions.forEach(r=>{const [x,y,z,t]=r.bbox;const d=document.createElement('div');d.className='box '+(r.kind==='block'?'block':'');d.style.cssText=`left:${x*100}%;top:${y*100}%;width:${(z-x)*100}%;height:${(t-y)*100}%`;document.getElementById('picture').append(d)})}
pack.pages.forEach(p=>{const o=document.createElement('option');o.value=p;o.textContent=p;document.getElementById('page').append(o);const l=document.createElement('label');l.innerHTML=`<input type="checkbox" data-negative="${p}"> Đã kiểm tra tất cả vùng còn lại của trang ${p}, không bỏ heading vào negative`;document.getElementById('negative-pages').append(l)});document.getElementById('page').onchange=show;
a.links.forEach((l,i)=>{const s=document.createElement('section');s.dataset.index=i;const title=document.createElement('b');title.textContent=nodes[l.node_id].text+' ['+nodes[l.node_id].role+']';s.append(title);const relation=document.createElement('select');['one_to_one','split','merged','missing','ambiguous'].forEach(v=>{const o=document.createElement('option');o.textContent=o.value=v;relation.append(o)});relation.value=l.relation;s.append(relation);const ids=document.createElement('textarea');ids.value=l.block_ids.join('\n');s.append(ids);const values=document.createElement('pre');s.append(values);const check=document.createElement('label');check.innerHTML='<input type="checkbox" class="verified"> Tôi đã đối chiếu node này';s.append(check);function change(){l.relation=relation.value;l.block_ids=ids.value.split(/[\s,]+/).filter(Boolean);values.textContent=l.block_ids.map(id=>id+' : '+(pack.blocks[id]?.text||'(ID không có)')).join('\n');check.firstChild.checked=false;show()}relation.onchange=ids.onchange=change;change();s.onclick=()=>{document.querySelectorAll('section').forEach(x=>x.classList.remove('selected'));active=s;s.classList.add('selected');const p=nodes[l.node_id].regions?.[0]?.page;if(p)document.getElementById('page').value=p;show()};document.getElementById('links').append(s)});
document.getElementById('search').oninput=e=>{const q=e.target.value.toLocaleLowerCase();document.getElementById('found').textContent=q?Object.entries(pack.blocks).filter(([id,b])=>id.toLowerCase().includes(q)||b.text.toLocaleLowerCase().includes(q)).slice(0,12).map(([id,b])=>`Trang ${b.page} | ${id}\n${b.text}`).join('\n\n'):''};
document.getElementById('save').onclick=async()=>{try{const name=who();if([...document.querySelectorAll('.verified,[data-negative]')].some(x=>!x.checked))throw Error('Cần kiểm tra đủ links và các vùng negative của mọi trang.');for(const l of a.links){if(l.relation==='ambiguous')throw Error('Giải quyết ambiguous trước.');if(l.block_ids.some(id=>!pack.blocks[id])||new Set(l.block_ids).size!==l.block_ids.length)throw Error('ID block lạ hoặc trùng.');if((l.relation==='missing')!==(l.block_ids.length===0))throw Error('Missing phải có 0 block.');if(l.relation==='one_to_one'&&l.block_ids.length!==1)throw Error('1–1 phải có đúng một block.');if(l.relation==='split'&&l.block_ids.length<2)throw Error('Split cần ít nhất hai block.');l.status='reviewed'}a.status='reviewed';a.negatives_reviewed=true;a.review_receipt={kind:'human_alignment_review',reviewer_name:name,human_declared:true,pages:pack.pages,annotation_sha256:a.annotation_sha256,normalized_sha256:a.normalized_sha256,links_sha256:await hash(a.links),created_utc:new Date().toISOString()};downloadJSON(a,a.run_id+'.human-alignment.json')}catch(e){alert(e.message)}};show();
</script></html>'''.replace('__PAYLOAD__', payload).replace('__CANONICAL__', CANONICAL_JS)
    output.write_text(page, encoding='utf-8')
    return output


def packet(root, freeze_dir):
    root, freeze_dir = Path(root).resolve(), Path(freeze_dir).resolve()
    status = audit(root, freeze_dir)
    rows = []
    for source in load_manifest(root)['sources']:
        key = source['source_id']
        source_form(root, source)
        anchors = []
        for engine, path, record in latest_runs(root, source):
            if record and record['status'] == 'completed':
                normalized = normalized_run(root, source, path, record)
                alignment_form(root, source, path, record, normalized)
                anchors.append(f'<a href="{key}/alignment-{engine}.html">{engine}</a>')
        n = next(s for s in status['sources'] if s['source_id'] == key)
        rows.append(f'<tr><td><a href="{key}/index.html">{html.escape(key)}</a></td><td>{n["headings"]}</td><td>{html.escape(n["status"])}</td><td>{" / ".join(anchors)}</td></tr>')
    index = root / 'review/index.html'
    index.write_text('''<!doctype html><html lang="vi"><meta charset="utf-8"><title>Gói duyệt bộ test v2</title><style>body{font:16px system-ui;max-width:1100px;margin:35px auto;padding:15px}table{border-collapse:collapse;width:100%}td,th{padding:12px;border:1px solid #bbb;text-align:left}.pending{padding:15px;background:#fff3d4}</style><h1>Gói duyệt test: 5 nguồn, 25 trang</h1><p class="pending"><b>Chưa chấm model.</b> 55 heading và các role khác là đề xuất từ trang gốc, chưa là nhãn chuẩn độc lập. Không nhập tên người chưa thực sự kiểm tra.</p><ol><li>Người A mở từng tài liệu, sửa role/depth/cha/vùng, thêm heading bị thiếu, xác nhận đủ 5 trang và xuất JSON.</li><li>Người B mở cùng trang, nạp JSON của A, kiểm lại đủ trang rồi xuất bản tiếp. Có xem nhãn đề xuất; không gọi đây là gán nhãn mù.</li><li>Import 5 JSON đã qua hai người; tạo lại packet để alignment khớp hash nhãn cuối.</li><li>Mở các trang alignment, kiểm node–block và các vùng negative trên từng trang; xuất và import 10 JSON.</li><li>Chạy audit. Chỉ khi hết blocker mới lock và chạy test chính thức.</li></ol><p>Lệnh cụ thể: xem <code>HƯỚNG-DẪN.md</code> trong cùng thư mục. Số heading bên dưới có thể thay đổi khi người duyệt sửa.</p><table><tr><th>Nhãn nguồn</th><th>Heading đề xuất</th><th>Trạng thái</th><th>Alignment đề xuất</th></tr>'''+''.join(rows)+'</table></html>', encoding='utf-8')
    exposure = root / 'reports/assessment-exposure.json'
    if status['scores_opened']:
        current = index.read_text(encoding='utf-8')
        link = Path(os.path.relpath(Path(read(exposure)['output'])/'index.html', index.parent)).as_posix()
        current = current.replace('<b>Chưa chấm model.</b>', '<b>Đã có đánh giá với nhãn do trợ lý tự kiểm; chưa nghiệm thu độc lập.</b>')
        current = current.replace('<ol>', '<p><a href="'+html.escape(link)+'">Mở kết quả và demo cây đã chấm</a>. Các bước duyệt bên dưới giữ để kiểm tra nhãn; bộ nguồn đã mở điểm không được gọi lại là test mù mới.</p><ol>', 1)
        index.write_text(current, encoding='utf-8')
    (root / 'review/HƯỚNG-DẪN.md').write_text('''# Hoàn tất duyệt và chấm test

Gói này không có điểm hoặc prediction model. Không dùng lượt test để điều chỉnh mô hình.

1. Kiểm tra nhãn nguồn theo hướng dẫn trên index.html; người B nạp JSON người A để kiểm tiếp.
2. Lưu 5 file `*.human-reviewed.json` vào `review/submissions/source/`.
3. Từ D:\\EduScan\\ai, import và tạo lại packet:

```powershell
$python = '..\\be\\.venv\\Scripts\\python.exe'
$test = 'datasets/local/heading-v2-test-r1'
$freeze = 'evaluation_runs/heading-v2-freeze-r1'
& $python -X utf8 -m heading_levels.v2.test_review accept $test "$test/review/submissions/source"
& $python -X utf8 -m heading_levels.v2.test_review packet $test $freeze
```

4. Duyệt toàn bộ alignment và negative pages, lưu 10 file `*.human-alignment.json` vào `review/submissions/alignment/`.

```powershell
& $python -X utf8 -m heading_levels.v2.test_review accept $test "$test/review/submissions/alignment"
& $python -X utf8 -m heading_levels.v2.test_review audit $test $freeze
```

5. Sau khi người dùng xác nhận sẵn sàng chấm, chạy `finish`; lệnh từ chối nếu review chưa đủ hoặc dữ liệu/hash thay đổi:

```powershell
& $python -X utf8 -m heading_levels.v2.test_review finish $test $freeze evaluation_runs/heading-v2-test-final01
```

`finish` khóa và gọi scorer đã freeze, tạo test.json, records.json, REPORT.md. Không tự triển khai model.
Nếu chưa duyệt đủ, không chạy trực tiếp final_test để bỏ qua gate bổ sung này.
Đây là kiểm tra receipt người dùng đã cung cấp, không phải phần mềm chứng minh người đó thực sự đã đọc.
''', encoding='utf-8')
    for name in ('source', 'alignment'):
        (root / 'review/submissions' / name).mkdir(parents=True, exist_ok=True)
    return dict(index=str(index), formal_ready=status['formal_ready'], blockers=len(status['blockers']))


def accept(root, submissions):
    root, submissions = Path(root).resolve(), Path(submissions).resolve()
    paths = sorted(submissions.glob('*.json')) if submissions.is_dir() else [submissions]
    if not paths:
        raise ValueError('No submitted human decisions')
    sources = {s['source_id']: s for s in load_manifest(root)['sources']}
    plans = []
    for path in paths:
        incoming = read(path)
        source = sources[incoming['source_id']]
        if 'nodes' in incoming:
            validate_annotation(incoming, source)
            source_receipts(incoming, source, require_two=incoming['status'] == 'independent_review')
            for _, record_path, record in latest_runs(root, source):
                if record and record['status'] == 'completed':
                    normalized_run(root, source, record_path, record)
            target = root / source['annotation']
            plans.append((target, incoming, 'annotation_history'))
        else:
            annotation = read(root / source['annotation'])
            records = [r for _, _, r in latest_runs(root, source) if r and r['run_id'] == incoming['run_id']]
            if len(records) != 1:
                raise ValueError('Alignment is not for a selected run')
            record = records[0]
            normalized = normalized_run(root, source, root / 'runs' / source['source_id'] / record['engine'] / record['run_id'] / 'record.json', record)
            validate_alignment(incoming, annotation, normalized)
            alignment_receipt(incoming, source)
            target = root / 'alignments' / source['source_id'] / f'{record["run_id"]}.json'
            plans.append((target, incoming, 'alignment_history'))
    if len({p[0] for p in plans}) != len(plans):
        raise ValueError('Multiple submissions for one target; keep only adjudicated version')
    # Validate the entire batch before changing any dataset file.
    for target, incoming, history in plans:
        old = read(target)
        write(root / history / incoming['source_id'] / f'{digest(old)}.json', old)
        write(target, incoming)
        if history == 'annotation_history':
            source = sources[incoming['source_id']]
            for engine, run_path, record in latest_runs(root, source):
                if record and record['status'] == 'completed':
                    destination = root / 'alignments' / source['source_id'] / f'{record["run_id"]}.json'
                    if destination.exists():
                        previous = read(destination)
                        if previous['annotation_sha256'] == digest(incoming):
                            continue
                        write(root / 'alignment_history' / source['source_id'] / f'{digest(previous)}.json', previous)
                    normalized = normalized_run(root, source, run_path, record)
                    write(destination, propose(incoming, normalized, record['run_id']))
    return dict(imported=len(plans), targets=[str(p[0]) for p in plans], scores_opened=False)


def finish(root, freeze_dir, output):
    from .final_test import lock, run
    root, freeze_dir, output = map(lambda p: Path(p).resolve(), (root, freeze_dir, output))
    if output.exists():
        raise ValueError('Test output already exists; do not reopen or overwrite')
    status = audit(root, freeze_dir)
    if not status['formal_ready']:
        raise ValueError('Formal scoring blocked: '+ '; '.join(status['blockers']))
    with inference_directory():
        if not (root / 'test-lock.json').exists():
            lock(root, freeze_dir)
        result = run(root, freeze_dir, output)
    report = ['# Kết quả test nguồn mới — LightGBM v2', '',
        'Protocol/model đã đóng băng; nhãn nguồn có hai người kiểm tra và alignment có receipt. Không triển khai model.', '',
        '| Phương pháp | Engine | F1 heading | Đúng cấp | Đúng cha |', '|---|---|---:|---:|---:|']
    for name, scores in result.items():
        for engine, values in scores['per_engine'].items():
            report.append(f'| {name} | {engine} | {values["f1"]:.3f} | {values["level_accuracy"]:.3f} | {values["parent_accuracy"]:.3f} |')
    report += ['', 'Tập hiện tại chỉ 5 nguồn: 2 legal, 2 paper, 1 report; không có SGK. Không suy ra tổng quát hóa mọi bố cục hoặc bốn engine.',
        'Xem test.json cho per-domain/per-family, khoảng bootstrap mô tả và tiêu chí đã đăng ký. Không dùng điểm test để sửa model rồi chấm lại cùng tập.']
    (output / 'REPORT.md').write_text('\n'.join(report)+'\n', encoding='utf-8')
    return dict(output=str(output), methods=len(result), scores_opened=True, deployment_approved=False)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for name in ('audit', 'packet', 'finish'):
        p = sub.add_parser(name)
        p.add_argument('root', type=Path)
        p.add_argument('freeze', type=Path)
        if name == 'finish':
            p.add_argument('output', type=Path)
    p = sub.add_parser('accept')
    p.add_argument('root', type=Path)
    p.add_argument('submissions', type=Path)
    a = parser.parse_args()
    result = accept(a.root, a.submissions) if a.command == 'accept' else (
        finish(a.root, a.freeze, a.output) if a.command == 'finish' else
        packet(a.root, a.freeze) if a.command == 'packet' else audit(a.root, a.freeze))
    print(json.dumps(result, ensure_ascii=False, indent=2))
