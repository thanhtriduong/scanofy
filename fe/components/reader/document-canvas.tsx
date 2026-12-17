"use client";

import { forwardRef, useEffect, useImperativeHandle, useMemo, useRef, useState, useSyncExternalStore } from "react";
import type { KeyboardEvent, PointerEvent } from "react";
import { Plus, Minus, Scan, Undo2, Redo2, BookOpen, X, Quote, FileText, PanelLeft, Link2, Hand, MousePointer2, ArrowUpRight, Network, StickyNote, LayoutGrid, Focus, ChevronLeft, LoaderCircle, Sparkles, ImageIcon, ListChecks } from "lucide-react";
import { getDocumentFileUrl, getDocumentPreview, getDocumentTree, getNodeLearning, getNodeSummaries, getTreeNode } from "@/lib/api";
import type { DocumentPreviewBlock, DocumentPreviewResponse, DocumentTree, DocumentTreeNode, TreeNodeDetail } from "@/types/documents";
import type { CanvasResult } from "./canvas-result-action";
import { blockVersion, EMPTY_BOARD, INITIAL_CAMERA, LABEL_MAX, linkKey, MAX_ITEMS, NOTE_COLORS, NOTE_MAX, previewVersion, refKey, restoreBoard } from "./canvas-model";
import type { Board, Camera, CanvasRef, NoteColor, Placement } from "./canvas-model";
import { childrenOf, DEPTHS, folded, KIND_LABEL, layoutMap, mapSections, NODE_H, NODE_W, NOTE_W, noteHeight } from "./canvas-map";
import { TASK_LABELS, type TaskKind } from "./ai-results";
import { FigureCrop } from "./canvas-figure";
import { CanvasSourcePeek, type SourcePeek } from "./canvas-source-peek";
import { ExerciseCard, isExercise } from "./canvas-exercise";
import { recordQuiz, sectionStatus, STATUS_LABEL, useStudy } from "@/lib/study-progress";
import "./document-canvas.css";

export type CanvasHandle = { placeResult: (result: CanvasResult) => void; placeBeside: (result: CanvasResult, nodeId: string) => void; placeBlock: (block: DocumentPreviewBlock) => void; placeBlocks: (blocks: DocumentPreviewBlock[]) => void; notify: (message: string) => void; focus: () => void; closeCatalog: () => void };
type Props = { preview: DocumentPreviewResponse; snapshot: string; active: boolean; onSource: (detail: TreeNodeDetail, blockId: string) => void; onBlockSource: (block: DocumentPreviewBlock) => void;
  /** Saved AI results the workspace already loaded, by result key, for drops from the AI panel. */
  resolveResult: (key: string) => CanvasResult | undefined;
  /** Own source block ids of a tree node, for drops from the outline. */
  resolveNode: (nodeId: string) => string[];
  /** The tree node the AI panel is working on: its card is marked. */
  scopeNodeId?: string | null;
  /** A task the canvas asked for that is still running. */
  aiBusy?: { nodeId: string; kind: TaskKind } | null;
  /** One card chosen: the AI panel follows it. */
  onPick?: (ref: CanvasRef) => void;
  /** Run an AI task for a section card. The result comes back through placeBeside. */
  onAiTask?: (nodeId: string, kind: TaskKind) => void;
  /** The catalog opened or closed: the workspace keeps one left column at a time. */
  onCatalogChange?: (open: boolean) => void };
const AI_TASKS: TaskKind[] = ["summary", "explanation", "multiple_choice", "flashcards", "essay", "translation"];
const DROP_TYPES = ["application/x-scanofy-canvas", "application/x-scanofy-result", "application/x-scanofy-node"];
const labels: Record<string,string> = { summary: "Tóm tắt", translation: "Bản dịch", multiple_choice: "Trắc nghiệm", essay: "Tự luận", explanation: "Giải thích", flashcards: "Flashcards" };
const resultRef = (r: CanvasResult): CanvasRef => ({ kind: "kind" in r ? "learning" : "summary", id: r.id, nodeId: r.node_id });
const content = (r: CanvasResult) => "items" in r ? r.items.map(i => `${i.prompt}\n${i.options.map((v,n) => `${String.fromCharCode(65+n)}. ${v}`).join("\n")}\n${i.correct_option!==null?`Đáp án: ${String.fromCharCode(65+i.correct_option)}\n`:""}${i.answer}`).join("\n\n") : r.points.map(p => p.text).join("\n\n");
function subscribeCardWidth(callback:()=>void){const query=window.matchMedia("(max-width:767px)");query.addEventListener("change",callback);return()=>query.removeEventListener("change",callback);}
function cardWidthSnapshot(){return window.matchMedia("(max-width:767px)").matches?300:310;}
/** Card colour by what the card is: a level of the tree, a quote, a figure, an AI result or an exercise. */
const NODE_KIND = ["root","chapter","section","subsection"] as const;
const NOTE_LABEL: Record<NoteColor,string> = { yellow:"vàng", green:"xanh lá", blue:"xanh dương", pink:"hồng" };
const plain = (text: string) => text.normalize("NFD").replace(/\p{M}/gu,"").replace(/đ/gi,"d").toLocaleLowerCase();
const isResult = (ref: CanvasRef): ref is Extract<CanvasRef,{kind:"summary"|"learning"}> => ref.kind==="summary"||ref.kind==="learning";
function pruneLabels(labels: Board["labels"], links: Board["links"]) { const keep=new Set(links.map(([a,b])=>linkKey(a,b))); return Object.fromEntries(Object.entries(labels??{}).filter(([k])=>keep.has(k))); }
/** A picture region the OCR engine marked on a page: shown on the board as a crop of the source page. */
export const isFigure = (b: DocumentPreviewBlock) => (b.corrected_block_type ?? b.block_type) === "image" && b.coordinate_system === "normalized_0_1"
  && b.bbox?.length === 4 && b.bbox.every(Number.isFinite) && b.bbox[2] > b.bbox[0] && b.bbox[3] > b.bbox[1];
type NoteDraft = { key: string; id: string; text: string; color: NoteColor; x: number; y: number; isNew: boolean };

export const DocumentCanvas = forwardRef<CanvasHandle, Props>(function DocumentCanvas({ preview, snapshot, active, onSource, onBlockSource, resolveResult, resolveNode, scopeNodeId, aiBusy, onPick, onAiTask, onCatalogChange }, handle) {
  const study = useStudy(preview.document.id);
  const cardWidth=useSyncExternalStore(subscribeCardWidth,cardWidthSnapshot,()=>310);
  const [board, setBoard] = useState<Board>(EMPTY_BOARD);
  const [camera, setCamera] = useState<Camera>(INITIAL_CAMERA);
  const [past, setPast] = useState<Board[]>([]);
  const [future, setFuture] = useState<Board[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [results, setResults] = useState<Record<string, CanvasResult>>({});
  const [tree, setTree] = useState<DocumentTree | null>(null);
  const [nodeId, setNodeId] = useState("");
  const [category, setCategory] = useState<"blocks" | "figures" | "results" | "board">("blocks");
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
  const [depth, setDepth] = useState(2);
  const [draft, setDraft] = useState<NoteDraft | null>(null);
  const [linkSel, setLinkSel] = useState<string | null>(null);
  const [labelDraft, setLabelDraft] = useState("");
  const [connect, setConnect] = useState<{ from: string; query: string } | null>(null);
  const [linking, setLinking] = useState<{ from: string; x: number; y: number } | null>(null);
  const [focusKey, setFocusKey] = useState<string | null>(null);
  const [newIds, setNewIds] = useState<string[]>([]);
  const [treeNoticeFor, setTreeNoticeFor] = useState("");
  const [peek, setPeek] = useState<SourcePeek | null>(null);
  const catalogChange = useRef(onCatalogChange);
  useEffect(() => { catalogChange.current = onCatalogChange; }, [onCatalogChange]);
  useEffect(() => { catalogChange.current?.(catalog); }, [catalog]);
  const peekId = useRef(0);
  const focusCamera = useRef<Camera | null>(null);
  const linkDragged = useRef(false);
  const spacePan=useRef(false);
  const fileUrl=getDocumentFileUrl(preview.document.id);
  const blockIndex=useMemo(()=>new Map(preview.blocks.map(block=>[block.id,{block,version:blockVersion(block)}])),[preview.blocks]);
  const blockRefs=useMemo<CanvasRef[]>(()=>Array.from(blockIndex.values()).filter(({block:b})=>(b.corrected_text??b.text)?.trim()||(isFigure(b)&&preview.document.file_type!=="docx")).map(({block:b,version})=>({kind:"block",id:b.id,version})),[blockIndex,preview.document.file_type]);
  const nodeById=useMemo(()=>new Map((tree?.nodes??[]).map(n=>[n.id,n])),[tree]);
  // Paragraphs under each section, for the card's "N đoạn".
  const blockCount=useMemo(()=>{
    const kids=new Map<string,DocumentTreeNode[]>();
    for(const n of tree?.nodes??[])if(n.parent_id)kids.set(n.parent_id,[...(kids.get(n.parent_id)??[]),n]);
    const out=new Map<string,number>();
    const count=(id:string):number=>{let c=0;for(const k of kids.get(id)??[])c+=k.node_type==="block"?1:count(k.id);out.set(id,c);return c;};
    if(tree?.root_id)count(tree.root_id);
    return out;
  },[tree]);
  const area = useRef<HTMLDivElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const focusBeforeDialog = useRef<HTMLElement | null>(null);
  const storageKey = `scanofy.canvas.v1:${preview.document.user_id ?? "local"}:${preview.document.id}`;
  const gesture = useRef<{ kind: "move" | "pan" | "link"; x: number; y: number; board: Board; camera: Camera; keys: string[]; moved: boolean } | null>(null);
  const currentBoard = useRef(board);
  const currentCamera = useRef(camera);
  const requests = useRef(0);
  const sourceRequest = useRef(0);
  const alive = useRef(true);
  const pickRef = useRef(onPick);
  useEffect(() => { pickRef.current = onPick; });
  const picked = selected.length === 1 ? selected[0] : "";
  useEffect(() => {
    if (!active || !picked) return;
    const ref = currentBoard.current.items.find(p => refKey(p.ref) === picked)?.ref;
    if (ref) pickRef.current?.(ref);
  }, [picked, active]);
  function displayBoard(next: Board) { currentBoard.current = next; setBoard(next); }
  function commit(next: Board, previous = currentBoard.current) {
    if (JSON.stringify(next) === JSON.stringify(previous)) return;
    setPast(p => [...p.slice(-39), previous]); setFuture([]); displayBoard(next);
  }
  function cancelGesture() { const g = gesture.current; setLinking(null); if (g) { displayBoard(g.board); setCamera(g.camera); gesture.current = null; } }
  // Read the board before displayBoard replaces it: React runs these updaters later, when the ref already holds the new board.
  function undo() { cancelGesture(); const previous = past.at(-1); if (!previous) return; const now = currentBoard.current; setPast(past.slice(0,-1)); setFuture(f => [now,...f]); displayBoard(previous); setMenu(null); setLinkSel(null); }
  function redo() { cancelGesture(); const next = future[0]; if (!next) return; const now = currentBoard.current; setPast(p => [...p,now]); setFuture(future.slice(1)); displayBoard(next); setMenu(null); setLinkSel(null); }
  function focus(key?: string) { requestAnimationFrame(() => { const card = key ? Array.from(area.current?.querySelectorAll<HTMLElement>("[data-canvas-card]") ?? []).find(el => el.dataset.canvasCard === key) : null; (card ?? area.current)?.focus(); }); }
  function frame(items = currentBoard.current.items) {
    items = items.filter(shown);
    if (!items.length || !area.current) { setCamera(INITIAL_CAMERA); return; }
    const minX = Math.min(...items.map(i=>i.x)), minY = Math.min(...items.map(i=>i.y));
    const rendered = new Map(Array.from(area.current.querySelectorAll<HTMLElement>("[data-canvas-card]")).map(el=>[el.dataset.canvasCard,el.offsetHeight]));
    const w = Math.max(...items.map(i=>i.x+size(i).w))-minX, h = Math.max(...items.map(i=>i.y+(rendered.get(refKey(i.ref))??size(i).h)))-minY;
    const { width, height } = area.current.getBoundingClientRect();
    const zoom = Math.min(1, Math.max(.05, Math.min((width-64)/w,(height-64)/h)));
    setCamera({ x: (width-w*zoom)/2-minX*zoom, y:(height-h*zoom)/2-minY*zoom, zoom });
  }
  const pages=(n:DocumentTreeNode)=>n.page_start==null?"Chưa rõ trang":n.page_start===n.page_end?`Tr.${n.page_start}`:`Tr.${n.page_start}–${n.page_end}`;
  function size(p: Placement) {
    if (p.ref.kind==="node") return { w:NODE_W, h:NODE_H };
    if (p.ref.kind==="note") return { w:NOTE_W, h:noteHeight(p.ref.text) };
    return { w:cardWidth, h:p.collapsed?100:260 };
  }
  /** Connector height: the middle of a map card or note, the title area of a reading card. */
  const anchorY=(p:Placement)=>p.ref.kind==="node"||p.ref.kind==="note"?p.y+size(p).h/2:p.y+(p.collapsed?30:80);
  function shown(p: Placement) { return !(p.ref.kind==="node"&&folded(tree,p.ref.id,currentBoard.current.map?.collapsed??[])); }
  function worldPoint(clientX:number,clientY:number){const b=area.current!.getBoundingClientRect();return{x:(clientX-b.left-camera.x)/camera.zoom,y:(clientY-b.top-camera.y)/camera.zoom};}
  function centre(){const b=area.current?.getBoundingClientRect();return{x:((b?.width||600)/2-camera.x)/camera.zoom,y:((b?.height||500)/2-camera.y)/camera.zoom};}

  /** Lays the content tree out as section cards. Never calls AI; keeps notes, arrows and cards the reader moved. */
  function buildMap(chosen: number, update = false) {
    if (!tree?.root_id || !tree.tree_fingerprint) { setMessage("Chưa có cây nội dung. Dựng cây ở Đọc & tác vụ AI trước."); return; }
    cancelGesture();
    const b=currentBoard.current, sections=mapSections(tree,chosen), want=new Set(sections.map(n=>n.id));
    const onBoard=new Set(b.items.flatMap(p=>p.ref.kind==="node"?[p.ref.id]:[]));
    // Sections deeper than the chosen depth leave the map. Sections gone from the tree stay, marked, until the reader removes them.
    const leaving=new Set(b.items.flatMap(p=>p.ref.kind==="node"&&nodeById.has(p.ref.id)&&!want.has(p.ref.id)?[refKey(p.ref)]:[]));
    const kept=b.items.filter(p=>!leaving.has(refKey(p.ref)));
    const add=sections.filter(n=>!onBoard.has(n.id));
    if(kept.length+add.length>MAX_ITEMS){setMessage(`Sơ đồ cần thêm ${add.length} thẻ nhưng canvas giới hạn ${MAX_ITEMS} đối tượng. Chọn độ sâu nhỏ hơn.`);return;}
    const rootNew=!onBoard.has(tree.root_id);
    const collapsed=(b.map?.collapsed??[]).filter(id=>want.has(id));
    let items:Placement[]=[...kept,...add.map(n=>({ref:{kind:"node" as const,id:n.id},x:0,y:0,collapsed:false}))];
    items=layoutMap(tree,chosen,collapsed,items,rootNew);
    if(rootNew){
      // A new map goes to the right of whatever is already on the canvas.
      const others=kept.filter(p=>p.ref.kind!=="node"), mine=items.filter(p=>p.ref.kind==="node"&&want.has(p.ref.id));
      const minY=Math.min(...mine.map(p=>p.y)), right=others.length?Math.max(...others.map(p=>p.x+size(p).w))+160:0, top=others.length?Math.min(...others.map(p=>p.y)):0;
      items=items.map(p=>p.ref.kind==="node"&&want.has(p.ref.id)?{...p,x:p.x+right,y:p.y-minY+top}:p);
    }
    const links=b.links.filter(l=>!l.some(k=>leaving.has(k)));
    const next:Board={...b,items,links,labels:pruneLabels(b.labels,links),map:{tree:tree.tree_fingerprint,depth:chosen,collapsed}};
    commit(next); setDepth(chosen); setNewIds(update?add.map(n=>n.id):[]); setFocusKey(null);
    setMessage(update?`Đã cập nhật sơ đồ: ${add.length} mục mới. Ghi chú, mũi tên và thẻ đã kéo được giữ nguyên.`:rootNew?`Đã dựng sơ đồ ${sections.length} mục từ cây. Không gọi AI.`:"Đã cập nhật độ sâu sơ đồ.");
    if(rootNew||update)requestAnimationFrame(()=>{
      if(!alive.current)return;
      frame(next.items.filter(p=>p.ref.kind==="node"));
      // A phone cannot show a whole map legibly: open it readable, from the document card, and let the reader pan.
      const root=next.items.find(p=>p.ref.kind==="node"&&p.ref.id===tree.root_id), height=area.current?.clientHeight??500;
      if(root&&window.matchMedia("(max-width:767px)").matches)setCamera(c=>c.zoom>=.6?c:{zoom:.6,x:12-root.x*.6,y:height/2-(root.y+NODE_H/2)*.6});
    });
  }
  function tidy() { const b=currentBoard.current; if(!b.map||!tree)return; cancelGesture(); commit({...b,items:layoutMap(tree,b.map.depth,b.map.collapsed,b.items,true)}); setMessage("Đã sắp gọn sơ đồ theo cây. Ghi chú giữ nguyên chỗ."); }
  function fold(id: string) {
    const b=currentBoard.current; if(!b.map||!tree)return;
    const collapsed=b.map.collapsed.includes(id)?b.map.collapsed.filter(x=>x!==id):[...b.map.collapsed,id];
    commit({...b,map:{...b.map,collapsed},items:layoutMap(tree,b.map.depth,collapsed,b.items)});
    setSelected(s=>s.filter(k=>{const p=b.items.find(q=>refKey(q.ref)===k);return !(p?.ref.kind==="node"&&folded(tree,p.ref.id,collapsed));}));
  }

  function startNote(at?: { x: number; y: number }) {
    if (currentBoard.current.items.length >= MAX_ITEMS) { setMessage(`Canvas giới hạn ${MAX_ITEMS} đối tượng.`); return; }
    const p=at??(()=>{const c=centre();return{x:c.x-NOTE_W/2,y:c.y-40};})(), id=crypto.randomUUID();
    setMenu(null); setSelected([]); setDraft({ key:`note:${id}`, id, text:"", color:"yellow", x:p.x, y:p.y, isNew:true });
  }
  function editNote(key: string) { const p=currentBoard.current.items.find(q=>refKey(q.ref)===key); if(p?.ref.kind!=="note")return; setMenu(null); setDraft({ key, id:p.ref.id, text:p.ref.text, color:p.ref.color, x:p.x, y:p.y, isNew:false }); }
  function saveNote() {
    const d=draft; if(!d)return; setDraft(null);
    const text=d.text.replace(/\s+$/,"").slice(0,NOTE_MAX), b=currentBoard.current;
    if(d.isNew){ if(text.trim()){commit({...b,items:[...b.items,{ref:{kind:"note",id:d.id,text,color:d.color},x:d.x,y:d.y,collapsed:false}]});setSelected([d.key]);focus(d.key);} else focus(); return; }
    if(!text.trim()){const links=b.links.filter(l=>!l.includes(d.key));commit({...b,items:b.items.filter(p=>refKey(p.ref)!==d.key),links,labels:pruneLabels(b.labels,links)});setSelected([]);setMessage("Đã xoá ghi chú trống.");focus();return;}
    commit({...b,items:b.items.map(p=>refKey(p.ref)===d.key&&p.ref.kind==="note"?{...p,ref:{...p.ref,text}}:p)}); focus(d.key);
  }
  function paint(key: string, color: NoteColor) { const b=currentBoard.current; commit({...b,items:b.items.map(p=>refKey(p.ref)===key&&p.ref.kind==="note"?{...p,ref:{...p.ref,color}}:p)}); }

  function addLink(from: string, to: string) {
    const b=currentBoard.current;
    if(from===to)return;
    if(b.links.some(([a,c])=>(a===from&&c===to)||(a===to&&c===from))){setMessage("Hai thẻ này đã được nối.");return;}
    if(b.links.length>=300){setMessage("Canvas giới hạn 300 mũi tên.");return;}
    commit({...b,links:[...b.links,[from,to]]}); setConnect(null); setSelected([]); selectLink(linkKey(from,to),"");
    setMessage("Đã nối. Thêm nhãn để ghi lại quan hệ, ví dụ “giải thích”.");
  }
  function selectLink(key: string | null, label?: string) { setLinkSel(key); setLabelDraft(label ?? (key?currentBoard.current.labels?.[key]??"":"")); if(key){setMenu(null);setSelected([]);} }
  function saveLabel() {
    if(!linkSel)return; const b=currentBoard.current, value=labelDraft.trim().slice(0,LABEL_MAX), labels={...(b.labels??{})};
    if((labels[linkSel]??"")===value)return;
    if(value)labels[linkSel]=value;else delete labels[linkSel];
    commit({...b,labels});
  }
  function reverseLink() {
    if(!linkSel)return; const b=currentBoard.current, link=b.links.find(([a,c])=>linkKey(a,c)===linkSel); if(!link)return;
    const flipped=linkKey(link[1],link[0]), labels={...(b.labels??{})}; if(labels[linkSel]!==undefined){labels[flipped]=labels[linkSel];delete labels[linkSel];}
    commit({...b,links:b.links.map(l=>l===link?[link[1],link[0]]:l),labels}); setLinkSel(flipped);
  }
  function removeLink() { if(!linkSel)return; const b=currentBoard.current, links=b.links.filter(([a,c])=>linkKey(a,c)!==linkSel); commit({...b,links,labels:pruneLabels(b.labels,links)}); setLinkSel(null); setMessage("Đã xoá mũi tên."); focus(); }
  function startLink(event: PointerEvent, key: string) {
    if(event.button!==0)return; event.stopPropagation(); linkDragged.current=false;
    gesture.current={kind:"link",x:event.clientX,y:event.clientY,board:currentBoard.current,camera,keys:[key],moved:false};
    event.currentTarget.setPointerCapture(event.pointerId); event.preventDefault();
  }

  /** The card, its parent and child sections, its saved AI results and whatever it is joined to. */
  function relatives(key: string) {
    const b=currentBoard.current, set=new Set([key]);
    for(const [a,c] of b.links){if(a===key)set.add(c);if(c===key)set.add(a);}
    const p=b.items.find(q=>refKey(q.ref)===key);
    if(p?.ref.kind==="node"&&tree){const id=p.ref.id,n=nodeById.get(id);if(n?.parent_id)set.add(`node:${n.parent_id}`);for(const c of childrenOf(tree,id))set.add(`node:${c.id}`);for(const q of b.items)if(isResult(q.ref)&&q.ref.nodeId===id)set.add(refKey(q.ref));}
    if(p&&isResult(p.ref))set.add(`node:${p.ref.nodeId}`);
    return set;
  }
  function focusOn(key: string) {
    const set=relatives(key); if(!focusKey)focusCamera.current=camera;
    setFocusKey(key); setMenu(null); frame(currentBoard.current.items.filter(p=>set.has(refKey(p.ref))));
    setMessage(`Tập trung: ${set.size} thẻ liên quan. Esc để thoát.`);
  }
  function exitFocus() { setFocusKey(null); if(focusCamera.current)setCamera(focusCamera.current); focusCamera.current=null; setMessage(""); }
  function place(ref: CanvasRef) {
    cancelGesture();
    const key = refKey(ref), found = currentBoard.current.items.find(p=>refKey(p.ref)===key);
    if (found) { setSelected([key]); frame([found]); focus(key); return; }
    if (currentBoard.current.items.length >= MAX_ITEMS) { setMessage(`Canvas giới hạn ${MAX_ITEMS} đối tượng. Dỡ bớt đối tượng trước khi thêm.`); return; }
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
      if (items.length >= MAX_ITEMS) { setMessage(`Canvas giới hạn ${MAX_ITEMS} đối tượng. Dỡ bớt đối tượng trước khi thêm.`); break; }
      // Two columns with room for the tallest card (header, 220px body, footer).
      const item: Placement = { ref, x: x + (added.length % 2) * 340, y: y + Math.floor(added.length / 2) * 380, collapsed: false };
      items.push(item); added.push(item);
    }
    if (added.length) { commit({ ...currentBoard.current, items }); setMessage(`Đã thêm ${added.length} đối tượng vào canvas. Nguồn được giữ nguyên.`); }
    setSelected(keys);
    const shown = items.filter(p=>keys.includes(refKey(p.ref)));
    requestAnimationFrame(()=>frame(shown)); focus(keys[0]);
  }
  // An AI result made from a section card sits to its right, joined by an arrow named after the task.
  function placeBeside(result: CanvasResult, nodeId: string) {
    const ref = resultRef(result), key = refKey(ref), nodeKey = refKey({ kind: "node", id: nodeId });
    setResults(r => ({ ...r, [key]: result }));
    const b = currentBoard.current, anchor = b.items.find(p => refKey(p.ref) === nodeKey);
    if (!anchor) { place(ref); return; }
    cancelGesture();
    let items = b.items;
    if (!items.some(p => refKey(p.ref) === key)) {
      if (items.length >= MAX_ITEMS) { setMessage(`Canvas giới hạn ${MAX_ITEMS} đối tượng. Dỡ bớt đối tượng trước khi thêm.`); return; }
      const x = anchor.x + NODE_W + 72; let y = anchor.y;
      for (let i = 0; i < 60 && items.some(p => p.x < x + cardWidth && p.x + cardWidth > x && p.y < y + 320 && p.y + 320 > y); i++) y += 340;
      items = [...items, { ref, x, y, collapsed: false }];
    }
    const task = "kind" in result ? labels[result.kind] : labels.summary;
    const joined = b.links.some(([from, to]) => (from === nodeKey && to === key) || (from === key && to === nodeKey));
    const links: Board["links"] = joined ? b.links : [...b.links, [nodeKey, key]];
    commit({ ...b, items, links, labels: joined ? b.labels : { ...b.labels, [linkKey(nodeKey, key)]: task } });
    setSelected([key]);
    setMessage(`Đã đặt ${task.toLocaleLowerCase("vi")} cạnh “${nodeById.get(nodeId)?.title ?? "mục"}”.`);
    const shown = items.filter(p => [key, nodeKey].includes(refKey(p.ref)));
    requestAnimationFrame(() => frame(shown)); focus(key);
  }
  const blockRefFor = (block: DocumentPreviewBlock): CanvasRef | null => { const source=preview.blocks.find(b=>b.id===block.id); return source ? { kind:"block", id:source.id, version:blockVersion(source) } : null; };
  useImperativeHandle(handle, () => ({
    placeResult(result) { if (result.document_id !== preview.document.id) return; setNodeId(result.node_id);setResults(r=>({...r,[refKey(resultRef(result))]:result})); requestAnimationFrame(()=>{if(alive.current)place(resultRef(result));}); },
    placeBeside(result, node) { if (result.document_id !== preview.document.id) return; requestAnimationFrame(()=>{if(alive.current)placeBeside(result,node);}); },
    placeBlock(block) { const source=preview.blocks.find(b=>b.id===block.id); if (source) requestAnimationFrame(()=>{if(alive.current)place({ kind:"block", id:source.id, version:blockVersion(source) });}); },
    placeBlocks(blocks) { const refs=blocks.map(blockRefFor).filter((ref): ref is CanvasRef => !!ref); if (refs.length===1) requestAnimationFrame(()=>{if(alive.current)place(refs[0]);}); else if (refs.length) requestAnimationFrame(()=>{if(alive.current)placeMany(refs);}); },
    notify(text) { setMessage(text); },
    focus() { focus(selected[0]); },
    closeCatalog() { setCatalog(false); },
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
      try { localStorage.setItem(storageKey,JSON.stringify({ version:1,snapshot,items:board.items,links:board.links,labels:board.labels,map:board.map,camera })); }
      catch { setMessage("Trình duyệt không lưu được bố cục. Bạn vẫn có thể làm việc trong phiên này."); }
    },200);
    return () => clearTimeout(timer);
  },[board,camera,loaded,snapshot,storageKey]);
  useEffect(()=>{currentCamera.current=camera;},[camera]);
  useEffect(()=>{
    if(!loaded)return;
    const save=()=>{const b=currentBoard.current;try{localStorage.setItem(storageKey,JSON.stringify({version:1,snapshot,items:b.items,links:b.links,labels:b.labels,map:b.map,camera:currentCamera.current}));}catch{ /* Regular saves show the storage notice. */ }};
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
        const nodes = new Set([chosen,...currentBoard.current.items.flatMap(p=>isResult(p.ref)?[p.ref.nodeId]:[])]);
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

  /** The figure's own text, else the caption the engine put right after it on the same page. */
  function captionOf(block: DocumentPreviewBlock) {
    const own=(block.corrected_text??block.text)?.trim(); if(own)return own;
    const onPage=preview.blocks.filter(b=>b.page_number===block.page_number).sort((a,b)=>(a.reading_order??0)-(b.reading_order??0));
    const next=onPage[onPage.findIndex(b=>b.id===block.id)+1];
    return next&&(next.corrected_block_type??next.block_type)==="caption"?(next.corrected_text??next.text)?.trim()||undefined:undefined;
  }
  function blockFor(ref: CanvasRef) { const entry=blockIndex.get(ref.id);return ref.kind==="block"&&entry?.version===ref.version?entry.block:undefined; }
  function object(ref: CanvasRef) {
    if (ref.kind==="note") return { title:ref.text.split("\n").find(l=>l.trim())?.slice(0,80)||"Ghi chú",text:ref.text,block:undefined,result:undefined };
    if (ref.kind==="node") { const n=nodeById.get(ref.id);
      return n ? { title:n.title,text:`${KIND_LABEL[Math.min(n.level,3)]} · ${pages(n)} · ${blockCount.get(n.id)??0} đoạn`,block:undefined,result:undefined }
        : { title:tree?"Mục không còn trong cây":"Đang tải cây nội dung…",text:"Mục này đã bị xoá hoặc gộp khi sửa cây. Có thể dỡ thẻ khỏi canvas.",block:undefined,result:undefined }; }
    const block = blockFor(ref), result = results[refKey(ref)];
    if (block&&isFigure(block)) { const caption=captionOf(block);
      return { title:caption?.split(/\r?\n/)[0].slice(0,80)||`Hình · Trang ${block.page_number}`,text:caption??"",block,result:undefined }; }
    if (block) { const text=block.corrected_text??block.text??"";return { title:text.split(/\r?\n/).find(line=>line.trim())?.replace(/^[#*\s]+/,"").slice(0,80)||`Đoạn trích · Trang ${block.page_number}`,text,block,result:undefined }; }
    if (ref.kind!=="block" && result) return { title:`${labels["kind" in result?result.kind:"summary"]} · ${result.node_title}`,text:content(result),block:undefined,result };
    return { title: loading?"Đang xác minh đối tượng…":"Đối tượng chưa khả dụng",text:"Nguồn đã thay đổi hoặc kết quả chưa tải được. Thử tải lại kết quả; có thể dỡ đối tượng khỏi canvas.",block:undefined,result:undefined };
  }
  async function reveal(ref: CanvasRef, blockId?: string) {
    const ticket=++sourceRequest.current;
    try {
      setSourceBusy(true);
      if (ref.kind==="note") return;
      if (ref.kind==="node") {
        const detail=await getTreeNode(preview.document.id,ref.id);
        if (!alive.current || ticket!==sourceRequest.current) return;
        if (detail.tree_fingerprint!==tree?.tree_fingerprint) throw new Error("Cây nội dung đã thay đổi. Hãy tải lại tài liệu.");
        const first=detail.source_blocks[0]; if (!first) throw new Error("Mục này chưa có đoạn nguồn.");
        setPeek({id:++peekId.current,title:nodeById.get(ref.id)?.title??"Mục",page:first.page_number,ids:detail.source_blocks.map(b=>b.id),openInReader:()=>{setPeek(null);onSource(detail,first.id);}});
      }
      else if (ref.kind==="block") {
        const block=blockFor(ref); if (!block) throw new Error("Đoạn trích không còn khớp phiên bản nguồn.");
        const fresh=await getDocumentPreview(preview.document.id);
        if(!alive.current||ticket!==sourceRequest.current)return;
        if(previewVersion(fresh)!==snapshot||!["parsed","completed"].includes(fresh.document.status))throw new Error("Nguồn đã thay đổi. Hãy tải lại tài liệu trước khi mở đoạn trích.");
        setPeek({id:++peekId.current,title:object(ref).title,page:block.page_number,ids:[block.id],openInReader:()=>{setPeek(null);onBlockSource(block);}});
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
        setPeek({id:++peekId.current,title:`${labels[r&&"kind" in r?r.kind:"summary"]} · ${r.node_title}`,page:block.page_number,ids:[cite.block_id],quote:cite.quote,openInReader:()=>{setPeek(null);onSource(detail,cite.block_id);}});
      }
      dialog.current?.close(); setReading(null); setMenu(null);
    } catch(e) { if(alive.current&&ticket===sourceRequest.current) setMessage(e instanceof Error?e.message:"Không thể mở nguồn."); }
    finally { if(alive.current&&ticket===sourceRequest.current) setSourceBusy(false); }
  }
  function open(ref: CanvasRef) { focusBeforeDialog.current=document.activeElement as HTMLElement; setReading(ref); dialog.current?.showModal(); }
  function remove() { cancelGesture(); const b=currentBoard.current, keep=b.items.filter(p=>!selected.includes(refKey(p.ref))), links=b.links.filter(l=>!l.some(k=>selected.includes(k))); commit({...b,items:keep,links,labels:pruneLabels(b.labels,links)});setSelected([]);setMenu(null);setMessage("Đã dỡ khỏi canvas. Tài liệu và kết quả vẫn còn.");focus(); }
  function toggle(key: string) { commit({...board,items:board.items.map(p=>refKey(p.ref)===key?{...p,collapsed:!p.collapsed}:p)}); }
  function start(event: PointerEvent, key?: string, group?: string[]) {
    if (event.button!==0 || (event.target as HTMLElement).closest("button,input,select,textarea,a")) return;
    const pan=handMode||spacePan.current;
    const keys=key&&!pan ? group ?? (event.shiftKey||event.ctrlKey||event.metaKey ? selected.includes(key)?selected.filter(k=>k!==key):[...selected,key] : selected.includes(key)?selected:[key]) : selected;
    // preventDefault below stops text selection while dragging, and also the focus a click would give: give it here, before
    // the selection is set, so the card's onFocus (which selects just that card) cannot undo a Shift+click multi-selection.
    (key&&!pan?event.currentTarget.closest<HTMLElement>("[data-canvas-card]"):area.current)?.focus({preventScroll:true});
    if(key&&!pan)setSelected(group?[key]:keys);else if(!pan)setSelected([]);setMenu(null);setLinkSel(null);
    gesture.current={kind:key&&!pan?"move":"pan",x:event.clientX,y:event.clientY,board:currentBoard.current,camera,keys,moved:false};
    event.currentTarget.setPointerCapture(event.pointerId);event.preventDefault();
  }
  function move(event: PointerEvent) {
    const g=gesture.current;if(!g)return;
    const dx=event.clientX-g.x,dy=event.clientY-g.y;
    if(!g.moved&&Math.hypot(dx,dy)<4)return;g.moved=true;
    if(g.kind==="link"){linkDragged.current=true;const at=worldPoint(event.clientX,event.clientY);setLinking({from:g.keys[0],...at});}
    else if(g.kind==="pan")setCamera({...g.camera,x:g.camera.x+dx,y:g.camera.y+dy});
    else displayBoard({...g.board,items:g.board.items.map(p=>g.keys.includes(refKey(p.ref))?{...p,x:p.x+dx/g.camera.zoom,y:p.y+dy/g.camera.zoom}:p)});
  }
  function finish(event: PointerEvent) {
    const g=gesture.current;gesture.current=null;
    if(g?.kind==="link"){setLinking(null);if(!g.moved)return;
      const to=(document.elementFromPoint(event.clientX,event.clientY) as HTMLElement|null)?.closest<HTMLElement>("[data-canvas-card]")?.dataset.canvasCard;
      if(to&&to!==g.keys[0])addLink(g.keys[0],to);else setMessage("Thả lên một thẻ khác để nối.");return;}
    // A dragged map card keeps its place when the map is rebuilt.
    if(g?.kind==="move"&&g.moved){const cur=currentBoard.current;commit({...cur,items:cur.items.map(p=>p.ref.kind==="node"&&g.keys.includes(refKey(p.ref))?{...p,moved:true}:p)},g.board);}
  }
  function zoom(value:number, px?:number, py?:number) { const bounds=area.current?.getBoundingClientRect();const x=px??(bounds?.width??600)/2,y=py??(bounds?.height??500)/2;setCamera(c=>{const z=Math.min(1.8,Math.max(.05,value));return{x:x-(x-c.x)*z/c.zoom,y:y-(y-c.y)*z/c.zoom,zoom:z};}); }
  function keys(event: KeyboardEvent) {
    if(event.key==="Escape"&&menu){event.preventDefault();setMenu(null);focus(menu);return;}
    if(event.key==="Escape"&&connect){event.preventDefault();setConnect(null);focus(connect.from);return;}
    if(event.key==="Escape"&&linkSel&&!(event.target as HTMLElement).closest("input")){event.preventDefault();setLinkSel(null);focus();return;}
    if(event.key==="Escape"&&focusKey&&!(event.target as HTMLElement).closest("input,textarea,dialog")){event.preventDefault();exitFocus();return;}
    if((event.target as HTMLElement).closest("input,select,textarea,button,a,dialog") || event.altKey)return;
    if(event.nativeEvent.isComposing)return;
    if(event.code==="Space"){event.preventDefault();spacePan.current=true;return;}
    const mod=event.ctrlKey||event.metaKey;
    if(mod && event.key.toLowerCase()==="z"){event.preventDefault();if(event.shiftKey)redo();else undo();return;}
    if(mod && !["ArrowLeft","ArrowRight","ArrowUp","ArrowDown"].includes(event.key))return;
    if(event.key==="Escape"){cancelGesture();setMenu(null);return;}
    if((event.target as HTMLElement).closest(".canvas-exercise"))return;
    const card=(event.target as HTMLElement).closest<HTMLElement>("[data-canvas-card]")?.dataset.canvasCard;
    if(!mod&&event.key.toLowerCase()==="n"){event.preventDefault();startNote();return;}
    if(!mod&&event.key.toLowerCase()==="f"&&(card??selected[0])){event.preventDefault();focusOn((card??selected[0])!);return;}
    if(!mod&&event.key.toLowerCase()==="c"&&(card??selected[0])){event.preventDefault();setConnect({from:(card??selected[0])!,query:""});return;}
    if(linkSel&&["Delete","Backspace"].includes(event.key)){event.preventDefault();removeLink();return;}
    if(card && event.key==="Enter"){event.preventDefault();const p=board.items.find(p=>refKey(p.ref)===card);if(p?.ref.kind==="note")editNote(card);else if(p?.ref.kind==="node")void reveal(p.ref);else if(p)open(p.ref);}
    if(card && (event.key==="F10"&&event.shiftKey)){event.preventDefault();setSelected([card]);setMenu(card);}
    if(selected.length && ["Delete","Backspace"].includes(event.key)){event.preventDefault();remove();}
    if(event.shiftKey&&["!","1","@","2"].includes(event.key)){event.preventDefault();frame(["@","2"].includes(event.key)?board.items.filter(p=>selected.includes(refKey(p.ref))):board.items);}
    const delta:Record<string,number[]>={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]};
    if(delta[event.key]&&!mod){event.preventDefault();const [dx,dy]=delta[event.key];const step=event.shiftKey?64:16;
      if(card)commit({...board,items:board.items.map(p=>(selected.includes(refKey(p.ref))||refKey(p.ref)===card)?{...p,x:p.x+dx*step,y:p.y+dy*step,...(p.ref.kind==="node"?{moved:true}:{})}:p)});
      else setCamera(c=>({...c,x:c.x-dx*50,y:c.y-dy*50}));}
  }
  const resultRefs=Object.values(results).filter(r=>r.node_id===(nodeId||tree?.root_id)).map(resultRef);
  const list=(category==="blocks"?blockRefs.filter(r=>{const b=blockFor(r);return !b||!isFigure(b);}):category==="figures"?blockRefs.filter(r=>{const b=blockFor(r);return !!b&&isFigure(b);}):category==="results"?resultRefs:board.items.map(p=>p.ref)).filter(ref=>{const o=object(ref);return `${o.title} ${o.text}`.toLocaleLowerCase().includes(query.toLocaleLowerCase());});
  const selectedItem=board.items.find(p=>refKey(p.ref)===menu);
  const readingObject=reading?object(reading):null;
  const related=selected.length===2&&board.links.some(l=>l.every(k=>selected.includes(k)));
  const visible=board.items.filter(shown);
  const focusSet=focusKey?relatives(focusKey):null;
  const dim=(key:string)=>!!focusSet&&!focusSet.has(key);
  const nodePlace=new Map(visible.flatMap(p=>p.ref.kind==="node"?[[p.ref.id,p] as const]:[]));
  const sourceEdges:{id:string;from:Placement;to:Placement}[]=[];
  for(const to of visible){
    const result=results[refKey(to.ref)];if(!result?.is_current)continue;
    const ids=new Set(result.points.flatMap(point=>point.citations.map(c=>c.block_id)));
    for(const from of visible)if(from.ref.kind==="block"&&ids.has(from.ref.id)&&blockFor(from.ref))sourceEdges.push({id:`source:${refKey(from.ref)}:${refKey(to.ref)}`,from,to});
  }
  const treeEdges=Array.from(nodePlace.values()).flatMap(c=>{
    const n=c.ref.kind==="node"?nodeById.get(c.ref.id):undefined, parent=n?.parent_id?nodePlace.get(n.parent_id):undefined;if(!parent)return[];
    const x=parent.x+NODE_W,y=parent.y+NODE_H/2,tx=c.x,ty=c.y+NODE_H/2,m=(x+tx)/2;
    return[{id:`tree:${refKey(c.ref)}`,d:`M${x},${y} C${m},${y} ${m},${ty} ${tx},${ty}`,dim:dim(refKey(c.ref))||dim(refKey(parent.ref))}];
  });
  function arrow(a: Placement, b: Placement) {
    const A=size(a),B=size(b),ay=anchorY(a),by=anchorY(b),acx=a.x+A.w/2,bcx=b.x+B.w/2;
    // Same column: bow out to the right instead of cutting through the cards in between.
    if(Math.abs(acx-bcx)<Math.max(A.w,B.w)*.6){const x1=a.x+A.w,x2=b.x+B.w,bow=Math.max(x1,x2)+70;return{d:`M${x1},${ay} C${bow},${ay} ${bow},${by} ${x2},${by}`,mx:bow-16,my:(ay+by)/2};}
    const fwd=bcx>acx,x1=fwd?a.x+A.w:a.x,x2=fwd?b.x:b.x+B.w,c=Math.max(40,Math.abs(x2-x1)/2)*(fwd?1:-1);
    return{d:`M${x1},${ay} C${x1+c},${ay} ${x2-c},${by} ${x2},${by}`,mx:(x1+x2)/2,my:(ay+by)/2};
  }
  const arrows=board.links.flatMap(([a,b])=>{const from=visible.find(p=>refKey(p.ref)===a),to=visible.find(p=>refKey(p.ref)===b);if(!from||!to)return[];const key=linkKey(a,b);return[{key,label:board.labels?.[key]??"",dim:dim(a)||dim(b),...arrow(from,to)}];});
  const chosenArrow=arrows.find(r=>r.key===linkSel);
  // Each chapter and its visible sections sit in one tinted frame; dragging the frame's label moves them together.
  const frames=board.map&&tree?Array.from(nodePlace.values()).flatMap(p=>{
    const n=p.ref.kind==="node"?nodeById.get(p.ref.id):undefined;if(n?.level!==1)return[];
    const group=Array.from(nodePlace.entries()).filter(([id])=>{for(let q=nodeById.get(id);q;q=q.parent_id?nodeById.get(q.parent_id):undefined)if(q.id===n.id)return true;return false;}).map(([,q])=>q);
    const x=Math.min(...group.map(q=>q.x))-18,y=Math.min(...group.map(q=>q.y))-38,r=Math.max(...group.map(q=>q.x+NODE_W))+18,b=Math.max(...group.map(q=>q.y+NODE_H))+18;
    return[{key:refKey(p.ref),title:n.title,keys:group.map(q=>refKey(q.ref)),x,y,w:r-x,h:b-y,tone:n.order_index,dim:dim(refKey(p.ref))}];
  }).map((f,i)=>({...f,tone:i%4})):[];
  const treeChanged=!!(board.map&&tree?.tree_fingerprint&&board.map.tree!==tree.tree_fingerprint&&treeNoticeFor!==tree.tree_fingerprint);
  const connectFrom=connect?board.items.find(p=>refKey(p.ref)===connect.from):undefined;
  const targets=connect?visible.filter(p=>refKey(p.ref)!==connect.from&&plain(object(p.ref).title).includes(plain(connect.query.trim()))).slice(0,30):[];
  const menuButton=(key:string)=><button type="button" className="canvas-card-menu" aria-label="Thao tác đối tượng" aria-expanded={menu===key} onClick={()=>{setSelected([key]);setMenu(menu===key?null:key);}}>···</button>;
  const linkHandle=(key:string)=>selected.length===1&&selected[0]===key&&!draft&&<button type="button" className="canvas-link-handle" aria-label="Nối tới thẻ khác" title="Kéo sang thẻ khác để nối, hoặc bấm để chọn thẻ"
    onPointerDown={e=>startLink(e,key)} onClick={()=>{if(linkDragged.current){linkDragged.current=false;return;}setConnect({from:key,query:""});}}><Plus size={12}/></button>;
  const noteEditor=(d:NoteDraft)=><textarea aria-label="Nội dung ghi chú" placeholder="Viết ghi chú…" autoFocus maxLength={NOTE_MAX} value={d.text} onChange={e=>{const text=e.target.value;setDraft(x=>x&&{...x,text});}} onBlur={saveNote}
    onKeyDown={e=>{if(e.key==="Escape"||(e.key==="Enter"&&(e.ctrlKey||e.metaKey))){e.preventDefault();e.stopPropagation();e.currentTarget.blur();}}}/>;
  function nodeCard(p: Placement) {
    if(p.ref.kind!=="node")return null;
    const key=refKey(p.ref),id=p.ref.id,n=nodeById.get(id),o=object(p.ref),isFolded=!!board.map?.collapsed.includes(id);
    const kids=tree?childrenOf(tree,id).filter(k=>board.items.some(q=>q.ref.kind==="node"&&q.ref.id===k.id)):[];
    return <article tabIndex={0} data-canvas-card={key} key={key} aria-label={`${n?KIND_LABEL[Math.min(n.level,3)]:"Mục"}: ${o.title}`} className={`canvas-object canvas-node level-${Math.min(n?.level??3,3)} ${selected.includes(key)?"is-selected":""} ${dim(key)?"is-dim":""} ${n?"":"is-gone"} ${scopeNodeId===id?"is-scope":""}`} aria-busy={aiBusy?.nodeId===id||undefined} data-kind={NODE_KIND[Math.min(n?.level??3,3)]} data-study={n?sectionStatus(study,id):undefined}
      style={{left:p.x,top:p.y,width:NODE_W,height:NODE_H}} onPointerDown={e=>start(e,key)} onFocus={()=>{if(!selected.includes(key))setSelected([key]);}} onContextMenu={e=>{e.preventDefault();setSelected([key]);setMenu(key);}} onDoubleClick={e=>{if(!(e.target as HTMLElement).closest("button"))void reveal(p.ref);}}>
      <p className="canvas-node-kind"><span className="canvas-kind-badge">{n?KIND_LABEL[Math.min(n.level,3)]:"Không còn trong cây"}</span>{n&&sectionStatus(study,id)!=="unread"&&<span className="canvas-study-badge" data-status={sectionStatus(study,id)}>{STATUS_LABEL[sectionStatus(study,id)]}</span>}{newIds.includes(id)&&<span className="canvas-badge">Mới</span>}</p>
      <h2 title={o.title}>{o.title}</h2>
      {aiBusy?.nodeId===id?<p className="canvas-node-meta canvas-node-busy" role="status"><LoaderCircle className="animate-spin" size={12} aria-hidden="true"/>Đang tạo {TASK_LABELS[aiBusy.kind].toLocaleLowerCase("vi")}…</p>
        :<p className="canvas-node-meta">{n?`${pages(n)} · ${blockCount.get(id)??0} đoạn`:"Có thể dỡ thẻ này"}{scopeNodeId===id&&<span className="canvas-scope-tag" title="Bảng AI đang làm việc với mục này"><Sparkles size={11} aria-hidden="true"/>AI</span>}</p>}
      {menuButton(key)}
      {kids.length>0&&<button type="button" className="canvas-fold" aria-expanded={!isFolded} aria-label={isFolded?`Mở ${kids.length} mục con`:"Thu gọn mục con"} onClick={()=>fold(id)}>{isFolded?`+${kids.length}`:<ChevronLeft size={14}/>}</button>}
      {linkHandle(key)}
    </article>;
  }
  function noteCard(p: Placement) {
    if(p.ref.kind!=="note")return null;
    const key=refKey(p.ref),editing=draft&&!draft.isNew&&draft.key===key?draft:null;
    return <article tabIndex={0} data-canvas-card={key} key={key} aria-label={`Ghi chú: ${object(p.ref).title}`} className={`canvas-object canvas-note note-${editing?.color??p.ref.color} ${selected.includes(key)?"is-selected":""} ${dim(key)?"is-dim":""}`}
      style={{left:p.x,top:p.y,width:NOTE_W}} onPointerDown={e=>{if(!editing)start(e,key);}} onFocus={()=>{if(!selected.includes(key))setSelected([key]);}} onContextMenu={e=>{e.preventDefault();setSelected([key]);setMenu(key);}} onDoubleClick={e=>{if(!editing&&!(e.target as HTMLElement).closest("button"))editNote(key);}}>
      {editing?noteEditor(editing):<p className="canvas-note-text">{p.ref.text}</p>}
      {!editing&&menuButton(key)}{linkHandle(key)}
    </article>;
  }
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
      <span className="canvas-tool-divider"/>
      <button type="button" aria-label="Sơ đồ từ cây" title={tree?.root_id?"Dựng các mục của cây thành thẻ. Không gọi AI.":"Chưa có cây nội dung"} disabled={!tree?.root_id} onClick={()=>buildMap(board.map?.depth??depth)}><Network size={17}/><span>Sơ đồ từ cây</span></button>
      <select className="canvas-depth" aria-label="Độ sâu sơ đồ" value={board.map?.depth??depth} onChange={e=>{const d=Number(e.target.value);setDepth(d);if(board.map)buildMap(d);}}>{DEPTHS.map(d=><option key={d.value} value={d.value}>{d.label}</option>)}</select>
      <button type="button" aria-label="Sắp gọn sơ đồ" disabled={!board.map} onClick={tidy}><LayoutGrid size={17}/><span>Sắp gọn</span></button>
      <button type="button" aria-label="Thêm ghi chú" onClick={()=>startNote()}><StickyNote size={17}/><span>Ghi chú</span></button>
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
        <div className="canvas-categories" role="group" aria-label="Loại đối tượng">{([["blocks","Đoạn trích"],["figures","Hình ảnh"],["results","Kết quả AI"],["board","Trên canvas"]] as const).map(([key,label])=><button type="button" key={key} aria-pressed={category===key} onClick={()=>setCategory(key)}>{label}</button>)}</div>
        {category==="results"&&<div className="canvas-result-controls"><label>Mục tài liệu<select value={nodeId||tree?.root_id||""} onChange={e=>setNodeId(e.target.value)}><option value="" disabled>Chọn mục</option>{tree?.nodes.map(n=><option key={n.id} value={n.id}>{n.title}</option>)}</select></label><button type="button" disabled={loading} onClick={()=>setReload(r=>r+1)}>Tải lại kết quả đã lưu</button><p>Để tạo kết quả mới, mở Đọc & tác vụ AI. Thêm lên canvas không gọi AI.</p></div>}
        {loadError&&<p role="alert" className="canvas-feedback text-danger">{loadError}<button type="button" onClick={()=>setReload(r=>r+1)}>Thử tải lại</button></p>}
        {loading&&category==="results"&&<p role="status" className="canvas-feedback">Đang tải kết quả đã lưu…</p>}
        <div className="canvas-catalog-list">{list.slice(0,60).map(ref=>{const o=object(ref),key=refKey(ref);return <div className="canvas-catalog-row" draggable={!!(o.block||o.result)} key={key} onDragStart={e=>{e.dataTransfer.setData("application/x-scanofy-canvas",JSON.stringify(ref));e.dataTransfer.effectAllowed="copy";}}>
          <p className="canvas-object-label">{o.title}</p><p className="canvas-excerpt">{o.text}</p>
          <div><span className="canvas-catalog-page">{o.block?`Tr. ${o.block.page_number}`:o.result?"Kết quả AI đã lưu":""}</span><button type="button" disabled={!loaded||!(o.block||o.result)} onClick={()=>{place(ref);if(window.innerWidth<1024)setCatalog(false);}}><Plus size={14}/> {board.items.some(p=>refKey(p.ref)===key)?"Tìm trên canvas":"Thêm"}</button><button type="button" className="canvas-catalog-open" onClick={()=>open(ref)}>Mở</button></div>
        </div>;})}{!list.length&&!loading&&<p className="canvas-feedback">{category==="results"?"Mục này chưa có kết quả đã lưu. Chọn mục khác hoặc tạo trong Đọc & tác vụ AI.":category==="board"?"Chưa có đối tượng. Thêm một đoạn trích để bắt đầu.":category==="figures"?"Engine OCR không đánh dấu hình nào trong tài liệu này.":"Không có đoạn trích phù hợp."}</p>}{list.length>60&&<p className="canvas-feedback">Hiện 60/{list.length} đối tượng. Dùng tìm kiếm để thu hẹp.</p>}</div>
        <footer className="canvas-catalog-foot">Kéo một mục vào canvas, hoặc bấm <strong>Thêm</strong>.<br/>Mỗi khối luôn giữ nguồn của nó.</footer>
      </aside>}
      <div ref={area} tabIndex={0} className="canvas-viewport" aria-label="Vùng canvas" onPointerDown={e=>{if(!(e.target as HTMLElement).closest("[data-canvas-card],button,input,select,details"))start(e);}} onPointerMove={move} onPointerUp={finish} onPointerCancel={cancelGesture} onLostPointerCapture={()=>{if(gesture.current)cancelGesture();}}
        onDoubleClick={e=>{if((e.target as HTMLElement).closest("[data-canvas-card],button,input,textarea,select,details,.canvas-frame-label,.canvas-context,.canvas-connect,.canvas-link-tools,.canvas-banner"))return;const at=worldPoint(e.clientX,e.clientY);startNote({x:at.x-NOTE_W/2,y:at.y-20});}}
        onDragOver={e=>{if(DROP_TYPES.some(type=>e.dataTransfer.types.includes(type))){e.preventDefault();e.dataTransfer.dropEffect="copy";}}}
        onDrop={e=>{e.preventDefault();const b=area.current!.getBoundingClientRect();const at={x:(e.clientX-b.left-camera.x)/camera.zoom,y:(e.clientY-b.top-camera.y)/camera.zoom};
          const nodeId=e.dataTransfer.getData("application/x-scanofy-node");
          if(nodeId){const refs=resolveNode(nodeId).map(id=>blockRefs.find(r=>r.id===id)).filter((r): r is CanvasRef=>!!r);if(refs.length)placeMany(refs,at);else setMessage("Mục này chưa có đoạn văn để đặt lên canvas.");return;}
          const resultId=e.dataTransfer.getData("application/x-scanofy-result");
          if(resultId){const result=resolveResult(resultId);if(!result||result.document_id!==preview.document.id){setMessage("Không thể thả kết quả này.");return;}setResults(r=>({...r,[refKey(resultRef(result))]:result}));placeMany([resultRef(result)],at);return;}
          try{const ref:CanvasRef=JSON.parse(e.dataTransfer.getData("application/x-scanofy-canvas"));const valid=[...blockRefs,...Object.values(results).map(resultRef)].find(r=>refKey(r)===refKey(ref));if(!valid)return;const existing=board.items.find(p=>refKey(p.ref)===refKey(valid));if(existing){place(valid);return;}const b=area.current!.getBoundingClientRect();const p:Placement={ref:valid,x:(e.clientX-b.left-camera.x)/camera.zoom,y:(e.clientY-b.top-camera.y)/camera.zoom,collapsed:false};if(board.items.length<MAX_ITEMS){commit({...board,items:[...board.items,p]});setSelected([refKey(valid)]);focus(refKey(valid));}}catch{setMessage("Không thể thả đối tượng này.");}}}
        onWheel={e=>{if(e.ctrlKey||e.metaKey)return;if((e.target as HTMLElement).closest("button,input,select,details"))return;if(e.altKey){const b=area.current!.getBoundingClientRect();zoom(camera.zoom*Math.exp(-e.deltaY*.002),e.clientX-b.left,e.clientY-b.top);}else setCamera(c=>({...c,x:c.x-e.deltaX,y:c.y-e.deltaY}));}}
        style={{backgroundSize:`${24*camera.zoom}px ${24*camera.zoom}px`,backgroundPosition:`${camera.x}px ${camera.y}px`}}>
        <div className="canvas-world" style={{transform:`translate(${camera.x}px,${camera.y}px) scale(${camera.zoom})`}}>
          {frames.map(f=><div key={`frame:${f.key}`} className={`canvas-frame tone-${f.tone} ${f.dim?"is-dim":""}`} style={{left:f.x,top:f.y,width:f.w,height:f.h}}>
            <span className="canvas-frame-label" title="Kéo để dời cả chương" onPointerDown={e=>start(e,f.key,f.keys)}>{f.title}</span></div>)}
          <svg className="canvas-edges" aria-hidden="true">
            <defs><marker id="canvas-arrowhead" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,1 L9,5 L0,9 z"/></marker></defs>
            {treeEdges.map(edge=><path key={edge.id} className={`canvas-tree-edge ${edge.dim?"is-dim":""}`} d={edge.d}/>)}
            {sourceEdges.map(edge=>{
              const fw=size(edge.from).w,tw=size(edge.to).w,forward=edge.from.x<=edge.to.x,direction=forward?1:-1;
              const x=edge.from.x+(forward?fw:0),y=anchorY(edge.from),tx=edge.to.x+(forward?0:tw),ty=anchorY(edge.to),bend=Math.min(60,Math.abs(tx-x)/2);
              const faded=dim(refKey(edge.from.ref))||dim(refKey(edge.to.ref));
              return <g key={edge.id} className={faded?"is-dim":""}><path className="canvas-source-edge" d={`M${x},${y} C${x+bend*direction},${y} ${tx-bend*direction},${ty} ${tx},${ty}`}/><text x={(x+tx)/2} y={(y+ty)/2-8} textAnchor="middle">nguồn</text></g>;
            })}
            {arrows.map(r=><g key={r.key} className={`${r.dim?"is-dim":""} ${r.key===linkSel?"is-chosen":""}`}>
              <path className="canvas-link-hit" d={r.d} onPointerDown={e=>{e.stopPropagation();selectLink(r.key);}}/>
              <path className="canvas-relation-edge" d={r.d} markerEnd="url(#canvas-arrowhead)"/>
              <text x={r.mx} y={r.my-8} textAnchor="middle">{r.label||"liên quan"}</text></g>)}
            {linking&&(()=>{const from=visible.find(p=>refKey(p.ref)===linking.from);if(!from)return null;return <path className="canvas-linking-edge" d={`M${from.x+size(from).w},${anchorY(from)} L${linking.x},${linking.y}`} markerEnd="url(#canvas-arrowhead)"/>;})()}
          </svg>
          {draft?.isNew&&<article className={`canvas-object canvas-note note-${draft.color} is-draft`} style={{left:draft.x,top:draft.y,width:NOTE_W}} aria-label="Ghi chú mới">{noteEditor(draft)}</article>}
          {visible.map(p=>{if(p.ref.kind==="node")return nodeCard(p);if(p.ref.kind==="note")return noteCard(p);const key=refKey(p.ref),o=object(p.ref);const citations=o.result?.points.flatMap(point=>point.citations).filter((cite,index,all)=>all.findIndex(c=>c.block_id===cite.block_id)===index)??[];const kind=o.result?(isExercise(o.result)?"exercise":"result"):o.block&&isFigure(o.block)?"figure":"quote";return <article tabIndex={0} data-canvas-card={key} aria-label={o.title} key={key} data-kind={kind} className={`canvas-object ${o.result?"is-result":""} ${selected.includes(key)?"is-selected":""} ${dim(key)?"is-dim":""}`} style={{left:p.x,top:p.y}} onFocus={()=>{if(!selected.includes(key))setSelected([key]);}} onContextMenu={e=>{e.preventDefault();setSelected([key]);setMenu(key);}} onDoubleClick={e=>{if(!(e.target as HTMLElement).closest("button,input"))open(p.ref);}}>
            <header onPointerDown={e=>start(e,key)}>{o.result&&isExercise(o.result)?<ListChecks size={16} aria-hidden="true"/>:o.result?<FileText size={16} aria-hidden="true"/>:o.block&&isFigure(o.block)?<ImageIcon size={16} aria-hidden="true"/>:<Quote size={16} aria-hidden="true"/>}<h2 title={o.title}>{o.title}</h2><button type="button" aria-label="Thao tác đối tượng" aria-expanded={menu===key} onClick={()=>{setSelected([key]);setMenu(menu===key?null:key);}}>···</button></header>
            {o.result&&!o.result.is_current&&<p className="canvas-stale">Nguồn/cây cũ · chỉ đọc</p>}{o.result&&"is_policy_current" in o.result&&o.result.is_policy_current===false&&<p className="canvas-stale">Yêu cầu tạo đã cập nhật</p>}
            {!p.collapsed&&<div className="canvas-card-body">{o.block&&isFigure(o.block)?<>
              <p className="canvas-card-kind"><span className="canvas-kind-badge">Hình ảnh</span>Trang {o.block.page_number}</p>
              <FigureCrop fileUrl={fileUrl} isPdf={preview.document.file_type==="pdf"} page={o.block.page_number} bbox={o.block.bbox!} label={o.title} width={cardWidth-32}/>
              {o.text&&<p className="canvas-figure-caption">{o.text}</p>}</>
            :o.result&&isExercise(o.result)&&o.result.is_current?<><p className="canvas-card-kind"><span className="canvas-kind-badge">Bài tập</span>{labels[o.result.kind]} · Đã lưu</p><ExerciseCard result={o.result} onScore={(right,total)=>{if(o.result)recordQuiz(preview.document.id,o.result.node_id,right,total);}}/></>
            :<><p className="canvas-card-kind">{o.block?<><span className="canvas-kind-badge">Đoạn trích</span>Trang {o.block.page_number}</>:<><span className="canvas-kind-badge">Kết quả AI</span>Đã lưu</>}</p><p className="canvas-card-content">{o.text}</p></>}</div>}
            <footer>{citations.length?citations.map((cite,i)=><button type="button" key={cite.block_id} aria-label={i===0?"Xem nguồn":`Xem nguồn trích dẫn ${i+1} · Trang ${cite.page_number}`} title={cite.quote} disabled={sourceBusy||!o.result?.is_current} onClick={()=>void reveal(p.ref,cite.block_id)}><ArrowUpRight size={13}/>[{i+1}] Tr. {cite.page_number}</button>):<button type="button" aria-label="Xem nguồn" disabled={sourceBusy||!(o.block||o.result?.is_current)} onClick={()=>void reveal(p.ref)}><ArrowUpRight size={13}/>{o.block?`Tr. ${o.block.page_number}`:"Nguồn"}</button>}<button type="button" className="canvas-open-card" aria-label="Mở đầy đủ" onClick={()=>open(p.ref)}>Mở <BookOpen size={13}/></button></footer>
            {linkHandle(key)}
          </article>;})}
        </div>
        {!board.items.length&&!draft&&<div className="canvas-empty"><Scan size={28} aria-hidden="true"/><h2>Đặt ý tưởng cạnh nguồn</h2><p>Dựng sơ đồ từ cây nội dung, hoặc kéo một mục, đoạn văn, kết quả AI vào đây.<br/>Nhấp đúp vào chỗ trống để viết ghi chú.</p>
          <div className="canvas-empty-actions"><button type="button" className="is-primary" disabled={!tree?.root_id} onClick={()=>buildMap(depth)}><Network size={16}/>Dựng sơ đồ từ cây</button><button type="button" onClick={()=>{setCatalog(true);setCategory("blocks");}}>Chọn đoạn trích</button></div>
          {tree&&!tree.root_id&&<p className="canvas-feedback">Tài liệu chưa có cây nội dung. Dựng cây ở Đọc & tác vụ AI trước.</p>}</div>}
        {treeChanged&&<div className="canvas-banner" role="status"><span>Cây nội dung đã thay đổi sau khi dựng sơ đồ.</span><button type="button" className="is-primary" onClick={()=>buildMap(board.map!.depth,true)}>Cập nhật sơ đồ</button><button type="button" onClick={()=>setTreeNoticeFor(tree!.tree_fingerprint!)}>Để sau</button></div>}
        {chosenArrow&&<div className="canvas-link-tools" role="group" aria-label="Mũi tên đang chọn" style={{left:chosenArrow.mx*camera.zoom+camera.x,top:chosenArrow.my*camera.zoom+camera.y}}>
          <input aria-label="Nhãn mũi tên" placeholder="Thêm nhãn…" autoFocus maxLength={LABEL_MAX} value={labelDraft} onChange={e=>setLabelDraft(e.target.value)} onBlur={saveLabel}
            onKeyDown={e=>{if(e.key==="Enter"){e.preventDefault();saveLabel();setLinkSel(null);focus();}if(e.key==="Escape"){e.preventDefault();e.stopPropagation();setLinkSel(null);focus();}}}/>
          <button type="button" onClick={reverseLink}>Đảo chiều</button><button type="button" onClick={removeLink}>Xoá</button><button type="button" aria-label="Bỏ chọn mũi tên" onClick={()=>{setLinkSel(null);focus();}}><X size={14}/></button></div>}
        {connect&&<div className="canvas-connect" role="dialog" aria-label="Nối tới thẻ khác">
          <header><span>Nối <strong>{connectFrom?object(connectFrom.ref).title:""}</strong> tới…</span><button type="button" aria-label="Đóng" onClick={()=>{const from=connect.from;setConnect(null);focus(from);}}><X size={14}/></button></header>
          <input aria-label="Tìm thẻ để nối" placeholder="Gõ để lọc, không cần dấu" autoFocus value={connect.query} onChange={e=>{const query=e.target.value;setConnect(c=>c&&{...c,query});}}
            onKeyDown={e=>{if(e.key==="Enter"&&targets[0]){e.preventDefault();addLink(connect.from,refKey(targets[0].ref));}if(e.key==="Escape"){e.preventDefault();e.stopPropagation();const from=connect.from;setConnect(null);focus(from);}}}/>
          <ul>{targets.map(p=><li key={refKey(p.ref)}><button type="button" onClick={()=>addLink(connect.from,refKey(p.ref))}><span>{p.ref.kind==="node"?"Mục":p.ref.kind==="note"?"Ghi chú":p.ref.kind==="block"?"Đoạn":"Kết quả AI"}</span>{object(p.ref).title}</button></li>)}
            {!targets.length&&<li className="canvas-feedback">Không có thẻ phù hợp.</li>}</ul></div>}
        {focusKey&&<div className="canvas-focus-bar" role="status"><Focus size={14}/>Đang tập trung · {focusSet?.size??0} thẻ liên quan<button type="button" onClick={exitFocus}>Thoát (Esc)</button></div>}
        {selectedItem&&<div className="canvas-context" role="group" aria-label="Thao tác đối tượng đang chọn">
          <button type="button" onClick={()=>{setMenu(null);focus(menu??undefined);}} aria-label="Đóng thao tác"><X size={16}/></button>
          {selectedItem.ref.kind==="note"?<><button type="button" onClick={()=>editNote(menu!)}>Sửa ghi chú</button>
            <div className="canvas-swatches" role="group" aria-label="Màu ghi chú">{NOTE_COLORS.map(c=><button type="button" key={c} className={`note-${c}`} aria-label={`Màu ${NOTE_LABEL[c]}`} aria-pressed={selectedItem.ref.kind==="note"&&selectedItem.ref.color===c} onClick={()=>paint(menu!,c)}/>)}</div></>
          :selectedItem.ref.kind==="node"?<><button type="button" disabled={sourceBusy||!nodeById.has(selectedItem.ref.id)} onClick={()=>void reveal(selectedItem.ref)}>Xem nguồn</button>
            <button type="button" disabled={!nodeById.has(selectedItem.ref.id)} onClick={()=>{if(selectedItem.ref.kind!=="node")return;const refs=resolveNode(selectedItem.ref.id).map(id=>blockRefs.find(r=>r.id===id)).filter((r): r is CanvasRef=>!!r);setMenu(null);if(refs.length)placeMany(refs);else setMessage("Mục này chưa có đoạn văn để đặt lên canvas.");}}>Đặt các đoạn lên canvas</button>
            {onAiTask&&nodeById.has(selectedItem.ref.id)&&<div className="canvas-ai-tasks" role="group" aria-label="Tạo bằng AI"><p><Sparkles size={12} aria-hidden="true"/>Tạo bằng AI · có thể tính phí</p>
              {AI_TASKS.map(kind=><button type="button" key={kind} disabled={!!aiBusy} onClick={()=>{if(selectedItem.ref.kind!=="node")return;setMenu(null);onAiTask(selectedItem.ref.id,kind);}}>{TASK_LABELS[kind]}</button>)}</div>}</>
          :<><button type="button" onClick={()=>open(selectedItem.ref)}>Mở đầy đủ</button><button type="button" onClick={()=>toggle(menu!)}>{selectedItem.collapsed?"Mở rộng":"Thu gọn"}</button></>}
          <button type="button" onClick={()=>{setConnect({from:menu!,query:""});setMenu(null);}}>Nối tới…</button><button type="button" onClick={()=>focusOn(menu!)}><Focus size={14}/>Tập trung</button>
          <label>X<input type="number" aria-label="Vị trí X" value={Math.round(selectedItem.x)} onChange={e=>{const n=Number(e.target.value);if(Number.isFinite(n)&&Math.abs(n)<=100000)commit({...board,items:board.items.map(p=>p===selectedItem?{...p,x:n}:p)});}}/></label>
          <label>Y<input type="number" aria-label="Vị trí Y" value={Math.round(selectedItem.y)} onChange={e=>{const n=Number(e.target.value);if(Number.isFinite(n)&&Math.abs(n)<=100000)commit({...board,items:board.items.map(p=>p===selectedItem?{...p,y:n}:p)});}}/></label><button type="button" onClick={remove}>{selectedItem.ref.kind==="note"?"Xoá ghi chú":"Dỡ khỏi canvas"}</button>
        </div>}
        <div className="canvas-camera" role="group" aria-label="Điều khiển canvas"><button type="button" onClick={()=>zoom(camera.zoom/1.2)} aria-label="Thu nhỏ canvas"><Minus size={16}/></button><button type="button" onClick={()=>zoom(1)} aria-label="Zoom canvas 100%">{Math.round(camera.zoom*100)}%</button><button type="button" onClick={()=>zoom(camera.zoom*1.2)} aria-label="Phóng to canvas"><Plus size={16}/></button><button type="button" onClick={()=>frame()} aria-label="Vừa khung canvas"><Scan size={16}/></button></div>
        <span className="canvas-pan-hint">Kéo nền để di chuyển · Alt + cuộn để zoom</span>
      </div>
      {peek&&active&&<CanvasSourcePeek key={peek.id} peek={peek} blocks={preview.blocks} pageCount={Math.max(preview.pages.length,...preview.blocks.map(b=>b.page_number),1)}
        fileUrl={fileUrl} isPdf={preview.document.file_type==="pdf"} onClose={()=>setPeek(null)}/>}
    </div>
    <div className="canvas-bottom"><span role="status">{message||"Kéo nền để di chuyển · Alt + cuộn để zoom · Mũi tên di chuyển khối"}</span><details><summary>Phím & lưu bố cục</summary><p>Enter mở · Shift+F10 thao tác · N ghi chú · C nối tới… · F tập trung · Shift+1 vừa khung · Shift+2 vùng chọn · Delete dỡ · Ctrl/Cmd+Z hoàn tác. Shift+bấm tiêu đề chọn nhiều. Đường đứt: nguồn; mũi tên: quan hệ bạn tự nối, không phải chứng cứ. Nhấp đúp chỗ trống để viết ghi chú.</p><p>Bố cục lưu trong trình duyệt này theo tài liệu/phiên bản nguồn. Không đồng bộ thiết bị. Không lưu nội dung OCR/AI.</p><button type="button" onClick={()=>{if(window.confirm("Dỡ mọi đối tượng khỏi canvas? Tài liệu và kết quả vẫn được giữ.")){commit(EMPTY_BOARD);setSelected([]);setCamera(INITIAL_CAMERA);}}}>Đặt lại bố cục</button></details></div>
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
