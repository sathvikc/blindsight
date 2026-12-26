"""Independent sandboxed WebCodecs APNG frames rendered on white, before matching."""
from __future__ import annotations
import base64,hashlib,json,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
HERE=Path(__file__).resolve().parent
RAW,CONTROLS,CHROME=map(lambda x:Path(x).resolve(),sys.argv[1:4])
manifest=json.loads((HERE/"freeze.json").read_text())
rows=[]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=str(CHROME),headless=True,chromium_sandbox=True,
        args=["--disable-background-networking","--disable-sync","--no-first-run"])
    page=browser.new_page()
    # Local file origin is secure for WebCodecs; no outside requests.
    page.route("**/*",lambda route: route.continue_() if route.request.url.startswith("file:") else route.abort())
    page.goto((CONTROLS/"poster.png").as_uri())
    for record in manifest["real"]+manifest["controls"]:
        path=(RAW if record["kind"]=="published" else CONTROLS)/(record["id"]+".png")
        data=base64.b64encode(path.read_bytes()).decode()
        poster=int(record["metadata"]["poster"])
        index=[v["index"]-poster for v in record["cases"]]
        try:
            answer=page.evaluate('''async ({data,index})=>{
             const d=new ImageDecoder({data:Uint8Array.from(atob(data),c=>c.charCodeAt(0)),type:"image/png",preferAnimation:true,colorSpaceConversion:"none"});
             await d.tracks.ready;const t=d.tracks.selectedTrack;const count=t.frameCount;const frames=[];
             for(const i of index){ const f=(await d.decode({frameIndex:i,completeFramesOnly:true})).image;
             const c=new OffscreenCanvas(f.displayWidth,f.displayHeight);const ctx=c.getContext("2d");
             ctx.fillStyle="white";ctx.fillRect(0,0,c.width,c.height);ctx.drawImage(f,0,0);
             const rgba=ctx.getImageData(0,0,c.width,c.height).data;const rgb=new Uint8Array(c.width*c.height*3);
             for(let j=0,k=0;j<rgba.length;j+=4){rgb[k++]=rgba[j];rgb[k++]=rgba[j+1];rgb[k++]=rgba[j+2];}
             const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",rgb)),b=>b.toString(16).padStart(2,"0")).join("");
             frames.push({animation_index:i,size:[c.width,c.height],white_rgb:hash,duration_us:f.duration});f.close();}
             d.close();return {count,frames};}''',{"data":data,"index":index})
            rows.append({"id":record["id"],"status":"decoded",**answer})
        except Exception as e:rows.append({"id":record["id"],"status":"refused","error":str(e)[:500]})
        print(record["id"],rows[-1]["status"],flush=True)
    version=browser.version;browser.close()
out=HERE/"browser-reference.json"
result={"browser":version,"sandbox":True,"freeze_sha256":hashlib.sha256((HERE/"freeze.json").read_bytes()).hexdigest(),"records":rows}
text=json.dumps(result,indent=2)+"\n"
if out.exists():assert out.read_text()==text
else:out.write_text(text)
