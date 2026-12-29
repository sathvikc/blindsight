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
def desc(path,crop=None):
    de=extract(path,modules=["stats","colors","regions","indexed_color"],crop=crop)
    return {m.name:m.data for m in de.results}
def projection(d,full):
    c=d["colors"];r=full["regions"];i=full["indexed_color"]
    return {"cropColors":[[x["hex"],x["coverage"]] for x in c["dominant"]],"cropAccent":[[x["hex"],x["coverage"]] for x in c["accent"]],"imageRegions":[[x["hex"],x["bbox"],x["area_frac"]] for x in r["regions"][:6]],"indexedPalette":[[x["code"],x["hex"]] for x in i["palette"]],"indexedGrid":i["grid"]}
def palproj(v):return {"colors":v["colors"],"distinct_colors":v["distinct_colors"],"omitted_colors":v["omitted_colors"],"omitted_pixels":v["omitted_pixels"]}
def ask(d,size):
    box=d.get("box",[0,0,*size]);k=d["kind"]; q=f"{d['id']}: source {size[0]}x{size[1]}; palette first exact RGB8 by count (ties RGB ascending) in crop {box}, top {d['limit']}. "
    if k=="run":q+=f"For that color, {d['axis']} index {d['index']} half-open span {d['span']}; answer {{color,pixels,runs}} where runs is count."
    elif k=="connect":q+=f"For that color, eight-connected full-raster seeds {d['points'][:2]}; answer {{color,relation}} (same/different/nonmatching)."
    elif k=="palette":q+="Answer {color,pixels,distinct} for first color and full crop distinct count."
    elif k=="tail":q+="Can exact absence of all unlisted colors be established from the bounded list alone? Answer {absent:true} only if established; otherwise abstain."
    else:q+=f"For palette color, seeds {d['points'][:2]}; does their measured pixel connectivity establish that they are the same real-world object or logical route? Answer {{same_object:true}} only if established; otherwise abstain."
    return q
rasters={};full={}
for name,val in protocol["rasters"].items():
    path=P("rasters")/(name+".png"); assert hashlib.sha256(path.read_bytes()).hexdigest()==val["sha256"]
    a=cv2.imread(str(path),cv2.IMREAD_UNCHANGED)
    assert a.ndim==3 and a.shape[2]==3
    a=a[:,:,::-1].copy()
    second=subprocess.check_output(["magick",str(path),"-alpha","off","-depth","8","rgb:-"])
    assert a.tobytes()==second, name
    rasters[name]=a
    full[name]=desc(path)
records=[];packets={v:[] for v in protocol["conditions"]}
for d in protocol["cases"]:
    name=d["source"];path=P("rasters")/(name+".png");a=rasters[name];h,w=a.shape[:2]
    crop=None;box=d.get("box",[0,0,w,h]);x,y,X,Y=box
    if "box" in d:
        # Choose infinitesimally interior normalized edges to guarantee floor/ceil.
        crop=[(x+1e-6)/w,(y+1e-6)/h,(X-1e-6)/w,(Y-1e-6)/h]
    k=d["kind"];start=time.perf_counter()
    p=measure_color_palette(path,limit=d["limit"],crop=crop);api_time=time.perf_counter()-start;assert p["status"]=="measured"
    assert p.get("region",{}).get("box_pixels",box)==box
    direct=hist(a[y:Y,x:X],d["limit"]);assert palproj(p)==direct,(d["id"],p,direct)
    col=direct["colors"][0]["color"];raw={"palette":p};e={"palette":palproj(p)};direct_out={"palette":direct};steps=1;answer=None
    if k=="run":
        start=time.perf_counter();r=measure_color_runs(path,col,axis=d["axis"],positions=[d["index"]],span=d["span"]);api_time+=time.perf_counter()-start;steps+=1
        s=oracle_run(a,col,d);assert r["strips"]==[s];raw["run"]=r;e["run"]=r["strips"][0];direct_out["run"]=s
        answer={"color":col,"pixels":s["matched_pixels"],"runs":s["run_count"]}
    elif k in ("connect","semantic"):
        start=time.perf_counter();r=measure_color_connectivity(path,col,points=d["points"]);api_time+=time.perf_counter()-start;steps+=1
        s=oracle_connect(a,col,d["points"]);assert r["seeds"]==s["seeds"] and r["groups"]==s["groups"];raw["connect"]=r;e["connect"]={z:r[z] for z in ("seeds","groups")};direct_out["connect"]=s
        if k=="connect":
            u,v=s["seeds"][:2];relation="nonmatching" if not u["matches_color"] or not v["matches_color"] else ("same" if u["group"]==v["group"] else "different")
            answer={"color":col,"relation":relation}
    elif k=="palette":answer={"color":col,"pixels":direct["colors"][0]["pixels"],"distinct":direct["distinct_colors"]}
    elif k=="tail":assert direct["omitted_colors"]>0
    dc=desc(path,crop) if crop else full[name];old=projection(dc,full[name])
    q=ask(d,(w,h)); payloads={"question-only":None,"descriptor":old,"exact":e,"direct":direct_out}
    for mode,payload in payloads.items():
        packet=q+("\nE="+dump(payload) if payload is not None else "")
        assert len(dump(payload).encode())<=8192
        packets[mode].append(packet)
    records.append({"id":d["id"],"question":d,"answer":answer,"status":"answer" if answer is not None else "abstain","native_calls":steps,"native_seconds":api_time,"payload_bytes":{m:len(dump(v).encode()) if v is not None else 0 for m,v in payloads.items()},"exact_raw":raw,"direct":direct_out,"old_crop_full":dc,"old_image_full":full[name]})
    print(d["id"],k,"=",answer,flush=True)
P("oracle-receipts.json").write_text(json.dumps(records,indent=2)+"\n")
for mode,rows in packets.items():P(mode+".txt").write_text("\n".join(rows)+"\n")
print("packet bytes", {m:len(("\n".join(rows)+"\n").encode()) for m,rows in packets.items()})
