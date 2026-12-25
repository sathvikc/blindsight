"""Frozen experiment: capture one existing OCR pass, grade against source annotations."""
import argparse, hashlib, json
from pathlib import Path
from collections import defaultdict
from unittest.mock import patch
from bisect import bisect_right
import numpy as np
import cv2
from blindsight import extract
from blindsight.modules import tables as T

def iou(a,b):
 x=max(0,min(a[2],b[2])-max(a[0],b[0]));y=max(0,min(a[3],b[3])-max(a[1],b[1]))
 inter=x*y;return inter/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter)

def measure(path):
 records=[]
 original=T._cell_texts
 ocr=T.pytesseract.image_to_data
 def intercept(ctx,bbox,ys,xs,w,h):
  data=[]
  def capture(*args,**kwargs):
   result=ocr(*args,**kwargs);data.append(result);return result
  with patch.object(T.pytesseract,'image_to_data',capture):
   legacy=original(ctx,bbox,ys,xs,w,h)
  gray=ctx.gray
  binary=cv2.adaptiveThreshold(gray,255,cv2.ADAPTIVE_THRESH_MEAN_C,cv2.THRESH_BINARY_INV,15,10)
  hm=T._line_mask(binary,True);vm=T._line_mask(binary,False)
  fw,fh=ctx.pil.size
  cells=[]
  for r,(y0,y1) in enumerate(zip(ys,ys[1:])):
   for c,(x0,x1) in enumerate(zip(xs,xs[1:])):
    def horizontal(y):return float((hm[max(0,y-2):y+3,x0:x1+1]>0).any(axis=0).mean())
    def vertical(x):return float((vm[y0:y1+1,max(0,x-2):x+3]>0).any(axis=1).mean())
    sides=[horizontal(y0),vertical(x1),horizontal(y1),vertical(x0)]
    corners=all(hm[max(0,y-3):y+4,max(0,x-3):x+4].any() and vm[max(0,y-3):y+4,max(0,x-3):x+4].any() for y in (y0,y1) for x in (x0,x1))
    cells.append(dict(row=r,col=c,box=[x0*fw/w,y0*fh/h,x1*fw/w,y1*fh/h],work=[x0,y0,x1,y1],supported=min(sides)>=.95 and bool(corners),sides=sides,legacy=None if legacy is None else legacy[r][c],text=None if not data else [],words=[]))
  unassigned=[];crossing=0
  if data:
   d=data[0]; ox=int(bbox[0]/w*fw);oy=int(bbox[1]/h*fh)
   for i,s in enumerate(d['text']):
    s=s.strip()
    if not s or float(d['conf'][i])<0:continue
    x0=ox+int(d['left'][i]);y0=oy+int(d['top'][i]);x1=x0+int(d['width'][i]);y1=y0+int(d['height'][i])
    b=[x0*w/fw,y0*h/fh,x1*w/fw,y1*h/fh]
    r=bisect_right(ys,(b[1]+b[3])/2)-1;c=bisect_right(xs,(b[0]+b[2])/2)-1
    token=dict(text=s,box=[x0,y0,x1,y1])
    if not (0<=r<len(ys)-1 and 0<=c<len(xs)-1):
     unassigned.append(token);continue
    cell=cells[r*(len(xs)-1)+c];l,t,rr,bb=cell['work']; valid=(b[0]>=l+1 and b[1]>=t+1 and b[2]<=rr-1 and b[3]<=bb-1 and x1>x0 and y1>y0)
    if not valid:crossing+=1
    if valid and cell['supported']:
     cell['text'].append(s);cell['words'].append(token)
    else:unassigned.append(token)
   for cell in cells:cell['text']=' '.join(cell['text']) if cell['supported'] else None
  records.append(dict(cells=cells,unassigned=unassigned,crossing_or_near_edge=crossing,ocr_calls=len(data)))
  return legacy
 with patch.object(T,'_cell_texts',intercept): extract(str(path),modules=['tables'])
 return records

def grade(meta,records):
 cells=[c for r in records for c in r['cells']]
 pairs=sorted(((iou(t['box'],c['box']),ti,ci) for ti,t in enumerate(meta['truth']) for ci,c in enumerate(cells)),reverse=True)
 matches={};used=set()
 for overlap,ti,ci in pairs:
  if overlap<.75:break
  if ti not in matches and ci not in used:matches[ti]=ci;used.add(ci)
 selected=[]; counts=defaultdict(int)
 for ti,t in enumerate(meta['truth']):
  c=cells[matches[ti]] if ti in matches else None
  k='true' if t['closed'] else 'false';counts[k]+=1
  if c:
   counts[k+'_legacy']+=1
   if c['supported']:counts[k+'_candidate']+=1
  if t['closed'] and t['text']:
   counts['nonempty']+=1
   for key in ('legacy','text'):
    if c and c[key] is not None and ' '.join(c[key].split())==' '.join(t['text'].split()): counts[key+'_exact']+=1
  selected.append(dict(truth=t,match=c))
 counts['total_legacy_cells']=len(cells);counts['total_supported_cells']=sum(c['supported'] for c in cells)
 counts['native_unassigned']=sum(len(r['unassigned']) for r in records)
 counts['crossing_or_near_edge']=sum(r['crossing_or_near_edge'] for r in records)
 counts['ocr_calls']=sum(r['ocr_calls'] for r in records)
 return dict(file=meta['file'],family=meta['family'],kind=meta['kind'],negative=meta['negative'],counts=dict(counts),selected=selected,records=records)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('fixtures',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
 metas=json.loads(Path(__file__).with_name('freeze.json').read_text())
 with a.out.open('w') as f:
  for m in metas:
   path=a.fixtures/m['file'];assert hashlib.sha256(path.read_bytes()).hexdigest()==m['sha256']
   result=grade(m,measure(path));f.write(json.dumps(result)+'\n');f.flush();print(m['file'],result['counts'],flush=True)
