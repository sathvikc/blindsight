import json,subprocess,hashlib,math
from pathlib import Path
from PIL import Image
import numpy as np
from scipy import ndimage
from blindsight import measure_color_regions_batch
from measure import freeze,rgb,exact_mask
p=json.load(open('known-color-plan.json'));assert hashlib.sha256(Path('known-color-plan.json').read_bytes()).hexdigest()=='2f913d9d702a11df02757b8e0b6d93c2fb82d863f22082232be98a40a2692473'
base=rgb('wide');version=subprocess.run(['magick','-version'],capture_output=True,text=True,check=True).stdout.splitlines()[0]
exact=[]
for id in ('identical','recolor','hide-label','move'):
 q=rgb(id);row,mask=exact_mask(base,q)
 ae=subprocess.run(['magick','compare','-metric','AE','-fuzz','0','wide.png',id+'.png','null:'],capture_output=True,text=True)
 assert ae.returncode in (0,1),ae.stderr;count=int(ae.stderr.split()[0]);assert count==row['changed_pixels']
 subprocess.run(['magick','wide.png',id+'.png','-compose','difference','-composite','-channel','RGB','-separate','+channel','-evaluate-sequence','max','-threshold','0','mask.png'],check=True)
 with Image.open('mask.png') as im:actual=np.asarray(im.convert('L'))!=0
 assert np.array_equal(actual,mask)
 exact.append(dict(case=id,**row,magick_ae=count,magick_mask_sha256=hashlib.sha256(np.asarray(actual,dtype=np.uint8).tobytes()).hexdigest()))
rows=[]
for id in p['cases']:
 q=rgb(id);w,h=q.shape[1],q.shape[0];queries=[{'color':x['color'],'crop':[x['box'][0]/w,x['box'][1]/h,x['box'][2]/w,x['box'][3]/h]} for x in p['queries']];out=measure_color_regions_batch(id+'.png',queries)
 for t,r in zip(p['queries'],out['results']):
  x0,y0,x1,y1=t['box'];rgbval=bytes.fromhex(t['color'][1:]);mask=np.all(q[y0:y1,x0:x1]==np.array(list(rgbval),np.uint8),axis=2)
  labels,n=ndimage.label(mask,structure=np.ones((3,3),np.uint8));boxes=[]
  for i,s in enumerate(ndimage.find_objects(labels),1):
   yy,xx=s;boxes.append(([xx.start,yy.start,xx.stop,yy.stop],int((labels[s]==i).sum())))
  boxes.sort(key=lambda x:(x[0][1],x[0][0],x[0][3],x[0][2],x[1]));assert r['matched_pixels']==int(mask.sum()) and r['components']==n and r['region']['box_pixels']==t['box']
  assert r['regions_complete'] and [(v['box_pixels'],v['pixels']) for v in r['regions']]==boxes
  y,x=np.nonzero(mask);whole=[int(x.min()+x0),int(y.min()+y0),int(x.max()+x0+1),int(y.max()+y0+1)] if len(x) else None
  rows.append(dict(case=id,color=t['color'],source_box=t['box'],pixels=int(mask.sum()),bbox_original=whole,components=n,result=r))
  print(id,t['color'],int(mask.sum()),whole,flush=True)
Path('exact-color-proof.json').write_text(json.dumps({'magick_version':version,'exact_masks':exact,'color_queries':rows},indent=2)+'\n')
