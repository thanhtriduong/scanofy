import { test, expect, type Page } from "@playwright/test";
import { openInspector } from "./reader-helpers";

const canvas = (page:Page) => page.getByRole("region",{name:"Canvas tài liệu",exact:true});
const pageErrors=new WeakMap<Page,string[]>();
test.beforeEach(async({page})=>{const errors:string[]=[];pageErrors.set(page,errors);page.on("pageerror",e=>errors.push(e.message));});
test.afterEach(async({page})=>{expect(pageErrors.get(page)).toEqual([]);});
async function openCanvas(page:Page,id:string) {
  await page.goto(`/documents/${id}`);
  await page.getByRole("button",{name:"Canvas",exact:true}).click();
  await expect(canvas(page)).toBeVisible();
  await expect(canvas(page).getByRole("button",{name:"Thêm",exact:true}).first()).toBeEnabled();
}
async function prepareAI(page:Page,id:string) {
  await page.goto(`/documents/${id}`);await openInspector(page);
  await page.getByRole("button",{name:"Dựng cây nội dung",exact:true}).click();
  await page.getByRole("navigation",{name:"Cây nội dung",exact:true}).getByRole("button",{name:/Giáo trình cây.pdf Trang/}).click();
  await page.locator('section[aria-label="Nội dung cho AI"]').waitFor({state:"attached"});await openInspector(page);
  await page.getByRole("button",{name:"Chuẩn bị nội dung AI",exact:true}).click();
}

test("canvas: real excerpt placement, zoom-correct dragging, undo, persistence and exact PDF source",async({page},info)=>{
  const errors:string[]=[];page.on("pageerror",e=>errors.push(e.message));
  await page.setViewportSize({width:1600,height:1000});
  const id="viewer-canvas-ui";
  await openCanvas(page,id);
  let writes=0;page.on("request",r=>{if(["POST","PATCH","DELETE"].includes(r.method()))writes++;});
  const row=canvas(page).locator(".canvas-catalog-row").filter({hasText:"Nội dung mục khái niệm"});
  await row.getByRole("button",{name:"Thêm",exact:true}).click();
  const card=page.locator(`[data-canvas-card="block:${id}-body"]`);
  await expect(card).toBeVisible();await expect(card).toContainText("Trang 3");
  await canvas(page).getByRole("button",{name:"Thu nhỏ canvas",exact:true}).click();
  const x=await card.evaluate(el=>parseFloat(el.style.left));
  const header=await card.locator("header").boundingBox();
  const scale=await card.evaluate(el=>el.getBoundingClientRect().width/(el as HTMLElement).offsetWidth);
  await page.mouse.move(header!.x+70,header!.y+16);await page.mouse.down();await page.mouse.move(header!.x+130,header!.y+46,{steps:8});await page.mouse.up();
  expect(await card.evaluate(el=>parseFloat(el.style.left))-x).toBeCloseTo(60/scale,0);
  await canvas(page).getByRole("button",{name:"Hoàn tác bố cục",exact:true}).click();
  expect(await card.evaluate(el=>parseFloat(el.style.left))).toBeCloseTo(x,0);
  await canvas(page).getByRole("button",{name:"Làm lại bố cục",exact:true}).click();
  await card.focus();await page.keyboard.press("ArrowRight");
  const placedX=await card.evaluate(el=>el.style.left);
  await expect.poll(()=>page.evaluate(()=>Object.entries(localStorage).filter(([k])=>k.startsWith("scanofy.canvas.v1:")).map(([,v])=>v).join(""))).toContain('"items":[{');
  const stored=await page.evaluate(()=>Object.entries(localStorage).filter(([k])=>k.startsWith("scanofy.canvas.v1:")).map(([,v])=>v).join(""));
  expect(stored).not.toContain("Nội dung mục");expect(stored).not.toContain("api_key");
  await page.waitForTimeout(300);await page.reload();await expect(canvas(page)).toBeVisible();
  await expect(card).toHaveCSS("left",placedX);
  await card.getByRole("button",{name:"Xem nguồn",exact:true}).click();
  await expect(page.locator(`[data-block-id="${id}-body"]`)).toHaveAttribute("aria-pressed","true");
  await expect(page.locator(`[data-block-id="${id}-body"]`)).toBeInViewport();
  expect(await page.locator("[data-pdf-scroll]").count()).toBe(1);
  await page.screenshot({path:info.outputPath("canvas-source-light.png"),fullPage:true,animations:"disabled"});
  await page.getByRole("button",{name:"← Quay lại canvas",exact:true}).click();await expect(card).toBeFocused();
  await page.locator("html").evaluate(el=>el.setAttribute("data-theme","dark"));
  await expect(canvas(page).locator('.canvas-categories [aria-pressed="true"]')).toHaveCSS("border-bottom-color","rgb(138, 164, 255)");
  await page.screenshot({path:info.outputPath("canvas-dark.png"),fullPage:true,animations:"disabled"});
  const previewRoute=`**/documents/${id}/preview`;
  await page.route(previewRoute,async route=>{const response=await route.fetch();const data=await response.json();await route.fulfill({response,json:{...data,parse_run_id:"replaced-output"}});});
  await card.getByRole("button",{name:"Xem nguồn",exact:true}).click();
  await expect(canvas(page).getByRole("status")).toContainText("Nguồn đã thay đổi");
  await expect(page.locator(".workspace-reader-host")).toBeHidden();await page.unroute(previewRoute);
  await card.focus();await page.keyboard.press("Delete");await expect(card).toHaveCount(0);
  await page.keyboard.press("Control+z");await expect(card).toBeVisible();
  expect(writes).toBe(0);expect(errors).toEqual([]);
});

test("canvas: actual saved summary and learning results keep citations after excerpt removal and reload",async({page},info)=>{
  await page.setViewportSize({width:1600,height:1000});const id="viewer-canvas-ai";
  await prepareAI(page,id);
  const summary=page.getByRole("region",{name:"Tóm tắt mục",exact:true});
  await summary.getByRole("button",{name:"Tóm tắt mục này",exact:true}).click();
  await expect(summary).toContainText("Mục này trình bày nội dung khái niệm");
  let writes=0;page.on("request",r=>{if(["POST","PATCH","DELETE"].includes(r.method()))writes++;});
  await summary.getByRole("button",{name:"Đưa lên canvas",exact:true}).click();
  const card=page.locator('[data-canvas-card^="summary:"]');await expect(card).toBeVisible();
  await card.getByRole("button",{name:"Xem nguồn",exact:true}).click();
  await expect(page.locator(`[data-block-id="${id}-body"]`)).toHaveAttribute("aria-pressed","true");
  await page.getByRole("button",{name:"Đưa đoạn lên canvas",exact:true}).click();
  await expect(page.locator(".canvas-source-edge")).toHaveCount(1);
  await canvas(page).getByRole("button",{name:"Vừa khung canvas",exact:true}).click();
  const anchors=await page.evaluate((id)=>{
    const path=document.querySelector<SVGPathElement>(".canvas-source-edge")!;
    const start=path.getPointAtLength(0).matrixTransform(path.getScreenCTM()!);
    const end=path.getPointAtLength(path.getTotalLength()).matrixTransform(path.getScreenCTM()!);
    const from=document.querySelector(`[data-canvas-card="block:${id}-body"]`)!.getBoundingClientRect();
    const to=document.querySelector('[data-canvas-card^="summary:"]')!.getBoundingClientRect();
    return {source:Math.min(Math.abs(start.x-from.left),Math.abs(start.x-from.right)),result:Math.min(Math.abs(end.x-to.left),Math.abs(end.x-to.right))};
  },id);
  expect(anchors.source).toBeLessThan(1);expect(anchors.result).toBeLessThan(1);
  await page.screenshot({path:info.outputPath("canvas-linked-source-light.png"),fullPage:true,animations:"disabled"});
  const excerpt=page.locator(`[data-canvas-card="block:${id}-body"]`);await excerpt.focus();await page.keyboard.press("Delete");await expect(excerpt).toHaveCount(0);
  await card.getByRole("button",{name:"Mở đầy đủ",exact:true}).click();
  await page.getByRole("dialog",{name:"Nội dung đối tượng",exact:true}).getByRole("button",{name:"Xem nguồn · Trang 3",exact:true}).click();
  await expect(page.locator(`[data-block-id="${id}-body"]`)).toBeInViewport();
  expect(writes).toBe(0);
  await page.getByRole("button",{name:"Trình đọc",exact:true}).click();await openInspector(page);
  const learning=page.getByRole("region",{name:"Học cùng tài liệu",exact:true});
  await learning.getByRole("button",{name:"Tạo kết quả",exact:true}).click();
  await expect(learning).toContainText("Giải thích và đáp án dựa trên nội dung nguồn.");
  writes=0;await learning.getByRole("button",{name:"Đưa lên canvas",exact:true}).click();
  await expect(page.locator('[data-canvas-card^="learning:"]')).toBeVisible();
  await page.waitForTimeout(350);await page.reload();
  await expect(page.locator('[data-canvas-card^="learning:"]')).toContainText("Giải thích và đáp án");
  await expect(card).toContainText("Mục này trình bày");
  await page.locator('[data-canvas-card^="learning:"]').getByRole("button",{name:"Xem nguồn",exact:true}).click();
  await expect(page.locator(`[data-block-id="${id}-body"]`)).toHaveAttribute("aria-pressed","true");
  await page.getByRole("button",{name:"← Quay lại canvas",exact:true}).click();
  await canvas(page).getByRole("button",{name:"Vừa khung canvas",exact:true}).click();
  await page.screenshot({path:info.outputPath("canvas-results-light.png"),fullPage:true,animations:"disabled"});
  await card.locator("header").click({modifiers:["Shift"]});
  await canvas(page).getByRole("button",{name:"Nối liên quan",exact:true}).click();
  await expect(page.locator(".canvas-relation-edge")).toHaveCount(1);
  await canvas(page).getByRole("button",{name:"Bỏ liên quan",exact:true}).click();
  await expect(page.locator(".canvas-relation-edge")).toHaveCount(0);
  const nodeRoute=new RegExp(`/documents/${id}/tree/nodes/[^/]+$`);
  await page.route(nodeRoute,async route=>{const response=await route.fetch();const data=await response.json();await route.fulfill({response,json:{...data,tree_fingerprint:"changed-tree"}});});
  await card.getByRole("button",{name:"Xem nguồn",exact:true}).click();
  await expect(canvas(page).getByRole("status")).toContainText("Nguồn/cây đã thay đổi");
  await expect(page.locator(".workspace-reader-host")).toBeHidden();
  await page.unroute(nodeRoute);
  await page.route("**/summaries",async route=>{const response=await route.fetch();const data=await response.json();await route.fulfill({response,json:{...data,summaries:data.summaries.map((r:object)=>({...r,is_current:false}))}});});
  await canvas(page).getByRole("button",{name:"Kết quả AI",exact:true}).click();
  await canvas(page).getByRole("button",{name:"Tải lại kết quả đã lưu",exact:true}).click();
  await expect(card).toContainText("Nguồn/cây cũ · chỉ đọc");
  await expect(card.getByRole("button",{name:"Xem nguồn",exact:true})).toBeDisabled();
  expect(writes).toBe(0);
});

test("canvas: native drop, keyboard alternatives, touch layout and storage failures",async({page},info)=>{
  await page.setViewportSize({width:1440,height:1000});await openCanvas(page,"viewer-canvas-mobile");
  const row=canvas(page).locator(".canvas-catalog-row").filter({hasText:"Nội dung mục khái niệm"});
  await row.dragTo(canvas(page).getByLabel("Vùng canvas",{exact:true}),{targetPosition:{x:200,y:200}});
  const card=page.locator('[data-canvas-card="block:viewer-canvas-mobile-body"]');await expect(card).toBeVisible();
  await card.focus();await page.keyboard.press("Shift+F10");
  const menu=canvas(page).getByRole("group",{name:"Thao tác đối tượng đang chọn",exact:true});await expect(menu).toBeVisible();
  await menu.getByRole("spinbutton",{name:"Vị trí X",exact:true}).fill("24");await menu.getByRole("spinbutton",{name:"Vị trí Y",exact:true}).fill("24");
  await page.keyboard.press("Escape");await expect(card).toBeFocused();await expect(menu).toHaveCount(0);
  for(const width of [320,390,768,1024]){
    await page.setViewportSize({width,height:844});
    if(await canvas(page).locator(".canvas-catalog").isVisible())await canvas(page).getByRole("button",{name:"Nguồn và kết quả",exact:true}).click();
    await canvas(page).getByRole("button",{name:"Vừa khung canvas",exact:true}).click();
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    if(width===390)await page.screenshot({path:info.outputPath("canvas-mobile.png"),fullPage:true,animations:"disabled"});
  }
  await page.setViewportSize({width:390,height:844});await card.getByRole("button",{name:"Xem nguồn",exact:true}).click();
  await expect(canvas(page)).not.toBeVisible();await expect(page.locator('[data-block-id="viewer-canvas-mobile-body"]')).toBeInViewport();
  await page.getByRole("button",{name:"← Quay lại canvas",exact:true}).click();await expect(card).toBeFocused();
  const viewport=canvas(page).getByLabel("Vùng canvas",{exact:true});
  const b=(await viewport.boundingBox())!;
  const before=await page.locator(".canvas-world").getAttribute("style");
  const cdp=await page.context().newCDPSession(page);await cdp.send("Emulation.setTouchEmulationEnabled",{enabled:true});
  await cdp.send("Input.dispatchTouchEvent",{type:"touchStart",touchPoints:[{x:b.x+20,y:b.y+200}]});
  await cdp.send("Input.dispatchTouchEvent",{type:"touchMove",touchPoints:[{x:b.x+50,y:b.y+230}]});
  await cdp.send("Input.dispatchTouchEvent",{type:"touchEnd",touchPoints:[]});
  await expect.poll(()=>page.locator(".canvas-world").getAttribute("style")).not.toBe(before);await cdp.detach();
  await page.addInitScript(()=>{Storage.prototype.setItem=function(){throw new DOMException("blocked","SecurityError");};});
  await page.reload();await expect(canvas(page)).toBeVisible();await expect(canvas(page).getByRole("status")).toContainText("không lưu được bố cục");
});

test("canvas: source changes reject saved placements; corrupt metadata cannot crash the reader",async({page})=>{
  await openCanvas(page,"viewer-canvas-stale");
  await canvas(page).getByRole("button",{name:"Thêm",exact:true}).first().click();await page.waitForTimeout(300);
  // Seed the next document before hydration: pagehide correctly flushes the old board.
  await page.addInitScript(()=>{const saved=sessionStorage.getItem("canvas-test-injected");if(saved){const {key,raw}=JSON.parse(saved);localStorage.setItem(key,raw);}});
  await page.evaluate(()=>{const key=Object.keys(localStorage).find(k=>k.startsWith("scanofy.canvas.v1:"))!;const v=JSON.parse(localStorage.getItem(key)!);v.snapshot="old-source";sessionStorage.setItem("canvas-test-injected",JSON.stringify({key,raw:JSON.stringify(v)}));});
  await page.reload();await expect(page.locator("[data-canvas-card]")).toHaveCount(0);await expect(canvas(page).getByRole("status")).toContainText("Bố cục cũ");
  await page.evaluate(()=>{const key=Object.keys(localStorage).find(k=>k.startsWith("scanofy.canvas.v1:"))!;sessionStorage.setItem("canvas-test-injected",JSON.stringify({key,raw:"{bad-json"}));});
  await page.reload();await expect(canvas(page)).toBeVisible();await expect(page.locator("[data-canvas-card]")).toHaveCount(0);
});

test("canvas: switching views retains an unsaved tree editor and avoids domain writes",async({page})=>{
  await page.setViewportSize({width:1440,height:1000});await page.goto("/documents/viewer-canvas-draft");await openInspector(page);
  await page.getByRole("button",{name:"Dựng cây nội dung",exact:true}).click();
  await page.getByRole("button",{name:"Sửa mục Giáo trình cây.pdf",exact:true}).click();
  const input=page.getByRole("textbox",{name:"Tên mục",exact:true});await input.fill("Bản nháp giữ lại");
  let writes=0;page.on("request",r=>{if(["POST","PATCH","DELETE"].includes(r.method()))writes++;});
  await page.getByRole("button",{name:"Canvas",exact:true}).click();await expect(canvas(page)).toBeVisible();
  await page.setViewportSize({width:390,height:844});await page.getByRole("button",{name:"Trình đọc",exact:true}).click();await openInspector(page);
  await expect(input).toHaveValue("Bản nháp giữ lại");expect(writes).toBe(0);
});

test("canvas: prototype composition fills the workspace with compact chrome, natural cards and inline sources",async({page},info)=>{
  await page.setViewportSize({width:1440,height:1000});await openCanvas(page,"viewer-canvas-ui");
  await expect(page.locator(".app-sidebar")).toBeHidden();
  await expect(page.locator(".reader-processing-tools")).toBeHidden();
  const geometry=await page.locator(".workspace-header,.canvas-topbar,.canvas-catalog,.canvas-viewport").evaluateAll(elements=>elements.map(el=>{const r=el.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height};}));
  expect(geometry[0]).toMatchObject({x:0,y:0,width:1440,height:54});
  expect(geometry[1].height).toBe(46);
  expect(geometry[2]).toMatchObject({x:0,y:100,width:278});
  expect(geometry[3]).toMatchObject({x:278,y:100,width:1162,height:874});
  await expect(page.locator(".canvas-topbar .canvas-selection")).toHaveCount(1);
  await expect(page.locator(".canvas-viewport .canvas-selection")).toHaveCount(0);
  const row=canvas(page).locator(".canvas-catalog-row").filter({hasText:"Nội dung mục khái niệm"});await row.getByRole("button",{name:"Thêm",exact:true}).click();
  const card=page.locator('[data-canvas-card="block:viewer-canvas-ui-body"]');
  await expect(card.locator("h2")).toHaveText("Nội dung mục khái niệm");
  expect(await card.evaluate(el=>el.getBoundingClientRect().height)).toBeLessThan(230);
  await expect(card.getByRole("button",{name:"Xem nguồn",exact:true})).toContainText("Tr. 3");
  await expect(card).toHaveCSS("width","310px");
  await page.screenshot({path:info.outputPath("canvas-prototype-aligned-light.png"),fullPage:true,animations:"disabled"});
  await page.getByRole("button",{name:"Đổi giao diện sáng tối",exact:true}).click();
  await expect(card).toHaveCSS("background-color","rgb(36, 36, 36)");
  await page.screenshot({path:info.outputPath("canvas-prototype-aligned-dark.png"),fullPage:true,animations:"disabled"});
  await page.setViewportSize({width:390,height:844});
  await canvas(page).getByRole("button",{name:"Đóng danh mục",exact:true}).click();
  await canvas(page).getByRole("button",{name:"Vừa khung canvas",exact:true}).click();
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
  await expect(card).toHaveCSS("width","300px");
  await page.screenshot({path:info.outputPath("canvas-prototype-aligned-mobile.png"),fullPage:true,animations:"disabled"});
});
