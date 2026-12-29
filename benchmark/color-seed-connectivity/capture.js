const fs=require("fs");
const {chromium}=require("playwright");
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROME_PATH,headless:true,args:["--no-sandbox"]});
  const specs={maze:[950,598],mtr:[2000,1600],trace:[1024,683]};
  for(const [name,[width,height]] of Object.entries(specs)){
    const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:1,javaScriptEnabled:false});
    const source=fs.readFileSync("inputs/"+name+".svg","utf8");
    await page.route("**/*",r=>r.request().url()==="https://fixture.invalid/source.svg"?r.fulfill({body:source,contentType:"image/svg+xml"}):r.abort());
    await page.goto("https://fixture.invalid/source.svg");
    let records=await page.evaluate(({name,width,height})=>{
      const root=document.documentElement;root.setAttribute("width",width);root.setAttribute("height",height);
      const elements=[...root.querySelectorAll("path,line,polyline,polygon,rect,circle,ellipse")];
      const pointsForStroke=e=>{
        const M=e.getScreenCTM(),length=e.getTotalLength();
        return [0.15,0.45,0.75].map(f=>{
          const p=e.getPointAtLength(length*f).matrixTransform(M);
          return {fraction:f,point:[Math.floor(p.x),Math.floor(p.y)],exact:[p.x,p.y]};
        });
      };
      const pointsForFill=e=>{
        const M=e.getScreenCTM(),r=e.getBoundingClientRect(),inv=M.inverse();
        // Source geometry only. A point must be well within the authored path
        // at a fixed fractional interior grid, including four +/-2px probes.
        const out=[];
        for(const fy of [.1,.25,.4,.55,.7,.85,.95])for(const fx of [.1,.25,.4,.55,.7,.85,.95]){
          const x=Math.floor(r.left+r.width*fx),y=Math.floor(r.top+r.height*fy);
          if(x<2||y<2||x>=width-2||y>=height-2)continue;
          if([[0,0],[2,0],[-2,0],[0,2],[0,-2]].every(([dx,dy])=>e.isPointInFill(new DOMPoint(x+.5+dx,y+.5+dy).matrixTransform(inv)))){
            out.push({fraction:[fx,fy],point:[x,y]});
          }
        }
        return out.length>3?[out[0],out[Math.floor(out.length/2)],out.at(-1)]:out;
      };
      return elements.flatMap((e,i)=>{
        const s=getComputedStyle(e),r=e.getBoundingClientRect(),m=e.getScreenCTM();
        if(!m||s.display==="none"||s.visibility==="hidden")return [];
        const out={i,id:e.id||null,tag:e.tagName,parent:e.parentElement.id||null,stroke:s.stroke,fill:s.fill,
                   strokeWidth:s.strokeWidth,opacity:s.opacity,fillOpacity:s.fillOpacity,
                   box:[r.left,r.top,r.right,r.bottom],points:[]};
        if(name==="trace"){
          if(e.tagName!=="path"||r.width*r.height<1500||s.fill!=="rgb(0, 0, 0)")return [];
          out.points=pointsForFill(e);
        }else{
          if((name==="maze"&&s.stroke!=="rgb(51, 51, 51)")||
             (name==="mtr"&&!["rgb(232, 42, 42)","rgb(142, 0, 219)","rgb(0, 182, 32)","rgb(0, 161, 122)"].includes(s.stroke)))return [];
          if(!e.getTotalLength||e.getTotalLength()<8)return [];
          out.points=pointsForStroke(e);
        }
        return out.points.length?[out]:[];
      });
    },{name,width,height});
    await page.screenshot({path:"rasters/"+name+".png"});
    fs.writeFileSync(name+"-anchors.json",JSON.stringify(records,null,2)+"\n");
    console.log(name,records.length);
    await page.close();
  }
  await browser.close();
})();
