"""Measure actual offline Tesseract passes on frozen crop bytes."""
from pathlib import Path
import argparse,hashlib,json,time,math
from unittest.mock import patch
from collections import defaultdict
import cv2,numpy as np
from PIL import Image
import pytesseract
from blindsight import extract
from blindsight.modules import ocr

def clean(s):return ' '.join(s.split())
def call(im):
 start=time.monotonic()
 try:
  d=pytesseract.image_to_data(im,config='--psm 7',output_type=pytesseract.Output.DICT,timeout=5)
 except RuntimeError as e:return {'text':'','words':[],'seconds':time.monotonic()-start,'error':str(e)}
 words=[]
 for i,s in enumerate(d['text']):
  if not s.strip():continue
  c=float(d['conf'][i])
  if c<0:continue
  words.append({'text':s.strip(),'confidence':c if math.isfinite(c) else None,'box':[int(d[k][i]) for k in ['left','top','width','height']]})
 words.sort(key=lambda w:w['box'][0])
 return {'text':clean(' '.join(w['text'] for w in words)),'words':words,'seconds':time.monotonic()-start}

def variants(im):
 g=cv2.cvtColor(np.asarray(im.convert('RGB')),cv2.COLOR_RGB2GRAY)
 median=int(np.median([g[0,0],g[0,-1],g[-1,0],g[-1,-1]]))
 p=cv2.copyMakeBorder(g,10,10,10,10,cv2.BORDER_CONSTANT,value=median)
 return Image.fromarray(p),Image.fromarray(cv2.resize(p,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC)),Image.fromarray(cv2.resize(p,None,fx=3,fy=3,interpolation=cv2.INTER_LANCZOS4))

def measure(path,meta):
 im=Image.open(path)
 assert im.width<=2048 and im.height<=256 and im.width*im.height<=262144
 started=time.monotonic(); n=0;original=ocr._extract_words
 def count(*a,**kw):
  nonlocal n;n+=1;return original(*a,**kw)
 with patch.object(ocr,'_extract_words',count):
  d=extract(str(path),modules=['ocr']).to_json()['modules']['ocr']['data']
 baseline={'text':clean(d['text']),'seconds':time.monotonic()-started,'calls':n,'used_pass':d['pass'],'confidence':d['confidence']}
 native=call(im);padded,scaled2,scaled3=variants(im)
 simple=call(padded)
 a=call(scaled2);b=call(scaled3)
 accepted=bool(a['text'] and a['text']==b['text'] and all(w['confidence'] is not None and w['confidence']>=70 for output in (a,b) for w in output['words']))
 candidate={'text':a['text'] if accepted else '','accepted':accepted,'seconds':a['seconds']+b['seconds'],'calls':2}
 return {**{k:meta[k] for k in ('file','family','kind','truth')},'default':baseline,'raw7':native,'padded7':simple,'2x':a,'3x':b,'candidate':candidate}

def edit(a,b):
 row=list(range(len(b)+1))
 for x in a:
  new=[row[0]+1]
  for j,y in enumerate(b):new.append(min(new[-1]+1,row[j+1]+1,row[j]+(x!=y)))
  row=new
 return row[-1]

def summary(rows):
 for kind in ['real','synthetic']:
  print(kind)
  for method in ('default','raw7','padded7','2x','3x','candidate'):
   pos=[r for r in rows if r['kind']==kind and r['truth']]
   neg=[r for r in rows if r['kind']==kind and not r['truth']]
   durations=[r[method]['seconds'] for r in pos+neg]
   exact=sum(r[method]['text']==r['truth'] for r in pos)
   wrong=sum(bool(r[method]['text']) and r[method]['text']!=r['truth'] for r in pos)
   ab=len(pos)-exact-wrong
   print(method,dict(exact=exact,wrong=wrong,abstain=ab,false_positive=sum(bool(r[method]['text']) for r in neg),cer=round(sum(edit(r['truth'],r[method]['text']) for r in pos)/sum(len(r['truth']) for r in pos),4),median=round(float(np.median(durations)),3),p95=round(float(np.percentile(durations,95)),3),max=round(max(durations),3)))
  for f in sorted({r['family'] for r in pos}):
   p=[r for r in pos if r['family']==f]
   print(f,len(p),*[sum(r[m]['text']==r['truth'] for r in p) for m in ('default','raw7','padded7','2x','3x','candidate')])

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('fixtures',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
 records=json.loads(Path(__file__).with_name('freeze.json').read_text())
 with a.out.open('w') as f:
  for r in records:
   path=a.fixtures/r['file'];assert hashlib.sha256(path.read_bytes()).hexdigest()==r['sha256']
   result=measure(path,r);f.write(json.dumps(result,ensure_ascii=False)+'\n');f.flush()
   print(r['file'],repr(r['truth']),*[repr(result[m]['text']) for m in ('default','raw7','padded7','2x','3x','candidate')],flush=True)
 summary([json.loads(line) for line in a.out.read_text().splitlines()])
