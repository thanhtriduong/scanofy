// Audit tooling only. Run with the isolated viewer backend and frontend at :3104.
// Does not edit application files or invoke a live AI provider.
import { chromium } from '../../../fe/node_modules/@playwright/test/index.mjs';
import fs from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
const out=fileURLToPath(new URL('./',import.meta.url));
const browser=await chromium.launch();
const page=await browser.newPage({viewport:{width:1440,height:1000}}), metrics=[];
async function snap(name){
  await page.screenshot({path:`${out}/${name}.png`});
  metrics.push(await page.evaluate(name=>({name,width:innerWidth,height:innerHeight,scrollWidth:document.documentElement.scrollWidth,
    h1:document.querySelectorAll('h1').length,font:getComputedStyle(document.body).fontFamily,
    controls:[...document.querySelectorAll('button,input,select,a')].filter(e=>{
      const b=e.getBoundingClientRect();return b.width&&b.height&&b.top<innerHeight&&b.bottom>0;
    }).slice(0,40).map(e=>({label:e.getAttribute('aria-label')||e.textContent.trim().slice(0,55),
      font:getComputedStyle(e).fontSize,radius:getComputedStyle(e).borderRadius,
      w:Math.round(e.getBoundingClientRect().width),h:Math.round(e.getBoundingClientRect().height)})),
    scrollRegions:[...document.querySelectorAll('*')].filter(e=>/(auto|scroll)/.test(getComputedStyle(e).overflowY)&&e.scrollHeight>e.clientHeight+1)
      .map(e=>({tag:e.tagName,label:e.getAttribute('aria-label'),height:e.clientHeight,scrollHeight:e.scrollHeight}))}),name));
}
try {
  await page.goto('http://127.0.0.1:3104/');
  await page.getByRole('heading',{name:'Thư viện tài liệu'}).waitFor();
  await page.getByText('Mở tài liệu',{exact:true}).first().waitFor();await snap('library-desktop');
  await page.getByRole('button',{name:'Tải tài liệu lên',exact:true}).click();await snap('upload-desktop');
  await page.setViewportSize({width:390,height:844});await snap('upload-mobile');
  await page.getByRole('button',{name:'Tải tài liệu lên',exact:true}).click();await snap('library-mobile');
  await page.getByRole('searchbox').fill('khong-co-ket-qua-audit');await snap('library-no-results');
  await page.setViewportSize({width:1440,height:1000});await page.goto('http://127.0.0.1:3104/documents/viewer-summary-ui');
  const build=page.getByRole('button',{name:'Dựng cây nội dung',exact:true});
  await page.getByRole('region',{name:'Cây nội dung',exact:true}).waitFor();await snap('reader-desktop');
  await page.waitForFunction(()=>!!document.querySelector('nav[aria-label="Cây nội dung"]') || [...document.querySelectorAll('button')].some(e=>e.textContent.includes('Dựng cây nội dung')));
  if(await build.isVisible()) await build.click();
  await page.getByRole('navigation',{name:'Cây nội dung',exact:true}).getByRole('button',{name:/Giáo trình cây.pdf Trang/}).click();
  const prepare=page.getByRole('button',{name:'Chuẩn bị nội dung AI',exact:true});
  await page.getByRole('region',{name:'Nội dung cho AI',exact:true}).waitFor();
  await page.waitForFunction(()=>[...document.querySelectorAll('[aria-label="Nội dung cho AI"]')].some(e=>e.textContent.includes('Chuẩn bị nội dung AI') || e.textContent.includes('Đã chuẩn bị')));
  if(await prepare.isVisible()) await prepare.click();
  const summarize=page.getByRole('button',{name:'Tóm tắt mục này',exact:true});
  await page.getByRole('region',{name:'Tóm tắt mục',exact:true}).waitFor();
  await page.waitForFunction(()=>[...document.querySelectorAll('[aria-label="Tóm tắt mục"]')].some(e=>e.textContent.includes('Tóm tắt mục này') || e.textContent.includes('Mục này trình bày')));
  if(await summarize.isVisible()) await summarize.click();
  await page.getByText('Mục này trình bày nội dung khái niệm.',{exact:true}).waitFor();await snap('reader-context-desktop');
  await page.getByRole('button',{name:'Sửa mục Giáo trình cây.pdf',exact:true}).click();await snap('tree-edit-desktop');
  await page.getByRole('button',{name:'Hủy',exact:true}).click();
  for(const width of [1280,1024,768,390]){
    await page.setViewportSize({width,height:width===390?844:1000});await page.evaluate(()=>scrollTo(0,0));await snap(`reader-${width}`);
  }
  await page.getByRole('region',{name:'Tóm tắt mục',exact:true}).scrollIntoViewIfNeeded();await snap('reader-context-mobile');
  await page.setViewportSize({width:1440,height:1000});await page.goto('http://127.0.0.1:3104/documents/viewer-live');
  await page.getByRole('button',{name:'Vùng block',exact:true}).waitFor();await snap('image-reader-desktop');
  await page.goto('http://127.0.0.1:3104/documents/not-found-audit');
  await page.getByRole('heading',{name:'Không thể mở tài liệu'}).waitFor();await snap('reader-error');
  await fs.writeFile(`${out}/runtime-metrics.json`,JSON.stringify(metrics,null,2));
  console.log(JSON.stringify({screenshots:metrics.length,overflow:metrics.filter(m=>m.scrollWidth>m.width).map(m=>m.name)}));
} finally { await browser.close(); }
