import json,time,hashlib
from pathlib import Path
import cv2,numpy as np
from PIL import Image
from blindsight import measure_color_regions_batch
cv2.setNumThreads(1)
F=json.load(open('freeze.json'));T=F['thresholds']
def hist(a):
 return [[lo,hi,int(((a>=lo)&(a<hi)).sum()),int(a[(a>=lo)&(a<hi)].sum(dtype=np.int64))] for lo,hi in zip(T,T[1:]+[4000001])]
def bfs(m):
 pts=set(zip(*np.nonzero(m)));out=[]
 while pts:
  y,x=pts.pop();q=[(y,x)];x0=x1=x;y0=y1=y;s=0
  while q:
   y,x=q.pop();s+=1;x0=min(x0,x);x1=max(x1,x);y0=min(y0,y);y1=max(y1,y)
   for dy in [-1,0,1]:
    for dx in [-1,0,1]:
     z=(y+dy,x+dx)
     if z in pts:pts.remove(z);q.append(z)
  out.append([int(x0),int(y0),int(x1+1),int(y1+1),s])
 return sorted(out,key=lambda r:(-r[4],r[1],r[0],r[3],r[2]))
rows=[]
for p in F['plans']:
 f=p['source_file'];assert hashlib.sha256(Path(f).read_bytes()).hexdigest()==p['sha256'];t=time.perf_counter()
 with Image.open(f) as im: rgba=np.asarray(im.convert('RGBA'),dtype=np.uint16)
 a=rgba[:,:,3,None];rgb=((rgba[:,:,:3]*a+255*(255-a)+127)//255).astype('uint8')
 mask=np.all(rgb==[int(p['color'][i:i+2],16) for i in (1,3,5)],axis=2).astype('uint8');n,_,s,_=cv2.connectedComponentsWithStats(mask,connectivity=8);s=s[1:];a=s[:,4]
 h=hist(a);ix=np.lexsort((s[:,0]+s[:,2],s[:,1]+s[:,3],s[:,0],s[:,1],-a))[:8]
 top=[[int(x),int(y),int(x+w),int(y+h),int(v)] for x,y,w,h,v in s[ix]];dt=time.perf_counter()-t
 if p['id']=='fragmented-max':assert n-1==1000000 and np.all(a==1) and top==[[x,0,x+1,1,1] for x in range(0,16,2)]
 elif p['id']=='solid-max':assert n-1==1 and top==[[0,0,2000,2000,4000000]]
 else:
  o=bfs(mask);assert len(o)==n-1 and o[:8]==top and hist(np.array([r[4] for r in o],dtype=int))==h,p['id']
 t=time.perf_counter();rr=[];calls=0
 stride=min(8,8000000//(p['size'][0]*p['size'][1]))
 for i in range(0,len(T),stride):
  rr+=measure_color_regions_batch(f,[{'color':p['color'],'min_pixels':z} for z in T[i:i+stride]])['results'];calls+=1
 bt=time.perf_counter()-t
 for r,lo in zip(rr,T):
  assert r['matched_pixels']==int(mask.sum()) and r['components']==n-1 and r['eligible_components']==int((a>=lo).sum()),(p['id'],lo,r)
  if r['regions_complete']:
   assert sorted([v['box_pixels']+[v['pixels']] for v in r['regions']])==sorted([[int(x),int(y),int(x+w),int(y+h),int(v)] for x,y,w,h,v in s if v>=lo])
 counts=[r['eligible_components'] for r in rr];assert [u-v for u,v in zip(counts,counts[1:]+[0])]==[v[2] for v in h]
 recovered=[v[1]-v[0]==1 or v[2]==0 for v in h]
 for i,r in enumerate(rr):
  if r['regions_complete']:recovered[i:]=[True]*(len(h)-i);break
 if recovered.count(False)==1:recovered=[True]*len(h)
 top_known=any(r['regions_complete'] and r['eligible_components']>=min(8,n-1) for r in rr)
 compact={'components':n-1,'matching_pixels':int(mask.sum()),'bins':h,'largest':top}
 row=dict(id=p['id'],**compact,baseline_counts=counts,baseline_complete=[r['regions_complete'] for r in rr],baseline_bins_pixel_sums_recoverable=sum(recovered),baseline_top8_recoverable=top_known,baseline_requests=calls,baseline_json_bytes=len(json.dumps(rr,separators=(',',':'))),compact_bytes=len(json.dumps(compact,separators=(',',':'))),direct_seconds=dt,baseline_seconds=bt)
 rows.append(row);print(p['id'],n-1,'bins',sum(recovered),'top8',top_known,'calls',calls,'bytes',row['baseline_json_bytes'],'->',row['compact_bytes'],'ms',round(dt*1000),round(bt*1000),flush=True);Path('results.json').write_text(json.dumps(rows,indent=2)+'\n')
