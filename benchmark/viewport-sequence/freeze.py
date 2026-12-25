from pathlib import Path
import json,hashlib
from PIL import Image
import numpy as np
D=json.loads(Path('captures.json').read_text())
captures=D['captures']; index={(x['source'],x['viewportLabel'],x['requestedY']):x for x in captures}
cases=[]
def add(id,kind,images,source,category,truth=True):
 if any(x is None for x in images):return
 if truth and not all(a['scrollY']<b['scrollY'] and b['scrollY']-a['scrollY']<=500 for a,b in zip(images,images[1:])):return
 cases.append(dict(id=id,kind=kind,source=source,category=category,files=[x['file'] for x in images],sha256=[x['sha256'] for x in images],absolute_y=[x['scrollY'] for x in images],reference=images[0]['referenceFile'] if truth else None,reference_sha=images[0]['referenceSha'] if truth else None,expected_offsets=[x['scrollY']-images[0]['scrollY'] for x in images] if truth else None))
for source in sorted({x['source'] for x in captures}):
 cat=next(x['category'] for x in captures if x['source']==source)
 for label,ys in [('desktop',[0,240,480,720,960]),('mobile',[0,180,360,540,720])]:
  imgs=[index.get((source,label,y)) for y in ys]
  add(source+'-'+label,'real_positive',imgs,source,cat)
  if label=='desktop':
   add(source+'-reverse','real_negative',imgs[:3][::-1],source,cat,False)
   if imgs[1] and index.get((source,label,1800)) and index[(source,label,1800)]['scrollY']-imgs[1]['scrollY']>=720:
    add(source+'-gap','real_negative',[imgs[0],imgs[1],index.get((source,label,1800))],source,cat,False)
   add(source+'-duplicate','real_negative',[imgs[0],imgs[1],imgs[1]],source,cat,False)
sources=sorted({x['source'] for x in captures})
for a,b in zip(sources,sources[1:]):
 add(a+'-'+b+'-splice','real_negative',[index.get((a,'desktop',0)),index.get((a,'desktop',240)),index.get((b,'desktop',480))],a,'cross_source',False)
rng=np.random.default_rng(71324)
for name,w,h in [('control-wide',640,480),('control-narrow',320,640)]:
 reference=rng.integers(0,256,(h+600,w,3),dtype=np.uint8)
 refname=name+'-full.png'; Image.fromarray(reference).save(Path('shots')/refname)
 def png(file,x):
  Image.fromarray(x).save(Path('shots')/file);return hashlib.sha256((Path('shots')/file).read_bytes()).hexdigest()
 offs=[0,150,300,450]
 for variant in ['plain','fixed','changed','reverse','gap','blank']:
  files=[];hashes=[];ys=offs if variant!='reverse' else offs[::-1]
  for i,y in enumerate(ys):
   data=reference[y:y+h].copy()
   if variant=='fixed':data[:64]=reference[:64]
   if variant=='changed' and i==1:data[180:212,64:96]=0
   if variant=='gap' and i==2:data=rng.integers(0,256,data.shape,dtype=np.uint8)
   if variant=='blank':data[:]=255
   f=name+'-'+variant+'-'+str(i)+'.png';files.append(f);hashes.append(png(f,data))
  positive=variant in ('plain','fixed','changed')
  cases.append(dict(id=name+'-'+variant,kind='controlled_positive' if positive else 'controlled_negative',source=name,category=variant,files=files,sha256=hashes,absolute_y=ys,reference=refname if positive else None,reference_sha=hashlib.sha256((Path('shots')/refname).read_bytes()).hexdigest() if positive else None,expected_offsets=ys if positive else None))
Path('freeze.json').write_text(json.dumps({'browser':D['browser'],'sandbox':True,'captures':captures,'cases':cases},indent=2)+'\n')
print({k:sum(x['kind']==k for x in cases) for k in {x['kind'] for x in cases}})
