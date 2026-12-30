from pathlib import Path
from PIL import Image
import numpy as np,json,hashlib,time
from oracle import exact_oracle,result
P=Path('.');manifest=json.loads(Path('corpus-freeze.json').read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
rows=[];derived=[]
for c in manifest['cases']:
 assert sha(c['reference'])==c['reference_sha256'] and sha(c['query'])==c['query_sha256'],c['id']
 if c['scope']!='admitted':continue
 q=np.asarray(Image.open(c['query']).convert('RGB'));r=np.asarray(Image.open(c['reference']).convert('RGB'))
 t=time.perf_counter();a=exact_oracle(q,r);ms=(time.perf_counter()-t)*1000
 rec=dict(id=c['id'],family=c['family'],kind=c['kind'],ms=ms,**result(a,q.shape)); h,w=q.shape[:2]
 found={(int(x),int(y)) for y,x in a};auth=sorted({(b[0],b[1]) for b in c['authored_boxes']} & found,key=lambda p:(p[1],p[0]))
 rec['authored_exact']=[list(x) for x in auth];rows.append(rec);print(c['id'],len(a),len(auth),round(ms,1),flush=True)
 if c['kind'].startswith('actual_') and len(auth)>=2:
  pair=next(((p,s) for i,p in enumerate(auth) for s in auth[i+1:] if abs(p[0]-s[0])>=w or abs(p[1]-s[1])>=h),None)
  if pair:
   p,s=pair; edit=(s[0]+w//2,s[1]+h//2);rr=r.copy();v=int(rr[edit[1],edit[0],0]);rr[edit[1],edit[0],0]^=1
   path='inputs/'+c['id']+'-edited.png';Image.fromarray(rr).save(path)
   dd=dict(c,id=c['id']+'-edit',reference=path,reference_sha256=sha(path),kind='derived_prospective_one_channel_edit',original=c['id'],edit_xy=list(edit),channel='R',before=v,after=v^1,unedited_authored_xy=list(p),edited_authored_xy=list(s))
   da=exact_oracle(q,rr); ds={(int(x),int(y)) for y,x in da}; assert p in ds and s not in ds
   derived.append(dd);rows.append(dict(id=dd['id'],family=dd['family'],kind=dd['kind'],**result(da,q.shape),authored_exact=[list(p) for p in auth if p in ds]))
Path('oracle-freeze.json').write_text(json.dumps(rows,indent=2)+'\n');Path('derived-freeze.json').write_text(json.dumps(derived,indent=2)+'\n')
print('complete',len(rows),'derived',len(derived))
