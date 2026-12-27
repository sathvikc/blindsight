"""Audit installed model-facing outputs using the frozen invented fixtures only."""
from __future__ import annotations
import base64, hashlib, json, os, re, subprocess, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from PIL import Image, ImageOps
import PIL, numpy, cv2
from blindsight import extract, locate_image, compare_images, find_occurrences, measure_viewport_overlap, measure_color_regions, __version__
from jsonschema import validate

HERE=Path(__file__).resolve().parent
ROOT=Path(sys.argv[1]).resolve()
OUT=Path(sys.argv[2]).resolve()
F=json.loads((HERE/'frozen.json').read_text())
paths={k:v['file'] for k,v in F['paths'].items()}
CLI=Path(sys.executable).with_name('blindsight')
SERVER=Path(sys.executable).with_name('blindsight-mcp')
for k,v in F['paths'].items():assert hashlib.sha256((ROOT/v['file']).read_bytes()).hexdigest()==v['sha256'],k
os.chdir(ROOT)
TMP=ROOT/F['temp_marker'];TMP.mkdir(exist_ok=True)
env={**os.environ,'TMPDIR':str(TMP),'NO_PROXY':'127.0.0.1','OMP_THREAD_LIMIT':'1'}
records=[]
markers=F['path_markers']+F['metadata_markers']+[F['url_marker'],F['temp_marker'],F['visible_marker']]
def norm(s):
 # Keep synthetic canaries and neutral labels, not actual workspace paths,
 # ephemeral loopback port or generated scratch basenames.
 return re.sub(r'blindsight-(?:crop-)?[a-z0-9_]{8}\.(?:img|png)', 'blindsight-<generated-file>',s.replace(str(ROOT),'<test-root>').replace(str(ROOT).replace('\\','\\\\'),'<test-root>').replace('127.0.0.1:'+str(port),'127.0.0.1:<port>'))
def record(name,val,*,error=False,success_obj=None):
 raw=val if isinstance(val,str) else json.dumps(val,sort_keys=True,ensure_ascii=True,separators=(',',':'))
 normalized=norm(raw)
 r={'name':name,'error':error,'canaries':[x for x in markers if x in raw],'bytes':len(raw.encode()),'normalized_sha256':hashlib.sha256(normalized.encode()).hexdigest()}
 if error:r['actual_error']=normalized
 if isinstance(val,dict):
  r['keys']=sorted(val)
 if success_obj is None and isinstance(val,dict):success_obj=val
 if isinstance(success_obj,dict):
  for k in ('source','source_orientation','region','status','coordinate_frame'):
   if k in success_obj:r[k]=json.loads(norm(json.dumps(success_obj[k],ensure_ascii=True)))
  if 'modules' in success_obj:
   r['module_names']=list(success_obj['modules'])
   ex=success_obj['modules'].get('exif')
   if ex is not None:r['exif']=ex
   o=success_obj['modules'].get('ocr')
   if o and o['available']:r['ocr_text']=o['data']['text']
   c=success_obj['modules'].get('codes')
   if c and c['available']:r['codes']=c['data']
 if isinstance(val,str) and not error:
  src=next((x for x in val.splitlines() if x.startswith('source:')),None)
  if src:r['source_line']=norm(src)
  omitted=next((x for x in val.splitlines() if x.startswith('omitted complete sections')),None)
  if omitted:r['omission_notice']=omitted
  r['exif_section']='[EXIF]' in val
 records.append(r)
 return r

class Handler(BaseHTTPRequestHandler):
 def do_GET(self):
  self.send_response(200);self.send_header('Content-Type','image/jpeg')
  self.send_header('Content-Length',str(len(image_bytes)));self.end_headers();self.wfile.write(image_bytes)
 def log_message(self,*args):pass
image_bytes=Path(paths['jpeg-tagged']).read_bytes()
http=ThreadingHTTPServer(('127.0.0.1',0),Handler);port=http.server_address[1]
threading.Thread(target=http.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{port}/image.jpg?token={F["url_marker"]}'
b64=base64.b64encode(image_bytes).decode()
uri='data:image/jpeg;base64,'+b64
bad=Path(paths['invalid']).read_bytes()
baduri='data:image/png;base64,'+base64.b64encode(bad).decode()
badbare=base64.b64encode(bad*4).decode()
path=paths['jpeg-tagged'];plain=paths['jpeg-untagged'];png=paths['png-tagged']
def descriptor_cases(tag,path):
 for name,mods in [('default',None),('stats-colors',['stats','colors']),('exif',['exif']),('ocr',['ocr'])]:
  d=extract(path,modules=mods);j=d.to_json();record(f'python-{tag}-{name}-json',j);record(f'python-{tag}-{name}-text',d.to_text())
  args=[str(CLI),path]+([] if mods is None else ['-m',','.join(mods)])
  c=json.loads(subprocess.check_output(args+['-f','json'],env=env));assert c==j
  t=subprocess.check_output(args,env=env,text=True).rstrip('\n');assert t==d.to_text()
  record(f'cli-{tag}-{name}-json',c);record(f'cli-{tag}-{name}-text',t)
descriptor_cases('jpeg',path);descriptor_cases('png',png)
d=extract(path)
# The current object supports changing the display label, not stripping evidence.
d.source='image';record('python-label-only-json',d.to_json());record('python-label-only-text',d.to_text())
for budget in (400,800,1200):
 try:
  a=extract(path).to_text(max_chars=budget);record(f'python-budget-{budget}',a)
  t=subprocess.check_output([str(CLI),path,'--max-chars',str(budget)],env=env,text=True).rstrip('\n');assert t==a;record(f'cli-budget-{budget}',t)
 except ValueError as e:record(f'python-budget-{budget}-error',str(e),error=True)

# Explicit proxy for this ordinary opaque still JPEG; no hidden metadata copied.
with Image.open(path) as src:
 exif=src.getexif();gps=exif.get_ifd(34853)
 assert gps and len(gps)>=4
 raw_exif={'direct_tags':sorted(exif.keys()),'gps_tags':sorted(gps.keys()),'orientation':exif[274],
           'device':exif[271]+' '+exif[272],'date_value':str(exif[306]),'gps_coordinate_components':[str(x) for x in gps[2]]+[str(x) for x in gps[4]]}
 shown=ImageOps.exif_transpose(src).convert('RGB')
 proxy=Image.frombytes('RGB',shown.size,shown.tobytes());proxy.save('image.png')
with Image.open('image.png') as p:
 assert not p.getexif() and p.info=={} and p.tobytes()==shown.tobytes()
 source_proxy={'size':list(p.size),'sha256':hashlib.sha256(Path('image.png').read_bytes()).hexdigest(),'rgb_sha256':hashlib.sha256(p.tobytes()).hexdigest(),'info_empty':not p.info,'exif_empty':not p.getexif()}
original=extract(path,modules=['stats','colors'],coordinate_frame='display').to_json()
safe=extract('image.png',modules=['stats','colors'])
assert safe.get('stats').data==original['modules']['stats']['data'] and safe.get('colors').data==original['modules']['colors']['data']
record('python-proxy-selected-json',safe.to_json());record('python-proxy-selected-text',safe.to_text())
record('python-proxy-whitelist-stats',safe.get('stats').data)
# Visible pixels are not anonymized: OCR and codes can still read intentionally present content.
record('python-proxy-ocr',extract('image.png',modules=['ocr']).to_json())
record('python-public-qr-codes',extract(paths['qr-tagged'],modules=['codes']).to_json())
# Pairwise successes/abstentions have geometric evidence, not source labels.
with Image.open(plain) as i:i.crop((360,0,720,480)).save('query.png')
for k,fun,args in [('locate',locate_image,('query.png',path)),('compare',compare_images,(path,plain)),('occurrences',find_occurrences,('query.png',path)),('viewport',measure_viewport_overlap,(path,plain)),('color',measure_color_regions,(path,'#ffffff'))]:
 record('python-'+k,fun(*args))

def calls():
 for source_name,source in [('path',path),('data-uri',uri),('base64',b64),('url',url),('proxy','image.png')]:
  for mode,mods in [('default',None),('selected',['stats','colors']),('exif',['exif'])]:
   a={'source':source}
   if mods is not None:a['modules']=mods
   yield f'{source_name}-{mode}','describe_image',a
  yield f'{source_name}-crop','inspect_region',{'source':source,'x0':0.2,'y0':0.2,'x1':0.8,'y1':0.8,'modules':['stats','exif']}
 for source_name,source in [('path',path),('data-uri',uri),('base64',b64),('url',url),('proxy','image.png')]:
  yield f'{source_name}-read','read_text',{'source':source}
 for kind,source in [('bad-uri',baduri),('bad-bare',badbare),('bad-local',paths['invalid'])]:
  yield f'{kind}-describe','describe_image',{'source':source,'modules':['stats']}
  yield f'{kind}-crop','inspect_region',{'source':source,'x0':0,'y0':0,'x1':1,'y1':1,'modules':['stats']}
  yield f'{kind}-read','read_text',{'source':source}
 yield 'path-budget-400','describe_image',{'source':path,'max_chars':400}
 yield 'pair-locate','locate_image',{'query':'query.png','reference':path}
 yield 'pair-compare','compare_images',{'query':path,'reference':plain}
 yield 'pair-occurrences','find_occurrences',{'query':'query.png','reference':path}
 yield 'pair-viewport','measure_viewport_overlap',{'first':path,'second':plain}
 yield 'color','measure_color_regions',{'source':path,'color':'#ffffff'}
def run_server(name,version,strict,fmt):
 selected=[];m=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':version,'capabilities':{},'clientInfo':{'name':'synthetic-audit','version':'1'}}},{'jsonrpc':'2.0','id':2,'method':'tools/list','params':{}}]
 for label,tool,args in calls():
  if tool=='read_text':
   # One text read comparison per protocol, not duplicated for both formats.
   if fmt=='json' and not strict:continue
  elif 'max_chars' in args:
   if fmt=='json':continue
  else:args={**args,'format':fmt}
  selected.append((label,tool,args));m.append({'jsonrpc':'2.0','id':len(m)+1,'method':'tools/call','params':{'name':tool,'arguments':args}})
 e={**env,'BLINDSIGHT_MCP_JSON_ONLY':'1' if strict else '0'}
 p=subprocess.run([str(SERVER)],input=''.join(json.dumps(x)+'\n' for x in m),capture_output=True,text=True,env=e,check=True)
 lines=[json.loads(l) for l in p.stdout.splitlines()]
 assert len(lines)==len(m)
 schemas={row['name']:row.get('outputSchema') for row in lines[1]['result']['tools']}
 for (label,tool,args),reply in zip(selected,lines[2:]):
  res=reply['result'];t=res['content'][0]['text'];data=None
  if res['isError']:assert 'structuredContent' not in res
  elif tool!='read_text' and fmt=='json':
   data=json.loads(t)
   if version=='2025-06-18':
    assert res['structuredContent']==data
    if strict:validate(data,schemas[tool])
   else:assert 'structuredContent' not in res
   record('mcp-'+name+'-'+label+'-json-object',data)
  record('mcp-'+name+'-'+label+'-wire-text',t,error=res['isError'],success_obj=data)
  # Record the returned tool result itself, never the raw image arguments.
  if 'structuredContent' in res:record('mcp-'+name+'-'+label+'-structured',res['structuredContent'])
try:
 run_server('modern-text','2025-06-18',False,'text')
 run_server('modern-json','2025-06-18',False,'json')
 run_server('strict-json','2025-06-18',True,'json')
 run_server('older-json','2025-03-26',False,'json')
finally:http.shutdown();http.server_close()
assert not list(TMP.iterdir()),'MCP scratch files left behind'
OUT.write_text(json.dumps({'version':__version__,'versions':{'Pillow':PIL.__version__,'numpy':numpy.__version__,'OpenCV':cv2.__version__},
 'source_exif':raw_exif,'proxy':source_proxy,'temporary_files_remaining':[],'records':records},indent=2,ensure_ascii=True)+'\n')
print(len(records),'records; scratch files cleaned; all JSON/text and schema checks passed')
