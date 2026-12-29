// Synthetic post-review counterexample; freeze authored DOM geometry before OCR.
const fs=require('fs');
const crypto=require('crypto');
const {chromium}=require('playwright');
const path=require('path');
const d=__dirname;
const sha=(p)=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
(async()=>{
  const browser=await chromium.launch({executablePath:process.argv[2],headless:true,args:['--no-sandbox']});
  const page=await browser.newPage({viewport:{width:420,height:120},deviceScaleFactor:1,javaScriptEnabled:false});
  await page.route('**/*',route=>route.abort());
  await page.setContent(fs.readFileSync(path.join(d,'close-labels.html'),'utf8'));
  const labels=await page.locator('button').evaluateAll(buttons=>buttons.map(b=>{const r=b.getBoundingClientRect();return {tag:b.tagName,text:b.textContent,box:[r.left,r.top,r.right,r.bottom]};}));
  const image=path.join(d,'close-labels.png');await page.screenshot({path:image});
  fs.writeFileSync(path.join(d,'close-labels-freeze.json'),JSON.stringify({source_sha256:sha(path.join(d,'close-labels.html')),image_sha256:sha(image),size:[420,120],query:'Alpha Beta',max_gap_ratio:1,authored_labels:labels},null,2)+'\n');
  await browser.close();
})();
