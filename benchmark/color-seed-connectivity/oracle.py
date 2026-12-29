"""Independent scalar BFS from exact matching seed pixels. No BlindSight or OpenCV labels."""
from array import array
from collections import deque
import hashlib,json,subprocess
from pathlib import Path
import cv2

f=json.loads(Path("freeze.json").read_text());out={"freeze_sha256":hashlib.sha256(Path("freeze.json").read_bytes()).hexdigest(),"rgb_sha256":{},"plans":{}}
cache={}
def decode(source):
    path="rasters/"+source+".png";meta=f["rasters"][path]
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==meta["sha256"]
    w,h=meta["size"];data=subprocess.check_output(["magick",path,"-alpha","off","-depth","8","rgb:-"])
    assert len(data)==w*h*3
    cv=cv2.imread(path,cv2.IMREAD_UNCHANGED)
    assert cv.shape==(h,w,3) and cv[:,:,::-1].tobytes()==data
    out["rgb_sha256"][source]=hashlib.sha256(data).hexdigest()
    return w,h,data
def witness(w,h,rgb,plan):
    c=bytes.fromhex(plan["color"][1:]);tol=plan["tolerance"];N=w*h
    if not tol:
        mask=bytearray(rgb[j:j+3]==c for j in range(0,len(rgb),3))
    else:
        mask=bytearray(all(abs(rgb[j+k]-c[k])<=tol for k in range(3)) for j in range(0,len(rgb),3))
    label=array("I",[0])*N
    assignments=[];groups=[]
    for x,y in plan["points"]:
        i=y*w+x
        if not mask[i]:
            assignments.append({"point":[x,y],"matches_color":False,"group":None})
            continue
        g=label[i]
        if not g:
            g=len(groups)+1;label[i]=g;queue=deque([i])
            pixels=0;left=x;right=x+1;top=y;bottom=y+1
            while queue:
                curr=queue.popleft();cy,cx=divmod(curr,w);pixels+=1
                left=min(left,cx);right=max(right,cx+1);top=min(top,cy);bottom=max(bottom,cy+1)
                for yy in range(max(0,cy-1),min(h,cy+2)):
                    base=yy*w
                    for xx in range(max(0,cx-1),min(w,cx+2)):
                        j=base+xx
                        if mask[j] and not label[j]:
                            label[j]=g;queue.append(j)
            groups.append({"group":g,"matched_pixels":pixels,"box_pixels":[left,top,right,bottom]})
        assignments.append({"point":[x,y],"matches_color":True,"group":g})
    return {"seeds":assignments,"groups":groups}
for p in f["plans"]:
    source=p["source"]
    if source not in cache:cache[source]=decode(source)
    r=witness(*cache[source],p);out["plans"][p["id"]]=r
    print(p["id"],"matches",sum(s["matches_color"] for s in r["seeds"]),"/",len(r["seeds"]),"groups",len(r["groups"]),flush=True)
Path("oracle.json").write_text(json.dumps(out,separators=(",",":"))+"\n")
