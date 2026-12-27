"""Freeze literal cases before matching; RGB color truth from the actual decoded rasters."""
from pathlib import Path
import hashlib,json,re,sys
import numpy as np
from PIL import Image
captures,out=map(Path,sys.argv[1:]);out.mkdir(parents=True,exist_ok=True)
M=json.loads((captures/'capture.json').read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def get(site,variant):
 row=next(r for r in M['captures'] if r['site']==site and r['variant']==variant)
 p=captures/row['file'];assert sha(p)==row['sha256']
 return Image.open(p).convert('RGB'),row
rows=[]
for site in M['sites']:
 s=site['id']; other='nhs' if s=='gov' else 'gov'
 master,meta=get(s,'master')
 mastername=s+'-ref.png';master.save(out/mastername)
 othermaster,_=get(other,'master');othername=s+'-other-ref.png';othermaster.save(out/othername)
 dup=Image.new('RGB',(1520,580));dup.paste(master,(0,0));dup.paste(master,(760,0));dupname=s+'-duplicate-ref.png';dup.save(out/dupname)
 for i,k in enumerate(site['target'],1):
  box=meta['tags'][k]['box'];x0,y0,x1,y1=box;rgb=tuple(map(int,re.findall(r'\d+',meta['tags'][k]['background'])))
  color='#'+''.join(f'{v:02x}' for v in rgb)
  crop=(10,10,750,570)
  original=np.array(master.crop(box));count=int(np.all(original==rgb,axis=2).sum());assert count>0
  shuffled=master.copy();a=original.copy();a=a[:,::-1].copy();shuffled.paste(Image.fromarray(a),(x0,y0));assert not np.array_equal(a,original) and np.all(a==rgb,axis=2).sum()==count
  for kind in ('exact','recolor','hide','other-recolor','partial','outside','rescale','reflow','duplicate','unrelated','equal-count-shuffle'):
   ref=mastername;off=None;expected=None;literal=None
   image=master
   if kind in ('recolor','hide','other-recolor'):
    v=f'{kind}-{i}' if kind!='other-recolor' else f'recolor-{3-i}'
    image,row=get(s,v)
    assert row['tags'][k]['box']==box
   if kind=='equal-count-shuffle':image=shuffled
   if kind in ('exact','recolor','hide','other-recolor','equal-count-shuffle'):
    off=[crop[0],crop[1]];query=image.crop(crop);literal=[x0-off[0],y0-off[1],x1-off[0],y1-off[1]]
    q=np.asarray(query.crop(literal));mask=np.all(q==rgb,axis=2)
    expected=int(mask.sum())
    if kind in ('exact','other-recolor','equal-count-shuffle'):assert expected==count
    if kind in ('recolor','hide'):assert expected<count
   elif kind=='partial':query=image.crop((10,10,(x0+x1)//2,570))
   elif kind=='outside':query=image.crop((10,10,x0,570))
   elif kind=='rescale':query=image.crop(crop).resize((370,280),Image.Resampling.BILINEAR)
   elif kind=='reflow':query,_=get(s,'reflow')
   elif kind=='duplicate':query=image.crop(crop);ref=dupname
   elif kind=='unrelated':query=image.crop(crop);ref=othername
   name=f'{s}-{i}-{kind}';file=name+'.png';query.save(out/file)
   rows.append(dict(id=name,site=s,target=i,kind=kind,query=file,reference=ref,query_sha256=sha(out/file),reference_sha256=sha(out/ref),master_box=box,color=color,master_count=count,expected_count=expected,literal_query_box=literal,offset=off,mask_equal=(None if expected is None else bool(np.array_equal(mask,np.all(original==rgb,axis=2))))))
(out/'frozen.json').write_text(json.dumps({'capture':M,'cases':rows},indent=2)+'\n')
print('frozen',len(rows),sha(out/'frozen.json'))
