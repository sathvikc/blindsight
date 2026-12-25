import hashlib,json,time
from pathlib import Path
import numpy as np
from PIL import Image
from candidate import candidate,baseline
def score(out,case):
 slots=case['slots'];bars=out['bars'];ran=np.ptp([v for _,v in case['ticks']]) if case['ticks'] else 0
 if not slots:return dict(correct=0,total=0,emitted=len(bars),extra=len(bars),wrong=0,gross=0,missing=0,matched=[])
 available=set(range(len(slots)));remaining=set(range(len(bars)));match=[]
 poss=[]
 for i,s in enumerate(slots):
  center=s['center']
  nearest=min((abs(center-t['center']) for j,t in enumerate(slots) if i!=j),default=100)
  for j,b in enumerate(bars):
   delta=abs(b['center']-center)
   if delta<=max(3,.45*nearest):poss.append((delta,i,j))
 for _,i,j in sorted(poss):
  if i not in available or j not in remaining:continue
  available.remove(i);remaining.remove(j)
  s=slots[i];b=bars[j];e=abs(s['value']-b['value']);norm=e/ran
  match.append(dict(slot=i,bar=j,expected=s['value'],observed=b['value'],error=e,norm_error=norm,correct=bool(s['value']!=0 and norm<=.01),zero_slot=s['value']==0))
 return dict(correct=sum(x['correct'] for x in match),total=sum(s['value']!=0 for s in slots),emitted=len(bars),
   extra=len(remaining)+sum(x['zero_slot'] for x in match),wrong=sum(not x['correct'] and not x['zero_slot'] for x in match),gross=sum(x['norm_error']>.03 and not x['zero_slot'] for x in match),missing=sum(slots[i]['value']!=0 for i in available),matched=match)
for c in json.loads(Path('freeze.json').read_text())['cases']:
 p=Path(c['file']);assert hashlib.sha256(p.read_bytes()).hexdigest()==c['sha256']
 im=np.asarray(Image.open(p).convert('RGB'))
 results={}
 for name,func in [('candidate',candidate),('native',lambda *a:baseline(*a,native=True)),('cc',baseline)]:
  start=time.perf_counter();out=func(im,c['axis'],c['plot'],c['ticks']);duration=time.perf_counter()-start
  results[name]={'output':out,'score':score(out,c),'seconds':duration}
 print(json.dumps(dict(id=c['id'],family=c['family'],kind=c['kind'],results=results),separators=(',',':'),default=lambda x:x.item()),flush=True)
