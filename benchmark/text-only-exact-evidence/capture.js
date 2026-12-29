const fs=require("fs");
const {chromium}=require("playwright");
(async()=>{
const b=await chromium.launch({executablePath:process.env.CHROME_BIN,headless:true,args:["--no-sandbox"]});
const authored={};
for(const [name,w,h] of [["swatches",1280,720],["graph",804,380],["labyrinth",1000,1000],["gradient",800,796]]){
 const page=await b.newPage({viewport:{width:w,height:h},deviceScaleFactor:1,javaScriptEnabled:false});
 const body=fs.readFileSync("inputs/"+name+".svg","utf8");
 await page.route("**/*",r=>r.request().url()==="https://fixture.invalid/source.svg"?r.fulfill({body,contentType:"image/svg+xml"}):r.abort());
 await page.goto("https://fixture.invalid/source.svg");
 const records=await page.evaluate(({w,h})=>{
   const root=document.documentElement;
   if(!root.hasAttribute("viewBox"))root.setAttribute("viewBox",`0 0 ${root.width.baseVal.value} ${root.height.baseVal.value}`);
   root.setAttribute("width",w);root.setAttribute("height",h);
   return [...root.querySelectorAll("rect,path,line,polyline,polygon,circle,ellipse,use")].flatMap((e,i)=>{
     const r=e.getBoundingClientRect(),s=getComputedStyle(e);
     if(!r.width&&!r.height)return [];
     const rec={i,id:e.id||null,tag:e.tagName,fill:s.fill,stroke:s.stroke,opacity:s.opacity,box:[r.left,r.top,r.right,r.bottom]};
     if(typeof e.getTotalLength==="function"&&s.stroke!=="none"){
      const len=e.getTotalLength(),m=e.getScreenCTM();
      rec.points=[.15,.45,.75].map(f=>{const p=e.getPointAtLength(len*f).matrixTransform(m);return [Math.floor(p.x),Math.floor(p.y)];});
     }
     return [rec];
   });
 },{w,h});
 authored[name]={size:[w,h],records};
 await page.screenshot({path:"rasters/"+name+".png"});await page.close();
 console.log(name,records.length)
}
await b.close();fs.writeFileSync("authored.json",JSON.stringify(authored,null,2)+"\n");
})();
