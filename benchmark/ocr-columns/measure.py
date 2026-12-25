"""Replay the fixed truth through the unchanged OCR and experimental corridor."""
import hashlib,json,sys
from pathlib import Path
from collections import defaultdict,Counter
import numpy as np
from blindsight import extract
from blindsight.context import load_context
from candidate import detect

HERE=Path(__file__).resolve().parent
def full(a,b,margin=0):
 return a and a[0]>=b[0]-margin and a[1]>=b[1]-margin and a[2]<=b[2]+margin and a[3]<=b[3]+margin

def truth_lane(word,lanes):
 b=word.get("bbox");hits=[i for i,r in enumerate(lanes) if full(b,r)]
 return hits[0] if len(hits)==1 else None

def baseline(words,cut, band=(0.,1.)):
 return {"status":"measured","gutter":[cut,cut],"band":list(band),
         "left":[i for i,w in enumerate(words) if w["bbox"] and w["bbox"][2]<=cut],
         "right":[i for i,w in enumerate(words) if w["bbox"] and w["bbox"][0]>=cut]}

def widest_gap(words):
 intervals=sorted((w["bbox"][0],w["bbox"][2]) for w in words if w.get("within_image") and w["bbox"])
 if not intervals:return {"status":"abstain","reason":"missing"}
 spans=[];l,r=intervals[0]
 for a,b in intervals[1:]:
  if a>r:spans.append((r,a));l,r=a,b
  else:r=max(r,b)
 gaps=[(b-a,a,b) for a,b in spans if a>=.18 and b<=.82 and b-a>=.006]
 if not gaps:return {"status":"abstain","reason":"no_global_gap"}
 _,a,b=max(gaps);result=baseline(words,(a+b)/2);result["gutter"]=[a,b];return result

def score(t,words,result,lines):
 counts={}
 measured=result["status"]=="measured"
 counts["accepted"]=int(measured)
 if t["kind"]!="positive":
  counts["false_accept"]=int(measured and t["kind"]=="negative")
  return counts
 lanes=t["lanes"];truth=[truth_lane(w,lanes) for w in words]
 counts["graded_words"]=sum(v is not None for v in truth)
 counts["ungraded_words"]=len(words)-counts["graded_words"]
 counts["transitions"]=sum(a!=b for a,b in zip([v for v in truth if v is not None],[v for v in truth if v is not None][1:]))
 if not measured:return counts
 band=result["band"];g=result["gutter"]
 truthband=[max(l[1] for l in lanes),min(l[3] for l in lanes)]
 gb=[lanes[0][2],lanes[1][0]]
 correct_gutter=(g[0]>=gb[0]-.005 and g[1]<=gb[1]+.005)
 coverage=max(0.,min(band[1],truthband[1])-max(band[0],truthband[0]))/(truthband[1]-truthband[0])
 graded=[i for i,v in enumerate(truth) if v is not None and words[i]["bbox"][1]>=band[0] and words[i]["bbox"][3]<=band[1]]
 assigned={i:s for s,k in enumerate(("left","right")) for i in result[k]}
 assert len(assigned)==len(result["left"])+len(result["right"])
 correct=sum(assigned.get(i)==truth[i] for i in graded)
 wrong=sum(i in assigned and truth[i]!=assigned[i] for i in graded)
 # Whole-line assignment baseline over identical graded words. A word
 # needs a unique line envelope containing its center, then the full line
 # must lie on the same side of the annotated gutter.
 line_correct=0
 for i in graded:
  b=words[i]["bbox"];cx=(b[0]+b[2])/2;cy=(b[1]+b[3])/2
  found=[l for l in lines if l["x0"]<=cx<=l["x1"] and l["y0"]<=cy<=l["y1"]]
  if len(found)==1:
   l=found[0];side=0 if l["x1"]<=gb[0]+.005 else 1 if l["x0"]>=gb[1]-.005 else None
   if side==truth[i]:line_correct+=1
 counts.update(correct_gutter=int(correct_gutter),band_coverage=round(coverage,4),band_graded=len(graded),correct=correct,wrong=wrong,line_correct=line_correct,
               total_graded_recovered=round(correct/max(1,counts["graded_words"]),4),ungraded_assigned=sum(truth[i] is None for i in assigned),
               success=int(correct_gutter and coverage>=.5 and len(graded)>0 and correct/len(graded)>=.85 and wrong==0))
 return counts

def run(root,output):
 frozen=json.loads((HERE/"freeze.json").read_text()); output=Path(output)
 done={r["file"] for r in map(json.loads,output.read_text().splitlines())} if output.exists() else set()
 with output.open("a") as f:
  for file,t in frozen.items():
   if file in done:continue
   p=root/file;assert hashlib.sha256(p.read_bytes()).hexdigest()==t["sha256"]
   d=extract(str(p),modules=["ocr"],ocr_word_extents=True,ocr_word_limit=2000)
   od=d.get("ocr");data=od.data if od.available else {};words=data.get("word_extents",[]);lines=data.get("line_boxes",[])
   ctx=load_context(str(p));result=detect(ctx.gray,data)
   cases={name:score(t,words,r,lines) for name,r in [("candidate",result),("center",baseline(words,.5)),("global_gap",widest_gap(words))]}
   row=dict(file=file,group=t["group"],kind=t["kind"],recognized=len(words),truncated=data.get("word_boxes_truncated"),reason=result.get("reason"),gutter=result.get("gutter"),band=result.get("band"),scores=cases)
   if t["group"]=="synthetic" and t["kind"]=="positive":
    # Separate oracle geometry check, not OCR performance: draft rectangles
    # directly from Pillow. This is additional evidence, not the release gate.
    oracle=[dict(bbox=b,quad=[[b[0],b[1]],[b[2],b[1]],[b[2],b[3]],[b[0],b[3]]],within_image=True) for _,b in t["oracle_words"]]
    o=detect(ctx.gray,{"word_extents":oracle,"word_boxes_truncated":False})
    row["oracle"]=score(t,oracle,o,[])
   f.write(json.dumps(row,sort_keys=True)+"\n");f.flush();print(file,row["reason"] or row["scores"]["candidate"],flush=True)
 summarize(output)

def summarize(output):
 rows=[json.loads(l) for l in Path(output).read_text().splitlines()];groups=defaultdict(Counter)
 for r in rows:
  for name,s in r["scores"].items():
   g=groups[(r["group"],r["kind"],name)]
   for k,v in s.items():g[k]+=v
   g["pages"]+=1
 for k,v in sorted(groups.items()):
  print(*k,dict(v))
 pos=[r for r in rows if r["kind"]=="positive"];syn=[r for r in pos if r["group"]=="synthetic"];real=[r for r in pos if r["group"].startswith("public")]
 successful=lambda r:r["scores"]["candidate"].get("success",0)
 print("real successes",[r["file"] for r in real if successful(r)])
 print("synthetic successes",[r["file"] for r in syn if successful(r)])
 print("candidate negative accepts",[r["file"] for r in rows if r["scores"]["candidate"].get("false_accept")])
 print("graded real successful pages with line/order benefit",[r["file"] for r in real if successful(r) and (r["scores"]["candidate"]["line_correct"]<r["scores"]["candidate"]["correct"] or r["scores"]["candidate"]["transitions"]>1)])
 if len(rows)<len(json.loads((HERE/"freeze.json").read_text())):print("INCOMPLETE")
if __name__=="__main__":
 if sys.argv[1]=="summary":summarize(Path(sys.argv[2]))
 else:run(Path(sys.argv[1]),Path(sys.argv[2]))
