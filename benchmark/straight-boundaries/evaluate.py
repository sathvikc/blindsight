"""Frozen experimental benchmark, not a library API."""
import json,math,time,sys,resource
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
HERE=Path(__file__).parent
R=8
def frame(im,query):
 a,b=np.asarray(query,dtype=float);v=b-a;length=float(np.linalg.norm(v));u=v/length;n=np.array([-u[1],u[0]])
 t=np.linspace(0,1,int(np.ceil(length/2))+1);centers=a+t[:,None]*v
 offsets=np.arange(-R-2,R+2.01,.25)
 def sample(delta):
  coords=centers[:,None,:]+(offsets[None,:,None]+delta)*n
  return cv2.remap(im,coords[:,:,0].astype('float32'),coords[:,:,1].astype('float32'),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
 field=sample(1.5)-sample(-1.5)
 return a,b,u,n,length,t,offsets,field
def witness(f, aa,bb):
 a,b,u,n,length,t,offsets,field=f
 if max(abs(aa),abs(bb))>R or abs(math.degrees(math.atan2(bb-aa,length)))>15:return None
 pos=aa+(bb-aa)*t
 vals=np.array([np.interp(p,offsets,row) for p,row in zip(pos,field)])
 signs=[vals>=12,vals<=-12]
 best=max(signs,key=np.count_nonzero); count=int(best.sum())
 runs=np.diff(np.flatnonzero(np.r_[True,best,True]))-1
 if count < .85*len(t) or max(runs,default=0)>max(3,.05*len(t)):return None
 return (count,float(np.minimum(abs(vals[best]),100).sum()))
def grid(f):
 candidates=[]
 for aa in range(-R,R+1):
  for bb in range(-R,R+1):
   score=witness(f,aa,bb)
   if score:candidates.append((score,aa,bb))
 return sorted(candidates,reverse=True)
def competing(candidates,a,b):
 return any((aa-a>2.5 and bb-b>2.5) or (aa-a<-2.5 and bb-b<-2.5) for _,aa,bb in candidates)
def measured(f,aa,bb):
 a,b,u,n,*_=f
 return [list(a+aa*n),list(b+bb*n)]
def candidate(f):
 fits=grid(f)
 if not fits:return {'status':'unsupported'}
 (count,contrast),a,b=fits[0]
 if competing(fits,a,b):return {'status':'ambiguous','eligible':len(fits)}
 return {'status':'measured','points':measured(f,a,b),'support':count,'eligible':len(fits)}
def robust(f):
 a,b,u,n,length,t,offsets,field=f
 ok=abs(offsets)<=R
 f2=field[:,ok];offs=offsets[ok]
 p=np.sum(np.max(f2,axis=1)>=12)>=np.sum(np.min(f2,axis=1)<=-12)
 vals=f2 if p else -f2
 y=offs[np.argmax(vals,axis=1)]
 valid=np.max(vals,axis=1)>=12
 if valid.sum()<2:return {'status':'unsupported'}
 coef=np.polyfit(t[valid],y[valid],1)
 residual=np.abs(y-np.polyval(coef,t))
 keep=valid & (residual<=np.quantile(residual[valid],.8))
 if keep.sum()<2:return {'status':'unsupported'}
 coef=np.polyfit(t[keep],y[keep],1)
 aa,bb=coef[1],coef.sum()
 if not witness(f,aa,bb):return {'status':'unsupported'}
 if competing(grid(f),aa,bb):return {'status':'ambiguous'}
 return {'status':'measured','points':measured(f,aa,bb)}
def lsd(im,f):
 a,b,u,n,length,*_=f
 low=np.maximum(0,np.floor(np.min([a,b],axis=0)-R-3)).astype(int)
 high=np.minimum([im.shape[1],im.shape[0]],np.ceil(np.max([a,b],axis=0)+R+4)).astype(int)
 cropped=np.rint(im[low[1]:high[1],low[0]:high[0]]).astype('uint8')
 segments=cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD).detect(cropped)[0]
 fits=[]
 if segments is not None:
  for row in segments[:,0]:
   p,q=np.asarray(row.reshape(2,2))+low
   tt=np.array([(p-a)@u,(q-a)@u]);vv=np.array([(p-a)@n,(q-a)@n])
   if abs(tt[1]-tt[0])<.85*length:continue
   slope=float((vv[1]-vv[0])/(tt[1]-tt[0]))
   if abs(math.degrees(math.atan(slope)))>15:continue
   if min(max(tt),length)-max(min(tt),0)<.85*length:continue
   aa=float(vv[0]-slope*tt[0]);bb=aa+slope*length
   if max(abs(aa),abs(bb))<=R:fits.append((float(abs(tt[1]-tt[0])),aa,bb))
 if not fits:return {'status':'unsupported'}
 fits.sort(reverse=True);_,aa,bb=fits[0]
 if competing(fits,aa,bb):return {'status':'ambiguous'}
 return {'status':'measured','points':measured(f,aa,bb)}
def grade(result,truth):
 if result['status']!='measured':return 'abstain'
 if truth is None:return 'false'
 a,b=np.asarray(truth,float);v=b-a;u=v/np.linalg.norm(v);n=np.array([-u[1],u[0]])
 pts=np.asarray(result['points']);pred=pts[1]-pts[0]
 err=float(np.max(np.abs((pts-a)@n)));angle=float(abs(math.degrees(math.atan2(pred@n,pred@u))))
 result['transverse_error_px']=err;result['angle_error_deg']=angle
 return 'correct' if err<=3 and angle<=2 else 'wrong'
def run(root):
 truth=json.loads((HERE/'truth.json').read_text());rows=[]
 for case in truth['cases']:
  im=np.asarray(Image.open(root/'raster'/f"{case['source']}.png").convert('L'),dtype=np.float32)
  f=frame(im,case['query']);row={'id':case['id'],'family':case['family'],'kind':case['kind'],'positive':case['truth']!=None}
  for name,func in [('candidate',lambda:candidate(f)),('normal',lambda:robust(f)),('lsd',lambda:lsd(im,f))]:
   start=time.perf_counter();r=func();r['ms']=(time.perf_counter()-start)*1000;r['grade']=grade(r,case['truth']);row[name]=r
  rows.append(row)
 data={'opencv':cv2.__version__,'numpy':np.__version__,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'rows':rows}
 (HERE/'results.json').write_text(json.dumps(data,indent=2)+'\n')
if __name__=='__main__': run(Path(sys.argv[1]))
