// Original fictional interfaces, rendered locally; no external assets or network.
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import path from 'node:path';
const require = createRequire(import.meta.url);
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const output = process.argv[2];
if (!output || !process.env.CHROMIUM) throw new Error('Usage: CHROMIUM=/path/chromium node generate.mjs OUTPUT');
const fonts = ['/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'];
const hash = b=>createHash('sha256').update(b).digest('hex');
const fontBytes=await Promise.all(fonts.map(f=>readFile(f)));
await mkdir(output,{recursive:true});
const browser=await chromium.launch({executablePath:process.env.CHROMIUM,headless:true});
const digest=hash(await readFile(process.env.CHROMIUM));
const palettes=[
 ['#f4f5f7','#1b293b','#2760ac','#d1e9e0','#ffffff','#1b293b','#ffffff'],
 ['#101928','#25344b','#8db7e6','#345f57','#162333','#f4f8fb','#101928'],
 ['#f0ece4','#593e39','#9a4d27','#d9e8cd','#fffaf0','#332a25','#ffffff'],
 ['#1c1429','#463754','#e0b5e8','#443f68','#30273f','#f8efff','#25192e']
];
// Deliberately distinct text and colour/layout variations; no random rerolls.
const terms=[
 ['Atlas','Fleet','Quota','Schedule','Copper','Review','Nectar','Horizon','Refresh','Confirm','Amber','Linen','Status','Draft','Notes'],
 ['Cedar','Harbor','Budget','Timeline','Birch','Export','Orchid','Summit','Restart','Accept','Indigo','Wool','Report','Saved','Details'],
 ['Mosaic','Travel','Orders','Calendar','Saffron','Publish','Tulip','Meadow','Update','Submit','Cobalt','Silk','Summary','Ready','Actions'],
 ['Beacon','Studio','Stock','Planner','Maple','Download','Lotus','Valley','Continue','Approve','Violet','Cotton','Overview','Queued','Settings']
];
const baseCSS = `
*{box-sizing:border-box}html,body{margin:0;width:100%;height:100%;overflow:hidden}
body{font-family:Bench, sans-serif;font-weight:400;line-height:1.35;color:var(--ink);background:var(--page);font-size:var(--size)}
h1,h2,p{margin:0}h1{font-size:1.7em;line-height:1.2}h2{font-size:1.24em}
header,button,aside,article,main,section,footer{display:block}button{font:inherit;border:0;cursor:default}
header{background:var(--rail);color:white;padding:15px 24px;display:flex;align-items:center;justify-content:space-between;gap:18px}
main{padding:24px;display:grid;gap:14px;align-content:start}
.shade{background:var(--panel);color:var(--ink)}.accent{background:var(--accent);color:var(--onaccent)}
.soft{background:var(--soft);color:var(--ink)}.box{border-radius:6px;padding:16px;min-width:0}
.split{display:grid;grid-template-columns:150px 1fr;height:calc(100% - 66px)}aside{padding:20px;background:var(--rail);color:white;display:grid;gap:20px;align-content:start}
.row{display:flex;align-items:center;justify-content:space-between;gap:14px}.cards{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.action{padding:12px 18px;border-radius:5px;min-width:120px}.field{border:1px solid #a5a9ad;padding:12px;border-radius:4px;margin-top:8px}
form{display:grid;gap:15px}.label{white-space:nowrap;display:inline-block}.small{font-size:.83em}
.dialog{margin:32px auto 0;width:min(82%,470px);padding:22px;border-radius:8px;display:grid;gap:22px}
.dim{background:var(--rail);position:absolute;inset:0;display:grid;place-items:center}.blank{width:100%;height:100%;background:var(--page)}
@media(max-width:480px){header{padding:14px}.split{grid-template-columns:1fr;height:auto}aside{display:flex;padding:12px;gap:18px}.cards{grid-template-columns:1fr}.action{min-width:80px;padding:10px 13px}.row{gap:10px}main{padding:16px}.box{padding:13px}.dialog{width:88%;margin:0}.field{padding:9px}}
`;
function L(id,s,cls=''){return `<span data-label="${id}" class="label ${cls}">${s}</span>`;}
function R(id,cls,body,tag='div'){return `<${tag} data-region="${id}" class="${cls}">${body}</${tag}>`;}
function header(t){return R('header','',L('brand',t[0])+L('menu',t[1]),'header');}
function content(kind,t){switch(kind){
 case 'dashboard':return header(t)+`<div class="split">${R('side','',L('nav1',t[2])+L('nav2',t[3])+L('nav3',t[4]),'aside')}<main><h1>${L('title',t[14])}</h1><div class="cards">${R('card1','soft box',`<h2>${L('metric',t[10])}</h2><p>${L('metricval','248 units')}</p>`)}${R('card2','shade box',`<h2>${L('metric2',t[11])}</h2><p>${L('metricval2','65 items')}</p>`)}</div><div class="row">${R('primary','accent action',L('primary',t[5]),'button')}${L('info',t[13])}</div></main></div>`;
 case 'form':return header(t)+`<main><h1>${L('title',t[14])}</h1>${R('form','shade box',`<form><div>${L('field1',t[2])}<div class="field">${L('fieldvalue1',t[6])}</div></div><div>${L('field2',t[3])}<div class="field">${L('fieldvalue2',t[7])}</div></div><div class="row">${L('help',t[13],'small')}${R('submit','accent action',L('submit',t[9]),'button')}</div></form>`)}</main>`;
 case 'toolbar':return header(t)+`<main><h1>${L('title',t[14])}</h1><div class="row">${R('first','accent action',L('first',t[5]),'button')}${R('second','soft action',L('second',t[8]),'button')}${R('third','shade action',L('third',t[9]),'button')}</div>${R('body','shade box',`<div class="row">${L('left',t[2])}${L('right',t[3])}</div><p style="margin-top:25px">${L('footer',t[13])}</p>`)}</main>`;
 case 'cards':return header(t)+`<main><h1>${L('title',t[14])}</h1><div class="cards">${R('card1','soft box',`<h2>${L('card1',t[6])}</h2><p>${L('sub1','12 tasks','small')}</p>`)}${R('card2','accent box',`<h2>${L('card2',t[7])}</h2><p>${L('sub2','34 tasks','small')}</p>`)}</div>${R('bar','shade box',`<div class="row">${L('left',t[10])}${L('right',t[11])}</div>`)}</main>`;
 case 'dialog':return `<div class="dim">${R('dialog','dialog shade',`<h1>${L('title',t[14])}</h1><p>${L('message1','Check your selection')}</p><p>${L('message2',t[12],'small')}</p><div class="row">${R('cancel','soft action',L('cancel','Cancel'),'button')}${R('confirm','accent action',L('confirm',t[9]),'button')}</div>`)}</div>`;
 case 'empty':return '<div class="blank"></div>';
}}
const matrix=[];
for (const split of ['dev','confirm']) {
 const offset=split==='dev'?0:2;
 for(const [k,kind] of ['dashboard','form','toolbar','cards','dialog','empty'].entries()){
  for(let variant=0;variant<2;variant++){
   const pi=offset+variant,pal=palettes[pi],t=terms[pi];
   const mobile=(k+variant)%2===1;
   const size=variant?14:18;
   const width=mobile?(split==='dev'?390:414):(split==='dev'?900:1024),height=mobile?740:640;
   const id=`${split}-${kind}-${variant}`;
   matrix.push({id,split,kind,width,height,size,pi,t,pal});
  }
 }
}
const manifest={browser:browser.version(),browser_sha256:digest,font_sha256:fonts.map((p,i)=>({name:path.basename(p),sha256:hash(fontBytes[i])})),cases:[]};
try{
for(const c of matrix){
 const context=await browser.newContext({viewport:{width:c.width,height:c.height},deviceScaleFactor:1,colorScheme:'light',locale:'en-US',timezoneId:'UTC',reducedMotion:'reduce',serviceWorkers:'block'});
 const page=await context.newPage();
 await context.route('**/*',route=>route.abort());
 const vars=['page','rail','accent','soft','panel','ink','onaccent'].map((k,i)=>`--${k}:${c.pal[i]}`).join(';');
 const faces=fontBytes.map((b,i)=>`@font-face{font-family:Bench;font-weight:${i?700:400};src:url(data:font/ttf;base64,${b.toString('base64')}) format('truetype')}`).join('');
 await page.setContent(`<!doctype html><meta charset="utf-8"><style>${faces}:root{${vars};--size:${c.size}px}${baseCSS}</style>${content(c.kind,c.t)}`);
 await page.evaluate(()=>document.fonts.ready);
 const truth=await page.evaluate(()=>{
   const b=r=>[r.left/innerWidth,r.top/innerHeight,r.right/innerWidth,r.bottom/innerHeight].map(n=>Math.round(n*1e6)/1e6);
   const regions=[...document.querySelectorAll('[data-region]')].map(el=>({id:el.dataset.region,box:b(el.getBoundingClientRect()),rgb:getComputedStyle(el).backgroundColor.match(/\d+/g).map(Number)}));
   const labels=[...document.querySelectorAll('[data-label]')].map(el=>{
     const node=el.firstChild;const words=[];for(const m of node.textContent.matchAll(/\S+/g)){const range=document.createRange();range.setStart(node,m.index);range.setEnd(node,m.index+m[0].length);words.push({text:m[0],box:b(range.getBoundingClientRect())});}
     return {id:el.dataset.label,text:el.textContent,box:b(el.getBoundingClientRect()),region:el.closest('[data-region]')?.dataset.region??null,words};
   });
   // Any clipping would invalidate the annotation, so fail rather than silently score.
   for(const l of labels)if(l.box.some(n=>n<0||n>1))throw Error('clipped label '+l.id);
   for(const r of regions)if(r.box.some(n=>n<0||n>1))throw Error('clipped region '+r.id);
   return {regions,labels};
 });
 const png=await page.screenshot({animations:'disabled',caret:'hide'});
 await writeFile(path.join(output,c.id+'.png'),png);
 manifest.cases.push({id:c.id,split:c.split,kind:c.kind,width:c.width,height:c.height,font_size:c.size,theme:c.pi%2?'dark':'light',sha256:hash(png),...truth});
 await context.close();
}
}finally{await browser.close();}
await writeFile(path.join(output,'manifest.json'),JSON.stringify(manifest,null,2)+'\n');
console.log('Rendered',manifest.cases.length,'screenshots',manifest.browser);
