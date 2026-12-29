const fs=require('fs'),path=require('path'),crypto=require('crypto');
const {chromium}=require('playwright');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
(async()=>{
 const browser=await chromium.launch({executablePath:path.resolve('browser/chrome-headless-shell-linux64/chrome-headless-shell'),headless:true,chromiumSandbox:true,args:['--disable-dev-shm-usage','--disable-background-networking']});
 const context=await browser.newContext({viewport:{width:1000,height:800},deviceScaleFactor:1,javaScriptEnabled:true,serviceWorkers:'block'});
 await context.route('**/*',async r=>r.request().url()==='https://fixture.invalid/canvas'?r.fulfill({contentType:'text/html',body:fs.readFileSync('canvas-control.html')}):r.abort());
 const page=await context.newPage();await page.goto('https://fixture.invalid/canvas',{waitUntil:'load'});
 const loc=page.locator('#canvas');
 await loc.evaluate(c=>{const x=c.getContext('2d');x.fillStyle='#eee';x.fillRect(0,0,c.width,c.height);x.fillStyle='#501020';x.font='20px Arial';x.fillText('Canvas text',85,34);});
 const truth=await loc.evaluate(el=>{const r=el.getBoundingClientRect(),s=getComputedStyle(el);return {box:[Math.floor(r.left),Math.floor(r.top),Math.ceil(r.right),Math.ceil(r.bottom)],dom_color:s.color,dom_background:s.backgroundColor,dom_text:el.textContent};});
 const visible=await page.screenshot({path:'canvas-addendum.png'});
 await loc.evaluate(c=>{const x=c.getContext('2d');x.fillStyle='#eee';x.fillRect(0,0,c.width,c.height);});
 const hidden=await page.screenshot({path:'canvas-addendum-hidden.png'});
 fs.writeFileSync('canvas-addendum-freeze.json',JSON.stringify({source_sha256:sha(fs.readFileSync('canvas-control.html')),browser:browser.version(),viewport:[1000,800],dpr:1,truth,known_control_draw:{text:'Canvas text',fill:'#501020',background:'#eeeeee'},visible_sha256:sha(visible),hidden_sha256:sha(hidden),rule:'DOM element CSS color is not canvas draw fill; rendered color witness with known caller colors only; no text semantic/contrast inference.'},null,2)+'\n');
 await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
