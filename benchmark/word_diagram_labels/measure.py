"""Score geometry, recognized text and actual directed paths independently."""
from pathlib import Path
import collections,hashlib,json,sys
from blindsight import extract
from association import association,picked,groups,controls
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"diagram_labels"))
# Prior line association source, loaded under an independent name.
import importlib.util
spec=importlib.util.spec_from_file_location("prior",Path(__file__).resolve().parent.parent/"diagram_labels"/"association.py")
prior=importlib.util.module_from_spec(spec);spec.loader.exec_module(prior)
def area(b): return max(0,b[2]-b[0])*max(0,b[3]-b[1])
def intersect(a,b):return area([max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])])
def iou(a,b):
 i=intersect(a,b);return i/(area(a)+area(b)-i) if i else 0
def compare(c,key,expected,value):
 if value is None:c[key+"_negative_ok" if expected is None else key+"_miss"]+=1
 elif value==expected:c[key+"_correct"]+=1
 else:c[key+"_wrong"]+=1
def measure(root):
 frozen=json.loads((Path(__file__).resolve().parent/"freeze.json").read_text())
 print("geometry controls",controls());totals={};sources=[]
 for name,t in frozen.items():
  assert hashlib.sha256((root/(name+".png")).read_bytes()).hexdigest()==t["sha256"]
  if "svg_sha256" in t:assert hashlib.sha256((root/(name+".svg")).read_bytes()).hexdigest()==t["svg_sha256"]
  c=collections.Counter();truth=t["boxes"];labels=t["labels"]
  for w in t.get("words",[]):
   c["oracle_positive" if w["node"] is not None else "oracle_negative"]+=1
   for key,center in [("oracle_word",False),("oracle_center",True)]:
    compare(c,key,w["node"],picked(association(w["box"],truth,center)))
  d=extract(str(root/(name+".png")),modules=["ocr","diagram","scoped_diagram"],ocr_word_extents=True)
  od=d.get("ocr");g=d.get("diagram").data; boxes=[n["box"] for n in g["nodes"]];words=od.data["word_extents"] if od.available else []
  c["nodes_annotated"]=len(truth);c["nodes_detected"]=len(boxes)
  mapping={}
  for i,b in enumerate(boxes):
   matches=[(iou(b,q),j) for j,q in enumerate(truth)]
   if matches and max(matches)[0]>=.6:mapping[i]=max(matches)[1]
  inverse={v:k for k,v in mapping.items()};c["nodes_mapped"]=len(inverse)
  lines=prior.associate(g,od.data["line_boxes"]) if od.available else []
  def lab(w):
   b=w["bbox"]
   if not b or area(b)<=0:return None
   candidates=[(intersect(b,r["box"])/area(b),i) for i,r in enumerate(labels) if intersect(b,r["box"])>0]
   if not candidates:return None
   above=[i for overlap,i in candidates if overlap>=.45]
   return above[0] if len(above)==1 else None
  def mp(i):return mapping.get(i,-1) if i is not None else None
  c["recognized_words"]=len(words)
  mapped_by_node=collections.defaultdict(list)
  for i,w in enumerate(words):
   b=w["bbox"];j=lab(w);v=picked(association(b,boxes));vc=picked(association(b,boxes,True))
   if v is not None:mapped_by_node[v].append(w["text"])
   if j is None:
    c["ungraded_words"]+=1
    if v is not None:c["ungraded_associated"]+=1
    continue
   label=labels[j];expected=label["node"]
   # Matching token case exactly within a selected human phrase; no correction.
   if w["text"] not in label["text"].split():
    c["spatial_text_mismatch"]+=1;continue
   c["graded_exact_words"]+=1
   if expected is not None and expected in inverse:
    c["eligible_exact_words"]+=1
    if mp(v)==expected:c["eligible_exact_correct"]+=1
   compare(c,"word",expected,mp(v));compare(c,"center",expected,mp(vc))
   center=[(b[0]+b[2])/2,(b[1]+b[3])/2]
   ls=[r for r in lines if r["box"][0]<=center[0]<=r["box"][2] and r["box"][1]<=center[1]<=r["box"][3]]
   l=ls[0]["candidates"][0] if len(ls)==1 and ls[0]["status"]=="inside" else None
   compare(c,"line",expected,mp(l))
  # Exact contiguous group or sequences across separate lines are not claimed
  # as a whole label. Require every observed in-box token exactly equals the
  # manually transcribed node phrase AND a single contiguous recognized group.
  gg=groups(words,boxes);expected_nodes=collections.defaultdict(list)
  for r in labels:
   if r["node"] is not None:expected_nodes[r["node"]].extend(r["text"].split())
  complete=set()
  for v,original in mapping.items():
   if not expected_nodes[original]:continue
   got=[r for r in gg if r["node"]==v]
   if len(got)==1 and got[0]["words"]==expected_nodes[original] and mapped_by_node[v]==expected_nodes[original]:
    complete.add(v)
  c["complete_exact_nodes"]=len(complete)
  actual_evidence=d.diagram_word_evidence()
  if actual_evidence is not None:
   assert actual_evidence["groups"]==gg
   c["runtime_group_parity"]+=1
  else: assert not words
  for a,b in t["paths"]:
   c["expected_paths"]+=1
   if a not in inverse or b not in inverse:continue
   route=d.diagram_path(inverse[a],inverse[b])
   if route is None:continue
   ids=[inverse[a]]
   for index in route:
    u,v=g["links"][index]["ends"];ids.append(v if u==ids[-1] else u)
   c["observed_paths"]+=1
   if all(i in complete for i in ids):
    c["fully_exact_paths"]+=1
    answer=d.diagram_word_path(expected_nodes[a],expected_nodes[b])
    if answer is not None:
     assert answer["links"]==route
     assert [entry["node"] for entry in answer["nodes"]]==ids
     c["runtime_exact_path_queries"]+=1
  sc=d.get("scoped_diagram")
  c["scoped_graphs"]=len(sc.data["scopes"]) if sc.available else 0
  if name=="synthetic_11":
   assert len(sc.data["scopes"])==1
   frame=sc.data["scopes"][0]["frame"]
   assert d.diagram_word_path(["Load","input"],["Save","output"],frame=frame)["links"]==[0,1]
   c["runtime_scoped_query"]+=1
  if t["group"]=="public" and c["fully_exact_paths"]:sources.append(name)
  print(name,dict(c),"groups",gg)
  totals.setdefault(t["group"],collections.Counter()).update(c)
 print("totals",json.dumps({k:dict(v) for k,v in totals.items()},indent=2,sort_keys=True))
 print("public fully exact path sources",sources)
 s,p=totals["synthetic"],totals["public"]
 gate={"synthetic_oracle_recall":s["oracle_word_correct"]>=.9*s["oracle_positive"],"synthetic_oracle_zero_wrong":s["oracle_word_wrong"]==0,"synthetic_paths":s["fully_exact_paths"]>=4,"synthetic_actual_zero_wrong":s["word_wrong"]==0,"public_paths":p["fully_exact_paths"]>=2 and len(sources)>=2,"public_eligible":p["eligible_exact_correct"]>=.7*p["eligible_exact_words"] and p["eligible_exact_words"]>0,"public_zero_wrong":p["word_wrong"]==0}
 print("gate",gate,"PASS" if all(gate.values()) else "REJECT")
if __name__=="__main__":measure(Path(sys.argv[1]))
