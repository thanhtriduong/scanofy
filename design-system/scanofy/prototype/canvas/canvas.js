/* Presentation-only canvas. All content resolves from the synthetic registry. */
// No application imports, network client, or production state.
const $=selector=>document.querySelector(selector), $$=selector=>[...document.querySelectorAll(selector)];
const esc=value=>String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const {registryVersion,documents,sources,resultRefs,resolve,initialItems}=window.ScanofyCanvasDemo;
const paths={quote:'M4 5h6v7H6c0 3-1 4-3 5M14 5h6v7h-4c0 3-1 4-3 5',spark:'m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5L12 3',more:'M5 12h.01M12 12h.01M19 12h.01',close:'m6 6 12 12M6 18 18 6',source:'M14 4h6v6M20 4l-9 9M10 5H5v14h14v-5',open:'M4 4h16v16H4zM10 4v16',hand:'M8 12V5a2 2 0 0 1 4 0v6-7a2 2 0 0 1 4 0v7-4a2 2 0 0 1 4 0v9c0 4-2 6-6 6h-1c-2 0-4-1-5-3l-4-5a2 2 0 0 1 3-2l1 1',cursor:'m5 3 14 10-7 1-3 7L5 3',undo:'m8 5-5 5 5 5M3 10h11a6 6 0 0 1 6 6v3',redo:'m16 5 5 5-5 5M21 10H10a6 6 0 0 0-6 6v3',trash:'M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 11v6M14 11v6',fit:'M8 3H3v5M16 3h5v5M3 16v5h5M21 16v5h-5M7 7h10v10H7z',moon:'M20 15a8 8 0 0 1-11-11 8 8 0 1 0 11 11',help:'M9 8a3 3 0 1 1 5 2c-2 1-2 2-2 4M12 18h.01M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0',plus:'M12 5v14M5 12h14',link:'m9 15 6-6M8 17l-2 2a4 4 0 0 1-6-6l5-5a4 4 0 0 1 6 0M16 7l2-2a4 4 0 0 1 6 6l-5 5a4 4 0 0 1-6 0'};
function icon(name){return `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[name]||paths.open}"/></svg>`;}
const STORAGE='scanofy.canvas-prototype.v1', WIDTH=310, LIMIT=10000;
const state={items:initialItems(),links:[],camera:{x:45,y:20,z:.95},selected:new Set(),category:'excerpts',catalog:true,source:null,mode:'select',linkFrom:null};
let history=[],future=[],counter=4,gesture=null,space=false,menuCard=null,lastTrigger=null,saveTimer,ignoreClick=false;
const item=id=>state.items.find(x=>x.id===id),cardElement=id=>$('#cards [data-card="'+id+'"]');
const wide=()=>innerWidth>=1024;
const clamp=(n,min,max)=>Math.max(min,Math.min(max,n));
function announce(text){$('#status').textContent=text;}
function snapshot(){return JSON.stringify({items:state.items,links:state.links});}
function checkpoint(before){if(before!==snapshot()){history.push(before);if(history.length>40)history.shift();future=[];}updateToolbar();save();}
function mutate(change){const before=snapshot();change();checkpoint(before);render();}
function save(){clearTimeout(saveTimer);saveTimer=setTimeout(()=>{try{localStorage.setItem(STORAGE,JSON.stringify({version:1,registryVersion,items:state.items,links:state.links,camera:state.camera,category:state.category,catalog:state.catalog,theme:document.documentElement.dataset.theme||'light'}));$('#save-state').textContent='Đã lưu bố cục mẫu';}catch{$('#save-state').textContent='Không lưu được bố cục';announce('Trình duyệt không cho lưu; canvas vẫn hoạt động trong phiên này.');}},180);}
function restore(){try{const raw=localStorage.getItem(STORAGE);if(!raw)return false;if(raw.length>100000)throw Error('Large state');const data=JSON.parse(raw);if(data?.version!==1||data.registryVersion!==registryVersion||!Array.isArray(data.items))throw Error('Invalid state');
 const ids=new Set();state.items=data.items.slice(0,80).filter(x=>x&&typeof x.id==='string'&&/^card-\d+$/.test(x.id)&&!ids.has(x.id)&&resolve(x.ref)&&Number.isFinite(x.x)&&Number.isFinite(x.y)&&(ids.add(x.id),true)).map(x=>({id:x.id,ref:x.ref,x:clamp(x.x,-LIMIT,LIMIT),y:clamp(x.y,-LIMIT,LIMIT),collapsed:x.collapsed===true}));
 state.links=Array.isArray(data.links)?data.links.slice(0,150).filter(l=>l&&ids.has(l.from)&&ids.has(l.to)&&l.from!==l.to).map(l=>({from:l.from,to:l.to})):[];
 const c=data.camera;if(c&&[c.x,c.y,c.z].every(Number.isFinite))state.camera={x:clamp(c.x,-30000,30000),y:clamp(c.y,-30000,30000),z:clamp(c.z,.01,1.8)};
 if(['excerpts','results','board'].includes(data.category))state.category=data.category;
 if(typeof data.catalog==='boolean')state.catalog=data.catalog;
 if(data.theme==='dark')document.documentElement.dataset.theme='dark';
 counter=Math.max(0,...state.items.map(x=>Number(x.id.slice(5))))+1;return true;
 }catch{state.items=initialItems();state.links=[];announce('Bố cục cũ không hợp lệ. Đang mở mẫu mặc định.');return false;}}
function syncPanels(){const catalog=$('#catalog'),source=$('#source-panel');
 if(wide()){if(catalog.matches(':modal'))catalog.close();if(state.catalog&&!catalog.open)catalog.show();if(!state.catalog&&catalog.open)catalog.close();if(source.matches(':modal'))source.close();if(state.source&&!source.open)source.show();if(!state.source&&source.open)source.close();}
 else{if(catalog.open&&!catalog.matches(':modal'))catalog.close();if(source.open&&!source.matches(':modal'))source.close();}
 $('.layout').classList.toggle('catalog-hidden',!state.catalog||!wide());$('.layout').classList.toggle('source-open',!!state.source&&wide());$('#catalog-toggle').setAttribute('aria-expanded',String(wide()?state.catalog:catalog.matches(':modal')));
}
function render(){renderCatalog();renderCards();updateToolbar();syncPanels();applyCamera();if(state.source)renderSource();}
function renderCatalog(){const query=$('#search').value.toLocaleLowerCase('vi');let objects;
 if(state.category==='excerpts')objects=Object.keys(sources).map(resolve);
 else if(state.category==='results')objects=[...new Set([...resultRefs,...state.items.filter(x=>resolve(x.ref)?.type==='result').map(x=>x.ref)])].map(resolve);
 else objects=state.items.map(x=>({...resolve(x.ref),placement:x.id}));
 objects=objects.filter(o=>o&&(o.title+' '+o.paragraphs.join(' ')).toLocaleLowerCase('vi').includes(query));
 let lastDoc=null;$('#catalog-content').innerHTML=objects.map(o=>{const d=documents[o.doc],onBoard=state.items.some(x=>x.ref===o.ref);const heading=lastDoc===o.doc?'':`<div class="catalog-label">${esc(d.title)}</div>`;lastDoc=o.doc;return heading+`<article class="catalog-item" draggable="true" data-drag-ref="${esc(o.ref)}"><h3>${esc(o.title)}</h3><p>${esc(o.paragraphs[0])}</p><div class="item-actions"><button class="source-preview" data-source="${o.sources[0]}" aria-label="Xem nguồn ${esc(o.title)}">Tr. ${sources[o.sources[0]].page}${o.sources.length>1?' · '+o.sources.length+' nguồn':''}</button><button data-add="${esc(o.ref)}" aria-label="${onBoard?'Tới khối':'Thêm'} ${esc(o.title)}">${icon(onBoard?'fit':'plus')}${onBoard?'Tới khối':'Thêm'}</button></div></article>`;}).join('')||'<p class="catalog-empty">Không có nội dung phù hợp.</p>';
 $$('[data-category]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.category===state.category)));
}
function renderCards(){const focused=document.activeElement?.closest('[data-card]')?.dataset.card;
 $('#cards').innerHTML=state.items.map(p=>{const o=resolve(p.ref),selected=state.selected.has(p.id);return `<article class="board-card ${o.type==='result'?'result':''} ${selected?'selected':''} ${p.collapsed?'collapsed':''}" tabindex="0" role="group" aria-label="Khối ${esc(o.title)}${selected?', đã chọn':''}" data-card="${p.id}" data-ref="${esc(p.ref)}" style="left:${p.x}px;top:${p.y}px"><header class="card-header" data-move="${p.id}"><span class="card-type">${icon(o.type==='result'?'spark':'quote')}</span><h3 class="card-title">${esc(o.title)}</h3><button class="card-menu" data-menu="${p.id}" aria-label="Thao tác ${esc(o.title)}">${icon('more')}</button></header><div class="card-body"><div class="card-kind">${o.type==='result'?'Kết quả AI · mẫu':'Đoạn trích'}</div>${o.paragraphs.map(t=>`<p>${esc(t)}</p>`).join('')}</div><footer class="card-footer">${o.sources.map((ref,i)=>`<button data-source="${ref}" data-origin="${p.id}" aria-label="Mở nguồn ${sources[ref].block} · ${esc(documents[sources[ref].doc].title)} · Trang ${sources[ref].page}">${icon('source')}${o.type==='excerpt'?'Tr. '+sources[ref].page:'['+(i+1)+'] Tr. '+sources[ref].page}</button>`).join('')}<button class="open-card" data-open="${p.id}">Mở ${icon('open')}</button></footer></article>`;}).join('');
 $('#empty-state').hidden=state.items.length>0;if(focused&&cardElement(focused))cardElement(focused).focus({preventScroll:true});requestAnimationFrame(drawConnections);
}
function heightOf(id){return cardElement(id)?.offsetHeight||240;}
function bounds(ids){const items=state.items.filter(x=>!ids||ids.includes(x.id));if(!items.length)return null;return {x:Math.min(...items.map(x=>x.x)),y:Math.min(...items.map(x=>x.y)),right:Math.max(...items.map(x=>x.x+WIDTH)),bottom:Math.max(...items.map(x=>x.y+heightOf(x.id)))};}
function drawConnections(){const edges=[];
 for(const target of state.items){const o=resolve(target.ref);if(o.type==='result')for(const ref of o.sources){const from=state.items.find(x=>x.ref===ref);if(from)edges.push({from:from.id,to:target.id,type:'source',label:'nguồn'});}}
 for(const link of state.links)if(item(link.from)&&item(link.to))edges.push({...link,type:'manual',label:'liên quan'});
 $('#connections').innerHTML=edges.map(e=>{const a=item(e.from),b=item(e.to),right=b.x>=a.x;const x1=a.x+(right?WIDTH:0),y1=a.y+heightOf(a.id)/2,x2=b.x+(right?0:WIDTH),y2=b.y+heightOf(b.id)/2;const bend=Math.max(50,Math.abs(x2-x1)*.45)*(right?1:-1);return `<path class="edge ${e.type}" data-from="${a.id}" data-to="${b.id}" d="M ${x1} ${y1} C ${x1+bend} ${y1},${x2-bend} ${y2},${x2} ${y2}"/><text class="edge-label" x="${(x1+x2)/2}" y="${(y1+y2)/2-7}" text-anchor="middle">${e.label}</text>`;}).join('');
}
function applyCamera(){const c=state.camera;$('#world').style.transform=`translate(${c.x}px,${c.y}px) scale(${c.z})`;$('#zoom-reset').textContent=Math.round(c.z*100)+'%';$('#zoom-in').disabled=c.z>=1.8;$('#zoom-out').disabled=c.z<=.01;$('#viewport').style.backgroundImage=c.z<.25?'none':'';$('#viewport').style.backgroundPosition=`${c.x}px ${c.y}px`;$('#viewport').style.backgroundSize=`${22*c.z}px ${22*c.z}px`;}
function pointToWorld(x,y){const rect=$('#viewport').getBoundingClientRect(),c=state.camera;return {x:(x-rect.left-c.x)/c.z,y:(y-rect.top-c.y)/c.z};}
function zoomTo(z,clientX,clientY){const rect=$('#viewport').getBoundingClientRect();const sx=clientX??rect.left+rect.width/2,sy=clientY??rect.top+rect.height/2,p=pointToWorld(sx,sy);state.camera.z=clamp(z,.01,1.8);state.camera.x=sx-rect.left-p.x*state.camera.z;state.camera.y=sy-rect.top-p.y*state.camera.z;applyCamera();save();}
function frame(ids,changeZoom=true){const b=bounds(ids);if(!b)return;const rect=$('#viewport').getBoundingClientRect(),pad=55;const z=changeZoom?clamp(Math.min((rect.width-pad*2)/(b.right-b.x),(rect.height-pad*2)/(b.bottom-b.y)),.01,1.2):state.camera.z;state.camera={x:rect.width/2-(b.x+b.right)/2*z,y:rect.height/2-(b.y+b.bottom)/2*z,z};applyCamera();save();}
function select(id,additive=false){if(!item(id))return;if(additive){if(state.selected.has(id))state.selected.delete(id);else state.selected.add(id);}else if(!state.selected.has(id))state.selected=new Set([id]);syncSelection();}
function syncSelection(){for(const p of state.items){const el=cardElement(p.id);if(el){el.classList.toggle('selected',state.selected.has(p.id));el.setAttribute('aria-label','Khối '+resolve(p.ref).title+(state.selected.has(p.id)?', đã chọn':''));}}updateToolbar();}
function selectedSources(){const order=Object.keys(sources);return [...new Set(state.items.filter(p=>state.selected.has(p.id)).flatMap(p=>resolve(p.ref).sources))].sort((a,b)=>order.indexOf(a)-order.indexOf(b));}
function updateToolbar(){const n=state.selected.size,refs=selectedSources(),sameDoc=new Set(refs.map(r=>sources[r].doc)).size<=1;$('#selection-count').textContent=n?n+' khối đã chọn':'Chọn một khối để thao tác';$('#generate-summary').disabled=$('#generate-explanation').disabled=!n||!sameDoc||refs.length>4;$('#connect').disabled=n!==1;$('#connect').setAttribute('aria-pressed',String(!!state.linkFrom));$('#remove-selected').disabled=$('#fit-selected').disabled=!n;$('#undo').disabled=!history.length;$('#redo').disabled=!future.length;$('#link-mode').hidden=!state.linkFrom;$('#select-tool').setAttribute('aria-pressed',String(state.mode==='select'));$('#hand-tool').setAttribute('aria-pressed',String(state.mode==='hand'));$('#viewport').classList.toggle('hand',state.mode==='hand');}
function add(ref,position){const object=resolve(ref);if(!object){announce('Không nhận diện được nguồn; chưa thêm khối.');return;}const existing=state.items.find(x=>x.ref===ref);if(existing){state.selected=new Set([existing.id]);syncSelection();frame([existing.id],false);cardElement(existing.id)?.focus({preventScroll:true});announce('Nội dung này đã có trên canvas; đã đưa vào khung nhìn.');return;}
 if(state.items.length>=80){announce('Bản thử hỗ trợ tối đa 80 khối.');return;}const rect=$('#viewport').getBoundingClientRect(),p=position||pointToWorld(rect.left+rect.width/2,rect.top+rect.height/2);const id='card-'+counter++;mutate(()=>{state.items.push({id,ref,x:clamp(Math.round(p.x-WIDTH/2),-LIMIT,LIMIT),y:clamp(Math.round(p.y-90),-LIMIT,LIMIT),collapsed:false});state.selected=new Set([id]);});if(!wide()&&$('#catalog').open)$('#catalog').close();cardElement(id)?.focus({preventScroll:true});announce('Đã thêm '+object.title+'. Liên kết nguồn được giữ nguyên.');}
function removeSelected(){if(gesture)cancelGesture();if(!state.selected.size)return;const ids=new Set(state.selected);mutate(()=>{state.items=state.items.filter(x=>!ids.has(x.id));state.links=state.links.filter(x=>!ids.has(x.from)&&!ids.has(x.to));state.selected.clear();state.linkFrom=null;});$('#viewport').focus();announce('Đã dỡ khối khỏi canvas. Nguồn và kết quả vẫn còn; có thể Hoàn tác.');}
function undo(redo=false){if(gesture)cancelGesture();const from=redo?future:history,to=redo?history:future;if(!from.length)return;to.push(snapshot());const restored=JSON.parse(from.pop());state.items=restored.items;state.links=restored.links;counter=Math.max(counter,...state.items.map(p=>Number(p.id.slice(5))+1));state.selected=new Set([...state.selected].filter(id=>item(id)));state.linkFrom=null;render();save();announce(redo?'Đã làm lại thao tác bố cục.':'Đã hoàn tác thao tác bố cục.');}
function generate(kind){const refs=selectedSources();if(!refs.length||refs.length>4||new Set(refs.map(r=>sources[r].doc)).size!==1){announce('Chọn tối đa bốn đoạn trong cùng một tài liệu để tạo kết quả mẫu.');return;}const b=bounds([...state.selected]),ref='ai:'+kind+':'+refs.join(',');add(ref,{x:b.right+80+WIDTH/2,y:b.y+90});const p=state.items.find(x=>x.ref===ref);if(p)frame([p.id],false);announce('Đã thêm '+(kind==='summary'?'tóm tắt':'giải thích')+' mẫu từ đúng '+refs.length+' đoạn đã chọn. Không gọi AI.');}
function renderSource(){const s=sources[state.source];if(!s)return;const d=documents[s.doc];$('#source-heading').textContent=d.title;$('#source-panel').dataset.document=s.doc;$('#source-panel').dataset.page=String(s.page);$('#source-scope').textContent=`Trang ${s.page} · Block ${s.block} · ${d.snapshot}`;$('#source-content').innerHTML=`<article class="source-paper"><div class="paper-caption">SCANOFY / TÀI LIỆU MẪU TỔNG HỢP</div><h3>${esc(d.heading)}</h3>${d.pages[s.page].map(ref=>`<button class="source-paragraph ${ref===state.source?'highlighted':''}" data-source-block="${ref}" data-drag-ref="${ref}" draggable="true" aria-pressed="${ref===state.source}">${esc(sources[ref].text)}</button>`).join('')}<footer>Trang ${s.page}</footer></article>`;}
function openSource(ref,origin){const source=sources[ref];if(!source||source.snapshot!==documents[source.doc]?.snapshot){announce('Nguồn không còn hợp lệ; không mở sang một đoạn khác.');return;}if(origin&&item(origin))state.selected=new Set([origin]);if(!wide()&&$('#catalog').open)$('#catalog').close();state.source=ref;syncSelection();renderSource();syncPanels();if(!wide()&&!$('#source-panel').open){lastTrigger=cardElement(origin)||document.activeElement;$('#source-panel').showModal();}requestAnimationFrame(()=>{if(origin&&wide())frame([origin],false);const b=$('[data-source-block="'+ref+'"]');b?.scrollIntoView({block:'center',behavior:'instant'});b?.focus({preventScroll:true});});announce('Đã mở '+documents[source.doc].title+' · Trang '+source.page+' · Block '+source.block+'.');}
function closeSource(){state.source=null;if($('#source-panel').open)$('#source-panel').close();syncPanels();const p=[...state.selected][0];if(p)cardElement(p)?.focus({preventScroll:true});else $('#viewport').focus();}
function openDetail(id){const p=item(id),o=p&&resolve(p.ref);if(!o)return;state.selected=new Set([id]);syncSelection();$('#detail-heading').textContent=o.title;$('#detail-content').innerHTML=`<p class="meta">${o.type==='result'?'Kết quả AI mô phỏng, không gọi API.':'Đoạn trích nguyên văn từ tài liệu mẫu.'}</p>${o.paragraphs.map(t=>`<${o.type==='result'?'p':'blockquote'}>${esc(t)}</${o.type==='result'?'p':'blockquote'}>`).join('')}<h3>Liên kết về nguồn</h3>${o.sources.map(ref=>`<button class="detail-citation" data-detail-source="${ref}" data-origin="${id}">${icon('source')}${esc(documents[sources[ref].doc].title)} · Trang ${sources[ref].page} · ${sources[ref].block}</button>`).join('')}`;lastTrigger=cardElement(id);$('#detail-dialog').showModal();}
function openMenu(id,x,y){if(!item(id))return;state.selected=new Set([id]);syncSelection();menuCard=id;const menu=$('#context-menu');menu.hidden=false;const height=menu.offsetHeight;menu.style.left=clamp(x,8,innerWidth-menu.offsetWidth-8)+'px';menu.style.top=clamp(y,8,innerHeight-height-8)+'px';menu.querySelector('button').focus();}
function closeMenu(restoreFocus=true){$('#context-menu').hidden=true;if(restoreFocus&&menuCard)cardElement(menuCard)?.focus({preventScroll:true});menuCard=null;}
function connectTo(id){const from=state.linkFrom;if(!from||!item(from)||!item(id))return;if(from===id){announce('Chọn một khối khác làm đích.');return;}mutate(()=>{if(!state.links.some(x=>x.from===from&&x.to===id||x.from===id&&x.to===from))state.links.push({from,to:id});state.linkFrom=null;});announce('Đã nối hai khối bằng liên kết “liên quan”; đây không phải chứng cứ dẫn nguồn.');}
function moveDialog(id){const p=item(id);if(!p)return;lastTrigger=cardElement(id);$('#position-x').value=p.x;$('#position-y').value=p.y;$('#move-dialog').dataset.movingCard=id;$('#move-dialog').showModal();}
function nudge(dx,dy){const ids=[...state.selected];mutate(()=>{for(const id of ids){const p=item(id);if(p){p.x=clamp(p.x+dx,-LIMIT,LIMIT);p.y=clamp(p.y+dy,-LIMIT,LIMIT);}}});const id=ids[0];cardElement(id)?.focus({preventScroll:true});announce('Đã di chuyển '+ids.length+' khối; nguồn không đổi.');}
function runAction(action,id){const p=item(id);if(!p)return;if(action==='open')openDetail(id);if(action==='source')openSource(resolve(p.ref).sources[0],id);if(action==='fold')mutate(()=>p.collapsed=!p.collapsed);if(action==='move')moveDialog(id);if(action==='connect'){state.linkFrom=id;updateToolbar();$('#viewport').focus();announce('Chọn khối đích; Escape để hủy.');}if(action==='remove')removeSelected();}
// Events are installed below; state changes never call a business API.
$('#viewport').addEventListener('pointerdown',event=>{
  if(event.button!==0&&event.button!==1)return;
  if(event.target.closest('button,input'))return;
  closeMenu(false);const card=event.target.closest('[data-card]'),id=card?.dataset.card;
  if(id&&state.linkFrom){event.preventDefault();connectTo(id);return;}
  const pan=event.button===1||space||state.mode==='hand'||!card;
  if(pan){if(!card&&!event.shiftKey){state.selected.clear();syncSelection();}event.preventDefault();$('#viewport').focus({preventScroll:true});gesture={kind:'pan',pointer:event.pointerId,x:event.clientX,y:event.clientY,camera:{...state.camera},moved:false};$('#viewport').classList.add('panning');}
  else{select(id,event.shiftKey||event.ctrlKey||event.metaKey);card.focus({preventScroll:true});if(!event.target.closest('[data-move]')||!state.selected.has(id))return;event.preventDefault();gesture={kind:'move',pointer:event.pointerId,x:event.clientX,y:event.clientY,before:snapshot(),positions:state.items.filter(p=>state.selected.has(p.id)).map(p=>({id:p.id,x:p.x,y:p.y})),moved:false};}
  $('#viewport').setPointerCapture(event.pointerId);
});
$('#viewport').addEventListener('pointermove',event=>{if(!gesture||event.pointerId!==gesture.pointer)return;const dx=event.clientX-gesture.x,dy=event.clientY-gesture.y;if(!gesture.moved&&Math.hypot(dx,dy)<4)return;gesture.moved=true;
 if(gesture.kind==='pan'){state.camera.x=gesture.camera.x+dx;state.camera.y=gesture.camera.y+dy;applyCamera();}
 else{for(const origin of gesture.positions){const p=item(origin.id);if(!p)continue;p.x=clamp(Math.round(origin.x+dx/state.camera.z),-LIMIT,LIMIT);p.y=clamp(Math.round(origin.y+dy/state.camera.z),-LIMIT,LIMIT);const el=cardElement(p.id);el.style.left=p.x+'px';el.style.top=p.y+'px';el.classList.add('dragging');}drawConnections();}
});
function endGesture(event,cancel=false){if(!gesture||event.pointerId!==gesture.pointer)return;const g=gesture;gesture=null;$('#viewport').classList.remove('panning');$$('.board-card.dragging').forEach(el=>el.classList.remove('dragging'));if(cancel){if(g.kind==='pan')state.camera=g.camera;else{for(const p of g.positions)Object.assign(item(p.id),{x:p.x,y:p.y});}render();return;}if(g.moved){ignoreClick=true;setTimeout(()=>ignoreClick=false,0);if(g.kind==='move'){checkpoint(g.before);announce('Đã di chuyển '+g.positions.length+' khối; liên kết nguồn không đổi.');}else save();}}
function cancelGesture(){if(!gesture)return;const pointerId=gesture.pointer;endGesture({pointerId},true);if($('#viewport').hasPointerCapture(pointerId))$('#viewport').releasePointerCapture(pointerId);announce('Đã hủy kéo. Vị trí trước đó được giữ nguyên.');}
$('#viewport').addEventListener('pointerup',event=>endGesture(event));$('#viewport').addEventListener('pointercancel',event=>endGesture(event,true));
$('#viewport').addEventListener('wheel',event=>{if(event.ctrlKey||event.metaKey)return;event.preventDefault();if(event.altKey){zoomTo(state.camera.z*Math.exp(-event.deltaY*.0015),event.clientX,event.clientY);}else{state.camera.x-=event.shiftKey?event.deltaY:event.deltaX;state.camera.y-=event.shiftKey?0:event.deltaY;applyCamera();save();}},{passive:false});
document.addEventListener('dragstart',event=>{const target=event.target.closest('[data-drag-ref]');if(!target)return;event.dataTransfer.setData('application/x-scanofy-object',JSON.stringify({version:1,ref:target.dataset.dragRef}));event.dataTransfer.effectAllowed='copy';});
$('#viewport').addEventListener('dragover',event=>{if([...event.dataTransfer.types].includes('application/x-scanofy-object')){event.preventDefault();event.dataTransfer.dropEffect='copy';$('#viewport').classList.add('drop-over');}});
$('#viewport').addEventListener('dragleave',event=>{if(!$('#viewport').contains(event.relatedTarget))$('#viewport').classList.remove('drop-over');});
$('#viewport').addEventListener('drop',event=>{event.preventDefault();$('#viewport').classList.remove('drop-over');try{const data=JSON.parse(event.dataTransfer.getData('application/x-scanofy-object'));if(data.version!==1||!resolve(data.ref))throw Error('Unknown object');add(data.ref,pointToWorld(event.clientX,event.clientY));}catch{announce('Không nhận diện được mục kéo vào; chưa thêm hoặc đổi nguồn.');}});
$('#viewport').addEventListener('dblclick',event=>{if(event.target.closest('button'))return;const id=event.target.closest('[data-card]')?.dataset.card;if(id)openDetail(id);});
$('#viewport').addEventListener('contextmenu',event=>{const card=event.target.closest('[data-card]');if(card){event.preventDefault();openMenu(card.dataset.card,event.clientX,event.clientY);}});
document.addEventListener('pointerdown',event=>{if(!$('#context-menu').hidden&&!event.target.closest('#context-menu'))closeMenu(false);});
document.addEventListener('click',event=>{if(ignoreClick)return;const button=event.target.closest('button');if(!button)return;
 if(button.dataset.add){add(button.dataset.add);return;}
 if(button.dataset.source){openSource(button.dataset.source,button.dataset.origin);return;}
 if(button.dataset.sourceBlock){state.source=button.dataset.sourceBlock;renderSource();requestAnimationFrame(()=>$('[data-source-block="'+state.source+'"]').focus({preventScroll:true}));announce('Đang xem đoạn '+sources[state.source].block+'. Nguồn của các khối trên canvas không đổi.');return;}
 if(button.dataset.open){openDetail(button.dataset.open);return;}
 if(button.dataset.menu){const r=button.getBoundingClientRect();openMenu(button.dataset.menu,r.left,r.bottom+4);return;}
 if(button.dataset.action){const id=menuCard;closeMenu(false);runAction(button.dataset.action,id);return;}
 if(button.dataset.category){state.category=button.dataset.category;renderCatalog();save();return;}
 if(button.dataset.detailSource){$('#detail-dialog').close();openSource(button.dataset.detailSource,button.dataset.origin);return;}
 if(button.dataset.close){$('#'+button.dataset.close).close();return;}
 switch(button.id){
  case 'catalog-toggle':if(wide()){state.catalog=!state.catalog;syncPanels();save();}else{lastTrigger=button;if(!$('#catalog').open)$('#catalog').showModal();$('#catalog-toggle').setAttribute('aria-expanded','true');}break;
  case 'catalog-close':$('#catalog').close();break;
  case 'empty-add':$('#catalog-toggle').click();break;
  case 'source-close':closeSource();break;
  case 'source-add':if(state.source)add(state.source);if(!wide())closeSource();break;
  case 'select-tool':state.mode='select';updateToolbar();break;
  case 'hand-tool':state.mode='hand';updateToolbar();break;
  case 'zoom-in':zoomTo(state.camera.z*1.2);break;
  case 'zoom-out':zoomTo(state.camera.z/1.2);break;
  case 'zoom-reset':zoomTo(1);break;
  case 'fit-all':frame();break;
  case 'fit-selected':frame([...state.selected]);break;
  case 'undo':undo();break;
  case 'redo':undo(true);break;
  case 'remove-selected':removeSelected();break;
  case 'generate-summary':generate('summary');break;
  case 'generate-explanation':generate('explanation');break;
  case 'connect':state.linkFrom=state.linkFrom?null:[...state.selected][0];updateToolbar();$('#viewport').focus();break;
  case 'theme':document.documentElement.dataset.theme=document.documentElement.dataset.theme==='dark'?'light':'dark';save();break;
  case 'help':lastTrigger=button;$('#help-dialog').showModal();break;
  case 'reset':lastTrigger=button;$('#reset-dialog').showModal();break;
  case 'reset-from-help':$('#help-dialog').close();lastTrigger=$('#help');$('#reset-dialog').showModal();break;
  case 'confirm-reset':$('#reset-dialog').close();mutate(()=>{state.items=initialItems();state.links=[];state.selected.clear();state.linkFrom=null;state.source=null;state.camera={x:45,y:20,z:.95};});requestAnimationFrame(()=>wide()?frame():frame(['card-1']));announce('Đã đặt lại bố cục mẫu; không xóa tài liệu gốc.');break;
 }
});
$('#move-form').addEventListener('submit',event=>{event.preventDefault();const p=item($('#move-dialog').dataset.movingCard),x=Number($('#position-x').value),y=Number($('#position-y').value);if(!p||!Number.isFinite(x)||!Number.isFinite(y)||Math.abs(x)>LIMIT||Math.abs(y)>LIMIT)return;mutate(()=>Object.assign(p,{x:Math.round(x),y:Math.round(y)}));$('#move-dialog').close();frame([p.id],false);announce('Đã đổi vị trí khối. Liên kết nguồn không đổi.');});
$('#search').addEventListener('input',renderCatalog);
for(const id of ['detail-dialog','move-dialog','help-dialog','reset-dialog'])$('#'+id).addEventListener('close',()=>{if(document.querySelector('dialog:modal'))return;const target=lastTrigger?.isConnected?lastTrigger:cardElement([...state.selected][0])||$('#viewport');target.focus({preventScroll:true});});
$('#catalog').addEventListener('close',()=>{if(!wide()&&!$('#catalog').open){$('#catalog-toggle').setAttribute('aria-expanded','false');if(!document.querySelector('dialog:modal'))$('#catalog-toggle').focus();}});
$('#source-panel').addEventListener('cancel',event=>{event.preventDefault();closeSource();});
$('#source-panel').addEventListener('close',()=>{if(!wide()&&!$('#source-panel').open){state.source=null;if(!document.querySelector('dialog:modal')){const id=[...state.selected][0];(cardElement(id)||$('#viewport')).focus({preventScroll:true});}}});
document.addEventListener('keydown',event=>{
 const target=event.target instanceof Element?event.target:document.activeElement;
 const input=target?.closest('input,textarea,select,[contenteditable=true]'),modal=document.querySelector('dialog:modal');
 if(event.key==='Escape'){if(!$('#context-menu').hidden){event.preventDefault();closeMenu();return;}if(modal){event.preventDefault();if(modal.id==='source-panel')closeSource();else modal.close();return;}if(gesture){event.preventDefault();cancelGesture();return;}if(state.linkFrom){state.linkFrom=null;updateToolbar();announce('Đã hủy nối khối.');return;}state.selected.clear();syncSelection();return;}
 if(!$('#context-menu').hidden){const buttons=$$('#context-menu button'),index=buttons.indexOf(document.activeElement);if(['ArrowUp','ArrowDown','Home','End'].includes(event.key)){event.preventDefault();buttons[event.key==='Home'?0:event.key==='End'?buttons.length-1:(index+(event.key==='ArrowDown'?1:-1)+buttons.length)%buttons.length].focus();}if(event.key==='Tab')closeMenu(false);return;}
 if(input||modal)return;
 const card=target?.closest('[data-card]'),boardFocus=$('#viewport').contains(target),toolbarFocus=!!target?.closest('.toolbar');
 if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='z'&&(boardFocus||toolbarFocus)){event.preventDefault();undo(event.shiftKey);return;}
 if(event.ctrlKey||event.metaKey||event.altKey)return; // Browser navigation and zoom keep their own shortcuts.
 if(event.code==='Space'&&boardFocus&&!target.closest('button')){event.preventDefault();space=true;$('#viewport').classList.add('space-pan');return;}
 if(event.shiftKey&&event.key==='!'){event.preventDefault();frame();return;}
 if(event.shiftKey&&(event.key==='@'||event.key==='2')){event.preventDefault();frame([...state.selected]);return;}
 if(card&&event.key==='F10'&&event.shiftKey){event.preventDefault();const r=card.getBoundingClientRect();openMenu(card.dataset.card,r.left+20,r.top+40);return;}
 if(card&&event.key==='Enter'&&!target.closest('button')){event.preventDefault();openDetail(card.dataset.card);return;}
 if(['Delete','Backspace'].includes(event.key)&&(boardFocus||toolbarFocus)&&state.selected.size){event.preventDefault();removeSelected();return;}
 if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(event.key)&&boardFocus&&!target.closest('button')){event.preventDefault();const dx=event.key==='ArrowRight'?1:event.key==='ArrowLeft'?-1:0,dy=event.key==='ArrowDown'?1:event.key==='ArrowUp'?-1:0;if(card){if(!state.selected.has(card.dataset.card))select(card.dataset.card);nudge(dx*(event.shiftKey?64:16),dy*(event.shiftKey?64:16));}else{state.camera.x-=dx*50;state.camera.y-=dy*50;applyCamera();save();}}
});
document.addEventListener('keyup',event=>{if(event.code==='Space'){space=false;$('#viewport').classList.remove('space-pan');}});
window.addEventListener('blur',()=>{space=false;$('#viewport').classList.remove('space-pan');if(gesture)endGesture({pointerId:gesture.pointer},true);});
window.addEventListener('resize',()=>{syncPanels();applyCamera();drawConnections();if(state.source&&!wide()&&!$('#source-panel').open)$('#source-panel').showModal();});
for(const [id,name] of Object.entries({theme:'moon',help:'help','select-tool':'cursor','hand-tool':'hand',undo:'undo',redo:'redo','remove-selected':'trash','fit-selected':'fit','catalog-close':'close','source-close':'close'}))$('#'+id).innerHTML=icon(name);
$$('[data-close]').filter(b=>!b.textContent.trim()).forEach(b=>b.innerHTML=icon('close'));
const restored=restore();render();document.fonts.ready.then(()=>{drawConnections();if(!restored&&!wide())frame(['card-1']);});
