"""Existing APIs and independent exact-anchor/CCL comparator; no product change."""
from pathlib import Path
import hashlib,json,sys,time,tempfile
import cv2,numpy as np
from PIL import Image
from blindsight import compare_images,map_region,measure_region_retention,measure_color_regions
cv2.setNumThreads(1)
root=Path(sys.argv[1]);out=Path(sys.argv[2]);M=json.loads((root/'frozen.json').read_text())
def read(file,sha):
 p=root/file;assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
 return np.asarray(Image.open(p).convert('RGB'))
def anchor(q,r):
 h,w=q.shape[:2];H,W=r.shape[:2];a=q[:,:w//2]
 if h>H or w>W:return None,'query_extent'
 changes=np.count_nonzero(np.any(a[:,1:]!=a[:,:-1],axis=2),axis=1)
 y=int(np.argmax(changes))
 if changes[y]<16:return None,'flat_anchor'
 needle=a[y].tobytes();found=[];n=0
 for yy in range(y,H-h+y+1):
  line=r[yy].tobytes();start=0
  while (pos:=line.find(needle,start))>=0:
   start=pos+1
   if pos%3:continue
   x=pos//3;top=yy-y
   if x+w>W:continue
   n+=1
   if n>2048:return None,'candidate_cap'
   if np.array_equal(a,r[top:top+h,x:x+a.shape[1]]):
    found.append([x,top])
    if len(found)>1:return None,'duplicate_anchor'
 return (found[0],None) if found else (None,'no_exact_anchor')
def local_box(b,offset,q):
 x,y=offset;X,Y,U,V=b;box=[X-x,Y-y,U-x,V-y]
 h,w=q.shape[:2]
 if box[0]<0 or box[1]<0 or box[2]>w or box[3]>h:return None
 return box
def inspect(q,box,color):
 x,y,X,Y=box;rgb=tuple(int(color[i:i+2],16) for i in (1,3,5))
 mask=np.all(q[y:Y,x:X]==rgb,axis=2)
 n,_,stats,_=cv2.connectedComponentsWithStats(mask.astype(np.uint8),connectivity=8)
 regs=[]
 for L,T,W,H,pixels in stats[1:]:regs.append({'box_pixels':[int(L),int(T),int(L+W),int(T+H)],'pixels':int(pixels)})
 regs.sort(key=lambda r:(r['box_pixels'][1],r['box_pixels'][0],r['box_pixels'][3],r['box_pixels'][2],r['pixels']))
 return {'matched_pixels':int(mask.sum()),'components':n-1,'regions':regs}
def run(c):
 qp,rp=root/c['query'],root/c['reference']
 t=time.perf_counter();q=read(c['query'],c['query_sha256']);r=read(c['reference'],c['reference_sha256']);off,reason=anchor(q,r)
 b=local_box(c['master_box'],off,q) if off else None
 independent=inspect(q,b,c['color']) if b else None
 baseline_ms=(time.perf_counter()-t)*1000
 t=time.perf_counter();comp=compare_images(qp,rp);loc=comp['location'];H,W=r.shape[:2]
 bnorm=[v/d for v,d in zip(c['master_box'],[W,H,W,H])]
 retention=measure_region_retention(comp,bnorm);mapping=map_region(comp,bnorm,direction='reference_to_query')
 result=None;cand_reason=None;err=None;difference=None
 if comp['status']!='compared':cand_reason='comparison_abstain'
 elif off is None:cand_reason=reason
 elif b is None:cand_reason='region_not_fully_retained'
 elif retention['status']!='fully_retained':cand_reason='retention_'+retention['status']
 elif mapping['status']!='mapped':cand_reason='map_abstain'
 else:
  h,w=q.shape[:2];pts=np.array([[0,0],[1,0],[1,1],[0,1]],dtype=float);m=np.asarray(loc['query_to_reference']);fit=(pts@m[:,:2].T+m[:,2])*[W,H];known=pts*[w,h]+off
  err=float(np.max(np.abs(fit-known)))
  if err>0.5:cand_reason='not_integer_translation'
  else:
   x,y,X,Y=b
   with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/'crop.png';Image.fromarray(q[y:Y,x:X]).save(path)
    result=measure_color_regions(path,c['color'])
   difference=mapping['target_box_pixels']!=b
   assert {'matched_pixels':result['matched_pixels'],'components':result['components'],'regions':[{'box_pixels':z['box_pixels'],'pixels':z['pixels']} for z in result['regions']]}==independent
 candidate_ms=(time.perf_counter()-t)*1000+baseline_ms # includes shared independent anchor+decode as conservative complete end-to-end
 allcolor=measure_color_regions(qp,c['color'])
 if independent is not None:assert independent['matched_pixels']==c['expected_count'],c['id']
 assert result is None or result['matched_pixels']==c['expected_count']
 return {'id':c['id'],'kind':c['kind'],'site':c['site'],'expected_count':c['expected_count'],'master_count':c['master_count'],'anchor_offset':off,'anchor_reason':reason,'query_box':b,'baseline':independent,'candidate_reason':cand_reason,'candidate':result,'comparison':comp,'retention':retention,'mapping':mapping,'checked_corner_error_px':err,'estimated_enclosure_differs':difference,'whole_query_color_count':allcolor['matched_pixels'],'baseline_ms':baseline_ms,'candidate_ms':candidate_ms}
rows=[]
for c in M['cases']:
 row=run(c);rows.append(row);print(c['id'],row['anchor_reason'],row['candidate_reason'],row['expected_count'],flush=True)
out.write_text(json.dumps({'manifest_sha256':hashlib.sha256((root/'frozen.json').read_bytes()).hexdigest(),'rows':rows},indent=2)+'\n')
