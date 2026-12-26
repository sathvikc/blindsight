const fs=require('node:fs');
const path=require('node:path');
const crypto=require('node:crypto');
const [raw,out,pw,chrome]=process.argv.slice(2);
const {chromium}=require(path.resolve(pw));
const sources=JSON.parse(fs.readFileSync(path.join(raw,'acquired.json')));
const sha=f=>crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const targets={
 bootstrap:[['cart','.list-group.mb-3',0],['field','.needs-validation > .row.g-3 > .col-12',0]],
 pico:[['form','#preview form',0],['table','#tables table',0]],
 python:[['basic','#basic-use .highlight',1],['pure','#pure-paths .highlight',2]],
 furo:[['variables','#light-css-variables-dark-css-variables .highlight',0],['sidebar','#sidebar-hide-name',0]],
 mdbook:[['list','main > ul',0],['paragraph','main > p',1]],
 material:[['paragraph','.md-content__inner p',1],['code','.md-content__inner .highlight',0]],
 graphviz:[['cluster-a','g.cluster',0],['cluster-b','g.cluster',1]],
};
const manifest={browser:null,width:1200,height:780,devicePixelRatio:1,sources,cases:[]};
const options=[['light','light','none',0],['dark','dark','none',0],['shift','dark','shift',0],
 ['forced','dark','forced',0],['missing','dark','missing',0],['clipped','dark','clipped',0],
 ['reflow','dark','reflow',0]];
function verify(f,item){if(sha(f)!==item.sha256)throw Error('source changed '+f)}
function svgPage(row){
 const file=path.join(raw,row.svg.file);verify(file,row.svg);
 const svg=fs.readFileSync(file,'utf8').replace(/^[\s\S]*?(<svg\b)/,'$1');
 return '<!doctype html><html><meta charset="utf-8"><style>html,body{margin:0;background:white;color:black}body{min-height:1100px;padding:80px;box-sizing:border-box}svg{display:block;width:400px;height:auto} @media(prefers-color-scheme:dark){html,body{background:#171b22;color:#eee}g.graph>polygon{fill:#171b22}g.cluster polygon{fill:#29364b;stroke:#9abce8}g.node ellipse,g.node polygon,g.node path{fill:#253246;stroke:#ccd9eb}g.edge path{stroke:#d9e2f1}g.edge polygon{fill:#d9e2f1;stroke:#d9e2f1}svg text{fill:#f2f4f8}} @media(forced-colors:active){svg{forced-color-adjust:auto}}</style>'+svg+'</html>';
}
(async()=>{
 fs.mkdirSync(out,{recursive:true});
 const browser=await chromium.launch({executablePath:path.resolve(chrome),chromiumSandbox:true});
 manifest.browser=browser.version();manifest.browserSha256=sha(chrome);
 manifest.playwright=require(path.resolve(pw,'package.json')).version;
 try {
 for(const row of sources){
  const html=path.join(raw,row.html.file);verify(html,row.html);
  const allowed=new Map([[row.url,{file:html,type:'text/html; charset=UTF-8'}]]);
  for(const item of row.css){const f=path.join(raw,item.file);verify(f,item);allowed.set(item.url,{file:f,type:'text/css; charset=UTF-8'});}
  for(const [target,selector,index] of targets[row.id]){
   let lightScroll=0;
   for(const [variant,theme,kind] of options){
    const ctx=await browser.newContext({viewport:{width:kind==='reflow'?960:1200,height:780},deviceScaleFactor:1,colorScheme:theme,forcedColors:kind==='forced'?'active':'none',javaScriptEnabled:false});
    const page=await ctx.newPage();
    await page.route('**/*',route=>{
     const url=route.request().url(), hit=allowed.get(url);
     if(hit)return route.fulfill({status:200,contentType:hit.type,body:fs.readFileSync(hit.file)});
     return route.abort();
    });
    if(row.theme==='graphviz')await page.setContent(svgPage(row));else await page.goto(row.url,{waitUntil:'load'});
    // Native stylesheet theme controls. Only explicit selector state is
    // changed, not source page script execution.
    await page.evaluate(({theme,method,kind})=>{
     const root=document.documentElement,b=document.body;
     if(method==='bootstrap')root.setAttribute('data-bs-theme',theme);
     if(method==='pico')root.setAttribute('data-theme',theme);
     if(method==='furo')b.setAttribute('data-theme',theme);
     if(method==='mdbook'){root.classList.remove('light','rust','coal','navy','ayu');root.classList.add(theme==='light'?'light':'navy');}
     if(method==='material'){b.setAttribute('data-md-color-scheme',theme==='light'?'default':'slate');}
     const st=document.createElement('style');st.textContent='*,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}';document.head.appendChild(st);
     if(kind==='reflow')root.style.fontSize='125%';
    },{theme,method:row.theme,kind});
    await page.evaluate(()=>document.fonts.ready);
    const loc=page.locator(selector).nth(index);
    if(await loc.count()!==1)throw Error(row.id+' '+selector+' '+index);
    if(variant==='light'){
     await loc.evaluate(e=>e.scrollIntoView({block:'center',inline:'nearest'}));
     lightScroll=await page.evaluate(()=>window.scrollY);
    }else{
     await page.evaluate(y=>window.scrollTo(0,y),lightScroll);
    }
    if(kind==='shift'){
     // Actual scroll if possible; if an early region has no scroll room,
     // use a controlled layout shift rather than fabricating a screenshot.
     await page.evaluate(y=>window.scrollTo(0,y+47),lightScroll);
     if(await page.evaluate(()=>window.scrollY)===lightScroll){
      await loc.evaluate(e=>{e.style.transform='translate(17px,29px)';});
     }
    }
    if(kind==='missing')await loc.evaluate(e=>e.style.visibility='hidden');
    if(kind==='clipped')await loc.evaluate(e=>e.style.clipPath='inset(0 0 0 65%)');
    if(kind==='reflow')await loc.evaluate(e=>e.scrollIntoView({block:'center',inline:'nearest'}));
    const geom=await loc.evaluate(e=>{
      const r=e.getBoundingClientRect(),s=getComputedStyle(e),b=getComputedStyle(document.body);
      return {box:[Math.floor(r.left),Math.floor(r.top),Math.ceil(r.right),Math.ceil(r.bottom)],
       rect:{left:r.left,top:r.top,right:r.right,bottom:r.bottom,width:r.width,height:r.height},
       color:s.color,background:s.backgroundColor,bodyBackground:b.backgroundColor,
       visibility:s.visibility,font:s.fontFamily,fontSize:s.fontSize,scroll:[scrollX,scrollY],
       viewport:[innerWidth,innerHeight]};
    });
    const file=row.id+'-'+target+'-'+variant+'.png',f=path.join(out,file);
    await page.screenshot({path:f,animations:'disabled',caret:'hide'});
    const valid=geom.box[0]>=0&&geom.box[1]>=0&&geom.box[2]<=geom.viewport[0]&&geom.box[3]<=geom.viewport[1]&&geom.box[2]-geom.box[0]>=16&&geom.box[3]-geom.box[1]>=16;
    manifest.cases.push({source:row.id,target,selector,index,variant,theme,kind,file,sha256:sha(f),geometry:geom,valid});
    console.log(row.id,target,variant,geom.box,valid,geom.color,geom.bodyBackground);
    await ctx.close();
   }
  }
 }
 }finally{await browser.close();}
 fs.writeFileSync(path.join(out,'capture.json'),JSON.stringify(manifest,null,2)+'\n');
})().catch(e=>{console.error(e);process.exitCode=1;});
