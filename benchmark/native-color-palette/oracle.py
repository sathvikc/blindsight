"""Independent RGB byte Counter with exact native color and tie/tail accounting."""
from collections import Counter
from pathlib import Path
from PIL import Image
import cv2,hashlib,json,subprocess

f=json.loads(Path("freeze.json").read_text());out={"freeze_sha256":hashlib.sha256(Path("freeze.json").read_bytes()).hexdigest(),"rgb_sha256":{},"plans":{}}
cache={}
def decode(source):
    path="rasters/"+source+".png";meta=f["rasters"][path];w,h=meta["size"]
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==meta["sha256"]
    if source in ("alpha","key"):
        # Controlled file's actual alpha bytes, independent integer source-over white.
        im=Image.open(path);rgba=im.convert("RGBA")
        data=rgba.tobytes()
        cv=cv2.imread(path,cv2.IMREAD_UNCHANGED)
        assert cv.shape==(h,w,4) and cv[:,:,[2,1,0,3]].tobytes()==data
        rgb=bytes((data[i+k]*data[i+3]+255*(255-data[i+3])+127)//255 for i in range(0,len(data),4) for k in range(3))
    else:
        rgb=subprocess.check_output(["magick",path,"-alpha","off","-depth","8","rgb:-"])
        cv=cv2.imread(path,cv2.IMREAD_UNCHANGED)
        assert cv.shape==(h,w,3) and cv[:,:,::-1].tobytes()==rgb
    assert len(rgb)==w*h*3
    out["rgb_sha256"][source]=hashlib.sha256(rgb).hexdigest()
    return w,h,rgb
def histogram(w,h,data,box):
    x,y,X,Y=box
    rgb=b"".join(data[(j*w+x)*3:(j*w+X)*3] for j in range(y,Y))
    return Counter(zip(rgb[0::3],rgb[1::3],rgb[2::3]))
def hexcolor(c):return "#%02x%02x%02x"%c
def result(hist,plan):
    total=sum(hist.values());chosen=sorted(hist.items(),key=lambda kv:(-kv[1],kv[0]))[:plan["limit"]]
    listed=sum(n for c,n in chosen);digest=hashlib.sha256()
    for c,n in sorted(hist.items()):digest.update(bytes(c)+n.to_bytes(4,"big"))
    return {"measured_pixels":total,"distinct_colors":len(hist),"colors":[{"color":hexcolor(c),"pixels":n} for c,n in chosen],
            "omitted_colors":len(hist)-len(chosen),"omitted_pixels":total-listed,
            "histogram_digest":digest.hexdigest(),
            "targets":{c:hist[tuple(bytes.fromhex(c[1:]))] for c in plan["targets"]}}
if __name__=="__main__":
    for p in f["plans"]:
        name=p["source"]
        if name not in cache:cache[name]=decode(name)
        r=result(histogram(*cache[name],p["box"]),p);out["plans"][p["id"]]=r
        print(p["id"],r["distinct_colors"],r["measured_pixels"]-r["omitted_pixels"],"/",r["measured_pixels"],"targets",sum(v>0 for v in r["targets"].values()),flush=True)
    Path("oracle.json").write_text(json.dumps(out,separators=(",",":"))+"\n")
