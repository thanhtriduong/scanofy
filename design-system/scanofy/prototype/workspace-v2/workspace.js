const $ = selector => document.querySelector(selector);
const esc = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const kinds = {summary:'Tóm tắt',essay:'Câu hỏi tự luận',multiple_choice:'Câu hỏi trắc nghiệm',explanation:'Giải thích',translation:'Bản dịch',flashcards:'Flashcards'};
const docs = [
 {id:'biology',name:'Sinh học thực vật.pdf',chapter:'Quang hợp ở thực vật',nodes:[
  {id:'photosynthesis',title:'1.1 Quang hợp ở thực vật',page:1,blocks:['b1','b2'],english:'Photosynthesis uses light energy to synthesize organic compounds from carbon dioxide and water. It mainly occurs in chloroplasts and releases oxygen. Chlorophyll absorbs light for photosynthesis.'},
  {id:'factors',title:'1.2 Các yếu tố ảnh hưởng',page:2,blocks:['b3','b4'],english:'Light intensity, carbon dioxide concentration, and temperature affect the rate of photosynthesis. Excessively high temperature may reduce the activity of enzymes involved in this process.'},
 ],blocks:[
  {id:'b1',page:1,text:'Quang hợp là quá trình thực vật sử dụng năng lượng ánh sáng để tổng hợp chất hữu cơ từ carbon dioxide và nước. Quá trình này diễn ra chủ yếu ở lục lạp và giải phóng oxygen.'},
  {id:'b2',page:1,text:'Diệp lục hấp thụ ánh sáng cần cho quang hợp.'},
  {id:'b3',page:2,text:'Cường độ ánh sáng, nồng độ carbon dioxide và nhiệt độ ảnh hưởng đến tốc độ quang hợp.'},
  {id:'b4',page:2,text:'Nhiệt độ quá cao có thể làm giảm hoạt động của enzyme tham gia quá trình này.'},
 ]},
 {id:'algebra',name:'Đại số cơ bản.pdf',chapter:'Hàm số bậc nhất',nodes:[
  {id:'linear',title:'1. Hàm số bậc nhất',page:1,blocks:['a1','a2'],english:'A linear function has the form y = ax + b, where a and b are constants and a is nonzero. Its graph is a straight line.'},
  {id:'example',title:'2. Ví dụ và giá trị',page:2,blocks:['a3'],english:'For y = 2x + 1, x = 0 gives y = 1 and x = 1 gives y = 3.'},
 ],blocks:[
  {id:'a1',page:1,text:'Hàm số bậc nhất có dạng y = ax + b, trong đó a và b là các hằng số và a khác 0.'},
  {id:'a2',page:1,text:'Đồ thị của hàm số bậc nhất là một đường thẳng.'},
  {id:'a3',page:2,text:'Với hàm số y = 2x + 1: khi x = 0 thì y = 1; khi x = 1 thì y = 3.'},
 ]},
];
const key = 'scanofy.workspace-direction.v2';
const state = {active:'biology',tabs:['biology','algebra'],pinned:[],views:{},results:[],compare:true,inspector:false,focus:false};
let taskTimer = null, lastModalTrigger = null, mobileSource = false;
const wide = () => innerWidth >= 1100;
const doc = () => docs.find(d => d.id === state.active);
function view(){return state.views[state.active] ||= {node:doc().nodes[0].id,object:'source',page:1,block:null};}
const node = () => doc().nodes.find(n => n.id === view().node) || doc().nodes[0];
const result = () => state.results.find(r => r.id === view().object);
const resultId = (d,n,k) => `${d}:${n}:${k}`;
function announce(text){$('#announcement').textContent=text;}
function persist(){try{localStorage.setItem(key,JSON.stringify({version:2,active:state.active,tabs:state.tabs,pinned:state.pinned,views:state.views,results:state.results.map(r=>({doc:r.doc,node:r.node,kind:r.kind})),theme:document.documentElement.dataset.theme||'light'}));}catch{announce('Không lưu được bố cục trong trình duyệt; bản thử vẫn dùng được.');}}
function restore(){try{const saved=JSON.parse(localStorage.getItem(key)||'null');if(!saved||saved.version!==2)return;
 const ids=docs.map(d=>d.id);if(Array.isArray(saved.tabs)){const valid=[...new Set(saved.tabs)].filter(id=>ids.includes(id));if(valid.length)state.tabs=valid;}
 if(state.tabs.includes(saved.active))state.active=saved.active;
 if(Array.isArray(saved.pinned))state.pinned=saved.pinned.filter(id=>state.tabs.includes(id));
 if(Array.isArray(saved.results))for(const r of saved.results){const d=docs.find(d=>d.id===r?.doc);if(d?.nodes.some(n=>n.id===r.node)&&Object.hasOwn(kinds,r.kind)){const id=resultId(r.doc,r.node,r.kind);if(!state.results.some(x=>x.id===id))state.results.push({...r,id});}}
 for(const d of docs){const v=saved.views?.[d.id];if(v&&d.nodes.some(n=>n.id===v.node))state.views[d.id]={node:v.node,object:state.results.some(r=>r.id===v.object&&r.doc===d.id&&r.node===v.node)?v.object:'source',page:v.page===2?2:1,block:d.blocks.some(b=>b.id===v.block)?v.block:null};}
 if(saved.theme==='dark')document.documentElement.dataset.theme='dark';
 }catch{announce('Bố cục lưu trước đó không hợp lệ; đang dùng bố cục mặc định.');}}
function syncPanels(){const explorer=$('#explorer'),inspector=$('#inspector');
 if(wide()){if(explorer.matches(':modal'))explorer.close();if(!explorer.open)explorer.show();if(inspector.matches(':modal'))inspector.close();if(state.inspector&&!inspector.open)inspector.show();if(!state.inspector&&inspector.open)inspector.close();}
 else{if(explorer.open&&!explorer.matches(':modal'))explorer.close();if(inspector.open&&!inspector.matches(':modal'))inspector.close();}
 $('.workspace').classList.toggle('with-inspector',state.inspector&&wide());$('#inspect').setAttribute('aria-expanded',String(state.inspector));
}
function render(){const d=doc(),v=view(),n=node(),r=result();
 document.body.classList.toggle('focus-mode',state.focus);$('#focus').setAttribute('aria-pressed',String(state.focus));
 $('#tabs').innerHTML=state.tabs.map(id=>{const d=docs.find(d=>d.id===id);return `<div class="document-tab ${id===state.active?'active':''}"><button role="tab" aria-selected="${id===state.active}" aria-controls="workbench" tabindex="${id===state.active?'0':'-1'}" data-doc="${id}">${esc(d.name)}</button><button data-pin="${id}" class="pin" aria-label="${state.pinned.includes(id)?'Bỏ ghim':'Ghim'} ${esc(d.name)}">${state.pinned.includes(id)?'Đã ghim':'Ghim'}</button>${state.pinned.includes(id)?'':`<button data-close-tab="${id}" class="close" aria-label="Đóng ${esc(d.name)}">×</button>`}</div>`;}).join('');
 renderExplorer();$('#breadcrumb').textContent=d.name;$('#scope-title').textContent=n.title;$('#scope-meta').textContent=`Mục đang chọn · ${n.blocks.length} đoạn · Trang ${n.page}`;
 $('#object-navigation').innerHTML=`<button id="view-original" class="${!r||mobileSource?'active':''}">Tài liệu gốc</button>${r?`<button id="view-result" class="${!mobileSource?'active':''}">${esc(kinds[r.kind])}</button>`:''}`;
 $('#compare').hidden=!r;$('#compare').textContent=wide()?'Đối chiếu nguồn':mobileSource?'Về kết quả':'Xem nguồn';$('#compare').setAttribute('aria-pressed',String(wide()?!!r&&state.compare:mobileSource));
 renderStage();renderInspector();syncPanels();persist();
}
function renderExplorer(){const d=doc(),n=node();$('#explorer-content').innerHTML=`<div class="nav-label">Tài liệu</div>${docs.map(x=>`<button class="nav-item ${x.id===d.id?'active':''}" data-doc="${x.id}"><span class="nav-icon" aria-hidden="true">▤</span><span>${esc(x.name)}</span></button>`).join('')}<div class="nav-label">Cây nội dung</div><nav aria-label="Cây nội dung">${d.nodes.map(x=>`<button class="nav-item tree-row ${x.id===n.id&&view().object==='source'?'active':''}" data-node="${x.id}" draggable="true"><span class="nav-icon" aria-hidden="true">⌑</span><span>${esc(x.title)}</span></button>`).join('')}</nav><div class="nav-label">Kết quả của mục đang chọn</div><nav aria-label="Kết quả đã tạo">${state.results.filter(r=>r.doc===d.id&&r.node===n.id).map(r=>`<button class="nav-item result-row ${r.id===view().object?'active':''}" data-result="${r.id}"><span class="nav-icon" aria-hidden="true">↳</span><span>${esc(kinds[r.kind])}</span></button>`).join('')||'<p class="empty-nav">Chưa có kết quả. Dùng tác vụ ở vùng làm việc.</p>'}</nav>`;}
function paper(){const d=doc(),v=view();return `<section class="source-pane" aria-label="Tài liệu nguồn"><div class="source-label"><span>Nguồn · Trang ${v.page} / 2</span><div><button data-page="1" aria-label="Trang 1" aria-pressed="${v.page===1}">1</button><button data-page="2" aria-label="Trang 2" aria-pressed="${v.page===2}">2</button></div></div><article class="paper"><header>SCANOFY / TRANG MẪU TỔNG HỢP</header><h2>${esc(d.chapter)}</h2>${d.nodes.filter(n=>n.page===v.page).map(n=>`<h3 class="section-title">${esc(n.title)}</h3>${n.blocks.map(id=>{const b=d.blocks.find(b=>b.id===id);return `<button class="source-block ${v.block===id?'selected':''}" data-block="${id}" aria-pressed="${v.block===id}">${esc(b.text)}</button>`;}).join('')}`).join('')}<div class="page-number">${v.page}</div></article><p class="source-note">Bản xem nguồn HTML mô phỏng. Chọn một đoạn để xem phạm vi và thao tác theo ngữ cảnh.</p></section>`;}
function citation(id,index){const b=doc().blocks.find(b=>b.id===id);return `<button class="citation" data-citation="${id}">Nguồn ${index+1} · Tr. ${b.page} ↗</button>`;}
function resultContent(r){const n=doc().nodes.find(n=>n.id===r.node),blocks=n.blocks.map(id=>doc().blocks.find(b=>b.id===id));let content='';
 if(r.kind==='summary')content=`<h3>Những ý chính</h3>${blocks.map((b,i)=>`<p>${esc(b.text)}</p>${citation(b.id,i)}`).join('<div class="result-rule"></div>')}`;
 if(r.kind==='explanation')content=`<h3>Theo nguồn</h3>${blocks.map((b,i)=>`<p>${esc(b.text)}</p>${citation(b.id,i)}`).join('<br><br>')}<h3>Giới hạn đoạn trích</h3><p>Chỉ diễn giải trong phạm vi nội dung đã chọn. Đối chiếu từng ý với đoạn nguồn bên cạnh.</p>`;
 if(r.kind==='essay')content=`<h3>Câu hỏi tự luận</h3><p>Trình bày các ý chính được nêu trong mục “${esc(n.title)}”.</p><details><summary>Xem đáp án gợi ý và tiêu chí chấm</summary><p>${esc(blocks.map(b=>b.text).join(' '))}</p><h3>Tiêu chí chấm</h3><ul>${blocks.map(b=>`<li>Nêu đúng ý: ${esc(b.text)}</li>`).join('')}</ul></details>${blocks.map((b,i)=>citation(b.id,i)).join(' ')}`;
 if(r.kind==='multiple_choice')content=`<h3>Câu hỏi 1</h3><p>Ý nào được nêu trong đoạn nguồn đã chọn?</p><fieldset><legend class="meta">Chọn một đáp án</legend>${[blocks[0].text,'Đoạn trích không có nội dung văn bản.','Mọi ký hiệu đều chưa được giải thích.','Không thể xác định phạm vi nguồn.'].map((x,i)=>`<label class="quiz-option"><input type="radio" name="mcq" value="${i}"> ${String.fromCharCode(65+i)}. ${esc(x)}</label>`).join('')}</fieldset><details><summary>Xem đáp án và nguồn</summary><p>Đáp án A là câu được trích từ nguồn.</p>${citation(blocks[0].id,0)}</details>`;
 if(r.kind==='translation')content=`<h3>English translation</h3><p>${esc(n.english)}</p><h3>Đối chiếu với bản gốc</h3>${blocks.map((b,i)=>citation(b.id,i)).join(' ')}`;
 if(r.kind==='flashcards')content=`<h3>Ôn tập theo đoạn</h3>${blocks.map((b,i)=>`<details><summary>Thẻ ${i+1} · ${esc(n.title)} — ý ${i+1}</summary><p>${esc(b.text)}</p>${citation(b.id,i)}</details>`).join('')}`;
 return `<section class="result-pane" aria-label="Kết quả trong vùng làm việc"><article class="result-content"><div class="result-kicker"><span>${esc(kinds[r.kind])}</span><span>· Bản mẫu</span></div><h2>${esc(n.title.replace(/^\d+(\.\d+)?\.?\s*/,''))}</h2><p class="result-lede">Từ ${esc(n.title)} · ${blocks.length} đoạn · Trang ${n.page}</p>${content}<p class="result-notice">Nội dung minh họa tương tác, không phải kết quả AI đã được kiểm chứng.</p><div class="result-footer"><button data-export="${r.id}">Xuất bản mẫu</button> · Kết quả nằm trong tài liệu, không nằm trong Inspector.</div></article></section>`;}
function renderStage(){const r=result(),split=!!r&&state.compare&&wide();$('#stage').classList.toggle('split',split);$('#stage').innerHTML=!r?paper():!wide()&&mobileSource?paper():resultContent(r)+(split?paper():'');}
function renderInspector(){const d=doc(),v=view(),b=d.blocks.find(b=>b.id===v.block);$('#inspector-content').innerHTML=b?`<div class="meta">Vùng đang chọn</div><p>${esc(b.text)}</p><dl><dt>Tài liệu</dt><dd>${esc(d.name)}</dd><dt>Trang</dt><dd>${b.page}</dd><dt>Phạm vi nguồn</dt><dd>${esc(b.id)} · snapshot mẫu v2</dd><dt>Loại</dt><dd>Đoạn văn bản</dd></dl><p class="meta">Inspector chỉ chứa ngữ cảnh của đối tượng. Các tác vụ và kết quả ở vùng làm việc.</p>`:'<p>Chọn một vùng trên bản gốc hoặc một trích dẫn để xem chi tiết.</p>';}
function activateDoc(id){if(!docs.some(d=>d.id===id))return;if(!state.tabs.includes(id))state.tabs.push(id);state.active=id;mobileSource=false;closeNavigation();render();$('#scope-title').focus();announce('Đã chuyển tài liệu, giữ mục và kết quả đang mở của từng tài liệu.');}
function selectNode(id){const n=doc().nodes.find(n=>n.id===id);if(!n)return;Object.assign(view(),{node:id,object:'source',page:n.page,block:n.blocks[0]});mobileSource=false;closeNavigation();render();$('#scope-title').focus();announce('Đã chọn '+n.title+'. Tác vụ sẽ dùng đúng mục này.');}
function selectBlock(id){const b=doc().blocks.find(b=>b.id===id);if(!b)return;view().block=id;view().page=b.page;if(!result()){const n=doc().nodes.find(n=>n.blocks.includes(id));view().node=n.id;$('#scope-title').textContent=n.title;$('#scope-meta').textContent=`Mục đang chọn · ${n.blocks.length} đoạn · Trang ${n.page}`;renderExplorer();}document.querySelectorAll('[data-block]').forEach(el=>{el.classList.toggle('selected',el.dataset.block===id);el.setAttribute('aria-pressed',String(el.dataset.block===id));});renderInspector();persist();announce('Đã chọn đoạn nguồn '+id+'.');}
function openResult(id){const r=state.results.find(r=>r.id===id&&r.doc===state.active);if(!r)return;const n=doc().nodes.find(n=>n.id===r.node);Object.assign(view(),{node:r.node,object:id,page:n.page,block:n.blocks[0]});mobileSource=false;closeNavigation();render();lastModalTrigger=$('#scope-title');$('#scope-title').focus();announce('Đang đọc '+kinds[r.kind]+' tại vùng làm việc.');}
function revealCitation(id){const b=doc().blocks.find(b=>b.id===id);if(!b)return;view().block=id;view().page=b.page;state.compare=true;state.inspector=false;mobileSource=!wide();render();requestAnimationFrame(()=>{const target=$('#stage [data-block="'+id+'"]');target?.scrollIntoView({block:'center',behavior:'instant'});target?.focus();});announce('Đã mở đúng đoạn '+id+' · Trang '+b.page+'. '+(wide()?'Kết quả vẫn nằm cạnh nguồn.':'Bấm Về kết quả để tiếp tục.'));}
function closeNavigation(){if(!wide()&&$('#explorer').open)$('#explorer').close();}
function openModal(id,trigger){const dialog=$('#'+id);lastModalTrigger=trigger||document.activeElement;if(!dialog.open)dialog.showModal();}
function openTask(kind,trigger){$('#task-kind').value=Object.hasOwn(kinds,kind)?kind:'summary';$('#task-scope').textContent=node().title+' · '+node().blocks.length+' đoạn · Trang '+node().page;openModal('task-dialog',trigger);}
function setBusy(busy){$('#create-result').disabled=busy;$('#task-kind').disabled=busy;$('#create-result').textContent=busy?'Đang chuẩn bị bản mẫu…':'Tạo bản mẫu';}
function createResult(event){event.preventDefault();const kind=$('#task-kind').value,id=resultId(state.active,node().id,kind);if(state.results.some(r=>r.id===id)){$('#task-dialog').close();openResult(id);announce('Mở lại kết quả mẫu đã có, không tạo bản trùng.');return;}const context={doc:state.active,node:node().id,kind,id};setBusy(true);taskTimer=setTimeout(()=>{taskTimer=null;state.results.push(context);$('#task-dialog').close();setBusy(false);if(state.active===context.doc){state.compare=true;state.inspector=false;openResult(id);}announce('Đã tạo bản mẫu. Kết quả ở giữa, nguồn ở cạnh; bản này được giữ trong cây tài liệu.');},450);}
const commands=[['Tóm tắt mục đang chọn',()=>openTask('summary')],['Tạo câu hỏi tự luận',()=>openTask('essay')],['Giải thích mục đang chọn',()=>openTask('explanation')],['Dịch sang tiếng Anh',()=>openTask('translation')],['Ôn tập bằng flashcards',()=>openTask('flashcards')],['Về tài liệu gốc',()=>{view().object='source';mobileSource=false;render();}],['Bật / tắt tập trung',()=>{state.focus=!state.focus;render();}],['Chuyển tài liệu tiếp theo',()=>activateDoc(docs.find(d=>d.id!==state.active).id)]];
function renderCommands(){const query=$('#command-query').value.toLocaleLowerCase('vi');$('#command-results').innerHTML=commands.map(([label],i)=>({label,i})).filter(c=>c.label.toLocaleLowerCase('vi').includes(query)).map(c=>`<button data-command="${c.i}">${esc(c.label)}</button>`).join('')||'<p class="meta">Không có thao tác phù hợp.</p>';}
document.addEventListener('click',event=>{const button=event.target.closest('button');if(!button)return;
 if(button.dataset.doc)return activateDoc(button.dataset.doc);
 if(button.dataset.node)return selectNode(button.dataset.node);
 if(button.dataset.result)return openResult(button.dataset.result);
 if(button.dataset.block)return selectBlock(button.dataset.block);
 if(button.dataset.citation)return revealCitation(button.dataset.citation);
 if(button.dataset.task)return openTask(button.dataset.task,button);
 if(button.dataset.close){$('#'+button.dataset.close).close();if(button.dataset.close==='inspector'){state.inspector=false;render();$('#inspect').focus();}return;}
 if(button.dataset.pin){const id=button.dataset.pin;state.pinned=state.pinned.includes(id)?state.pinned.filter(x=>x!==id):[...state.pinned,id];render();return;}
 if(button.dataset.closeTab){const id=button.dataset.closeTab;if(state.tabs.length===1){announce('Bản thử giữ ít nhất một tài liệu mở.');return;}state.tabs=state.tabs.filter(x=>x!==id);if(state.active===id)state.active=state.tabs[0];render();return;}
 if(button.dataset.page){view().page=Number(button.dataset.page);renderStage();persist();return;}
 if(button.dataset.command!==undefined){const index=Number(button.dataset.command);$('#command-dialog').close();commands[index]?.[1]();return;}
 if(button.dataset.export){const r=result();if(!r)return;const text=$('.result-content').innerText;const url=URL.createObjectURL(new Blob(['SCANOFY / PROTOTYPE\n\n'+text],{type:'text/plain;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download='scanofy-prototype-'+r.kind+'.txt';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);announce('Đã xuất nội dung mẫu của kết quả đang mở.');return;}
 switch(button.id){
 case 'more-tasks':openTask('translation',button);break;
 case 'commands':$('#command-query').value='';renderCommands();openModal('command-dialog',button);$('#command-query').focus();break;
 case 'theme':document.documentElement.dataset.theme=document.documentElement.dataset.theme==='dark'?'light':'dark';persist();break;
 case 'show-explorer':openModal('explorer',button);break;
 case 'add-document':activateDoc(docs.find(d=>!state.tabs.includes(d.id))?.id||docs.find(d=>d.id!==state.active).id);break;
 case 'focus':state.focus=!state.focus;render();$('#focus').focus();break;
 case 'inspect':state.inspector=!state.inspector;if(state.inspector)state.compare=false;render();if(state.inspector&&!wide())openModal('inspector',button);break;
 case 'view-original':view().object='source';mobileSource=false;render();break;
 case 'view-result':mobileSource=false;render();break;
 case 'compare':if(wide()){state.compare=!state.compare;state.inspector=false;}else mobileSource=!mobileSource;render();break;
 }
});
$('#task-form').addEventListener('submit',createResult);$('#command-query').addEventListener('input',renderCommands);
for(const id of ['task-dialog','command-dialog'])$('#'+id).addEventListener('close',()=>{if(id==='task-dialog'){clearTimeout(taskTimer);taskTimer=null;setBusy(false);}if(lastModalTrigger?.isConnected)lastModalTrigger.focus();else $('#commands').focus();});
$('#explorer').addEventListener('close',()=>{if(!wide())$('#show-explorer').focus();});
$('#inspector').addEventListener('cancel',()=>{state.inspector=false;$('#inspect').setAttribute('aria-expanded','false');});
document.addEventListener('keydown',event=>{if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k'){event.preventDefault();$('#commands').click();return;}const modal=document.querySelector('dialog:modal');if(event.key==='Escape'&&modal){event.preventDefault();if(modal.id==='inspector'){state.inspector=false;$('#inspect').setAttribute('aria-expanded','false');}modal.close();return;}if(event.key==='Escape'&&state.focus&&!modal){state.focus=false;render();$('#focus').focus();}if(event.target.matches('#tabs [role=tab]')&&['ArrowLeft','ArrowRight'].includes(event.key)){event.preventDefault();const index=state.tabs.indexOf(state.active);activateDoc(state.tabs[(index+(event.key==='ArrowRight'?1:-1)+state.tabs.length)%state.tabs.length]);$('#tabs [aria-selected=true]').focus();}});
document.addEventListener('dragstart',event=>{const row=event.target.closest('[data-node]');if(row)event.dataTransfer.setData('application/x-scanofy-section',JSON.stringify({doc:state.active,node:row.dataset.node}));});
$('#stage').addEventListener('dragover',event=>{if([...event.dataTransfer.types].includes('application/x-scanofy-section')){event.preventDefault();$('#stage').classList.add('drop-over');}});
$('#stage').addEventListener('dragleave',event=>{if(!$('#stage').contains(event.relatedTarget))$('#stage').classList.remove('drop-over');});
$('#stage').addEventListener('drop',event=>{event.preventDefault();$('#stage').classList.remove('drop-over');try{const item=JSON.parse(event.dataTransfer.getData('application/x-scanofy-section'));if(item.doc===state.active)selectNode(item.node);}catch{announce('Không nhận diện được mục kéo vào.');}});
window.addEventListener('resize',()=>{syncPanels();renderStage();$('#compare').textContent=wide()?'Đối chiếu nguồn':mobileSource?'Về kết quả':'Xem nguồn';});
restore();render();
