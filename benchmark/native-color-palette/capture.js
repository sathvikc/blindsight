const fs=require("fs");
const {chromium}=require("playwright");
const read=n=>fs.readFileSync("inputs/"+n,"utf8");
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH,headless:true,args:["--no-sandbox"]});
 const all={};
 const makePage=async({width,height,body,type})=>{
   const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:1,colorScheme:"light",javaScriptEnabled:false});
   await page.route("**/*",r=>r.request().url()==="https://fixture.invalid/source"?r.fulfill({body,contentType:type}):r.abort());
   await page.goto("https://fixture.invalid/source");return page;
 };
 for(const family of ["bootstrap","pico"]){
   const page=await makePage({width:1000,height:800,body:read(family+".html"),type:"text/html"});
   let groups;
   if(family==="bootstrap"){
     groups={solid:await page.locator(".bd-example").filter({has:page.locator("button.btn-primary")}).first().evaluate(e=>e.outerHTML),
             outline:await page.locator(".bd-example").filter({has:page.locator("button.btn-outline-primary")}).first().evaluate(e=>e.outerHTML)};
   }else{
     groups={solid:await page.locator('article[aria-label="Button colors example"] .grid').evaluate(e=>e.outerHTML),
             outline:await page.locator('article[aria-label="Buttons outline example"] .grid').evaluate(e=>e.outerHTML)};
   }
   const style=family==="bootstrap"?read("bootstrap.css"):read("pico-main.css")+read("pico-docs.css");
   for(const [variant,html] of Object.entries(groups)){
     const name=family+"-"+variant;
     await page.setContent(`<!doctype html><html data-theme="light" data-bs-theme="light"><head><style>${style}</style><style>body{margin:20px;background:#fff}.study{width:900px}</style></head><body><div class="study">${html}</div></body></html>`);
     const records=await page.locator(".study button").evaluateAll(buttons=>buttons.map((b,i)=>{
       const r=b.getBoundingClientRect(),s=getComputedStyle(b);
       return {i,text:b.textContent.trim(),cssClass:b.className,box:[r.left,r.top,r.right,r.bottom],foreground:s.color,background:s.backgroundColor,
               backgroundImage:s.backgroundImage,border:s.borderTopColor,borderWidth:s.borderTopWidth,opacity:s.opacity};
     }));
     // Clip only the screenshot query later; retain full viewport raster and native DOM geometry.
     all[name]={width:1000,height:800,records,source_markup:html};
     await page.screenshot({path:"rasters/"+name+".png"});
   }
   await page.close();
 }
 for(const [name,width,height] of [["swatches",610,410],["stacked",692,395]]){
   const page=await makePage({width,height,body:read(name+".svg"),type:"image/svg+xml"});
   const rec=await page.evaluate(({name,width,height})=>{
      const svg=document.documentElement;if(!svg.hasAttribute("viewBox"))svg.setAttribute("viewBox",`0 0 ${width} ${height}`);
      svg.setAttribute("width",width);svg.setAttribute("height",height);
      function bounds(e){const r=e.getBoundingClientRect();return [r.left,r.top,r.right,r.bottom]}
      const records=[...svg.querySelectorAll("path,rect")].flatMap((e,i)=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);if(!r.width||!r.height)return [];return [{i,id:e.id||null,cssClass:e.getAttribute("class"),box:bounds(e),fill:s.fill,stroke:s.stroke,opacity:s.opacity}]});
      return {width,height,records,graphs:svg.querySelector("#graphs")?bounds(svg.querySelector("#graphs")):null,
              legend:svg.querySelector("#legend")?bounds(svg.querySelector("#legend")):null};
   },{name,width,height});
   all[name]=rec;await page.screenshot({path:"rasters/"+name+".png"});await page.close();
 }
 await browser.close();
 fs.writeFileSync("authored.json",JSON.stringify(all,null,2)+"\n");
 console.log(Object.fromEntries(Object.entries(all).map(([k,v])=>[k,v.records.length])));
})()
