const fs=require('fs'),path=require('path'),crypto=require('crypto');
const {chromium}=require('playwright');
const root=process.cwd();
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const src={
 ...Object.fromEntries(['default','secondary','warning','inverse','disabled'].map(t=>['https://design-system.service.gov.uk/components/button/'+t+'/',{file:'govuk-'+t+'.html',type:'text/html'}])),
 'https://design-system.service.gov.uk/stylesheets/govuk-frontend-19425e5e83713c223caeea2a404a39b8.min.css':{file:'govuk-main.css',type:'text/css'},
 'https://design-system.service.gov.uk/stylesheets/example-fefc95eb8efde8ae6167db60e417e88d.css':{file:'govuk-example.css',type:'text/css'},
 'https://designsystem.digital.gov/components/button/':{file:'uswds-button.html',type:'text/html'},
 'https://designsystem.digital.gov/assets/css/styles.css':{file:'uswds-main.css',type:'text/css'},
 'https://fixture.invalid/controls':{file:'controls.html',type:'text/html'}
};
const targets=[
 ...['default','secondary','warning','inverse','disabled'].map(t=>({id:'govuk-'+t,source:'https://design-system.service.gov.uk/components/button/'+t+'/',selector:'button.govuk-button',family:'GOV.UK'})),
 ...[
 ['default','button.usa-button:not([class*="--"]):not([disabled]):not([aria-disabled])'],
 ['secondary','button.usa-button--secondary:not([class*="--hover"]):not([class*="--active"]):not(.usa-focus):not([disabled]):not([aria-disabled]):not([class*="--unstyled"])'],
 ['accent-warm','button.usa-button--accent-warm:not([class*="--hover"]):not([class*="--active"]):not(.usa-focus):not([disabled]):not([aria-disabled]):not([class*="--unstyled"])'],
 ['outline-inverse','button.usa-button--outline.usa-button--inverse:not([class*="--hover"]):not([class*="--active"]):not(.usa-focus):not([disabled]):not([aria-disabled]):not([class*="--unstyled"])'],
 ['disabled','button.usa-button[disabled]']
 ].map(([id,sel])=>({id:'uswds-'+id,source:'https://designsystem.digital.gov/components/button/',selector:'#button-preview-content '+sel,family:'USWDS'})),
 ...['tiny','opacity','alpha','gradient','layer','transparent','canvas'].map(id=>({id:'control-'+id,source:'https://fixture.invalid/controls',selector:'#'+id,family:'controlled'}))
];
async function main(){
 const browser=await chromium.launch({executablePath:path.resolve('browser/chrome-headless-shell-linux64/chrome-headless-shell'),headless:true,chromiumSandbox:true,args:['--disable-dev-shm-usage','--disable-background-networking']});
 const context=await browser.newContext({viewport:{width:1000,height:800},deviceScaleFactor:1,javaScriptEnabled:false,serviceWorkers:'block',locale:'en-US',reducedMotion:'reduce'});
 const blocked=new Set();
 await context.route('**/*',async route=>{const hit=src[route.request().url()];if(hit)await route.fulfill({body:fs.readFileSync(hit.file),contentType:hit.type,status:200});else{blocked.add(route.request().url());await route.abort();}});
 const rows=[];
 for(const t of targets){
  const page=await context.newPage();await page.goto(t.source,{waitUntil:'load'});
  const loc=page.locator(t.selector).first();await loc.scrollIntoViewIfNeeded();
  if(t.id==='control-canvas') await loc.evaluate(c=>{let x=c.getContext('2d');x.fillStyle='#eee';x.fillRect(0,0,c.width,c.height);x.fillStyle='#501020';x.font='20px Arial';x.fillText('Canvas text',85,34);});
  await page.evaluate(()=>document.fonts.ready);
  const truth=await loc.evaluate(el=>{
   const chain=[];let p=el;
   for(;p;p=p.parentElement){const s=getComputedStyle(p);chain.push({tag:p.tagName,cssClass:p.className,color:s.color,backgroundColor:s.backgroundColor,backgroundImage:s.backgroundImage,opacity:s.opacity,mixBlendMode:s.mixBlendMode,filter:s.filter,textShadow:s.textShadow,fontFamily:s.fontFamily,fontSize:s.fontSize,fontWeight:s.fontWeight});}
   const canvas=el.tagName==='CANVAS';
   const range=document.createRange();range.selectNodeContents(el);
   const r=canvas?el.getBoundingClientRect():range.getBoundingClientRect();
   const box=[Math.floor(r.left),Math.floor(r.top),Math.ceil(r.right),Math.ceil(r.bottom)];
   return {text:canvas?null:el.textContent.trim(),box,chain,scroll:[window.scrollX,window.scrollY]};
  });
  if(truth.box[0]<0||truth.box[1]<0||truth.box[2]>1000||truth.box[3]>800||truth.box[2]-truth.box[0]<4||truth.box[3]-truth.box[1]<4)throw Error('infeasible '+t.id+' '+truth.box);
  // Entire viewport screenshot, then same geometry with only text paint hidden.
  const visible=await page.screenshot({path:t.id+'.png',animations:'disabled'});
  if(t.id==='control-canvas') await loc.evaluate(c=>{const x=c.getContext('2d');x.fillStyle='#eee';x.fillRect(0,0,c.width,c.height);});
  else await loc.evaluate(el=>el.style.setProperty('color','transparent','important'));
  const hidden=await page.screenshot({path:t.id+'-hidden.png',animations:'disabled'});
  const actualBox=await loc.evaluate(el=>{const r=document.createRange();r.selectNodeContents(el);let x=el.tagName==='CANVAS'?el.getBoundingClientRect():r.getBoundingClientRect();return[Math.floor(x.left),Math.floor(x.top),Math.ceil(x.right),Math.ceil(x.bottom)];});
  if(JSON.stringify(actualBox)!==JSON.stringify(truth.box))throw Error('geometry shift '+t.id);
  rows.push({...t,...truth,visible_sha:sha(visible),hidden_sha:sha(hidden)});
  console.log(t.id,truth.text,truth.box,truth.chain[0].color,truth.chain[0].backgroundColor,truth.chain[0].opacity);
  await page.close();
 }
 fs.writeFileSync('freeze.json',JSON.stringify({browser:browser.version(),viewport:[1000,800],dpr:1,sources:Object.entries(src).map(([url,x])=>({url,...x,sha256:sha(fs.readFileSync(x.file))})),blocked:[...blocked].sort(),targets:rows},null,2)+'\n');
 await browser.close();
}
main().catch(e=>{console.error(e);process.exit(1)});
