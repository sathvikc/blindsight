"""Experimental additive code-value statistic; not a supported runtime API."""
from __future__ import annotations
import argparse,gzip,json,time,resource,math
from pathlib import Path
import cv2
import numpy as np
from blindsight.image_relation import _load_working_image,_locate_loaded
from blindsight.image_changes import _working_matrix,compare_images
HERE=Path(__file__).resolve().parent

def observations(q,r,M):
 h,w=q.shape[:2]; rh,rw=r.shape[:2]
 aligned=cv2.warpAffine(r,M,(w,h),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
 valid=cv2.warpAffine(np.ones((rh,rw),np.uint8),M,(w,h),flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP)
 # Interior excludes interpolation, 5x5 blur and edge uncertainty.
 valid=cv2.erode(valid,np.ones((9,9),np.uint8),borderType=cv2.BORDER_CONSTANT,borderValue=0).astype(bool)
 a=cv2.GaussianBlur(q,(5,5),1).astype(np.float32)
 b=cv2.GaussianBlur(aligned,(5,5),1).astype(np.float32)
 return a,b,valid

def statistic(a,b,valid):
 # Shared baseline and candidate: finite signed RGB code-value estimates from
 # non-clipped observations, not physical irradiance. Prediction allows clip.
 if not valid.any():return {'status':'abstain','reason':'no_checked_interior'},None
 d=[]
 eligible=[]
 for i in range(3):
  mask=valid&(a[:,:,i]>2)&(a[:,:,i]<253)&(b[:,:,i]>2)&(b[:,:,i]<253)
  n=int(mask.sum());eligible.append(n)
  if n<max(128,math.ceil(valid.sum()*.10)):
   return {'status':'abstain','reason':'insufficient_unclipped_channel','unclipped_counts':eligible},None
  d.append(float(np.median(a[:,:,i][mask]-b[:,:,i][mask])))
 residual=np.max(np.abs(a-np.clip(b+np.asarray(d,np.float32),0,255)),axis=2)
 supported=(residual<=5)&valid
 support=float(supported.sum()/valid.sum())
 out={'status':'abstain','delta':d,'checked':int(valid.sum()),'unclipped_counts':eligible,'support_fraction':round(support,7)}
 if max(abs(x) for x in d)<5:out['reason']='below_offset_threshold'
 elif support<.90:out['reason']='global_residual_disagreement'
 else:out['status']='supported'
 return out,supported

def witness(base,supported,valid):
 if base['status']!='supported':return base
 cells=[]
 for ys in np.array_split(np.arange(valid.shape[0]),4):
  for xs in np.array_split(np.arange(valid.shape[1]),4):
   g=np.ix_(ys,xs);n=int(valid[g].sum());k=int(supported[g].sum())
   cells.append({'bounds_px':[int(xs[0]),int(ys[0]),int(xs[-1])+1,int(ys[-1])+1],'checked':n,'support':k})
 result={**base,'cells':cells}
 if any(c['checked']<64 or c['support']<.80*c['checked'] for c in cells):
  result.update(status='abstain',reason='spatial_disagreement')
 return result

def grade(row,answer,loc=None):
 if answer['status']!='supported':return 'miss' if row['kind']=='positive' else 'abstained'
 if row['kind']=='challenge':return 'ungraded_supported'
 if row['kind']!='positive':return 'false'
 good=max(abs(a-b) for a,b in zip(answer['delta'],row['delta']))<=2
 if loc is not None:
  w,h=row['query_size'];rw,rh=row['reference_size'];pts=np.array([[0,0],[w-1,0],[w-1,h-1],[0,h-1]],float)
  truth=np.asarray(row['truth']);norm=np.asarray(loc['query_to_reference'])
  actual=((pts+.5)/[w,h]@norm[:,:2].T+norm[:,2])*[rw,rh]-.5
  expected=pts@truth[:,:2].T+truth[:,2]
  error=float(np.linalg.norm(actual-expected,axis=1).max())
  answer['corner_error_px']=round(error,7)
  good=good and error<=max(4,.005*max(rw,rh))
 return 'correct' if good else 'wrong'

def run(root):
 f=HERE/'manifest.json';m=json.loads(f.read_text());results=[]
 for row in m['cases']:
  qpath=root/'cases'/row['query'];rpath=root/'cases'/row['reference']
  q=_load_working_image(qpath);r=_load_working_image(rpath)
  t=time.perf_counter();loc=_locate_loaded(q,r);tloc=time.perf_counter()-t
  t=time.perf_counter()
  if loc['status']=='mapped':
   M=_working_matrix(loc,q.gray.shape,r.gray.shape);a,b,valid=observations(q.rgb,r.rgb,M);base,support=statistic(a,b,valid);cand=witness(base,support,valid)
  else:base=cand={'status':'abstain','reason':'strict_location:'+loc['reason']}
  ms=time.perf_counter()-t
  direct={'status':'abstain','reason':'unequal_grid'}
  if q.rgb.shape==r.rgb.shape and min(q.gray.shape)>=16:
   a,b,valid=observations(q.rgb,r.rgb,np.array([[1.,0,0],[0,1.,0]]));direct,_=statistic(a,b,valid)
  old=compare_images(qpath,rpath)
  # direct method assumes exactly equal pixel coordinates; no transform oracle.
  ans={'id':row['id'],'family':row['family'],'kind':row['kind'],'variant':row['variant'],'location':loc,'old_comparison_status':old['status'],'old_region_count':old.get('region_count'),'baseline':base,'candidate':cand,'direct':direct,'alignment_seconds':tloc,'measurement_seconds':ms}
  ans['grades']={k:grade(row,v,loc if k!='direct' and loc['status']=='mapped' else None) for k,v in [('baseline',base),('candidate',cand),('direct',direct)]}
  # For same-sized images with nonidentity transforms (not generated positive),
  # direct grades would be insufficient; our direct positives are full identity.
  results.append(ans);print(row['id'],ans['grades'],flush=True)
 return {'results':results,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'versions':m['versions']}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('output',type=Path);a=p.parse_args();out=run(a.root);a.output.write_bytes(gzip.compress(json.dumps(out,sort_keys=True).encode(),mtime=0))
