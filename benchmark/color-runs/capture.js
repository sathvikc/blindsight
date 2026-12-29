const fs=require('fs');
const {chromium}=require('playwright');
const source=(name)=>fs.readFileSync(`inputs/${name}`,'utf8');
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME_PATH,headless:true,args:['--no-sandbox']});
  const specs={energy:[1000,750],temperature:[768,576],line:[715,630],circuit:[1200,527]};
  for(const [name,[width,height]] of Object.entries(specs)){
    const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:1,javaScriptEnabled:false});
    await page.route('**/*',r=>r.request().url()==='https://fixture.invalid/source.svg'?r.fulfill({body:source(name+'.svg'),contentType:'image/svg+xml'}):r.abort());
    await page.goto('https://fixture.invalid/source.svg');
    const vector=await page.evaluate(({width,height})=>{
      const svg=document.documentElement;
      const original=[svg.width.baseVal.value,svg.height.baseVal.value];
      if(!svg.hasAttribute('viewBox'))svg.setAttribute('viewBox',`0 0 ${original[0]} ${original[1]}`);
      svg.setAttribute('width',width);svg.setAttribute('height',height);
      const view=Array.from(document.querySelectorAll('path,line,polyline,polygon,rect,circle,ellipse')).flatMap((e,i)=>{
        const s=getComputedStyle(e),r=e.getBoundingClientRect();
        if(s.display==='none'||s.visibility==='hidden'||(r.width===0&&r.height===0)||!e.getScreenCTM())return [];
        const matrix=e.getScreenCTM();
        return [{index:i,id:e.id||null,tag:e.tagName,stroke:s.stroke,strokeWidth:s.strokeWidth,fill:s.fill,opacity:s.opacity,box:[r.left,r.top,r.right,r.bottom],matrix:[matrix.a,matrix.b,matrix.c,matrix.d,matrix.e,matrix.f],pathLength:typeof e.getTotalLength==='function'?e.getTotalLength():null}];
      });
      return {original,viewBox:svg.getAttribute('viewBox'),viewport:[width,height],elements:view};
    },{width,height});
    await page.screenshot({path:`rasters/${name}.png`});fs.writeFileSync(`${name}-vector.json`,JSON.stringify(vector,null,2));await page.close();
  }
  const page=await browser.newPage({viewport:{width:1000,height:800},deviceScaleFactor:1,javaScriptEnabled:false,colorScheme:'light'});
  await page.route('**/*',r=>r.request().url()==='https://fixture.invalid/table.html'?r.fulfill({body:source('bulma-table.html'),contentType:'text/html'}):r.abort());
  await page.goto('https://fixture.invalid/table.html');
  const tables={bulma:await page.locator('table.table.is-bordered').first().evaluate(e=>e.outerHTML),
                'bulma-full':await page.locator('table.table').first().evaluate(e=>e.outerHTML)};
  for(const [name,table] of Object.entries(tables)){
    await page.setContent(`<!doctype html><html><head><style>${source('bulma.min.css')}</style><style>body{margin:20px}</style></head><body>${table}</body></html>`);
    const oracle=await page.locator('table').evaluate(e=>{
      const t=e.getBoundingClientRect(); const cells=Array.from(e.querySelectorAll('td,th')).map(c=>{const r=c.getBoundingClientRect(),s=getComputedStyle(c);return {box:[r.left-t.left,r.top-t.top,r.right-t.left,r.bottom-t.top],color:s.borderTopColor,width:s.borderTopWidth,style:s.borderTopStyle,bottomColor:s.borderBottomColor,bottomWidth:s.borderBottomWidth,bottomStyle:s.borderBottomStyle};});return {box:[t.left,t.top,t.right,t.bottom],cells};
    });
    await page.locator('table').screenshot({path:`rasters/${name}.png`});fs.writeFileSync(`${name}-vector.json`,JSON.stringify(oracle,null,2));
  }
  await browser.close();
})();
