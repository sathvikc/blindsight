from pathlib import Path
import json,cv2,numpy as np,time,hashlib,math,sys
from blindsight import extract,locate_text
from blindsight.text_locations import project_text_locations
P=Path(__file__).resolve().parent
supplement='--supplement' in sys.argv
manifest=P/('supplement.json' if supplement else 'frozen.json')
rows=json.loads(manifest.read_text())
assert hashlib.sha256(manifest.read_bytes()).hexdigest()==('8329cfcae43be09f5c15ee0699df332695c4257ce37333957cd070280d5e8fcc' if supplement else 'fdcc7053e27460581a859ce6aa6882d6c6dd88272c3c7c1c7a1b9862dd97762c')
def raw_sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def inverse_edges(pts,H):
 pts=np.asarray(pts,dtype=np.float64);v=np.c_[pts-.5,np.ones(len(pts))]@H.T
 assert np.isfinite(v).all() and (v[:,2]!=0).all()
 return (v[:,:2]/v[:,2,None]+.5).tolist()
def iou(a,b):
 a=np.asarray(a,np.float32);b=np.asarray(b,np.float32);inter=cv2.intersectConvexConvex(a,b)[0];union=abs(cv2.contourArea(a))+abs(cv2.contourArea(b))-inter
 return max(0,min(1,inter/union)) if union>0 else 0
def analyze(d,queries,H):
 out=[]
 for q in queries+[{'query':'ZzyzxQ9 PaperFlux_2077','negative':True}]:
  result=project_text_locations(d,tuple(q['query'].split()),32,None);items=[]
  for m in result['matches']:
   item={'status':m['status']}
   if m['status']=='located':
    src=[inverse_edges(np.asarray(w['quad'])*[d.width,d.height],H) for w in m['words']];item.update(source_quads=src,ocr_words=m['words'])
    if 'source_word_quads' in q:
     item['center_hits']=[cv2.pointPolygonTest(np.asarray(b,np.float32),tuple(np.asarray(a).mean(axis=0)),False)>=0 for a,b in zip(src,q['source_word_quads'])]
     item['ious']=[iou(a,b) for a,b in zip(src,q['source_word_quads'])]
   items.append(item)
  out.append({'query':q['query'],'negative':q.get('negative',False),'observed_count':result.get('observed_match_count'),'status':result['status'],'matches':items,'truncated':result.get('matches_truncated')})
 return out
def warp(im,q,sz):
 w,h=sz;corners=np.float32([[0,0],[w-1,0],[w-1,h-1],[0,h-1]])
 fwd=cv2.getPerspectiveTransform(np.float32(q),corners);inv=np.linalg.inv(fwd)
 # Independent homogeneous edge mapping roundtrip over supplied corners.
 for a,b in zip(q,corners):
  o=inverse_edges([[float(b[0])+.5,float(b[1])+.5]],inv)[0]
  assert np.max(abs(np.asarray(o)-np.asarray(a)-.5))<1e-3
 return cv2.warpPerspective(im,fwd,(w,h),flags=cv2.INTER_LINEAR),inv
allout=[]
(P/"views").mkdir(exist_ok=True)
for case in rows:
 id=case['id'];path=P/(id+'.png');assert raw_sha(path)==case['input_sha256'],id
 im=cv2.imread(str(path));w,h=case['image_size'];assert im.shape[:2]==(h,w)
 corners=case['quad'];modes=[('raw',im,np.eye(3))]
 d=extract(str(path),modules=['page_outline']);page=d.get('page_outline').data
 if corners is not None:
  q=np.asarray(corners,dtype=float);x0,y0=np.floor(q.min(axis=0)).astype(int);x1,y1=np.ceil(q.max(axis=0)).astype(int)+1;x1=min(w,x1);y1=min(h,y1);assert min(x0,y0)>=0 and x1>x0 and y1>y0
  crop=im[y0:y1,x0:x1].copy();H=np.array([[1,0,x0],[0,1,y0],[0,0,1]],dtype=float)
  modes.append(('crop',crop,H))
  scale=max(case['output_size'])/max(crop.shape[:2]);rw,rh=max(2,round(crop.shape[1]*scale)),max(2,round(crop.shape[0]*scale))
  # OpenCV resize maps centers by (x+.5)/scale-.5.
  sx,sy=crop.shape[1]/rw,crop.shape[0]/rh
  H_up=np.array([[sx,0,x0+.5*sx-.5],[0,sy,y0+.5*sy-.5],[0,0,1]])
  modes.append(('crop_resized',cv2.resize(crop,(rw,rh),interpolation=cv2.INTER_LINEAR),H_up));z,H=warp(im,corners,case['output_size']);modes.append(('explicit_warp',z,H))
 if page['status']=='located':
  q=(np.asarray(page['quad'])*[w-1,h-1]).tolist();u,v=page['rectified_size_hint'];s=min(1,1600/max(u,v));sz=[max(2,round(u*s)),max(2,round(v*s))];z,H=warp(im,q,sz);modes.append(('estimated_warp',z,H))
 record={'id':id,'family':case['family'],'kind':case['kind'],'page_outline':page,'modes':[]}
 for mode,image,H in modes:
  name=P/'views'/f'{id}-{mode}.png';cv2.imwrite(str(name),image);t=time.perf_counter()
  d=extract(str(name),modules=['ocr'],ocr_word_limit=2000,ocr_word_extents=True,ocr_order='engine');elapsed=time.perf_counter()-t
  results=analyze(d,case['queries'],H)
  # Retain actual public projector output for queries, source-mapped polygons, no unrelated raw transcript persistence.
  data=d.get('ocr').data;record['modes'].append({'mode':mode,'image_size':[d.width,d.height],'view_sha256':raw_sha(name),'inverse':H.tolist(),'read_ms':elapsed*1000,'descriptor_bytes':len(json.dumps(d.to_json(),ensure_ascii=False,separators=(',',':')).encode()),'ocr_pass':data.get('pass'),'word_count':data.get('word_count'),'queries':results})
  print(id,mode,sum(bool(x['observed_count']) for x in results if not x['negative']), '/',len(case['queries']),flush=True)
 allout.append(record);(P/('supplement-results.json' if supplement else 'results.json')).write_text(json.dumps(allout,indent=2,ensure_ascii=False)+'\n')
