import json,sys,subprocess,os,hashlib
from pathlib import Path
from PIL import Image
import numpy as np,cv2,PIL,blindsight
from blindsight import find_occurrences,measure_viewport_overlap,compare_pixel_changes
root=Path(sys.argv[1]).resolve();dest=Path(sys.argv[2]);F=json.loads((root/'fixture-freeze.json').read_text());plans=[]
def p(n):return str(root/F[n]['path'])
def record(id,tool,a,b,**opts):plans.append({'id':id,'tool':tool,'a':p(a),'b':p(b),'options':opts})
for depth in (1,2,4,8):
 for kind in ['opaque','used','zero','unused','highbits','late']:
  a=f'd{depth}-{kind}';b=f'd{depth}-opaque'
  if a not in F:continue
  for rev in [False,True] if kind!='opaque' else [False]:
   x,y=(b,a) if rev else (a,b);suffix='reverse' if rev else 'forward'
   record(f'{depth}-{kind}-{suffix}-appearance','find_occurrences',x,y)
   record(f'{depth}-{kind}-{suffix}-viewport','measure_viewport_overlap',x,y)
   if kind in ['opaque','used','unused','highbits','late']:record(f'{depth}-{kind}-{suffix}-exact','find_occurrences',x,y,match_mode='exact')
for d in (2,4):
 record(f'{d}-outside-appearance','find_occurrences',f'd{d}-unique-query',f'd{d}-outside')
 record(f'{d}-outside-appearance-opaque','find_occurrences',f'd{d}-unique-query',f'd{d}-outside-opaque')
 record(f'{d}-outside-exact','find_occurrences',f'd{d}-unique-query',f'd{d}-outside',match_mode='exact')
 record(f'{d}-outside-viewport','measure_viewport_overlap',f'd{d}-outside',f'd{d}-outside-opaque')
 record(f'{d}-outside-pixel-roi','compare_pixel_changes',f'd{d}-outside',f'd{d}-outside-opaque',crop=[0,0,.1,.1])
functions={'find_occurrences':find_occurrences,'measure_viewport_overlap':measure_viewport_overlap,'compare_pixel_changes':compare_pixel_changes}
results=[]
for x in plans:
 try:r=functions[x['tool']](x['a'],x['b'],**x['options'])
 except Exception as ex:r={'exception':type(ex).__name__,'message':str(ex)}
 results.append({'id':x['id'],'api':r})
 print(x['id'],r.get('status'),r.get('reason'),r.get('count'),len(r.get('matches',[])),r.get('exception'),flush=True)
def args(x):
 a,b=x['a'],x['b'];tool=x['tool'];opts=x['options']
 if tool=='find_occurrences':
  q=[a,'--find-occurrences-in',b]+(['--occurrence-match-mode',opts['match_mode']] if 'match_mode' in opts else [])
 elif tool=='measure_viewport_overlap':q=[a,'--overlap-with',b]
 else:q=[a,'--compare-pixels-to',b]+(['--crop',*map(str,opts['crop'])] if 'crop' in opts else [])
 return q+['-f','json']
def mcp_args(x):
 keys={'find_occurrences':('query','reference'),'measure_viewport_overlap':('first','second'),'compare_pixel_changes':('first','second')}[x['tool']]
 return {keys[0]:x['a'],keys[1]:x['b'],**x['options'],'format':'json'}
# All affected and valid controls through actual public CLI + modern/strict/legacy.
selected=[(x,r) for x,r in zip(plans,results) if x['id'].startswith(('2-','4-','1-used','1-opaque','8-used','8-opaque','8-unused')) and 'late' not in x['id']]
for x,r in selected:
 p0=subprocess.run([sys.executable,'-I','-m','blindsight',*args(x)],capture_output=True,text=True,timeout=20)
 assert p0.returncode==0,(x,p0.stderr);c=json.loads(p0.stdout);assert c==r['api'],(x,c,r);r['cli']=c
for name,v,strict in [('modern','2025-06-18',False),('strict','2025-06-18',True),('legacy','2024-11-05',False)]:
 req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':v,'clientInfo':{'name':'gray-key-audit','version':'1'},'capabilities':{}}},{'jsonrpc':'2.0','method':'notifications/initialized'}]
 for i,(x,r) in enumerate(selected,start=2):req.append({'jsonrpc':'2.0','id':i,'method':'tools/call','params':{'name':x['tool'],'arguments':mcp_args(x)}})
 run=subprocess.run([sys.executable,'-I','-m','blindsight.mcp_server'],input=''.join(json.dumps(q)+'\n' for q in req),capture_output=True,text=True,timeout=90,env={**os.environ,'BLINDSIGHT_MCP_JSON_ONLY':'1' if strict else '0'},check=True)
 replies=[json.loads(l) for l in run.stdout.splitlines()]
 assert len(replies)==len(selected)+1
 for (x,r),reply in zip(selected,replies[1:]):
  result=reply['result'];assert not result['isError'],(x,result)
  actual=result.get('structuredContent') if name!='legacy' else None
  if actual is None:actual=json.loads(result['content'][0]['text'])
  assert actual==r['api'],(x,name,actual,r['api']);r[name]=actual
alpha={}
for name,f in F.items():
 path=root/f['path'];assert hashlib.sha256(path.read_bytes()).hexdigest()==f['sha256']
 with Image.open(path) as im:alpha[name]={'raw_sample_oracle':f['expected_alpha_zero'],'generic_rgba_zero':int(np.count_nonzero(np.asarray(im.convert('RGBA'))[:,:,3]==0)),'late':f['late']}
out={'versions':{'blindsight':blindsight.__version__,'Pillow':PIL.__version__,'numpy':np.__version__,'opencv':cv2.__version__},'alpha':alpha,'plans':plans,'results':results,'selected_transport_plans':len(selected)}
dest.write_text(json.dumps(out,indent=2).replace(str(root),'<fixture>')+'\n')
print('installed',out['versions'],'api',len(plans),'five transports',len(selected))
