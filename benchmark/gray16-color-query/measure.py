"""Capture actual installed color-region outputs and measured raster mask witness."""
from pathlib import Path
import hashlib,json,os,sys
import numpy as np,cv2
import blindsight.color_regions as mod
root,out=map(lambda x:Path(x).resolve(),sys.argv[1:]);M=json.loads((root/'frozen.json').read_text())
for f in M['files']:assert hashlib.sha256((root/f['file']).read_bytes()).hexdigest()==f['sha256']
cv2.setNumThreads(1);os.chdir(root)
original=mod._measure;mask_sha=None
def observe(rgb,color,tol,minimum):
 global mask_sha
 mask=np.all(np.abs(rgb.astype(np.int16)-np.array(color,dtype=np.int16))<=tol,axis=2)
 mask_sha=hashlib.sha256(mask.astype(np.uint8).tobytes()).hexdigest()
 return original(rgb,color,tol,minimum)
mod._measure=observe
rows=[]
for c in M['cases']:
 mask_sha=None;row={'id':c['id']}
 try:
  r=mod.measure_color_regions(c['file'],c['color'],tolerance=c['tolerance'],min_pixels=c['min_pixels'])
  row.update(result=r,mask_sha256=mask_sha)
  if c['kind']=='positive':
   t=c['truth'];w,h=r['image_size'];regions=[dict(box_pixels=x['box_pixels'],pixels=x['pixels']) for x in r['regions']]
   status='component_cap' if t['eligible_components']>128 else 'measured' if t['matched_pixels'] else 'no_match'
   normalized=all(x['bbox']==[v/d for v,d in zip(x['box_pixels'],[w,h,w,h])] for x in r['regions'])
   row['oracle_exact']=(r['matched_pixels']==t['matched_pixels'] and r['components']==t['components'] and r['eligible_components']==t['eligible_components'] and regions==t['regions'] and mask_sha==t['mask_sha256'] and r['status']==status and r['regions_complete']==(status!='component_cap') and normalized and r['matched_fraction']==t['matched_pixels']/(w*h))
 except Exception as e:row.update(error_type=type(e).__name__,error=str(e))
 rows.append(row)
out.write_text(json.dumps(dict(rows=rows),indent=2)+'\n')
print('measured',len(rows),'positive oracle exact',sum(r.get('oracle_exact',False) for r in rows),'errors',sum('error_type' in r for r in rows))
