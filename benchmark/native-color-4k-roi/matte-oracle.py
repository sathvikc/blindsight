"""Independent integer source-over-white oracle on declared synthetic decoded samples."""
from pathlib import Path
import json,hashlib,sys
from PIL import Image
import numpy as np
P=Path(__file__).resolve().parent;R=P/'controls';F=json.loads((P/'controls-freeze.json').read_text());extra=json.loads((P/'extra-freeze.json').read_text());actual={x['id']:x['result'][0]['hash'] for x in json.loads((P/'controls-results-current.json').read_text()) if x['status']=='eligible' and x['result']};actual.update({x['source']:x['roi_sha'] for x in json.loads((P/'extra-results-current.json').read_text()) if x['status']=='eligible'})
rows=[]
for q in F['cases']+extra['cases']:
 id=q.get('id',q['source']);
 if id not in actual or q.get('prior') or id in ('jpeg-cmyk','gray16','late-key.png','jpeg-exif','jpeg-gray'):continue
 f=P.parent/q['source'] if 'id' in q else R/q['source'];box=q['box'];x,y,X,Y=box
 with Image.open(f) as im:
  arr=np.asarray(im);mode=im.mode;trans=im.info.get('transparency');depth=f.read_bytes()[24] if im.format=='PNG' else 8;a=np.full((Y-y,X-x),255,np.uint32)
  r=arr[y:Y,x:X]
  if mode=='RGBA':rgb=r[:,:,:3].astype(np.uint32);a=r[:,:,3].astype(np.uint32)
  elif mode=='LA':rgb=np.repeat(r[:,:,:1],3,axis=2).astype(np.uint32);a=r[:,:,1].astype(np.uint32)
  elif mode=='RGB':
   rgb=r.astype(np.uint32)
   if trans is not None:a[np.all(rgb==trans,axis=2)]=0
  elif mode=='P':
   pal=np.asarray(im.getpalette(),np.uint8).reshape(-1,3);rgb=pal[r].astype(np.uint32)
   if isinstance(trans,int):a[r==trans]=0
   elif isinstance(trans,bytes):lookup=np.full(256,255,np.uint8);lookup[:len(trans)]=np.frombuffer(trans,np.uint8);a=lookup[r].astype(np.uint32)
  else:
   assert mode in ('1','L'),mode
   g=r.astype(np.uint32)*(255 if mode=='1' else 1);rgb=np.repeat(g[:,:,None],3,axis=2)
   if isinstance(trans,int):
    key=trans*(255//((1<<depth)-1)) if depth<8 else trans
    a[g==key]=0
  out=((rgb*a[:,:,None]+255*(255-a[:,:,None])+127)//255).astype(np.uint8);sha=hashlib.sha256(out.tobytes()).hexdigest();assert sha==actual[id],(id,sha,actual[id]);rows.append({'id':id,'mode':mode,'depth':depth,'sha':sha})
(P/'matte-oracle.json').write_text(json.dumps(rows,indent=2)+'\n');print('exact independent integer matte',len(rows))
