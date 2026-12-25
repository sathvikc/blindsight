import fs from 'node:fs/promises';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
const {chromium}=await import(pathToFileURL(process.env.PLAYWRIGHT));
const metadata=JSON.parse(await fs.readFile('assets.json','utf8'));
const sha=b=>createHash('sha256').update(b).digest('hex');
const browser=await chromium.launch({executablePath:process.env.CHROME,headless:true,chromiumSandbox:true});
console.log('browser',browser.version());
const captures=[];const planned=[];
const byKey=new Map();
await fs.mkdir('shots',{recursive:true});
async function runPage(pageInfo,viewport,label,values){
 if(!metadata.assets[pageInfo.url]?.file){console.log('no source',pageInfo.name);return}
 const context=await browser.newContext({viewport,deviceScaleFactor:1,javaScriptEnabled:false,serviceWorkers:'block',colorScheme:'light'});
 const missed=new Set(),loaded=new Set();
 await context.route('**/*',async route=>{
  const url=route.request().url();const a=metadata.assets[url];
  if(a?.file){const data=await fs.readFile(path.join('sources',a.file));if(sha(data)!==a.sha256)throw Error('source hash mismatch');loaded.add(url);await route.fulfill({status:200,body:data,contentType:a.mime})}
  else {missed.add(url);await route.abort()}
 });
 const page=await context.newPage();
 try {
  await page.goto(pageInfo.url,{waitUntil:'load',timeout:30000});
  await page.evaluate(()=>document.fonts.ready);
  const layout=await page.evaluate(()=>({title:document.title,scrollHeight:document.scrollingElement.scrollHeight,viewport:[innerWidth,innerHeight],dpr:devicePixelRatio,bodyLength:document.body?.innerText.length??0}));
  if(layout.bodyLength<300)throw Error('not a usable authored page: '+JSON.stringify(layout));
  console.log(pageInfo.name,label,layout,loaded.size,missed.size);
  const observed=new Set();
  for(const v of values){
   const key=observed.has(v)?String(v)+"-repeat":String(v);observed.add(v);
   await page.evaluate(v=>window.scrollTo({top:v,left:0,behavior:'instant'}),v);
   await page.waitForTimeout(200);
   const state=await page.evaluate(()=>({scrollY:window.scrollY,scrollX:window.scrollX,scrollHeight:document.scrollingElement.scrollHeight,viewport:[innerWidth,innerHeight],dpr:devicePixelRatio,sticky:[...document.querySelectorAll('*')].flatMap(el=>{const p=getComputedStyle(el).position;if(p!=='fixed'&&p!=='sticky')return [];const r=el.getBoundingClientRect();if(r.width<2||r.height<2||r.left>=innerWidth||r.right<=0||r.top>=innerHeight||r.bottom<=0)return [];return [{position:p,tag:el.tagName,box:[Math.round(r.left),Math.round(r.top),Math.round(r.right),Math.round(r.bottom)]}]}).slice(0,50)}));
   if(state.scrollX!==0||state.dpr!==1||state.viewport[0]!==viewport.width||state.viewport[1]!==viewport.height)throw Error('unexpected viewport '+JSON.stringify(state));
   const file=pageInfo.name+'-'+label+'-'+key+'.png';const b=await page.screenshot({path:path.join('shots',file),type:'png',fullPage:false,animations:'disabled',caret:'hide'});
   const record={source:pageInfo.name,category:pageInfo.category,url:pageInfo.url,license:pageInfo.license,viewportLabel:label,requestedY:v,file,sha256:sha(b),...state,title:layout.title,servedAssets:[...loaded].sort(),blockedAssets:[...missed].sort()};
   captures.push(record);byKey.set(pageInfo.name+'-'+label+'-'+key,record);
  }
 }catch(e){console.log('capture error',pageInfo.name,label,e.message)}
 finally{await context.close()}
}
try {
for(const p of metadata.pages){
 await runPage(p,{width:1024,height:720},'desktop',p.name==='python-other'?[0,180]:[0,180,420,650,1000,0]);
 if(p.name!=='python-other')await runPage(p,{width:390,height:720},'mobile',[0,170,410]);
}
// Build explicit pair list from observed capture coordinates, not a matcher.
function pair(id,a,b,kind='real_positive'){
 if(!a||!b)return;
 const sameSource=a.source===b.source&&a.viewportLabel===b.viewportLabel;
 const delta=sameSource?b.scrollY-a.scrollY:null;
 if(kind==='real_positive'&&(!sameSource||Math.abs(delta)<80||Math.abs(delta)>520))return;
 const truth=kind==='real_positive'?{delta,first:[0,Math.max(0,delta),a.viewport[0],Math.min(720,720+delta)],second:[0,Math.max(0,-delta),a.viewport[0],Math.min(720,720-delta)]}:null;
 planned.push({id,family:a.source.startsWith('bootstrap-')?'bootstrap':a.source,category:a.category,kind,first:a.file,second:b.file,first_sha:a.sha256,second_sha:b.sha256,actual_delta:delta,truth});
}
for(const p of metadata.pages.filter(p=>p.name!=='python-other')){
 const D=v=>byKey.get(p.name+'-desktop-'+v),M=v=>byKey.get(p.name+'-mobile-'+v);
 for(const [a,b] of [[0,180],[180,420],[420,0],[420,650]])pair(p.name+'-desk-'+a+'-'+b,D(a),D(b));
 for(const [a,b] of [[0,170],[170,410]])pair(p.name+'-mobile-'+a+'-'+b,M(a),M(b));
 if(D(0)&&D(1000)&&Math.abs(D(1000).scrollY-D(0).scrollY)>=720)pair(p.name+'-no-overlap',D(0),D(1000),'negative_no_overlap');
}
// Exact same observation repeated: cannot establish actual page identity or movement.
for(const p of ['python','bootstrap-dash','rust']){const a=byKey.get(p+'-desktop-0'),b=byKey.get(p+'-desktop-0-repeat');pair(p+'-identical',a,b,'identical')}
for(const [a,b] of [['python','python-other'],['bootstrap-dash','bootstrap-other'],['sqlite','uswds'],['rust','django']]){
 pair('different-'+a+'-'+b,byKey.get(a+'-desktop-0'),byKey.get(b+'-desktop-0'),'negative_other_page');
}
await fs.writeFile('captures.json',JSON.stringify({browser:browser.version(),sandbox:true,jsEnabled:false,captures,pairs:planned},null,2)+'\n');
console.log('captures',captures.length,'pairs',planned.length);
}finally{await browser.close()}
