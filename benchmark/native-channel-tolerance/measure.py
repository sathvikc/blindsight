"""Exact native RGB8 channel-delta study; existing library comparison unchanged."""
import json,hashlib,time,subprocess,sys
from pathlib import Path
import numpy as np
from PIL import Image,ImageChops
from scipy import ndimage
import blindsight
from blindsight import color_regions
P=Path(__file__).resolve().parent;O=P/'rasters';F=json.loads((P/'freeze.json').read_text());E=json.loads((P/'encoded-freeze.json').read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(P/'freeze.json')==E['capture_freeze_sha256'];assert blindsight.__version__=='0.43.0'
def load(f): 
 with Image.open(f) as im: return np.array(im.convert('RGB'))
def magnitude(a,b):return np.abs(a.astype(np.int16)-b.astype(np.int16)).max(axis=2).astype(np.uint8)
def digest(a):return hashlib.sha256(a.tobytes()).hexdigest()
def geometry(mask):
 labels,n=ndimage.label(mask,structure=np.ones((3,3),dtype=np.uint8));counts=np.bincount(labels.ravel())[1:]
 if n:
  boxes=ndimage.find_objects(labels)
  rows=sorted(([int(z[1].start),int(z[0].start),int(z[1].stop),int(z[0].stop),int(c)] for z,c in zip(boxes,counts)),key=lambda r:(r[1],r[0],r[3],r[2],r[4]))
 else:rows=[]
 return n,rows
def independent_mag(a,b):
 # Use same decoded RGB8 bytes; ImageMagick writes max of channel-wise differences.
 paths=[P/'oracle-a.png',P/'oracle-b.png']
 for x,p in zip((a,b),paths):Image.fromarray(x).save(p)
 raw=subprocess.check_output(['magick',*map(str,paths),'-compose','difference','-composite','-alpha','off','-separate','-evaluate-sequence','max','-depth','8','gray:-'])
 return np.frombuffer(raw,dtype=np.uint8).reshape(a.shape[:2])
def native(a,b):
 return blindsight.compare_pixel_changes(str(a),str(b))
encoded={}
for z in E['outputs']:
 p=O/z['file'];assert sha(p)==z['sha256'];encoded[(z['source'],z['original'],z['codec'])]=p
rows=[]
for source in F['sources']:
 id=source['id'];paths={x['mode']:O/x['raster'] for x in source['captures']}
 for x in source['captures']:assert sha(paths[x['mode']])==x['sha256']
 arrays={k:load(v) for k,v in paths.items()};pixels={k:magnitude(arrays['base'],v)>0 for k,v in arrays.items()}
 plans=[(m,'clean',paths['base'],v,m) for m,v in paths.items() if m!='base']
 for c in F['codec_modes']:
  key=c['type'].lower()+str(c['quality']);base=encoded[(id,'base',key)]
  plans.append(('base',key+'-mixed',paths['base'],base,'base'))
  for m in ('text-edit','accent-line','subtle-line','strong-fill'):
   dst=encoded[(id,m,key)];plans.extend([(m,key+'-mixed',paths['base'],dst,m),(m,key+'-both',base,dst,m)])
 for m,kind,a,b,oracle in plans:
  A,B=load(a),load(b);D=magnitude(A,B);ind=independent_mag(A,B);assert np.array_equal(D,ind),(id,m,kind,np.max(np.abs(D.astype(int)-ind)))
  original=pixels[oracle] if oracle!='lcd-disabled' else np.zeros(D.shape,bool)
  # renderer variation is a no-authored-edit control, not clean differences oracle.
  exact=native(a,b);assert exact['changed_pixels']==np.count_nonzero(D) and exact['status'] in ('compared','component_cap'),(id,m,kind,exact)
  salient=blindsight.compare_images(str(a),str(b)) if kind=='clean' or (m in ('text-edit','subtle-line') and kind in ('jpeg80-mixed','webp70-both')) else None
  trows=[]
  for t in F['thresholds']:
   M=D>t;count=int(M.sum());tp=int((M&original).sum());fp=count-tp;fn=int(original.sum())-tp
   n,boxes=geometry(M)
   R=color_regions._measure_mask(M.astype(np.uint8),1)
   assert R['matched_pixels']==count and R['components']==n
   if R['regions_complete']:assert [r['box_pixels']+[r['pixels']] for r in R['regions']]==boxes
   trows.append(dict(threshold=t,pixels=count,components=n,regions_complete=R['regions_complete'],regions=R['regions'],mask_sha256=digest(M),boxes_sha256=hashlib.sha256(json.dumps(boxes,separators=(',',':')).encode()).hexdigest(),on_clean_edit=tp,other_pixels=fp,missed_clean_edit=fn,compact_bytes=len(json.dumps(R,separators=(',',':')).encode())))
  assert trows[0]['regions']==exact['regions'] and trows[0]['components']==exact['components']
  rows.append(dict(source=id,edit=m,condition=kind,first=a.name,second=b.name,oracle_pixels=int(original.sum()),magnitude_sha256=digest(D),magnitude_max=int(D.max()),thresholds=trows,native_exact=exact,salient=None if salient is None else {'status':salient['status'],'regions':len(salient.get('regions',[]))}))
  print(id,m,kind,'exact',trows[0]['pixels'],'t8',trows[4]['pixels'],'target',int(original.sum()),'retain',trows[4]['on_clean_edit'],flush=True)
(P/'results.json').write_text(json.dumps(rows,separators=(',',':'))+'\n');print('measured',len(rows),len(rows)*len(F['thresholds']))
