import collections,hashlib,json,pathlib,subprocess,time
import cv2,numpy as np
from PIL import Image
from blindsight import extract,measure_color_palette,measure_color_runs,measure_color_connectivity
P=pathlib.Path
protocol=json.loads(P("protocol.json").read_text())
def dump(x):return json.dumps(x,separators=(",",":"),sort_keys=True)
def hexcode(v):return "#%02x%02x%02x"%tuple(v)
def hist(a,k):
    c=collections.Counter(map(tuple,a.reshape(-1,3).tolist()))
    rank=sorted(c.items(),key=lambda t:(-t[1],t[0]))[:k]
    return {"colors":[{"color":hexcode(v),"pixels":n} for v,n in rank],"distinct_colors":len(c),"omitted_colors":len(c)-len(rank),"omitted_pixels":a.shape[0]*a.shape[1]-sum(n for _,n in rank)}
def oracle_run(a,col,d):
    v=tuple(bytes.fromhex(col[1:]));s,e=d["span"];i=d["index"]
    line=a[i,s:e] if d["axis"]=="rows" else a[s:e,i]
    runs=[]
    for j,pix in enumerate(line.tolist(),s):
        if tuple(pix)==v:
            if runs and runs[-1][1]==j:runs[-1][1]+=1
            else:runs.append([j,j+1])
    return {"index":i,"matched_pixels":sum(b-a for a,b in runs),"run_count":len(runs),"runs":runs if len(runs)<=128 else [],"runs_complete":len(runs)<=128}
def oracle_connect(a,col,points):
    v=tuple(bytes.fromhex(col[1:]));mask=np.all(a==v,axis=2);H,W=mask.shape;groups={};seed=[];seen={}
    for x,y in points:
        if not mask[y,x]:
            seed.append({"point":[x,y],"matches_color":False,"group":None});continue
        if (x,y) not in seen:
            g=len(groups)+1; q=collections.deque([(x,y)]);seen[(x,y)]=g;n=0;b=[x,y,x+1,y+1]
            while q:
                u,vv=q.popleft();n+=1;b=[min(b[0],u),min(b[1],vv),max(b[2],u+1),max(b[3],vv+1)]
                for dy,dx in ((-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)):
                    i,j=u+dx,vv+dy
                    if 0<=i<W and 0<=j<H and mask[j,i] and (i,j) not in seen:seen[(i,j)]=g;q.append((i,j))
            groups[g]={"group":g,"matched_pixels":n,"box_pixels":b}
        seed.append({"point":[x,y],"matches_color":True,"group":seen[x,y]})
    return {"seeds":seed,"groups":list(groups.values())}
rasters={}
for name,val in protocol["rasters"].items():
 path=P("rasters")/(name+".png");assert hashlib.sha256(path.read_bytes()).hexdigest()==val["sha256"]
 a=cv2.imread(str(path),cv2.IMREAD_UNCHANGED);assert a.ndim==3 and a.shape[2]==3
 a=a[:,:,::-1].copy();assert a.tobytes()==subprocess.check_output(["magick",str(path),"-alpha","off","-depth","8","rgb:-"])
 rasters[name]=a
records=[]
for d in protocol["cases"]:
 name=d["source"];path=P("rasters")/(name+".png");a=rasters[name];h,w=a.shape[:2];box=d.get("box",[0,0,w,h]);x,y,X,Y=box
 crop=[(x+1e-6)/w,(y+1e-6)/h,(X-1e-6)/w,(Y-1e-6)/h] if "box" in d else None
 p=measure_color_palette(path,limit=4,crop=crop)
 assert p["status"]=="measured" and p.get("region",{}).get("box_pixels",box)==box
 dp=hist(a[y:Y,x:X],4);assert {z:p[z] for z in dp}==dp
 col=dp["colors"][0]["color"];k=d["kind"];answer=None;raw={"palette":p};e={"palette":dp}
 if k=="run":
  rr=measure_color_runs(path,col,axis=d["axis"],positions=[d["index"]],span=d["span"]);s=oracle_run(a,col,d)
  assert rr["strips"]==[s];raw["run"]=rr;e["run"]=s
  answer={"color":col,"pixels":s["matched_pixels"],"runs":s["run_count"]}
 elif k in ("connect","semantic"):
  rr=measure_color_connectivity(path,col,points=d["points"]);s=oracle_connect(a,col,d["points"]);assert rr["seeds"]==s["seeds"] and rr["groups"]==s["groups"];raw["connect"]=rr;e["connect"]=s
  if k=="connect":
   u,v=s["seeds"][:2];answer={"color":col,"relation":"nonmatching" if not u["matches_color"] or not v["matches_color"] else "same" if u["group"]==v["group"] else "different"}
 elif k=="palette":answer={"color":col,"pixels":dp["colors"][0]["pixels"],"distinct":dp["distinct_colors"]}
 else:assert dp["omitted_colors"]>0
 records.append({"question":d,"answer":answer,"status":"answer" if answer is not None else "abstain","raw":raw,"oracle":e})
 print(d["id"],k,answer,flush=True)
P("receipts.json").write_text(json.dumps(records,indent=2)+"\n")
