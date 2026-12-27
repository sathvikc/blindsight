const fs=require('fs'),path=require('path'),crypto=require('crypto');
const {chromium}=require('playwright');
const [src,out]=process.argv.slice(2).map(p=>path.resolve(p));
const sha=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const sites=[
 {id:'gov',url:'https://design-system.service.gov.uk/components/tag/multiple-tags/index.html', rights:'https://design-system.service.gov.uk/components/',css:['https://design-system.service.gov.uk/stylesheets/govuk-frontend-19425e5e83713c223caeea2a404a39b8.min.css','https://design-system.service.gov.uk/stylesheets/example-fefc95eb8efde8ae6167db60e417e88d.css'],target:[1,3]},
 {id:'nhs',url:'https://service-manual.nhs.uk/design-example/components/tag/multiple',rights:'https://service-manual.nhs.uk/terms-and-conditions',css:['https://service-manual.nhs.uk/stylesheets/nhsuk-frontend.9b8b6de.min.css','https://service-manual.nhs.uk/stylesheets/preview.e659bda.min.css'],target:[1,4]}
];
(async()=>{
 fs.mkdirSync(out,{recursive:true});
 const browser=await chromium.launch({executablePath:path.resolve(process.env.QA_CHROME),chromiumSandbox:true});
 const manifest={browser:browser.version(),playwright:require('playwright/package.json').version,sites:[],captures:[]};
 try {
 for(const site of sites) {
  const files=[site.id+'-example.html',site.id+'-frontend.css',site.id+'-preview.css'];
  manifest.sites.push({...site,files:files.map((f,i)=>({file:f,url:[site.url,...site.css][i],sha256:sha(path.join(src,f))}))});
  const resources=new Map([site.url,...site.css].map((u,i)=>[u,files[i]]));
  for (const variant of ['master','recolor-1','hide-1','recolor-2','hide-2','reflow']) {
   const ctx=await browser.newContext({viewport:{width:variant==='reflow'?540:760,height:580},deviceScaleFactor:1,javaScriptEnabled:false});
   const page=await ctx.newPage();
   await page.route('**/*',r=>{const f=resources.get(r.request().url());return f?r.fulfill({status:200,contentType:f.endsWith('.html')?'text/html':'text/css',body:fs.readFileSync(path.join(src,f))}):r.abort();});
   await page.goto(site.url);
   // Neutral data instead of publisher example names; component markup and classes unchanged.
   await page.evaluate(({variant,target})=>{
     [...document.querySelectorAll('tbody tr')].forEach((tr,i)=>tr.cells[0].textContent='Example record '+String(i+1).padStart(2,'0')+' / R'+(83+37*i));
     if(variant!=='master'&&variant!=='reflow'){
       const n=target[variant.endsWith('1')?0:1],tag=document.querySelectorAll('tbody strong')[n];
       if(variant.startsWith('hide'))tag.style.visibility='hidden';
       else tag.style.backgroundColor='rgb(222, 71, 113)';
     }
   },{variant,target:site.target});
   await page.evaluate(()=>document.fonts.ready);
   const tags=await page.locator('tbody strong').evaluateAll(es=>es.map(e=>{
     const r=e.getBoundingClientRect(),s=getComputedStyle(e);
     return {box:[Math.floor(r.left),Math.floor(r.top),Math.ceil(r.right),Math.ceil(r.bottom)],background:s.backgroundColor,visibility:s.visibility};
   }));
   const file=site.id+'-'+variant+'.png';
   await page.screenshot({path:path.join(out,file),animations:'disabled',caret:'hide'});
   manifest.captures.push({site:site.id,variant,file,sha256:sha(path.join(out,file)),size:[variant==='reflow'?540:760,580],tags});
   await ctx.close();
  }
 }
 }finally{await browser.close()}
 fs.writeFileSync(path.join(out,'capture.json'),JSON.stringify(manifest,null,2)+'\n');
})().catch(e=>{console.error(e);process.exitCode=1});
