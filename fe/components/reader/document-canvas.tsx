"use client";

import { forwardRef, useEffect, useImperativeHandle, useMemo, useRef, useState, useSyncExternalStore } from "react";
import type { KeyboardEvent, PointerEvent } from "react";
import { Plus, Minus, Scan, Undo2, Redo2, BookOpen, X, Quote, FileText, PanelLeft, Link2, Hand, MousePointer2, ArrowUpRight } from "lucide-react";
import { getDocumentPreview, getDocumentTree, getNodeLearning, getNodeSummaries, getTreeNode } from "@/lib/api";
import type { DocumentPreviewBlock, DocumentPreviewResponse, DocumentTree, TreeNodeDetail } from "@/types/documents";
import type { CanvasResult } from "./canvas-result-action";
import { blockVersion, EMPTY_BOARD, INITIAL_CAMERA, previewVersion, refKey, restoreBoard } from "./canvas-model";
import type { Board, Camera, CanvasRef, Placement } from "./canvas-model";
import "./document-canvas.css";

export type CanvasHandle = { placeResult: (result: CanvasResult) => void; placeBlock: (block: DocumentPreviewBlock) => void; placeBlocks: (blocks: DocumentPreviewBlock[]) => void; notify: (message: string) => void; focus: () => void };
type Props = { preview: DocumentPreviewResponse; snapshot: string; active: boolean; onSource: (detail: TreeNodeDetail, blockId: string) => void; onBlockSource: (block: DocumentPreviewBlock) => void;
  /** Saved AI results the workspace already loaded, by result key, for drops from the AI panel. */
  resolveResult: (key: string) => CanvasResult | undefined;
  /** Own source block ids of a tree node, for drops from the outline. */
  resolveNode: (nodeId: string) => string[] };
const DROP_TYPES = ["application/x-scanofy-canvas", "application/x-scanofy-result", "application/x-scanofy-node"];
const labels: Record<string,string> = { summary: "Tóm tắt", translation: "Bản dịch", multiple_choice: "Trắc nghiệm", essay: "Tự luận", explanation: "Giải thích", flashcards: "Flashcards" };
const resultRef = (r: CanvasResult): CanvasRef => ({ kind: "kind" in r ? "learning" : "summary", id: r.id, nodeId: r.node_id });
const content = (r: CanvasResult) => "items" in r ? r.items.map(i => `${i.prompt}\n${i.options.map((v,n) => `${String.fromCharCode(65+n)}. ${v}`).join("\n")}\n${i.correct_option!==null?`Đáp án: ${String.fromCharCode(65+i.correct_option)}\n`:""}${i.answer}`).join("\n\n") : r.points.map(p => p.text).join("\n\n");
function subscribeCardWidth(callback:()=>void){const query=window.matchMedia("(max-width:767px)");query.addEventListener("change",callback);return()=>query.removeEventListener("change",callback);}
function cardWidthSnapshot(){return window.matchMedia("(max-width:767px)").matches?300:310;}

export const DocumentCanvas = forwardRef<CanvasHandle, Props>(function DocumentCanvas({ preview, snapshot, active, onSource, onBlockSource, resolveResult, resolveNode }, handle) {
  const cardWidth=useSyncExternalStore(subscribeCardWidth,cardWidthSnapshot,()=>310);
  const [board, setBoard] = useState<Board>(EMPTY_BOARD);
  const [camera, setCamera] = useState<Camera>(INITIAL_CAMERA);
  const [past, setPast] = useState<Board[]>([]);
  const [future, setFuture] = useState<Board[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [results, setResults] = useState<Record<string, CanvasResult>>({});
  const [tree, setTree] = useState<DocumentTree | null>(null);
  const [nodeId, setNodeId] = useState("");
  const [category, setCategory] = useState<"blocks" | "results" | "board">("blocks");
  const [query, setQuery] = useState("");
  const [catalog, setCatalog] = useState(false);
  const [message, setMessage] = useState("");
  const [loadError, setLoadError] = useState("");
  const [loading, setLoading] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [reload, setReload] = useState(0);
  const [reading, setReading] = useState<CanvasRef | null>(null);
  const [sourceBusy, setSourceBusy] = useState(false);
  const [menu, setMenu] = useState<string | null>(null);
  const [handMode, setHandMode] = useState(false);
  const spacePan=useRef(false);
  const blockIndex=useMemo(()=>new Map(preview.blocks.map(block=>[block.id,{block,version:blockVersion(block)}])),[preview.blocks]);
  const blockRefs=useMemo<CanvasRef[]>(()=>Array.from(blockIndex.values()).filter(({block:b})=>(b.corrected_text??b.text)?.trim()).map(({block:b,version})=>({kind:"block",id:b.id,version})),[blockIndex]);
  const area = useRef<HTMLDivElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const focusBeforeDialog = useRef<HTMLElement | null>(null);
  const storageKey = `scanofy.canvas.v1:${preview.document.user_id ?? "local"}:${preview.document.id}`;
  const gesture = useRef<{ kind: "move" | "pan"; x: number; y: number; board: Board; camera: Camera; keys: string[]; moved: boolean } | null>(null);
  const currentBoard = useRef(board);
  const currentCamera = useRef(camera);
  const requests = useRef(0);
  const sourceRequest = useRef(0);
  const alive = useRef(true);
  function displayBoard(next: Board) { currentBoard.current = next; setBoard(next); }
  function commit(next: Board, previous = currentBoard.current) {
    if (JSON.stringify(next) === JSON.stringify(previous)) return;
    setPast(p => [...p.slice(-39), previous]); setFuture([]); displayBoard(next);
  }
  function cancelGesture() { const g = gesture.current; if (g) { displayBoard(g.board); setCamera(g.camera); gesture.current = null; } }
  function undo() { cancelGesture(); const previous = past.at(-1); if (!previous) return; setPast(past.slice(0,-1)); setFuture(f => [currentBoard.current,...f]); displayBoard(previous); setMenu(null); }
  function redo() { cancelGesture(); const next = future[0]; if (!next) return; setPast(p => [...p,currentBoard.current]); setFuture(future.slice(1)); displayBoard(next); setMenu(null); }
  function focus(key?: string) { requestAnimationFrame(() => { const card = key ? Array.from(area.current?.querySelectorAll<HTMLElement>("[data-canvas-card]") ?? []).find(el => el.dataset.canvasCard === key) : null; (card ?? area.current)?.focus(); }); }
  function frame(items = currentBoard.current.items) {
    if (!items.length || !area.current) { setCamera(INITIAL_CAMERA); return; }
    const minX = Math.min(...items.map(i=>i.x)), minY = Math.min(...items.map(i=>i.y));
    const rendered = new Map(Array.from(area.current.querySelectorAll<HTMLElement>("[data-canvas-card]")).map(el=>[el.dataset.canvasCard,el.offsetHeight]));
    const w = Math.max(...items.map(i=>i.x+cardWidth))-minX, h = Math.max(...items.map(i=>i.y+(rendered.get(refKey(i.ref))??(i.collapsed?100:260))))-minY;
    const { width, height } = area.current.getBoundingClientRect();
    const zoom = Math.min(1, Math.max(.05, Math.min((width-64)/w,(height-64)/h)));
    setCamera({ x: (width-w*zoom)/2-minX*zoom, y:(height-h*zoom)/2-minY*zoom, zoom });
  }
  function place(ref: CanvasRef) {
    cancelGesture();
    const key = refKey(ref), found = currentBoard.current.items.find(p=>refKey(p.ref)===key);
    if (found) { setSelected([key]); frame([found]); focus(key); return; }
    if (currentBoard.current.items.length >= 100) { setMessage("Canvas giới hạn 100 đối tượng. Dỡ bớt đối tượng trước khi thêm."); return; }
    const bounds = area.current?.getBoundingClientRect();
    const item: Placement = { ref, x: ((bounds?.width || 600)/2-camera.x)/camera.zoom-150, y: ((bounds?.height || 500)/2-camera.y)/camera.zoom-120, collapsed: false };
    if(currentBoard.current.items.some(p=>Math.abs(p.x-item.x)<320&&Math.abs(p.y-item.y)<300))item.x=Math.max(...currentBoard.current.items.map(p=>p.x+340));
    const items=[...currentBoard.current.items,item];
    commit({ ...currentBoard.current, items }); setSelected([key]); setMessage("Đã thêm vào canvas. Nguồn được giữ nguyên.");requestAnimationFrame(()=>frame(items)); focus(key);
  }
  // Several sources at once (a tree section) become one undoable step, stacked in a column.
  function placeMany(refs: CanvasRef[], at?: { x: number; y: number }) {
    cancelGesture();
    const items = [...currentBoard.current.items], keys: string[] = [], added: Placement[] = [];
    const bounds = area.current?.getBoundingClientRect();
    const y = at?.y ?? ((bounds?.height || 500)/2-camera.y)/camera.zoom-120;
    let x = at?.x ?? ((bounds?.width || 600)/2-camera.x)/camera.zoom-320;
    if (!at && items.some(p=>Math.abs(p.x-x)<660&&Math.abs(p.y-y)<300)) x = Math.max(...items.map(p=>p.x+340));
    for (const ref of refs) {
      const key = refKey(ref);
      if (!keys.includes(key)) keys.push(key);
      if (items.some(p=>refKey(p.ref)===key)) continue;
      if (items.length >= 100) { setMessage("Canvas giới hạn 100 đối tượng. Dỡ bớt đối tượng trước khi thêm."); break; }
      // Two columns with room for the tallest card (header, 220px body, footer).
      const item: Placement = { ref, x: x + (added.length % 2) * 340, y: y + Math.floor(added.length / 2) * 380, collapsed: false };
      items.push(item); added.push(item);
    }
    if (added.length) { commit({ ...currentBoard.current, items }); setMessage(`Đã thêm ${added.length} đối tượng vào canvas. Nguồn được giữ nguyên.`); }
    setSelected(keys);
    const shown = items.filter(p=>keys.includes(refKey(p.ref)));
    requestAnimationFrame(()=>frame(shown)); focus(keys[0]);
  }
  const blockRefFor = (block: DocumentPreviewBlock): CanvasRef | null => { const source=preview.blocks.find(b=>b.id===block.id); return source ? { kind:"block", id:source.id, version:blockVersion(source) } : null; };
  useImperativeHandle(handle, () => ({
    placeResult(result) { if (result.document_id !== preview.document.id) return; setNodeId(result.node_id);setResults(r=>({...r,[refKey(resultRef(result))]:result})); requestAnimationFrame(()=>{if(alive.current)place(resultRef(result));}); },
    placeBlock(block) { const source=preview.blocks.find(b=>b.id===block.id); if (source) requestAnimationFrame(()=>{if(alive.current)place({ kind:"block", id:source.id, version:blockVersion(source) });}); },
    placeBlocks(blocks) { const refs=blocks.map(blockRefFor).filter((ref): ref is CanvasRef => !!ref); if (refs.length===1) requestAnimationFrame(()=>{if(alive.current)place(refs[0]);}); else if (refs.length) requestAnimationFrame(()=>{if(alive.current)placeMany(refs);}); },
    notify(text) { setMessage(text); },
    focus() { focus(selected[0]); },
  }));

  useEffect(() => {
    alive.current=true;
    let cancelled = false;
    Promise.resolve().then(() => {
      if (cancelled) return;
      try { const raw = localStorage.getItem(storageKey); if (raw) { const saved = restoreBoard(raw,snapshot); currentBoard.current=saved.board; setBoard(saved.board); setCamera(saved.camera); } }
      catch (e) { setMessage(e instanceof Error ? e.message : "Không thể phục hồi bố cục."); }
      setLoaded(true);
    });
    return () => { cancelled=true; alive.current=false; };
  }, [storageKey,snapshot]);
  useEffect(() => {
    if (!loaded) return;
    const timer = window.setTimeout(() => {
      try { localStorage.setItem(storageKey,JSON.stringify({ version:1,snapshot,items:board.items,links:board.links,camera })); }
      catch { setMessage("Trình duyệt không lưu được bố cục. Bạn vẫn có thể làm việc trong phiên này."); }
    },200);
    return () => clearTimeout(timer);
  },[board,camera,loaded,snapshot,storageKey]);
  useEffect(()=>{currentCamera.current=camera;},[camera]);
  useEffect(()=>{
    if(!loaded)return;
    const save=()=>{try{localStorage.setItem(storageKey,JSON.stringify({version:1,snapshot,items:currentBoard.current.items,links:currentBoard.current.links,camera:currentCamera.current}));}catch{ /* Regular saves show the storage notice. */ }};
    window.addEventListener("pagehide",save);document.addEventListener("visibilitychange",save);
    return()=>{save();window.removeEventListener("pagehide",save);document.removeEventListener("visibilitychange",save);};
  },[loaded,snapshot,storageKey]);

  useEffect(() => {
    const viewport=area.current;
    if(!active||!viewport)return;
    const wheel=(event:WheelEvent)=>{if(!event.ctrlKey&&!event.metaKey && !(event.target as HTMLElement).closest("button,input,select,details"))event.preventDefault();};
    viewport.addEventListener("wheel",wheel,{passive:false});
    return()=>viewport.removeEventListener("wheel",wheel);
  },[active]);
  useEffect(()=>{if(menu)area.current?.querySelector<HTMLElement>(".canvas-context button")?.focus();},[menu]);
  useEffect(()=>{
    const viewport=area.current;if(!viewport)return;
    let previous={width:viewport.clientWidth,height:viewport.clientHeight};
    const observer=new ResizeObserver(()=>{
      const next={width:viewport.clientWidth,height:viewport.clientHeight};
      if(next.width>0&&next.height>0){if(previous.width>0&&previous.height>0)setCamera(c=>({...c,x:c.x+(next.width-previous.width)/2,y:c.y+(next.height-previous.height)/2}));previous=next;}
    });
    observer.observe(viewport);return()=>observer.disconnect();
  },[]);

  // Read-only catalog. No build/generation endpoint is invoked by canvas actions.
  useEffect(() => {
    if (!active || !loaded) return;
    const controller = new AbortController();
    const ticket = ++requests.current;
    Promise.resolve().then(async () => {
      setLoading(true); setLoadError("");
      try {
        const currentTree = await getDocumentTree(preview.document.id,controller.signal);
        if (controller.signal.aborted) return;
        if (currentTree.document_id !== preview.document.id || currentTree.source_output_id !== (preview.parse_run_id ?? null)) throw new Error("Nguồn đã thay đổi. Hãy tải lại tài liệu.");
        setTree(currentTree);
        const chosen = currentTree.nodes.some(n=>n.id===nodeId) ? nodeId : currentTree.root_id ?? "";
        const nodes = new Set([chosen,...currentBoard.current.items.flatMap(p=>p.ref.kind!=="block"?[p.ref.nodeId]:[])]);
        const fetched: Record<string,CanvasResult> = {};
        for (const id of nodes) {
          if (!id) continue;
          // Nodes deleted from the tree leave an unavailable placement, never a replacement source.
          if (!currentTree.nodes.some(n=>n.id===id)) continue;
          const [summaries,learning] = await Promise.all([getNodeSummaries(preview.document.id,id,controller.signal),getNodeLearning(preview.document.id,id,controller.signal)]);
          if (summaries.document_id !== preview.document.id || learning.document_id !== preview.document.id || summaries.node_id !== id || learning.node_id !== id) throw new Error("Kết quả không thuộc tài liệu/mục đã chọn.");
          for (const r of [...summaries.summaries,...learning.features]) if (r.document_id===preview.document.id && r.node_id===id) fetched[refKey(resultRef(r))]=r;
        }
        if (!controller.signal.aborted && ticket===requests.current) setResults(fetched);
      } catch (e) { if (!controller.signal.aborted) setLoadError(e instanceof Error?e.message:"Chưa tải được kết quả đã lưu."); }
      finally { if (!controller.signal.aborted) setLoading(false); }
    });
    return () => controller.abort();
  },[active,loaded,nodeId,preview.document.id,preview.parse_run_id,reload]);

  function blockFor(ref: CanvasRef) { const entry=blockIndex.get(ref.id);return ref.kind==="block"&&entry?.version===ref.version?entry.block:undefined; }
  function object(ref: CanvasRef) {
    const block = blockFor(ref), result = results[refKey(ref)];
    if (block) { const text=block.corrected_text??block.text??"";return { title:text.split(/\r?\n/).find(line=>line.trim())?.replace(/^[#*\s]+/,"").slice(0,80)||`Đoạn trích · Trang ${block.page_number}`,text,block,result:undefined }; }
    if (ref.kind!=="block" && result) return { title:`${labels["kind" in result?result.kind:"summary"]} · ${result.node_title}`,text:content(result),block:undefined,result };
    return { title: loading?"Đang xác minh đối tượng…":"Đối tượng chưa khả dụng",text:"Nguồn đã thay đổi hoặc kết quả chưa tải được. Thử tải lại kết quả; có thể dỡ đối tượng khỏi canvas.",block:undefined,result:undefined };
  }
  async function reveal(ref: CanvasRef, blockId?: string) {
    const ticket=++sourceRequest.current;
    try {
      setSourceBusy(true);
      if (ref.kind==="block") {
        const block=blockFor(ref); if (!block) throw new Error("Đoạn trích không còn khớp phiên bản nguồn.");
        const fresh=await getDocumentPreview(preview.document.id);
        if(!alive.current||ticket!==sourceRequest.current)return;
        if(previewVersion(fresh)!==snapshot||!["parsed","completed"].includes(fresh.document.status))throw new Error("Nguồn đã thay đổi. Hãy tải lại tài liệu trước khi mở đoạn trích.");
        onBlockSource(block);
      }
      else {
        const r=results[refKey(ref)]; if (!r?.is_current) throw new Error("Kết quả thuộc nguồn/cây cũ. Không thể mở nguồn hiện tại.");
        const detail=await getTreeNode(preview.document.id,ref.nodeId);
        if (!alive.current || ticket!==sourceRequest.current) return;
        if (detail.source_fingerprint!==r.source_fingerprint || detail.tree_fingerprint!==r.tree_fingerprint) throw new Error("Nguồn/cây đã thay đổi. Hãy tải lại kết quả.");
        const cite=r.points.flatMap(p=>p.citations).find(c=>!blockId || c.block_id===blockId);
        const block=detail.source_blocks.find(b=>b.id===cite?.block_id);
        if (!cite || !block || block.page_number!==cite.page_number || (block.source_fingerprint??null)!==cite.source_fingerprint
          || (block.correction_revision??0)!==cite.correction_revision
          || Array.from(block.corrected_text??block.text??"").slice(cite.quote_block_start,cite.quote_block_end).join("")!==cite.quote) throw new Error("Trích dẫn không còn khớp nguồn. Hãy tải lại tài liệu.");
        onSource(detail,cite.block_id);
      }
      dialog.current?.close(); setReading(null); setMenu(null);
    } catch(e) { if(alive.current&&ticket===sourceRequest.current) setMessage(e instanceof Error?e.message:"Không thể mở nguồn."); }
    finally { if(alive.current&&ticket===sourceRequest.current) setSourceBusy(false); }
  }
  function open(ref: CanvasRef) { focusBeforeDialog.current=document.activeElement as HTMLElement; setReading(ref); dialog.current?.showModal(); }
  function remove() { cancelGesture(); const keep=currentBoard.current.items.filter(p=>!selected.includes(refKey(p.ref))); commit({items:keep,links:currentBoard.current.links.filter(l=>!l.some(k=>selected.includes(k)))});setSelected([]);setMenu(null);setMessage("Đã dỡ khỏi canvas. Tài liệu và kết quả vẫn còn.");focus(); }
  function toggle(key: string) { commit({...board,items:board.items.map(p=>refKey(p.ref)===key?{...p,collapsed:!p.collapsed}:p)}); }
  function start(event: PointerEvent, key?: string) {
    if (event.button!==0 || (event.target as HTMLElement).closest("button,input,select,textarea,a")) return;
    const pan=handMode||spacePan.current;
    const keys=key&&!pan ? (event.shiftKey||event.ctrlKey||event.metaKey ? selected.includes(key)?selected.filter(k=>k!==key):[...selected,key] : selected.includes(key)?selected:[key]) : selected;
    if(key&&!pan)setSelected(keys);else if(!pan)setSelected([]);setMenu(null);
    gesture.current={kind:key&&!pan?"move":"pan",x:event.clientX,y:event.clientY,board:currentBoard.current,camera,keys,moved:false};
    event.currentTarget.setPointerCapture(event.pointerId);event.preventDefault();
  }
  function move(event: PointerEvent) {
    const g=gesture.current;if(!g)return;
    const dx=event.clientX-g.x,dy=event.clientY-g.y;
    if(!g.moved&&Math.hypot(dx,dy)<4)return;g.moved=true;
    if(g.kind==="pan")setCamera({...g.camera,x:g.camera.x+dx,y:g.camera.y+dy});
    else displayBoard({...g.board,items:g.board.items.map(p=>g.keys.includes(refKey(p.ref))?{...p,x:p.x+dx/g.camera.zoom,y:p.y+dy/g.camera.zoom}:p)});
  }
  function finish() { const g=gesture.current;gesture.current=null;if(g?.kind==="move"&&g.moved)commit(currentBoard.current,g.board); }
  function zoom(value:number, px?:number, py?:number) { const bounds=area.current?.getBoundingClientRect();const x=px??(bounds?.width??600)/2,y=py??(bounds?.height??500)/2;setCamera(c=>{const z=Math.min(1.8,Math.max(.05,value));return{x:x-(x-c.x)*z/c.zoom,y:y-(y-c.y)*z/c.zoom,zoom:z};}); }
  function keys(event: KeyboardEvent) {
    if(event.key==="Escape"&&menu){event.preventDefault();setMenu(null);focus(menu);return;}
    if((event.target as HTMLElement).closest("input,select,textarea,button,a,dialog") || event.altKey)return;
    if(event.nativeEvent.isComposing)return;
    if(event.code==="Space"){event.preventDefault();spacePan.current=true;return;}
    const mod=event.ctrlKey||event.metaKey;
    if(mod && event.key.toLowerCase()==="z"){event.preventDefault();if(event.shiftKey)redo();else undo();return;}
    if(mod && !["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"].includes(event.key))return;
    if(event.key==="Escape"){cancelGesture();setMenu(null);return;}
    const card=(event.target as HTMLElement).closest<HTMLElement>("[data-canvas-card]")?.dataset.canvasCard;
    if(card && event.key==="Enter"){event.preventDefault();const p=board.items.find(p=>refKey(p.ref)===card);if(p)open(p.ref);}
    if(card && (event.key==="F10"&&event.shiftKey)){event.preventDefault();setSelected([card]);setMenu(card);}
    if(selected.length && ["Delete","Backspace"].includes(event.key)){event.preventDefault();remove();}
    if(event.shiftKey&&["!","1","@","2"].includes(event.key)){event.preventDefault();frame(["@","2"].includes(event.key)?board.items.filter(p=>selected.includes(refKey(p.ref))):board.items);}
    const delta:Record<string,number[]>={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]};
    if(delta[event.key]&&!mod){event.preventDefault();const [dx,dy]=delta[event.key];const step=event.shiftKey?64:16;
      if(card)commit({...board,items:board.items.map(p=>(selected.includes(refKey(p.ref))||refKey(p.ref)===card)?{...p,x:p.x+dx*step,y:p.y+dy*step}:p)});
      else setCamera(c=>({...c,x:c.x-dx*50,y:c.y-dy*50}));}
  }
  const resultRefs=Object.values(results).filter(r=>r.node_id===(nodeId||tree?.root_id)).map(resultRef);
  const list=(category==="blocks"?blockRefs:category==="results"?resultRefs:board.items.map(p=>p.ref)).filter(ref=>{const o=object(ref);return `${o.title} ${o.text}`.toLocaleLowerCase().includes(query.toLocaleLowerCase());});
  const selectedItem=board.items.find(p=>refKey(p.ref)===menu);
  const readingObject=reading?object(reading):null;
  const related=selected.length===2&&board.links.some(l=>l.every(k=>selected.includes(k)));
  const edges:{id:string;from:Placement;to:Placement;source:boolean}[]=[];
  for(const to of board.items){
    const result=results[refKey(to.ref)];if(!result?.is_current)continue;
    const ids=new Set(result.points.flatMap(point=>point.citations.map(c=>c.block_id)));
    for(const from of board.items)if(from.ref.kind==="block"&&ids.has(from.ref.id)&&blockFor(from.ref))edges.push({id:`source:${refKey(from.ref)}:${refKey(to.ref)}`,from,to,source:true});
  }
  for(const [a,b] of board.links){const from=board.items.find(p=>refKey(p.ref)===a),to=board.items.find(p=>refKey(p.ref)===b);if(from&&to)edges.push({id:`relation:${a}:${b}`,from,to,source:false});}
  function toggleRelated(){commit({...board,links:related?board.links.filter(l=>!l.every(k=>selected.includes(k))):[...board.links,[selected[0],selected[1]]]});}
  return <section className="document-canvas" aria-label="Canvas tài liệu" hidden={!active} onKeyDown={keys} onKeyUp={e=>{if(e.code==="Space")spacePan.current=false;}} onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget))spacePan.current=false;}}>
    <div className="canvas-topbar">
      <button type="button" aria-label="Nguồn và kết quả" aria-expanded={catalog} onClick={()=>setCatalog(!catalog)}><PanelLeft size={17}/><span>Nguồn & kết quả</span></button>
      <span className="canvas-tool-divider"/>
      <button type="button" aria-label="Chọn khối" aria-pressed={!handMode} onClick={()=>setHandMode(false)}><MousePointer2 size={17}/></button>
      <button type="button" aria-label="Công cụ bàn tay" aria-pressed={handMode} onClick={()=>setHandMode(!handMode)}><Hand size={17}/></button>
      <span className="canvas-tool-divider"/>
      <button type="button" disabled={!past.length} onClick={undo} aria-label="Hoàn tác bố cục"><Undo2 size={17}/></button>
      <button type="button" disabled={!future.length} onClick={redo} aria-label="Làm lại bố cục"><Redo2 size={17}/></button>
      <div className="canvas-selection" role="group" aria-label="Vùng chọn canvas"><span>{selected.length?`${selected.length} đã chọn`:"Chọn một khối để thao tác"}</span>
        <button type="button" disabled={!selected.length} onClick={()=>frame(board.items.filter(p=>selected.includes(refKey(p.ref))))}>Vừa vùng chọn</button>
        <button type="button" disabled={selected.length!==2||(!related&&board.links.length>=300)} onClick={toggleRelated}><Link2 size={15}/>{related?"Bỏ liên quan":"Nối liên quan"}</button>
        <button type="button" disabled={!selected.length} onClick={remove}>Dỡ</button>
      </div>
    </div>
    <div className="canvas-body">
      {catalog&&<aside className="canvas-catalog" aria-label="Danh mục canvas">
        <header className="canvas-panel-heading"><strong>Nguồn & kết quả</strong><button type="button" className="canvas-catalog-close" aria-label="Đóng danh mục" onClick={()=>setCatalog(false)}><X size={17}/></button></header>
        <label className="canvas-search">Tìm đối tượng<input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Tìm trong nội dung…"/></label>
        <div className="canvas-categories" role="group" aria-label="Loại đối tượng">{([["blocks","Đoạn trích"],["results","Kết quả AI"],["board","Trên canvas"]] as const).map(([key,label])=><button type="button" key={key} aria-pressed={category===key} onClick={()=>setCategory(key)}>{label}</button>)}</div>
        {category==="results"&&<div className="canvas-result-controls"><label>Mục tài liệu<select value={nodeId||tree?.root_id||""} onChange={e=>setNodeId(e.target.value)}><option value="" disabled>Chọn mục</option>{tree?.nodes.map(n=><option key={n.id} value={n.id}>{n.title}</option>)}</select></label><button type="button" disabled={loading} onClick={()=>setReload(r=>r+1)}>Tải lại kết quả đã lưu</button><p>Để tạo kết quả mới, mở Đọc & tác vụ AI. Thêm lên canvas không gọi AI.</p></div>}
        {loadError&&<p role="alert" className="canvas-feedback text-danger">{loadError}<button type="button" onClick={()=>setReload(r=>r+1)}>Thử tải lại</button></p>}
        {loading&&category==="results"&&<p role="status" className="canvas-feedback">Đang tải kết quả đã lưu…</p>}
        <div className="canvas-catalog-list">{list.slice(0,60).map(ref=>{const o=object(ref),key=refKey(ref);return <div className="canvas-catalog-row" draggable={!!(o.block||o.result)} key={key} onDragStart={e=>{e.dataTransfer.setData("application/x-scanofy-canvas",JSON.stringify(ref));e.dataTransfer.effectAllowed="copy";}}>
          <p className="canvas-object-label">{o.title}</p><p className="canvas-excerpt">{o.text}</p>
          <div><span className="canvas-catalog-page">{o.block?`Tr. ${o.block.page_number}`:o.result?"Kết quả AI đã lưu":""}</span><button type="button" disabled={!loaded||!(o.block||o.result)} onClick={()=>{place(ref);if(window.innerWidth<1024)setCatalog(false);}}><Plus size={14}/> {board.items.some(p=>refKey(p.ref)===key)?"Tìm trên canvas":"Thêm"}</button><button type="button" className="canvas-catalog-open" onClick={()=>open(ref)}>Mở</button></div>
        </div>;})}{!list.length&&!loading&&<p className="canvas-feedback">{category==="results"?"Mục này chưa có kết quả đã lưu. Chọn mục khác hoặc tạo trong Đọc & tác vụ AI.":category==="board"?"Chưa có đối tượng. Thêm một đoạn trích để bắt đầu.":"Không có đoạn trích phù hợp."}</p>}{list.length>60&&<p className="canvas-feedback">Hiện 60/{list.length} đối tượng. Dùng tìm kiếm để thu hẹp.</p>}</div>
        <footer className="canvas-catalog-foot">Kéo một mục vào canvas, hoặc bấm <strong>Thêm</strong>.<br/>Mỗi khối luôn giữ nguồn của nó.</footer>
      </aside>}
      <div ref={area} tabIndex={0} className="canvas-viewport" aria-label="Vùng canvas" onPointerDown={e=>{if(!(e.target as HTMLElement).closest("[data-canvas-card],button,input,select,details"))start(e);}} onPointerMove={move} onPointerUp={finish} onPointerCancel={cancelGesture} onLostPointerCapture={()=>{if(gesture.current)cancelGesture();}}
        onDragOver={e=>{if(DROP_TYPES.some(type=>e.dataTransfer.types.includes(type))){e.preventDefault();e.dataTransfer.dropEffect="copy";}}}
        onDrop={e=>{e.preventDefault();const b=area.current!.getBoundingClientRect();const at={x:(e.clientX-b.left-camera.x)/camera.zoom,y:(e.clientY-b.top-camera.y)/camera.zoom};
          const nodeId=e.dataTransfer.getData("application/x-scanofy-node");
          if(nodeId){const refs=resolveNode(nodeId).map(id=>blockRefs.find(r=>r.id===id)).filter((r): r is CanvasRef=>!!r);if(refs.length)placeMany(refs,at);else setMessage("Mục này chưa có đoạn văn để đặt lên canvas.");return;}
          const resultId=e.dataTransfer.getData("application/x-scanofy-result");
          if(resultId){const result=resolveResult(resultId);if(!result||result.document_id!==preview.document.id){setMessage("Không thể thả kết quả này.");return;}setResults(r=>({...r,[refKey(resultRef(result))]:result}));placeMany([resultRef(result)],at);return;}
          try{const ref:CanvasRef=JSON.parse(e.dataTransfer.getData("application/x-scanofy-canvas"));const valid=[...blockRefs,...Object.values(results).map(resultRef)].find(r=>refKey(r)===refKey(ref));if(!valid)return;const existing=board.items.find(p=>refKey(p.ref)===refKey(valid));if(existing){place(valid);return;}const b=area.current!.getBoundingClientRect();const p:Placement={ref:valid,x:(e.clientX-b.left-camera.x)/camera.zoom,y:(e.clientY-b.top-camera.y)/camera.zoom,collapsed:false};if(board.items.length<100){commit({...board,items:[...board.items,p]});setSelected([refKey(valid)]);focus(refKey(valid));}}catch{setMessage("Không thể thả đối tượng này.");}}}
        onWheel={e=>{if(e.ctrlKey||e.metaKey)return;if((e.target as HTMLElement).closest("button,input,select,details"))return;if(e.altKey){const b=area.current!.getBoundingClientRect();zoom(camera.zoom*Math.exp(-e.deltaY*.002),e.clientX-b.left,e.clientY-b.top);}else setCamera(c=>({...c,x:c.x-e.deltaX,y:c.y-e.deltaY}));}}
        style={{backgroundSize:`${24*camera.zoom}px ${24*camera.zoom}px`,backgroundPosition:`${camera.x}px ${camera.y}px`}}>
        <div className="canvas-world" style={{transform:`translate(${camera.x}px,${camera.y}px) scale(${camera.zoom})`}}>
          <svg className="canvas-edges" aria-hidden="true">{edges.map(edge=>{
            const forward=edge.from.x<=edge.to.x,direction=forward?1:-1;
            const x=edge.from.x+(edge.source?(forward?cardWidth:0):cardWidth/2),y=edge.from.y+(edge.from.collapsed?30:80);
            const tx=edge.to.x+(edge.source?(forward?0:cardWidth):cardWidth/2),ty=edge.to.y+(edge.to.collapsed?30:80);
            const bend=Math.min(60,Math.abs(tx-x)/2);
            return <g key={edge.id}><path className={edge.source?"canvas-source-edge":"canvas-relation-edge"} d={edge.source?`M${x},${y} C${x+bend*direction},${y} ${tx-bend*direction},${ty} ${tx},${ty}`:`M${x},${y} L${tx},${ty}`}/>
              <text x={(x+tx)/2} y={(y+ty)/2-8} textAnchor="middle">{edge.source?"nguồn":"liên quan"}</text></g>;
          })}</svg>
          {board.items.map(p=>{const key=refKey(p.ref),o=object(p.ref);const citations=o.result?.points.flatMap(point=>point.citations).filter((cite,index,all)=>all.findIndex(c=>c.block_id===cite.block_id)===index)??[];return <article tabIndex={0} data-canvas-card={key} aria-label={o.title} key={key} className={`canvas-object ${o.result?"is-result":""} ${selected.includes(key)?"is-selected":""}`} style={{left:p.x,top:p.y}} onFocus={()=>{if(!selected.includes(key))setSelected([key]);}} onContextMenu={e=>{e.preventDefault();setSelected([key]);setMenu(key);}} onDoubleClick={e=>{if(!(e.target as HTMLElement).closest("button,input"))open(p.ref);}}>
            <header onPointerDown={e=>start(e,key)}>{o.result?<FileText size={16} aria-hidden="true"/>:<Quote size={16} aria-hidden="true"/>}<h2 title={o.title}>{o.title}</h2><button type="button" aria-label="Thao tác đối tượng" aria-expanded={menu===key} onClick={()=>{setSelected([key]);setMenu(menu===key?null:key);}}>···</button></header>
            {o.result&&!o.result.is_current&&<p className="canvas-stale">Nguồn/cây cũ · chỉ đọc</p>}{o.result&&"is_policy_current" in o.result&&o.result.is_policy_current===false&&<p className="canvas-stale">Yêu cầu tạo đã cập nhật</p>}
            {!p.collapsed&&<div className="canvas-card-body"><p className="canvas-card-kind">{o.block?`Đoạn trích · Trang ${o.block.page_number}`:"Kết quả AI · Đã lưu"}</p><p className="canvas-card-content">{o.text}</p></div>}
            <footer>{citations.length?citations.map((cite,i)=><button type="button" key={cite.block_id} aria-label={i===0?"Xem nguồn":`Xem nguồn trích dẫn ${i+1} · Trang ${cite.page_number}`} title={cite.quote} disabled={sourceBusy||!o.result?.is_current} onClick={()=>void reveal(p.ref,cite.block_id)}><ArrowUpRight size={13}/>[{i+1}] Tr. {cite.page_number}</button>):<button type="button" aria-label="Xem nguồn" disabled={sourceBusy||!(o.block||o.result?.is_current)} onClick={()=>void reveal(p.ref)}><ArrowUpRight size={13}/>{o.block?`Tr. ${o.block.page_number}`:"Nguồn"}</button>}<button type="button" className="canvas-open-card" aria-label="Mở đầy đủ" onClick={()=>open(p.ref)}>Mở <BookOpen size={13}/></button></footer>
          </article>;})}
        </div>
        {!board.items.length&&<div className="canvas-empty"><Scan size={28} aria-hidden="true"/><h2>Đặt ý tưởng cạnh nguồn</h2><p>Kéo một mục từ Mục lục, đoạn văn hoặc kết quả AI vào đây.<br/>Hoặc dùng nút Lên Canvas ở bảng AI.</p><button type="button" onClick={()=>{setCatalog(true);setCategory("blocks");}}>Chọn đoạn trích</button></div>}
        {selectedItem&&<div className="canvas-context" role="group" aria-label="Thao tác đối tượng đang chọn">
          <button type="button" onClick={()=>{setMenu(null);focus(menu??undefined);}} aria-label="Đóng thao tác"><X size={16}/></button>
          <button type="button" onClick={()=>open(selectedItem.ref)}>Mở đầy đủ</button><button type="button" onClick={()=>toggle(menu!)}>{selectedItem.collapsed?"Mở rộng":"Thu gọn"}</button>
          <label>X<input type="number" aria-label="Vị trí X" value={Math.round(selectedItem.x)} onChange={e=>{const n=Number(e.target.value);if(Number.isFinite(n)&&Math.abs(n)<=100000)commit({...board,items:board.items.map(p=>p===selectedItem?{...p,x:n}:p)});}}/></label>
          <label>Y<input type="number" aria-label="Vị trí Y" value={Math.round(selectedItem.y)} onChange={e=>{const n=Number(e.target.value);if(Number.isFinite(n)&&Math.abs(n)<=100000)commit({...board,items:board.items.map(p=>p===selectedItem?{...p,y:n}:p)});}}/></label><button type="button" onClick={remove}>Dỡ khỏi canvas</button>
        </div>}
        <div className="canvas-camera" role="group" aria-label="Điều khiển canvas"><button type="button" onClick={()=>zoom(camera.zoom/1.2)} aria-label="Thu nhỏ canvas"><Minus size={16}/></button><button type="button" onClick={()=>zoom(1)} aria-label="Zoom canvas 100%">{Math.round(camera.zoom*100)}%</button><button type="button" onClick={()=>zoom(camera.zoom*1.2)} aria-label="Phóng to canvas"><Plus size={16}/></button><button type="button" onClick={()=>frame()} aria-label="Vừa khung canvas"><Scan size={16}/></button></div>
        <span className="canvas-pan-hint">Kéo nền để di chuyển · Alt + cuộn để zoom</span>
      </div>
    </div>
    <div className="canvas-bottom"><span role="status">{message||"Kéo nền để di chuyển · Alt + cuộn để zoom · Mũi tên di chuyển khối"}</span><details><summary>Phím & lưu bố cục</summary><p>Enter mở · Shift+F10 thao tác · Shift+1 vừa khung · Shift+2 vùng chọn · Delete dỡ · Ctrl/Cmd+Z hoàn tác. Shift+bấm tiêu đề chọn nhiều. Đường đứt: nguồn; đường liền: liên quan, không phải chứng cứ.</p><p>Bố cục lưu trong trình duyệt này theo tài liệu/phiên bản nguồn. Không đồng bộ thiết bị. Không lưu nội dung OCR/AI.</p><button type="button" onClick={()=>{if(window.confirm("Dỡ mọi đối tượng khỏi canvas? Tài liệu và kết quả vẫn được giữ.")){commit(EMPTY_BOARD);setSelected([]);setCamera(INITIAL_CAMERA);}}}>Đặt lại bố cục</button></details></div>
    <dialog ref={dialog} className="canvas-read-dialog" aria-label="Nội dung đối tượng" onClose={()=>{setReading(null);const el=focusBeforeDialog.current;if(el?.isConnected)el.focus();else focus(selected[0]);}}>
      <header><h2>{readingObject?.title}</h2><button type="button" aria-label="Đóng nội dung" onClick={()=>dialog.current?.close()}><X size={20}/></button></header>
      <div className="canvas-full-content"><p className="whitespace-pre-wrap">{readingObject?.text}</p>{readingObject?.result&&<p className="canvas-feedback">AI tạo từ nguồn. Hãy đối chiếu; trích dẫn khớp không bảo đảm diễn giải/đáp án đúng.</p>}
        {reading&&readingObject?.block&&<button type="button" onClick={()=>void reveal(reading)}>Xem nguồn · Trang {readingObject.block.page_number}</button>}
        {reading&&readingObject?.result?.points.flatMap((p,n)=>p.citations.map((c,i)=><div className="canvas-citation" key={`${n}:${i}`}><blockquote>{c.quote}</blockquote><button type="button" disabled={sourceBusy||!readingObject.result?.is_current} onClick={()=>void reveal(reading,c.block_id)}>Xem nguồn · Trang {c.page_number}</button></div>))}
        {sourceBusy&&<p role="status">Đang kiểm tra nguồn…</p>}{message&&<p role="status">{message}</p>}
      </div>
    </dialog>
  </section>;
});
