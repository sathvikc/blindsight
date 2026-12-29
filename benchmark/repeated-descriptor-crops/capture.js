const fs=require('fs'),path=require('path'),crypto=require('crypto');
const {chromium}=require('playwright');
const base=path.resolve('../ui-contrast'),sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const original=JSON.parse(fs.readFileSync(path.join(base,'freeze.json')));
const src=Object.fromEntries(original.sources.filter(s=>s.file==='uswds-button.html'||s.file==='uswds-main.css').map(s=>[s.url,s]));
(async()=>{
 const browser=await chromium.launch({executablePath:path.join(base,'browser/chrome-headless-shell-linux64/chrome-headless-shell'),headless:true,chromiumSandbox:true,args:['--disable-dev-shm-usage','--disable-background-networking']});
 const context=await browser.newContext({viewport:{width:1000,height:800},deviceScaleFactor:1,javaScriptEnabled:false,serviceWorkers:'block',locale:'en-US',reducedMotion:'reduce'});
 await context.route('**/*',async route=>{const hit=src[route.request().url()];if(hit){let bytes=fs.readFileSync(path.join(base,hit.file));if(sha(bytes)!==hit.sha256)throw Error('source mismatch');await route.fulfill({body:bytes,contentType:hit.type,status:200});}else await route.abort()});
 const page=await context.newPage();await page.goto('https://designsystem.digital.gov/components/button/',{waitUntil:'load'});await page.locator('#button-preview-content button.usa-button').first().scrollIntoViewIfNeeded();await page.evaluate(()=>document.fonts.ready);
 const visible=await page.screenshot({path:'ui.png',animations:'disabled'});const expected=original.targets.find(t=>t.id==='uswds-default');if(sha(visible)!==expected.visible_sha)throw Error('snapshot mismatch '+sha(visible));
 const buttons=await page.locator('#button-preview-content > button.usa-button').evaluateAll(els=>els.slice(0,7).map(el=>{const r=el.getBoundingClientRect();return {text:el.textContent.trim(),box:[Math.floor(r.left),Math.floor(r.top),Math.ceil(r.right),Math.ceil(r.bottom)]}}));
 fs.writeFileSync('ui-truth.json',JSON.stringify({source:expected.source,source_hashes:Object.values(src),browser:browser.version(),raster_sha256:sha(visible),size:[1000,800],targets:buttons},null,2)+'\n');console.log(buttons);await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
