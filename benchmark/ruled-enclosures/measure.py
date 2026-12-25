"""Actual installed old projected grids and isolated experimental candidate."""
import argparse,json,hashlib,time,resource
from pathlib import Path
import cv2
from blindsight import extract
from blindsight.context import load_context
from blindsight.modules import tables
from candidate import measure,masks,complement

def iou(a,b):
 v=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
 return v/max(1,(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-v)
def score(c,data,spans=False):
 t=c['truth']['cells'];w,h=c['size'];ww,hh=data['working_size']
 pred=[];edges=[]
 for gp in data['groups']:
  start=len(pred)
  pred+=gp['cells']
  edges.extend((start+e['a'],start+e['b'],e['axis']) for e in gp.get('adjacency',[]))
 p=[[x*(w/ww if k%2==0 else h/hh) for k,x in enumerate(r['box_pixels'])] for r in pred]
 pairs={};used=set()
 for v,i,j in sorted((iou(b,q['box_pixels']),i,j) for i,b in enumerate(p) for j,q in enumerate(t))[::-1]:
  if v<.8:break
  if i not in pairs and j not in used:pairs[i]=j;used.add(j)
 nunit=lambda q:q.get('row_span',1)>1 or q.get('col_span',1)>1
 span_correct=span_wrong=span_extra=0;wrong_counts=[]
 for i,r in enumerate(pred):
  j=pairs.get(i)
  if j is None:
   span_extra+=nunit(r)
   continue
  q=t[j]
  if nunit(q) and r.get('row_span',1)==q['row_span'] and r.get('col_span',1)==q['col_span']:span_correct+=1
  if nunit(r) and (r.get('row_span',1)!=q['row_span'] or r.get('col_span',1)!=q['col_span']):
   span_wrong+=1;wrong_counts.append(dict(pred=i,truth=j,observed=[r.get('row_span',1),r.get('col_span',1)],expected=[q['row_span'],q['col_span']]))
 actual_edges={tuple(e) for e in c['truth']['adjacency']}
 reported={(min(pairs[i],pairs[j]),max(pairs[i],pairs[j]),a) for i,j,a in edges if i in pairs and j in pairs}
 return dict(truth=len(t),localized=len(pairs),extra=len(pred)-len(pairs),spans=sum(nunit(q) for q in t),span_correct=span_correct,span_wrong=span_wrong,span_extra=span_extra,span_wrong_details=wrong_counts,adjacency_truth=len(actual_edges),adjacency_correct=len(reported&actual_edges),adjacency_wrong=len(reported-actual_edges),adjacency_unmatched=sum(i not in pairs or j not in pairs for i,j,a in edges),matches=pairs,missed=sorted(set(range(len(t)))-used))
def old(source):
 out=[];wh=[];func=tables._cell_texts
 def capture(ctx,bbox,ys,xs,work_w,work_h):
  wh[:]=[work_w,work_h];out.append(dict(cells=[dict(box_pixels=[x,y,X,Y],row_span=1,col_span=1) for y,Y in zip(ys,ys[1:]) for x,X in zip(xs,xs[1:])]))
  return None
 try:
  tables._cell_texts=capture;result=extract(str(source),modules=['tables']).get('tables')
 finally:tables._cell_texts=func
 return dict(status='observed' if out else 'none',groups=out,working_size=wh or [1,1],actual_table_geometry=result.data)
def simple(ctx):
 h,w=ctx.gray.shape;_,hm,vm=masks(ctx.gray);boxes=complement(hm,vm)
 return dict(status='ambiguous' if boxes is None else 'observed' if boxes else 'none',groups=[dict(cells=[dict(box_pixels=[x-1,y-1,X,Y],row_span=1,col_span=1) for x,y,X,Y in boxes or []])],working_size=[w,h])
def main():
 p=argparse.ArgumentParser();p.add_argument('manifest',type=Path);p.add_argument('cases',type=Path);p.add_argument('output',type=Path);a=p.parse_args();cv2.setNumThreads(1)
 with a.output.open('w') as f:
  for c in json.loads(a.manifest.read_text())['cases']:
   source=a.cases/(c['id']+'.png');assert hashlib.sha256(source.read_bytes()).hexdigest()==c['sha256'];ctx=load_context(str(source),composite_alpha=True)
   row=dict(id=c['id'],category=c['category'],source=c['source'])
   for label,fn in [('old',lambda:old(source)),('simple',lambda:simple(ctx)),('candidate',lambda:measure(ctx))]:
    start=time.perf_counter();d=fn();sc=score(c,d);row[label]=dict(data=d,score=sc,seconds=time.perf_counter()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
   print(c['id'],[(k,row[k]['score']['localized'],row[k]['score']['extra'],row[k]['score']['span_correct'],row[k]['score']['span_wrong'],row[k]['score']['span_extra']) for k in ('old','simple','candidate')],flush=True);f.write(json.dumps(row)+'\n');f.flush()
if __name__=='__main__':main()
