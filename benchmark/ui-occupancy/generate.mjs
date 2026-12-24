// Original fictional interfaces, local browser only. Fresh confirmation corpus.
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import path from 'node:path';
const require=createRequire(import.meta.url);
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const out=process.argv[2]; if(!out||!process.env.CHROMIUM)throw Error('CHROMIUM=/path/chromium node generate.mjs OUTPUT');
const fonts=['/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'];
const hash=b=>createHash('sha256').update(b).digest('hex');
const bytes=await Promise.all(fonts.map(readFileSafe));
function readFileSafe(p){return readFile(p)}
const browser=await chromium.launch({executablePath:process.env.CHROMIUM,headless:true});
await mkdir(out,{recursive:true});
const manifest={browser:browser.version(),browser_sha256:hash(await readFile(process.env.CHROMIUM)),font_sha256:fonts.map((p,i)=>({name:path.basename(p),sha256:hash(bytes[i])})),cases:[]};
const palettes=[
 ['#f7f1dd','#283d55','#bed8cf','#3669ad','#fefbfa','#243041','#ffffff'],
 ['#192b37','#46505b','#375f77','#b0d0aa','#2c3b49','#f5f1e8','#1c2b35'],
 ['#edf1e8','#544331','#e9caa4','#567848','#ffffff','#332c29','#ffffff'],
 ['#232034','#4c5470','#546653','#d7a8c6','#36324b','#fbf3e5','#24223d']
];
const css=`
*{box-sizing:border-box}html,body{width:100%;height:100%;margin:0;overflow:hidden}
body{font-family:Bench,sans-serif;font-size:var(--size);line-height:1.4;color:var(--ink);background:var(--page)}
p,h1,h2{margin:0}h1{font-size:1.45em}h2{font-size:1.14em}
header,aside,footer{background:var(--rail);color:white}
header,footer{display:flex;align-items:center;justify-content:space-between;padding:10px 18px;gap:12px}
header{height:64px}footer{height:48px}.nav{padding:16px;display:flex;flex-direction:column;gap:16px}
.shell{display:grid;grid-template-columns:140px auto;height:calc(100% - 64px)}
.shell.withfooter{height:calc(100% - 112px)}
.shell.right{grid-template-columns:auto 140px}
main{padding:14px;display:grid;align-content:start;gap:12px;min-width:0}
.label{display:inline-block;white-space:nowrap}
.panel{background:var(--panel);padding:15px}.muted{background:var(--soft);padding:12px}
.action{background:var(--accent);color:var(--onaccent);padding:10px 12px;text-align:center}
.row{display:flex;justify-content:space-between;align-items:center;gap:10px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.trio{display:grid;grid-template-columns:1fr 1fr 1fr;gap:9px}
.field{padding:10px;border:1px solid #8194a4;margin-top:8px}
.dialog{width:82%;margin:64px auto;background:var(--panel);padding:16px;display:grid;gap:18px}
@media(max-width:460px){.shell{grid-template-columns:104px auto}.shell.right{grid-template-columns:auto 104px}.nav{padding:11px;gap:15px}main{padding:10px}.grid{grid-template-columns:1fr}.trio{gap:4px}.action{padding:8px 5px}}
`;
const R=(id,cls,body,tag='div')=>`<${tag} data-region="${id}" class="${cls}">${body}</${tag}>`;
const L=(id,t)=>`<span data-label="${id}" class="label">${t}</span>`;
const terms=[
 ['Poppy','Ledger','Dispatch','North','Quartz','Release','Harbor','Clover','Queue','Archive','Silver','Inbox','Parcel','Index','Report'],
 ['Spruce','Library','Workshop','West','Opal','Review','Canyon','Marigold','Issue','Upload','Bronze','Journal','Bundle','Map','Notice'],
 ['Lunar','Records','Port','Center','Agate','Apply','Sierra','Dahlia','Task','Forward','Pearl','Catalog','Entry','List','Summary'],
 ['Elm','Supplies','Station','East','Jade','Update','Ocean','Iris','Batch','Return','Topaz','Logbook','Packet','Notes','Roster']
];
function fixture(kind,t){
 const header=R('header','',L('brand',t[0])+L('menu',t[1]),'header');
 const rail=R('rail','nav',L('r1',t[2])+L('r2',t[3])+L('r3',t[4]),'aside');
 const footer=R('footer','',L('foot1',t[12])+L('foot2',t[13]),'footer');
 const contents=`<main><h1>${L('title',t[14])}</h1>${R('card','panel',`<h2>${L('cardtitle',t[6])}</h2><p>${L('count','39 cases')}</p>`)}${R('status','muted',L('status',t[7]))}</main>`;
 if(kind==='left')return header+`<div class="shell">${rail}${contents}</div>`;
 if(kind==='right')return header+`<div class="shell right">${contents}${rail}</div>`;
 if(kind==='u')return header+`<div class="shell withfooter">${rail}${contents}</div>`+footer;
 if(kind==='controls')return header+`<main><h1>${L('title',t[14])}</h1><div class="trio">${R('a','action',L('a',t[5]))}${R('b','muted',L('b',t[8]))}${R('c','panel',L('c',t[9]))}</div>${R('body','panel',`<div class="row">${L('status',t[10])}${L('item',t[11])}</div>`)}<p>${L('page',t[13])}</p></main>`;
 if(kind==='forms')return header+`<main><h1>${L('title',t[14])}</h1>${R('form','panel',`<div>${L('field',t[2])}<div class="field">${L('value',t[6])}</div></div><div>${L('field2',t[4])}<div class="field">${L('value2',t[7])}</div></div><div class="row">${L('hint',t[13])}${R('submit','action',L('submit',t[5]))}</div>`)}</main>`;
 if(kind==='cards')return header+`<main><h1>${L('title',t[14])}</h1><div class="grid">${R('card1','muted',L('left',t[7])+ '<p>'+L('number1','76 units')+'</p>')}${R('card2','muted',L('right',t[6])+'<p>'+L('number2','28 items')+'</p>')}</div>${R('card3','panel',L('body',t[8]))}</main>`;
 if(kind==='dialog')return R('dialog','dialog',`<h1>${L('title',t[14])}</h1><p>${L('message','Choose one option')}</p><p>${L('second',t[8])}</p><div class="row">${R('cancel','muted',L('cancel','Back'))}${R('accept','action',L('accept',t[5]))}</div>`);
 if(kind==='empty')return '';
 throw Error(kind);
}
try{
 for(const [k,kind] of ['left','right','u','controls','forms','cards','dialog','empty'].entries()){
  for(let v=0;v<2;v++){
   const p=(k+v*2)%4, mobile=(k+v)%2===1, width=mobile?428:936,height=mobile?786:672,size=v?15:17;
   const id=`fresh-${kind}-${v}`;
   const context=await browser.newContext({viewport:{width,height},deviceScaleFactor:1,colorScheme:'light',locale:'en-US',timezoneId:'UTC',reducedMotion:'reduce',serviceWorkers:'block'});
   const page=await context.newPage();await context.route('**/*',r=>r.abort());
   const vars=['page','rail','soft','accent','panel','ink','onaccent'].map((key,i)=>`--${key}:${palettes[p][i]}`).join(';');
   const faces=bytes.map((b,i)=>`@font-face{font-family:Bench;font-weight:${i?700:400};src:url(data:font/ttf;base64,${b.toString('base64')}) format('truetype')}`).join('');
   await page.setContent(`<!doctype html><meta charset=utf-8><style>${faces}:root{${vars};--size:${size}px}${css}</style>${fixture(kind,terms[p])}`);
   await page.evaluate(()=>document.fonts.ready);
   const truth=await page.evaluate(()=>{
    const b=r=>[r.left/innerWidth,r.top/innerHeight,r.right/innerWidth,r.bottom/innerHeight].map(n=>Math.round(n*1e6)/1e6);
    const regions=[...document.querySelectorAll('[data-region]')].map(el=>({id:el.dataset.region,box:b(el.getBoundingClientRect()),rgb:getComputedStyle(el).backgroundColor.match(/\d+/g).map(Number)}));
    const labels=[...document.querySelectorAll('[data-label]')].map(el=>{
     const node=el.firstChild,words=[];
     for(const m of node.textContent.matchAll(/\S+/g)){const range=document.createRange();range.setStart(node,m.index);range.setEnd(node,m.index+m[0].length);words.push({text:m[0],box:b(range.getBoundingClientRect())});}
     return {id:el.dataset.label,text:el.textContent,box:b(el.getBoundingClientRect()),region:el.closest('[data-region]')?.dataset.region??null,words};
    });
    for(const r of [...regions,...labels]) if(r.box.some(n=>n<0||n>1))throw Error('clipped '+r.id);
    return {regions,labels};
   });
   const png=await page.screenshot({animations:'disabled',caret:'hide'});await writeFile(path.join(out,id+'.png'),png);
   manifest.cases.push({id,split:'confirm',kind,width,height,font_size:size,theme:p%2?'dark':'light',sha256:hash(png),...truth});
   await context.close();
 }
 }
}finally{await browser.close()}
await writeFile(path.join(out,'manifest.json'),JSON.stringify(manifest,null,2)+'\n');
console.log('Rendered',manifest.cases.length,'new screenshots',manifest.browser);
