from pathlib import Path
import subprocess,sys,json,random,statistics,hashlib
from collections import Counter
import numpy as np,cv2
from PIL import Image
P=Path(__file__).resolve().parent;F=json.loads((P/'freeze.json').read_text());base=Path(sys.argv[1]).absolute();ocr=Path(sys.argv[2]).absolute()
def run(id,mode,mixed=False):
 exe=base if mode=='base' else ocr;args=[str(exe),'-I',str(P/'worker.py'),id,mode]+(['mixed'] if mixed else [])
 return json.loads(subprocess.check_output(args,text=True))
jobs=[(s['id'],m,k) for s in F['sources'] for m in ('base','normal','skip-cell-reader') for k in range(3)]
random.Random(4501).shuffle(jobs);rows=[]
for id,mode,repeat in jobs:
 x=run(id,mode);rows.append({**x,'repeat':repeat});print(id,mode,repeat,x['geometry']['count'],len(x['reader_wrapper_calls']),round(x['wall_ms'],1),flush=True)
(P/'results.json').write_text(json.dumps(rows,indent=2)+'\n')
def iou(a,b):
 w=max(0,min(a[2],b[2])-max(a[0],b[0]));h=max(0,min(a[3],b[3])-max(a[1],b[1]));inter=w*h
 return inter/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter) if inter else 0
def segments(mask):
 v=np.flatnonzero(mask)
 if not v.size:return []
 chunks=np.split(v,np.flatnonzero(np.diff(v)>2)+1);return [int((x[0]+x[-1])//2) for x in chunks]
def projection(path):
 with Image.open(path) as im:g=np.asarray(im.convert('L'))
 _,b=cv2.threshold(g,0,255,cv2.THRESH_BINARY_INV+cv2.THRESH_OTSU);h,w=b.shape
 ys=segments((b>0).sum(axis=1)>=.6*w);xs=segments((b>0).sum(axis=0)>=.6*h)
 if len(ys)<3 or len(xs)<3:return []
 return [{'rows':len(ys)-1,'cols':len(xs)-1,'bbox':[xs[0]/w,ys[0]/h,(xs[-1]+1)/w,(ys[-1]+1)/h]}]
scores=[]
for s in F['sources']:
 id=s['id'];a=[r for r in rows if r['id']==id];assert len(a)==9
 # Existing geometry must be identical in every reader condition, including negative detections.
 g=a[0]['geometry'];assert all(x['geometry']==g for x in a),(id,a)
 assert all(not x['reader_wrapper_calls'] and not x['tesseract_process_calls'] for x in a if x['mode'] in ('base','skip-cell-reader'))
 normal=[x for x in a if x['mode']=='normal'];assert all(len(x['table_cell_calls'])==g['count'] for x in normal)
 score=dict(id=id,family=s['family'],category=s['category'],geometry=g,projection=projection(P/'rasters'/s['raster']),measure={})
 if 'oracle' in s:
  w,h=s['size'];box=s['oracle']['grid_box'];truth=[box[0]/w,box[1]/h,box[2]/w,box[3]/h]
  score['truth']={'rows':s['oracle']['rows'],'cols':s['oracle']['cols'],'box':truth}
  def assess(c):
   return [{'rows':z['rows'],'cols':z['cols'],'iou':iou(z['bbox'],truth),'row_col_match':(z['rows'],z['cols'])==(s['oracle']['rows'],s['oracle']['cols'])} for z in c]
  score['existing_geometry_assessment']=assess(g['tables']);score['projection_assessment']=assess(score['projection'])
  score['qualified']=s['category'] in ('ruled','separated') and len(g['tables'])==1 and all(z['row_col_match'] and z['iou']>=.9 for z in score['existing_geometry_assessment'])
 for mode in ('base','normal','skip-cell-reader'):
  sub=[x for x in a if x['mode']==mode]
  score['measure'][mode]={'reader_calls':[len(x['reader_wrapper_calls']) for x in sub],'tesseract_reads':[sum(c['kind']=='read' for c in x['tesseract_process_calls']) for x in sub],'tesseract_version':[sum(c['kind']=='version' for c in x['tesseract_process_calls']) for x in sub],'median_ms':statistics.median(x['wall_ms'] for x in sub),'range_ms':[min(x['wall_ms'] for x in sub),max(x['wall_ms'] for x in sub)],'json_bytes':[x['json_bytes'] for x in sub],'text_bytes':[x['text_bytes'] for x in sub],'render_says_missing_or_failed':sub[0]['text_reports_unavailable']}
 scores.append(score)
(P/'summary.json').write_text(json.dumps(scores,indent=2)+'\n')
# Predeclared mixed process controls: NASA, NLM bordered, MDN spending and actual borderless.
mixed=[]
for id in ('nasa-planets','nlm-1','mdn-spending','mdn-borderless'):
 a=run(id,'normal',True);b=run(id,'skip-cell-reader',True)
 mixed.extend([a,b]);print('mixed',id,'general exact',a['general_ocr_sha256']==b['general_ocr_sha256'],'table geometry exact',a['geometry']==b['geometry'],flush=True)
(P/'mixed-results.json').write_text(json.dumps(mixed,indent=2)+'\n')
print('done',len(rows),len(mixed),'qualified',[x['id'] for x in scores if x.get('qualified')])
