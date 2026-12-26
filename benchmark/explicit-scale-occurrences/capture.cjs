// Requires an existing Playwright install and Chrome for Testing headless shell.
// Usage: node capture.cjs RAW OUTPUT PLAYWRIGHT_MODULE CHROME
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const [raw, out, pw, chrome] = process.argv.slice(2);
const {chromium} = require(path.resolve(pw));
const sources = JSON.parse(fs.readFileSync(path.join(__dirname,'sources.json')));
const sizes = [24,40,72,104];
const sha = (f)=>crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const asset = (row, key) => path.join(raw, row.id+'-'+key+path.extname(row[key]));
const data = (file) => 'data:'+(file.endsWith('.svg')?'image/svg+xml':'image/png')+';base64,'+fs.readFileSync(file).toString('base64');
const manifest={sources:[],cases:[],sizes,viewport:[640,420],devicePixelRatio:1};
const base = '<style>html,body{margin:0;width:100%;height:100%;background:#fff;}img{display:block;position:absolute;box-sizing:border-box;} .card{position:absolute;border:1px solid #e5e7eb;border-radius:10px;background:#fff;box-sizing:border-box;} p{position:absolute;font:14px Arial;color:#333;margin:0}</style>';
const layout = base + '<div class="card" style="left:12px;top:12px;width:616px;height:164px"></div><div class="card" style="left:12px;top:184px;width:616px;height:224px"></div><p style="left:25px;top:150px">Library assets</p><p style="left:25px;top:385px">Variant preview</p>';
const positive = [
 ['target',30,30,24,'truth',''],['target',88,35,40,'truth',''],
 ['target',160,42,72,'truth',''],['target',270,27,104,'truth',''],
 ['target',430,35,40,'truth',''],['distractor',535,45,72,'negative',''],
 ['target',38,215,72,'negative','opacity:.65'],
 ['target',166,215,72,'negative','transform:rotate(25deg)'],
 ['target',290,215,72,'negative','clip-path:inset(0 35% 0 0)'],
 ['target',425,215,58,'unsupported','']
];
const negative = [
 ['distractor',30,30,24,'negative',''],['distractor',88,35,40,'negative',''],
 ['distractor',160,42,72,'negative',''],['distractor',270,27,104,'negative',''],
 ['target',38,215,72,'negative','opacity:.55'],
 ['target',166,215,72,'negative','transform:rotate(25deg)'],
 ['target',290,215,72,'negative','clip-path:inset(0 35% 0 0)'],
 ['target',425,215,72,'negative','background:#d0d0d0']
];
function img(url,x,y,s,kind,css){return '<img data-kind="'+kind+'" src="'+url+'" style="left:'+x+'px;top:'+y+'px;width:'+s+'px;height:'+s+'px;'+css+'">';}
(async()=>{
 fs.mkdirSync(out,{recursive:true});
 const browser=await chromium.launch({executablePath:path.resolve(chrome), chromiumSandbox:true});
 try {
  manifest.browser=browser.version(); manifest.browserSha256=sha(chrome);
  manifest.playwright=require(path.resolve(pw,'package.json')).version;
  const page=await browser.newPage({viewport:{width:640,height:420},deviceScaleFactor:1});
  await page.route('**/*',r=>r.abort()); // all input data is embedded.
  async function set(html) {
   await page.setContent(html);
   await page.evaluate(()=>Promise.all([...document.images].map(i=>i.decode())));
  }
  for(const row of sources) {
   let s={...row,files:{}};
   for(const k of ['target','distractor','license_path']){
    const file=k==='license_path'?path.join(raw,row.id+'-license_path.txt'):asset(row,k);
    s.files[k]={sha256:sha(file),bytes:fs.statSync(file).size};
   }
   manifest.sources.push(s);
   const urls={target:data(asset(row,'target')),distractor:data(asset(row,'distractor'))};
   s.templates={};
   for(const n of sizes){
    await set(base+img(urls.target,0,0,n,'template',''));
    const name=row.id+'-template-'+n+'.png', f=path.join(out,name);
    await page.screenshot({path:f,clip:{x:0,y:0,width:n,height:n}});
    s.templates[n]={file:name,sha256:sha(f)};
   }
   for(const [id, placements] of [['positive',positive],['negative',negative]]){
    await set(layout+placements.map(([a,x,y,n,k,css])=>img(urls[a],x,y,n,k,css)).join(''));
    const actual=await page.evaluate(()=>[...document.images].map(i=>({kind:i.dataset.kind,box:[i.offsetLeft,i.offsetTop,i.offsetLeft+i.offsetWidth,i.offsetTop+i.offsetHeight],visibleRect:JSON.parse(JSON.stringify(i.getBoundingClientRect().toJSON()))})));
    for(let i=0;i<placements.length;i++){
     const [a,x,y,n,k,css]=placements[i], b=actual[i];
     if(JSON.stringify(b.box)!==JSON.stringify([x,y,x+n,y+n])||b.kind!==k)throw Error('DOM truth changed');
     b.asset=a;b.css=css;
    }
    for(const ext of id==='positive'?['png','jpg']:['png']){
     const name=row.id+'-'+id+'.'+ext, f=path.join(out,name);
     await page.screenshot({path:f,type:ext==='png'?'png':'jpeg',...(ext==='jpg'?{quality:92}:{})});
     manifest.cases.push({id:row.id+'-'+id+'-'+ext,source:row.id,reference:name,sha256:sha(f),format:ext,kind:id,placements:actual});
    }
   }
  }
  for(let i=0;i<sources.length;i++){
   const a=sources[i], b=sources[(i+1)%sources.length];
   const ref=manifest.cases.find(c=>c.id===b.id+'-positive-png');
   manifest.cases.push({id:a.id+'-cross-'+b.id,source:a.id,reference:ref.reference,sha256:ref.sha256,format:'png',kind:'cross',placements:[]});
  }
 } finally {await browser.close();}
 fs.writeFileSync(path.join(out,'browser-freeze.json'),JSON.stringify(manifest,null,2)+'\n');
})().catch(e=>{console.error(e);process.exitCode=1;});
