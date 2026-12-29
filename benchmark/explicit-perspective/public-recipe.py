"""Small explicit direct OpenCV + public BlindSight recipe; not a product API."""
from pathlib import Path
import tempfile,cv2,numpy as np,json,sys
from blindsight import locate_text,extract
from PIL import Image
from blindsight.context import check_image_size
P=Path(__file__).resolve().parent
def guard(quad,output_size):
 if not isinstance(output_size,(tuple,list)) or len(output_size)!=2 or any(type(x) is not int or not 2<=x<=2048 for x in output_size):
  raise ValueError("choose output dimensions 2–2048")
 if not isinstance(quad,(tuple,list)) or len(quad)!=4 or any(not isinstance(p,(tuple,list)) or len(p)!=2 or any(type(v) not in (float,int) for v in p) for p in quad):
  raise ValueError("four caller-ordered finite corner points required")
 q=np.asarray(quad,dtype=np.float64)
 if not np.isfinite(q).all():raise ValueError("nonfinite corner")
 e=np.roll(q,-1,axis=0)-q;cross=e[:,0]*np.roll(e[:,1],-1)-e[:,1]*np.roll(e[:,0],-1)
 if not (cross>1).all():raise ValueError("expected a nondegenerate clockwise convex quad")
 return q

def source_hits(path,quad,output_size,query):
 q=guard(quad,output_size)
 with Image.open(path) as header:
  check_image_size(header)
  w,h=header.size
  if header.format!="PNG" or header.mode!="RGB" or (q<0).any() or (q>[w-1,h-1]).any():raise ValueError("trusted RGB PNG and in-raster pixel centers required")
 image=cv2.imread(str(path),cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
 width,height=output_size
 destination=np.float32([[0,0],[width-1,0],[width-1,height-1],[0,height-1]])
 mat=cv2.getPerspectiveTransform(np.float32(q),destination)
 if not np.isfinite(mat).all() or abs(np.linalg.det(mat))<1e-12:raise ValueError('singular projection')
 view=cv2.warpPerspective(image,mat,(width,height),flags=cv2.INTER_LINEAR)
 with tempfile.TemporaryDirectory() as temp:
  out=Path(temp)/'view.png';cv2.imwrite(str(out),view)
  result=locate_text(out,query,match_limit=32)
 # Map pixel edges back through the center-coordinate transform; keep every quad.
 inv=np.linalg.inv(mat);hits=[]
 for match in result['matches']:
  if match['status']!='located':hits.append({'status':'unlocated'});continue
  vertices=[]
  for word in match['words']:
   edges=np.asarray(word['quad'],dtype=np.float64)*[width,height]
   mapped=cv2.perspectiveTransform((edges-.5).reshape(1,-1,2),inv)[0]+.5
   vertices.append(mapped.tolist())
  hits.append({'status':'located','source_quads':vertices})
 return {'status':result['status'],'observed_count':result.get('observed_match_count'),'matches':hits}
if __name__=='__main__':
 cases={x['id']:x for x in json.loads((P/'frozen.json').read_text())}
 receipts={x['id']:x for x in json.loads((P/'results.json').read_text())}
 chosen=[('fda-side-oblique','Handling Flour Safely:'),('nasa-low-oblique','The Telescope'),('va-side-oblique','Food Safety:'),('letter-actual','Letter (paper size)'),('smartdoc-130','Features')]
 proof=[]
 for id,q in chosen:
  row=cases[id];r=source_hits(P/(id+'.png'),row['quad'],row['output_size'],q)
  old=next(x for m in receipts[id]['modes'] if m['mode']=='explicit_warp' for x in m['queries'] if x['query']==q)
  assert r['status']==old['status'] and r['observed_count']==old['observed_count'] and len(r['matches'])==len(old['matches'])
  for a,b in zip(r['matches'],old['matches']):
   assert a['status']==b['status']
   if a['status']=='located':assert np.max(abs(np.asarray(a['source_quads'])-np.asarray(b['source_quads'])))<1e-8
  proof.append({'id':id,'query':q,'mapped_matches_equal':True,'result':r})
  print(id,r['observed_count'],flush=True)
 # Public native crop check: generated PNG image crop is exactly same original decoded pixels.
 row=cases['fda-side-oblique'];w,h=row['image_size'];q=np.asarray(row['quad']);l,t=np.floor(q.min(axis=0)).astype(int);r,b=np.ceil(q.max(axis=0)).astype(int)+1
 d=extract(P/(row['id']+'.png'),modules=['ocr'],ocr_word_limit=2000,ocr_word_extents=True,ocr_order='engine',crop=tuple(map(float,(l/w,t/h,r/w,b/h))))
 independent=extract(P/'views'/f"{row['id']}-crop.png",modules=['ocr'],ocr_word_limit=2000,ocr_word_extents=True,ocr_order='engine')
 assert d.get('ocr').data==independent.get('ocr').data
 controls=[]
 valid=[[0,0],[100,0],[100,100],[0,100]]
 negatives=[('duplicate',[[0,0],[100,0],[100,0],[0,100]],[100,100]),('crossed',[[0,0],[100,100],[100,0],[0,100]],[100,100]),('concave',[[0,0],[100,0],[20,20],[0,100]],[100,100]),('reverse',valid[::-1],[100,100]),('nonfinite',[[0,0],[100,0],[100,float('nan')],[0,100]],[100,100]),('boolean',[[False,0],[100,0],[100,100],[0,100]],[100,100]),('oversize',valid,[999999,100]),('zero',valid,[0,100]),('out_of_bounds',[[0,0],[100000,0],[100000,100],[0,100]],[100,100])]
 for name,q,sz in negatives:
  path=P/'fda-side-oblique.png' if name=='out_of_bounds' else P/'absent-file.png'
  try:source_hits(path,q,sz,'Features')
  except ValueError as e:controls.append({'id':name,'reason':str(e)})
  else:raise AssertionError(name)
 (P/'public-recipe-results.json').write_text(json.dumps({'proof':proof,'native_crop_ocr_equal':True,'recipe_geometry_controls':controls},indent=2)+'\n')
