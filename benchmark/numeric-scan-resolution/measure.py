import hashlib,json,re,time,os
from pathlib import Path
import cv2
import pytesseract
from PIL import Image
from blindsight import extract

cv2.setNumThreads(1)
m=json.load(open('freeze.json'))
assert all(hashlib.sha256(Path(f).read_bytes()).hexdigest()==h for f,h in m['raster_hashes'].items())
assert hashlib.sha256(Path('state-annual-1969.pdf').read_bytes()).hexdigest()==m['pdf_sha256']
W,H=m['master_size']

def norm(box):
 return [box[0]/W,box[1]/H,box[2]/W,box[3]/H]

def score(expected,tokens):
 if not tokens: return 'missing'
 if expected=='-':return 'exact-dash' if tokens==['-'] else 'wrong-or-fragment'
 digits=expected.replace(' ','')
 if all(re.fullmatch('[0-9]+',t) for t in tokens) and ''.join(tokens)==digits:
  return 'exact-single' if len(tokens)==1 else 'exact-grouped'
 return 'wrong-or-fragment'

def selected(words,box):
 a,b,c,d=norm(box)
 choose=sorted((w for w in words if a<=w['cx']<c and b<=w['cy']<d),key=lambda w:w['cx'])
 return [w['text'] for w in choose]

def whole(query, limit):
 t=time.monotonic();data=extract(query,modules=['ocr'],ocr_word_limit=limit).get('ocr');delta=time.monotonic()-t
 assert data.available, data.note
 d=data.data;ws=d['word_boxes'];rows=[]
 for target in m['numeric_targets']:
  tokens=selected(ws,target['box']);rows.append({**target,'tokens':tokens,'state':score(target['printed'],tokens)})
 return dict(method='full-'+str(limit),elapsed_s=delta,word_count=d['word_count'],word_boxes_count=d['word_boxes_count'],word_boxes_truncated=d['word_boxes_truncated'],ocr_pass=d['pass'],confidence=d['confidence'],text_sha256=hashlib.sha256(d['text'].encode()).hexdigest(),rows=rows,negative=[selected(ws,b) for b in m['negative_boxes']])

def cropped(query,psm):
 start=time.monotonic();rows=[];neg=[]
 with Image.open(query) as im:
  w,h=im.size
  def read(box):
   coords=norm(box)
   if psm:
    actual=tuple(round(v*s) for v,s in zip(coords,(w,h,w,h)))
    return pytesseract.image_to_string(im.crop(actual),config='--psm 7',timeout=10).split()
   d=extract(query,modules=['ocr'],crop=coords).get('ocr')
   return d.data['text'].split() if d.available else []
  for target in m['numeric_targets']:
   tokens=read(target['box']);rows.append({**target,'tokens':tokens,'state':score(target['printed'],tokens)})
  for box in m['negative_boxes']:neg.append(read(box))
 return dict(method='manual-cell-psm7' if psm else 'manual-cell-current',elapsed_s=time.monotonic()-start,rows=rows,negative=neg)

results=[]
for query in m['raster_hashes']:
 methods=[]
 for limit in (80,2000):
  methods.append(whole(query,limit));print(query,methods[-1]['method'],flush=True)
 for psm in (False,True):
  methods.append(cropped(query,psm));print(query,methods[-1]['method'],flush=True)
 results.append(dict(image=query,methods=methods))
 Path('results.json').write_text(json.dumps(results,indent=2)+'\n')
