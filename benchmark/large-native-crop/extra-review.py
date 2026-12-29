from pathlib import Path
import json,hashlib,subprocess,sys,random,struct,zlib
from PIL import Image
import numpy as np
from scipy import ndimage
P=Path(__file__).resolve().parent;O=P/'rasters';exe=Path(sys.argv[1]).absolute();F=json.loads((P/'extra-modes-freeze.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for x in F:assert sha(O/x['file'])==x['sha256']
def run(p):return json.loads(subprocess.check_output([str(exe),'-I',str(P/'feasibility.py'),json.dumps(p)],text=True))
def oracle(a,b,box):
 with Image.open(O/a) as x:A=np.array(x.crop(box).convert('RGB'))
 with Image.open(O/b) as x:B=np.array(x.crop(box).convert('RGB'))
 m=np.any(A!=B,axis=2);n=int(ndimage.label(m,np.ones((3,3)))[1]);return int(m.sum()),n
# Independently frozen secondary area endpoint (valid 9M exactly, small unchanged ROI).
for name,color in [('exact9m-a.png',(1,2,3)),('exact9m-b.png',(1,2,4))]:
 Image.new('RGB',(4000,2250),color).save(O/name)
(P/'exact-bound-freeze.json').write_text(json.dumps([{'file':n,'sha256':sha(O/n)} for n in ('exact9m-a.png','exact9m-b.png')])+'\n')
plans=[]
for mode in ('gray-key','palette-key','gray-alpha','gray1','gray-jpeg'):
 a=next(x['file'] for x in F if x['mode']==mode and x['side']=='a');b=next(x['file'] for x in F if x['mode']==mode and x['side']=='b')
 for box in ([10,10,250,150],[0,0,2000,2000]):
  expected=oracle(a,b,box)
  for repeat in range(3):plans.append({'case':mode,'method':'candidate','a':a,'b':b,'crop':box,'repeat':repeat,'expected':list(expected)})
random.Random(4451).shuffle(plans)
rows=[]
for plan in plans:
 r=run(plan);assert [r['result']['changed_pixels'],r['result']['components']]==plan['expected'],(plan,r)
 rows.append(r);print(plan['case'],plan['crop'],plan['repeat'],r['post']['VmHWM']/1024,flush=True)
(P/'extra-modes-results.json').write_text(json.dumps(rows,indent=2)+'\n')
controls=[
 {'case':'rgb16-rejected','a':'extra-rgb16-header.png','b':'extra-rgb16-header.png','crop':[0,0,1,1],'reason':'unsupported_sample_depth'},
 {'case':'webp-large-abstain','a':'extra-webp.webp','b':'extra-webp.webp','crop':[0,0,1,1],'reason':'unsupported_large_source_format'},
 {'case':'gif-large-abstain','a':'extra-gif.gif','b':'extra-gif.gif','crop':[0,0,1,1],'reason':'unsupported_large_source_format'},
 {'case':'out-of-range-box','a':'pure-retina-base.png','b':'pure-retina-text.png','crop':[0,0,3841,1],'reason':'error'},
 {'case':'one-source-overcap-other-dim','a':'area-over.png','b':'pure-retina-base.png','crop':[0,0,1,1],'reason':'different_dimensions'},
 {'case':'exact9m-source','a':'exact9m-a.png','b':'exact9m-b.png','crop':[0,0,1,1],'reason':None},
 {'case':'roi-one-over-limit','a':'exact9m-a.png','b':'exact9m-b.png','crop':[0,0,2000,2001],'reason':'crop_cap'}]
out=[]
for plan in controls:
 r=run({**plan,'method':'candidate'});v=r['result'];why=v.get('reason',v.get('status') if v.get('status')=='error' else None);assert why==plan['reason'],(plan,r)
 if plan['case']=='exact9m-source':assert v['changed_pixels']==1 and v['region']['original_width']==4000 and v['region']['original_height']==2250
 out.append(r);print('control',plan['case'],why,len(r['decoder_load_invocations']),flush=True)
(P/'extra-modes-results.json').write_text(json.dumps(rows,indent=2)+'\n');(P/'extra-controls-results.json').write_text(json.dumps(out,indent=2)+'\n')
