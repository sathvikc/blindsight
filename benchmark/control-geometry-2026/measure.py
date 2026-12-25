"""Score actual installed-package mark detections; no truth enters extraction."""
import argparse, hashlib, json, resource, time
from pathlib import Path
from collections import Counter
import cv2
from blindsight import extract

def xywh(b,w,h):return [b[0]*w,b[1]*h,(b[0]+b[2])*w,(b[1]+b[3])*h]
def iou(a,b):
 v=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]));return v/max(1,(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-v)
def score(c,controls):
 truth=c['truth'];w,h=c['size'];boxes=[xywh(q['box'],w,h) for q in controls];matched={};used=set()
 for overlap,i,j in sorted((iou(b,t['box']),i,j) for i,b in enumerate(boxes) for j,t in enumerate(truth))[::-1]:
  if overlap<.5:break
  if i not in matched and j not in used:matched[i]=(j,overlap);used.add(j)
 rows=[];wrong_state=0;wrong_kind=0;kind_correct=0;exact=0;ambiguous=0;truth_counts=Counter(t['kind']+'-'+t['state'] for t in truth);kind_counts=Counter();exact_counts=Counter()
 for i,q in enumerate(controls):
  row={'mark':i,'truth':None,'iou':None,'kind_ok':False,'state_ok':False}
  if i in matched:
   j,overlap=matched[i];t=truth[j];kind=q['kind']==t['kind'];state=q['state']==t['state'];row.update(truth=j,iou=round(overlap,7),kind_ok=kind,state_ok=state)
   wrong_kind+=not kind;wrong_state+=not state and q['state']!='ambiguous';ambiguous+=q['state']=='ambiguous';kind_correct+=kind;exact+=kind and state
   if kind:kind_counts[t['kind']+'-'+t['state']]+=1
   if kind and state:exact_counts[t['kind']+'-'+t['state']]+=1
  rows.append(row)
 return dict(truth=len(truth),localized=len(matched),kind_correct=kind_correct,exact=exact,wrong_kind=wrong_kind,wrong_state=wrong_state,ambiguous_state=ambiguous,extra=len(controls)-len(matched),truth_counts=truth_counts,kind_counts=kind_counts,exact_counts=exact_counts,rows=rows,missed=sorted(set(range(len(truth)))-used))

def main():
 ap=argparse.ArgumentParser();ap.add_argument('manifest',type=Path);ap.add_argument('cases',type=Path);ap.add_argument('output',type=Path);a=ap.parse_args();cv2.setNumThreads(1)
 with a.output.open('w') as out:
  for c in json.loads(a.manifest.read_text())['cases']:
   p=a.cases/(c['id']+'.png');assert hashlib.sha256(p.read_bytes()).hexdigest()==c['sha256']
   start=time.perf_counter();d=extract(str(p),modules=['control_marks']).get('control_marks');elapsed=time.perf_counter()-start
   data=d.data if d.available else {};result=dict(id=c['id'],source=c['source'],category=c['category'],negative=c['negative'],available=d.available,note=d.note,data=data,score=score(c,data.get('controls',[])),seconds=elapsed,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
   print(c['id'],data.get('status'),data.get('reason',''),result['score']['localized'],result['score']['kind_correct'],result['score']['exact'],'/',len(c['truth']),'wrong',result['score']['wrong_kind'],result['score']['wrong_state'],'extra',result['score']['extra'],round(elapsed,3),flush=True)
   out.write(json.dumps(result)+'\n');out.flush()
if __name__=='__main__':main()
