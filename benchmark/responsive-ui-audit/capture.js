const fs=require('fs'),path=require('path'),crypto=require('crypto');
const {chromium}=require('playwright');
const base=path.resolve('../ui-contrast'),sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const original=JSON.parse(fs.readFileSync(path.join(base,'freeze.json')));
const src=Object.fromEntries(original.sources.filter(s=>s.file==='uswds-button.html'||s.file==='uswds-main.css').map(s=>[s.url,s]));
const cases=[{id:'wide',width:1000},{id:'identical',width:1000},{id:'recolor',width:1000,change:'background-color:#d83933'},{id:'hide-label',width:1000,change:'color:transparent'},{id:'move',width:1000,change:'transform:translateY(-8px)'},{id:'scroll',width:1000,scroll:180},{id:'narrow',width:640}];
(async()=>{
 const browser=await chromium.launch({executablePath:path.join(base,'browser/chrome-headless-shell-linux64/chrome-headless-shell'),headless:true,chromiumSandbox:true,args:['--disable-dev-shm-usage','--disable-background-networking']});
 const rows=[];
 for(const c of cases){
 const context=await browser.newContext({viewport:{width:c.width,height:800},deviceScaleFactor:1,javaScriptEnabled:false,serviceWorkers:'block',locale:'en-US',reducedMotion:'reduce'});
 await context.route('**/*',async route=>{const hit=src[route.request().url()];if(hit){let bytes=fs.readFileSync(path.join(base,hit.file));if(sha(bytes)!==hit.sha256)throw Error('source mismatch');await route.fulfill({body:bytes,contentType:hit.type,status:200});}else await route.abort()});
 const page=await context.newPage();await page.goto('https://designsystem.digital.gov/components/button/',{waitUntil:'load'});const buttons=page.locator('#button-preview-content > button.usa-button');await buttons.first().scrollIntoViewIfNeeded();await page.evaluate(()=>document.fonts.ready);
 if(c.scroll)await page.evaluate(y=>window.scrollTo(0,y),c.scroll);
 if(c.change)await buttons.first().evaluate((el,change)=>{const i=change.indexOf(':');el.style.setProperty(change.slice(0,i),change.slice(i+1),'important')},c.change);
 const truth=await buttons.evaluateAll(els=>els.slice(0,7).map(el=>{const r=el.getBoundingClientRect(),range=document.createRange();range.selectNodeContents(el);const t=range.getBoundingClientRect(),style=getComputedStyle(el);const box=x=>[Math.floor(x.left),Math.floor(x.top),Math.ceil(x.right),Math.ceil(x.bottom)];return{text:el.textContent.trim(),box:box(r),text_box:box(t),color:style.color,background_color:style.backgroundColor}}));
 const state=await page.evaluate(()=>({scroll:[scrollX,scrollY],viewport:[innerWidth,innerHeight]}));const visible=await page.screenshot({path:c.id+'.png',animations:'disabled'});
 rows.push({...c,...state,targets:truth,sha256:sha(visible)});await context.close();
 }
 const expected=original.targets.find(t=>t.id==='uswds-default');if(rows[0].sha256!==expected.visible_sha||rows[0].sha256!==rows[1].sha256)throw Error('baseline mismatch');
 const unrelated=fs.readFileSync(path.join(base,'govuk-default.png'));const other=original.targets.find(t=>t.id==='govuk-default');if(sha(unrelated)!==other.visible_sha)throw Error('negative mismatch');fs.writeFileSync('unrelated.png',unrelated);
 const freeze={protocol:'Public USWDS page baseline and separate identical replay; controlled same-viewport first button recolor, hidden text paint, vertical shift -8px; actual scroll +180, independently rendered width640 and unrelated published GOV.UK screenshot. First seven explicit DOM elements fixed. No BlindSight results consulted. Compare exact same-size direct pixel masks, report salient returned region overlap and location/viewport contract. Different width is not pixel-aligned change localization; evaluate only explicit exact unchanged local patch occurrence and DOM geometry, no semantic mapping claim.',source:expected.source,source_hashes:Object.values(src),browser:browser.version(),viewport_height:800,cases:rows,negative:{id:'unrelated',source:other.source,sha256:sha(unrelated)}};
 fs.writeFileSync('freeze.json',JSON.stringify(freeze,null,2)+'\n');console.log(rows.map(x=>({id:x.id,scroll:x.scroll,boxes:x.targets.map(t=>t.box)})));console.log('freeze',sha(fs.readFileSync('freeze.json')));await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
