from pathlib import Path
from PIL import Image
import numpy as np, json,hashlib,subprocess,sys,random,statistics,time
P=Path(__file__).resolve().parent;I=P/'inputs';sha=lambda b:hashlib.sha256(b).hexdigest();rng=random.Random(3047)
for name,w,h in [('fragment',4096,976),('odd-fragment',4093,973)]:
 a=np.zeros((h,w,3),np.uint8);a[::2,::2]=(17,34,51);Image.fromarray(a).save(I/(name+'.png'))
Image.new('RGB',(4096,976),(17,34,51)).save(I/'dense.png')
cases=[('actual-govuk','govuk-default.png','#0f7a52',[[35,35],[39,39],[190,60],[0,0]]),('actual-uswds','uswds-0-0.png','#005ea2',[[40,570],[45,575],[115,580],[0,0]]),('dense','dense.png','#112233',[[4095,975],[0,0]]),('fragment','fragment.png','#112233',[[2*i,0]for i in range(32)]),('odd-fragment','odd-fragment.png','#112233',[[2*i,0]for i in range(32)])]
freeze=[{'id':id,'file':f,'sha256':sha((I/f).read_bytes()),'color':c,'points':p}for id,f,c,p in cases];(P/'combined-freeze.json').write_text(json.dumps(freeze,indent=2)+'\n')
# Actual installed end-to-end API call, same interpreter versions within each stack.
worker='''import blindsight,sys,json,time; p=sys.argv[1];c=sys.argv[2];points=json.loads(sys.argv[3]); a=time.perf_counter();r=blindsight.measure_color_connectivity(p,c,points=points);print(json.dumps({'ms':(time.perf_counter()-a)*1000,'output':r}))'''
oldcur,oldleg,newcur,newleg=map(lambda x:Path(x).absolute(),sys.argv[1:5]);rows=[]
for id,f,c,p in cases:
 for stack,old,new in [('current',oldcur,newcur),('legacy',oldleg,newleg)]:
  for visit in range(5):
   pair=[('old',old),('new',new)];rng.shuffle(pair)
   for variant,exe in pair:
    r=json.loads(subprocess.check_output([str(exe),'-I','-c',worker,str(I/f),c,json.dumps(p)],text=True));rows.append({'id':id,'stack':stack,'visit':visit,'variant':variant,**r})
  subset=[r for r in rows if r['id']==id and r['stack']==stack];assert all(r['output']==subset[0]['output']for r in subset),(id,stack)
  print(id,stack,*[f'{v} {statistics.median(x["ms"]for x in subset if x["variant"]==v):.2f}ms' for v in ('old','new')],flush=True)
 (P/'combined-results.json').write_text(json.dumps(rows,indent=2)+'\n')
