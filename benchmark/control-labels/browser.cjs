// Offline controlled screenshot generator. DOM information is used for truth only.
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright-core');
const fs=require('node:fs');const path=require('node:path');
const output=process.argv[2], chrome=process.env.CHROME_BIN;
if(!output||!chrome)throw Error('Specify output and CHROME_BIN');
const cases=[
 {id:'browser-native',kind:'checkbox',style:'native',labels:['Send summaries','Show new files','Retain drafts','Arrange folders','Use local storage','Include archives']},
 {id:'browser-outline',kind:'checkbox',style:'outline',labels:['Export details','Show history','Save templates','Group results','Keep originals','Include notes']},
 {id:'browser-radio',kind:'radio',style:'outline',labels:['Daily summary','Weekly summary','Monthly summary','Quarterly summary','Annual summary']},
 {id:'browser-columns',kind:'checkbox',style:'outline',cols:2,labels:['Read access','Print pages','Copy records','Edit title','Clear filters','Save layout','Sort records','Show count']},
 {id:'browser-dense',kind:'checkbox',style:'native',dense:true,labels:['Small entries','Compact rows','Wrap labels','Show counts','Keep notes','Use tabs']},
 {id:'browser-dark',kind:'radio',style:'native',dark:true,labels:['Dark appearance','Light appearance','System appearance','High contrast','Reduced motion']},
 {id:'browser-left',kind:'checkbox',style:'outline',left:true,negative:true,labels:['Label on left','Another left label','Third left label','Fourth left label','Fifth left label']},
 {id:'browser-decoration',kind:'checkbox',style:'outline',decoration:true,negative:true,labels:['','','','','']},
 {id:'browser-table',kind:'checkbox',style:'outline',table:true,negative:true,labels:['Group one','Group two','Group three','Group four','Group five']}
];
(async()=>{const b=await chromium.launch({executablePath:chrome,chromiumSandbox:true});const rows=[];
try {for(const c of cases){const page=await b.newPage({viewport:{width:900,height:600},deviceScaleFactor:1});
await page.route('**/*',r=>r.abort());
const controls=c.labels.map((t,i)=>{const inp=c.decoration?'<span class="decor"></span>':`<input type="${c.kind}" name="choice${c.kind==='radio'?'':i}" ${c.kind==='radio'?i===2?'checked':'':i%2===1?'checked':''}>`;
return `<label class="row">${c.left?`<span class="label">${t}</span>${inp}`:inp+`<span class="label">${t}</span>`}${c.table?'<i>Yes</i><i>No</i>':''}</label>`}).join('');
const html=`<!doctype html><meta charset="utf-8"><style>body{margin:0;padding:36px;font:24px 'DejaVu Sans',sans-serif;color:#111;background:#fff}main{display:grid;grid-template-columns:${c.cols?'1fr 1fr':'1fr'};column-gap:50px;width:${c.cols?'820':'800'}px}h1{font-size:30px;margin:0 0 24px}.row{display:flex;gap:16px;align-items:center;height:${c.dense?25:66}px;font-size:${c.dense?14:24}px;justify-content:flex-start}input{margin:0;width:${c.dense?13:26}px;height:${c.dense?13:26}px;flex:none}.outline input,.decor{appearance:none;box-sizing:border-box;border:2px solid #111;border-radius:${c.kind==='radio'?'50%':'0'};width:26px;height:26px;position:relative;background:#fff;margin:0;flex:none}.outline input:checked:after{content:'';position:absolute;inset:6px;background:#111;border-radius:${c.kind==='radio'?'50%':'0'}}.row i{font-style:normal;border:1px solid #444;padding:4px}.table .row{display:grid;grid-template-columns:300px 180px 80px 80px;border-bottom:1px solid}.table input{margin-left:260px}${c.dark?'body{background:#181a1d;color:#eee;color-scheme:dark}':''}</style><h1>Preferences</h1><main class="${c.style} ${c.table?'table':''}">${controls}</main>`;
await page.setContent(html);await page.evaluate(()=>document.fonts.ready);
const truth=await page.locator('.row').evaluateAll(els=>els.map(el=>{const input=el.querySelector('input'),mark=input||el.querySelector('.decor'),label=el.querySelector('.label');const rect=(a)=>{const r=a.getBoundingClientRect();return [r.x,r.y,r.x+r.width,r.y+r.height]};return {box:rect(mark),label_box:rect(label),text:label.textContent,state:input&&input.checked?'marked':'empty',kind:input&&input.type==='radio'?'circle':'square'}}));
const file=path.join(output,c.id+'.png');await page.screenshot({path:file,animations:'disabled'});rows.push({id:c.id,negative:!!c.negative,truth});await page.close();}
}finally{await b.close()};fs.writeFileSync(path.join(output,'browser-truth.json'),JSON.stringify(rows,null,2)+'\n');})().catch(e=>{console.error(e);process.exit(1)});
