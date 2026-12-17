"""Offline source review pack; HTML displays page images and exports editable annotations."""
import html
import json
from pathlib import Path

from .data import local_path, read


def write_index(root):
    root = Path(root)
    rows = []
    for source in read(root / "manifest.json")["sources"]:
        annotation = read(local_path(root, source["annotation"]))
        count = sum(n["role"] == "section_heading" and not n.get("context_only") for n in annotation["nodes"])
        key = html.escape(source["source_id"])
        rows.append(f'<tr><td><a href="{key}/index.html">{key}</a></td><td>{len(source["pages"])}</td>'
                    f'<td>{count}</td><td>{html.escape(annotation["status"])}</td>'
                    f'<td><a href="../{html.escape(source["annotation"])}">JSON</a></td></tr>')
    page = ('<!doctype html><html lang="vi"><meta charset="utf-8"><title>Pilot source labels</title>'
        '<style>body{font:16px system-ui;max-width:1000px;margin:40px auto;padding:15px}'
        'td,th{padding:9px;border-bottom:1px solid #ddd;text-align:left}table{border-collapse:collapse;width:100%}</style>'
        '<h1>Nhãn nguồn pilot</h1><p>Nhìn ảnh gốc, kiểm tra role và quan hệ cha–con. Nhãn reviewed hiện là tự kiểm; '
        'chưa có duyệt độc lập. Sửa và xuất JSON tạo bản draft để được kiểm tra lại.</p>'
        '<table><tr><th>Tài liệu</th><th>Trang</th><th>Heading quan sát</th><th>Trạng thái</th><th>Nhãn</th></tr>'
        + ''.join(rows) + '</table></html>')
    target = root / "review/index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(page, encoding="utf-8")
    return target


def render(root, source, scale=1.2):
    import pypdfium2 as pdfium
    root = Path(root)
    annotation = read(local_path(root, source["annotation"]))
    output = root / "review" / source["source_id"]
    output.mkdir(parents=True, exist_ok=True)
    document = pdfium.PdfDocument(str(local_path(root, source["file"])))
    try:
        for number in source["pages"]:
            page = document[number - 1]
            bitmap = page.render(scale=scale)
            image = bitmap.to_pil()
            image.save(output / f"page-{number}.png")
            image.close()
            bitmap.close()
            page.close()
    finally:
        document.close()
    payload = json.dumps(annotation, ensure_ascii=False).replace("<", "\\u003c")
    template = '''<!doctype html><html lang="vi"><meta charset="utf-8"><title>Heading source review</title>
<style>body{font:15px system-ui;margin:20px;background:#eee} main{display:grid;grid-template-columns:1fr 420px;gap:20px}
.page{position:relative;margin-bottom:20px}.page img{width:100%;display:block}.box{position:absolute;border:2px solid #1670d5;box-sizing:border-box}
aside{position:sticky;top:10px;height:95vh;overflow:auto}label{display:block;margin:10px 0}input,select,textarea{width:95%;padding:5px}
button{padding:8px;margin:4px}#list button{display:block;text-align:left;width:95%} .hint{color:#754100}</style>
<h1>Source annotation review</h1><p class="hint">Imported labels are draft. Verify every source heading, omitted heading and role.
Exports remain draft until separately validated and reviewed. Click a page to add a bounding box: top-left then bottom-right.</p>
<button id="download">Export annotation JSON</button><main><div id="pages"></div><aside>
<button id="add">Add node</button><div id="editor"></div><h2>Nodes</h2><div id="list"></div></aside></main>
<script>const data=__PAYLOAD__, pages=__PAGES__;let selected=null, corner=null;
const roles=['section_heading','document_title','callout_title','caption','running_header','toc_entry','body','other','uncertain'];
function choose(n){selected=n;draw()}
function field(label,key,type='input'){const l=document.createElement('label');l.textContent=label;const x=document.createElement(type);
if(type==='select')roles.forEach(r=>{const o=document.createElement('option');o.value=r;o.textContent=r;x.append(o)});
x.value=selected[key]??'';x.onchange=()=>{selected[key]=key==='depth'?(x.value?Number(x.value):null):(x.value||null);
if(key==='role'&&x.value!=='section_heading'){selected.depth=null;selected.parent_id=null}draw()};l.append(x);return l}
function draw(){const list=document.getElementById('list');list.replaceChildren();data.nodes.forEach(n=>{const b=document.createElement('button');
b.textContent=n.id+' · '+n.role+' · '+n.text.slice(0,75);b.onclick=()=>choose(n);list.append(b)});
const ed=document.getElementById('editor');ed.replaceChildren();if(selected){['id','text','role','parent_id','depth'].forEach(k=>ed.append(field(k,k,k==='role'?'select':k==='text'?'textarea':'input')));
const p=document.createElement('pre');p.textContent=JSON.stringify(selected.regions,null,2);ed.append(p);
const del=document.createElement('button');del.textContent='Delete node';del.onclick=()=>{data.nodes=data.nodes.filter(n=>n!==selected);selected=null;draw()};ed.append(del)}
document.querySelectorAll('.box').forEach(x=>x.remove());data.nodes.forEach(n=>(n.regions||[]).forEach(r=>{const p=document.getElementById('p'+r.page);if(!p)return;
const box=document.createElement('div');box.className='box';box.style.cssText=`left:${r.bbox[0]*100}%;top:${r.bbox[1]*100}%;width:${(r.bbox[2]-r.bbox[0])*100}%;height:${(r.bbox[3]-r.bbox[1])*100}%`;
box.title=n.id+' '+n.text;box.style.pointerEvents='none';if(n===selected)box.style.borderColor='#e43';p.append(box)}))}
pages.forEach(number=>{const p=document.createElement('div');p.className='page';p.id='p'+number;const img=document.createElement('img');
img.src='page-'+number+'.png';img.alt='Source page '+number;p.append(img);p.onclick=e=>{if(!selected)return;const r=p.getBoundingClientRect();
const point=[Math.max(0,Math.min(1,(e.clientX-r.left)/r.width)),Math.max(0,Math.min(1,(e.clientY-r.top)/r.height))];
if(!corner||corner.page!==number){corner={page:number,point};return}const a=corner.point;selected.regions=[{page:number,bbox:[Math.min(a[0],point[0]),Math.min(a[1],point[1]),Math.max(a[0],point[0]),Math.max(a[1],point[1])]}];corner=null;draw()};document.getElementById('pages').append(p)});
document.getElementById('add').onclick=()=>{let i=1;while(data.nodes.some(n=>n.id==='new'+i))i++;const n={id:'new'+i,role:'section_heading',text:'',depth:1,parent_id:null,regions:[]};data.nodes.push(n);choose(n)};
document.getElementById('download').onclick=()=>{data.status='draft';data.reviewer=null;data.complete=false;const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));a.download=data.source_id+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)};draw();
</script></html>'''
    template = template.replace("__PAYLOAD__", payload).replace("__PAGES__", json.dumps(source["pages"]))
    (output / "index.html").write_text(template, encoding="utf-8")
    write_index(root)
    return output / "index.html"
