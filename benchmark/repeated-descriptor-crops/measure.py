import argparse,hashlib,json,math,statistics,tempfile,time
from pathlib import Path
import cv2
from PIL import Image
import numpy as np
from blindsight import extract

cv2.setNumThreads(1)
freeze=json.load(open('freeze.json'))
for c in freeze['sources']:assert hashlib.sha256(Path(c['path']).read_bytes()).hexdigest()==c['sha256']
opts=dict(ocr_word_limit=2000,ocr_word_extents=True)

def normalized(box,w,h):return [box[0]/w,box[1]/h,box[2]/w,box[3]/h]
def direct(c,modules):
 w,h=c['size'];return [extract(c['path'],modules=modules,crop=normalized(t['box'],w,h),**opts).to_json() for t in c['targets']]

def manual(c,modules):
 out=[]
 with Image.open(c['path']) as src, tempfile.TemporaryDirectory() as tmp:
  assert src.mode=='RGB' and 'transparency' not in src.info
  src.load();path=Path(tmp)/'crop.png'
  for t in c['targets']:
   crop=src.crop(tuple(t['box']));crop.info.clear();crop.save(path)
   out.append(extract(path,modules=modules,**opts).to_json())
 return out

def full(c):return extract(c['path'],modules=['ocr'],**opts).to_json()
def normalize(text):return ' '.join(text.split())
def ocr(d):return d['modules']['ocr']['data']
def selected_text(d,box,size):
 w,h=size
 data=ocr(d);out=[]
 for v in data['word_extents']:
  x0,y0,x1,y1=v['bbox'];x=(x0+x1)*w/2;y=(y0+y1)*h/2
  if box[0]<=x<box[2] and box[1]<=y<box[3]:out.append(v['text'])
 return normalize(' '.join(out)),out

def counts(c,mods,func):
 oldopen=Image.open;oldsave=Image.Image.save
 count={'open_all':0,'open_original':0,'save_all':0}
 def op(f,*a,**k):
  count['open_all']+=1
  if isinstance(f,(str,Path)) and Path(f).resolve()==Path(c['path']).resolve():count['open_original']+=1
  return oldopen(f,*a,**k)
 def save(obj,*a,**k):count['save_all']+=1;return oldsave(obj,*a,**k)
 Image.open=op;Image.Image.save=save
 try:r=func(c,mods)
 finally:Image.open=oldopen;Image.Image.save=oldsave
 return count,r

def reduced(d):return {k:v for k,v in d.items() if k not in ('source','region')}

def timing(c,mods):
 funcs={'A1':direct,'A2':direct,'B':manual}
 for f in funcs.values():f(c,mods)
 samples={k:[] for k in funcs}
 for i in range(5):
  ks=list(funcs);ks=ks[i%3:]+ks[:i%3]
  for k in ks:
   start=time.perf_counter_ns();funcs[k](c,mods);samples[k].append((time.perf_counter_ns()-start)/1e6)
 return dict(samples_ms=samples,median_ms={k:statistics.median(v) for k,v in samples.items()})

def main():
 p=argparse.ArgumentParser();p.add_argument('--timings-only',action='store_true');p.add_argument('--correctness-only',action='store_true');a=p.parse_args()
 if not a.timings_only:
  proof=[]
  for c in freeze['sources']:
   mods=['ocr','stats','colors'];w,h=c['size'];f=full(c)
   dc,d=counts(c,mods,direct);mc,m=counts(c,mods,manual)
   rows=[]
   for t,x,y in zip(c['targets'],d,m):
    assert x['region']['box_pixels']==t['box']
    assert reduced(x)==reduced(y),(t['text'],reduced(x).keys(),reduced(y).keys())
    physical=ocr(x);local=normalize(physical['text']);fl,words=selected_text(f,t['box'],c['size']);truth=normalize(t['text'])
    rows.append(dict(truth=t,full_selected=fl,full_words=words,local=local,full_exact=fl==truth,local_exact=local==truth,local_descriptor=x,manual_equal_except_source_region=True))
    print(c['id'],repr(truth),repr(fl),repr(local),flush=True)
   proof.append(dict(id=c['id'],full=f,original_direct_counts=dc,manual_once_counts=mc,targets=rows))
   print(c['id'],dc,mc,flush=True)
  Path('results.json').write_text(json.dumps(proof,indent=2)+'\n')
 if not a.correctness_only:
  out=[]
  for c in freeze['sources']:
   for mods in (['stats','colors'],['ocr','stats','colors']):
    t=timing(c,mods);out.append(dict(id=c['id'],modules=mods,**t));print(c['id'],mods,t['median_ms'],flush=True)
   full(c);samples=[]
   for _ in range(5):
    start=time.perf_counter_ns();d=full(c);[selected_text(d,t['box'],c['size']) for t in c['targets']];samples.append((time.perf_counter_ns()-start)/1e6)
   out.append(dict(id=c['id'],modules=['ocr-full-filter'],samples_ms=samples,median_ms=statistics.median(samples)));print(c['id'],'full',statistics.median(samples),flush=True)
  Path('timings.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':main()
