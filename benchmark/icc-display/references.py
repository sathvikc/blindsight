"""Reference samples from independent Chrome and ImageMagick, before scoring."""
import base64
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

raw,controls,chrome,output=map(Path,sys.argv[1:5])
freeze_path=Path(__file__).with_name("freeze.json")
freeze=json.loads(freeze_path.read_text())
profile=raw/"srgb-reference.icc"
def sha(b):return hashlib.sha256(b).hexdigest()

def check(row):
    f=(raw if row["directory"]=="source" else controls)/row["file"]
    assert sha(f.read_bytes())==row["sha256"],row["id"];return f
def samples(row):
    pts=[*row["samples"],*[c["xy"] for c in row.get("css_p3_centers",[])]]
    return list(dict.fromkeys(tuple(a) for a in pts))
def magick_ref(f,w,h,pts):
    # No auto-orient: coordinates refer to the encoded JPEG/PNG raster.
    proc=subprocess.run(["magick","-limit","thread","1",str(f),"-intent","Relative",
                         "-profile",str(profile),"-background","white","-alpha","remove","-alpha","off",
                         "-depth","8","rgb:-"],capture_output=True,check=True)
    if len(proc.stdout)!=w*h*3:raise ValueError(f"ImageMagick dimensions/format mismatch {f}")
    ar=np.frombuffer(proc.stdout,dtype=np.uint8).reshape(h,w,3)
    return [ar[y,x].tolist() for x,y in pts],sha(proc.stdout)
SCRIPT="""async ({encoded,mime,pts,w,h,orientation,css})=>{
  let blob=new Blob([Uint8Array.from(atob(encoded),c=>c.charCodeAt(0))],{type:mime});
  let url=URL.createObjectURL(blob);
  try{
    let im=new Image();im.src=url;await im.decode();
    let canvas=document.createElement('canvas');canvas.width=im.naturalWidth;canvas.height=im.naturalHeight;
    let ctx=canvas.getContext('2d',{colorSpace:'srgb',willReadFrequently:true,alpha:false});
    ctx.fillStyle='white';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(im,0,0);
    let data=ctx.getImageData(0,0,canvas.width,canvas.height,{colorSpace:'srgb'}).data;
    let actual=pts.map(([x,y])=>{if(orientation===6){let a=x;x=h-1-y;y=a;}
      let i=4*(y*canvas.width+x);return [data[i],data[i+1],data[i+2]];});
    let square=document.createElement('canvas');square.width=Math.max(1,css.length);square.height=1;
    let c=square.getContext('2d',{colorSpace:'srgb',alpha:false});
    c.fillStyle='white';c.fillRect(0,0,square.width,1);
    css.forEach((s,i)=>{c.fillStyle='color(display-p3 '+s.p3_rgb.map(v=>v/255).join(' ')+' / '+s.alpha/255+')';c.fillRect(i,0,1,1)});
    let d=c.getImageData(0,0,square.width,1,{colorSpace:'srgb'}).data;
    return {size:[canvas.width,canvas.height],samples:actual,css:css.map((s,i)=>[d[4*i],d[4*i+1],d[4*i+2]])};
  }finally{URL.revokeObjectURL(url);}
}"""
out={"freeze_sha256":sha(freeze_path.read_bytes()),"browser_binary_sha256":sha(chrome.read_bytes()),
     "magick_version":subprocess.check_output(["magick","-version"],text=True).strip(),"target_icc_sha256":sha(profile.read_bytes()),"records":[]}
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=str(chrome.resolve()),chromium_sandbox=True)
    out["browser_version"]=browser.version
    page=browser.new_page()
    page.route("**/*",lambda route:route.abort())
    for row in freeze["cases"]:
        if row["kind"] not in {"rgb-matrix","gray","cmyk","alpha","orientation","literal-reference"}:continue
        f=check(row);w,h=row["size"];pts=samples(row)
        im,rawsha=magick_ref(f,w,h,pts)
        mime="image/jpeg" if f.suffix.lower() in (".jpg",".jpeg") else "image/png"
        b=page.evaluate(SCRIPT,{"encoded":base64.b64encode(f.read_bytes()).decode(),"mime":mime,"pts":pts,"w":w,"h":h,
                                "orientation":row["orientation"],"css":row.get("css_p3_centers",[])})
        expected=[h,w] if row["orientation"]==6 else [w,h]
        assert b["size"]==expected,(row["id"],b["size"],expected)
        out["records"].append({"id":row["id"],"sample_coordinates":pts,"browser":b["samples"],
             "browser_size":b["size"],"browser_orientation":row["orientation"],"imagemagick":im,
             "imagemagick_full_raw_sha256":rawsha,"css_reference":b["css"]})
        print(row["id"],len(pts),flush=True)
    browser.close()
data=json.dumps(out,separators=(",",":")).encode()
output.write_bytes(gzip.compress(data,mtime=0));print("reference sha",sha(output.read_bytes()),len(out["records"]))
