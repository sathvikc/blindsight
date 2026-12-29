"""Actual installed explicit-language error/status, old defaults, source and schema controls."""
from pathlib import Path
import base64,json,sys,os,subprocess,hashlib,threading,http.server,contextlib
import blindsight
P=Path(__file__).resolve().parent;root=P.parent;exe=Path(sys.executable).parent
old=Path(sys.argv[1]).absolute();base=len(sys.argv)>2 and sys.argv[2]=='base'
assert blindsight.__version__=='0.43.0'
modes=[('2025-06-18',0),('2025-06-18',1),('2024-11-05',0)]
def requests(env_dir,tool,args,protocol,strict,env=None,ping=False):
 req=[{'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':protocol,'clientInfo':{'name':'language-controls','version':'1'},'capabilities':{}}},{'jsonrpc':'2.0','method':'notifications/initialized'}]
 if tool is None:req.append({'jsonrpc':'2.0','id':2,'method':'tools/list'})
 else:req.append({'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':tool,'arguments':args}})
 if ping:req.append({'jsonrpc':'2.0','id':3,'method':'ping'})
 rs=[json.loads(l) for l in subprocess.check_output([str(env_dir/'blindsight-mcp')],input=''.join(json.dumps(x)+'\n' for x in req),text=True,env=dict(env or os.environ,BLINDSIGHT_MCP_JSON_ONLY=str(strict))).splitlines()]
 if ping:assert rs[-1]['result']=={};return rs[-2]['result']
 return rs[-1]['result']
def unpack(r,protocol):
 assert not r['isError'],r;v=json.loads(r['content'][0]['text'])
 if protocol=='2025-06-18':assert r['structuredContent']==v
 else:assert 'structuredContent' not in r
 return v
def cli(path,q,lang,env=None,mode='batch'):
 args=[str(exe/'blindsight'),str(path),'-f','json']
 args+=['--locate-texts',json.dumps(q,ensure_ascii=False)] if mode=='batch' else ['--locate-text',q[0]]
 if lang is not None:args+=['--ocr-language',lang]
 return json.loads(subprocess.check_output(args,text=True,env=env))
def normalize(v):
 if isinstance(v,dict):return {k:normalize(x) for k,x in v.items()}
 if isinstance(v,list):return [normalize(x) for x in v]
 if isinstance(v,str):return v.replace(str(root)+'/', '')
 return v
def unavailable(v,lang):
 assert all(r['status']=='ocr_unavailable' and r['ocr_language']==lang and 'observed_match_count' not in r and not r['matches'] for r in v['results'])
@contextlib.contextmanager
def prefix(path):
 old=os.environ.get('TESSDATA_PREFIX');os.environ['TESSDATA_PREFIX']=str(path)
 try:yield
 finally:
  if old is None:os.environ.pop('TESSDATA_PREFIX',None)
  else:os.environ['TESSDATA_PREFIX']=old
def tools_parity():
 records=[]
 for protocol,strict in modes:
  a=requests(old.parent,None,{},protocol,strict)['tools'];b=requests(exe,None,{},protocol,strict)['tools']
  assert len(a)==len(b)==18
  for x,y in zip(a,b):
   assert x['name']==y['name']
   name=x['name']
   if name in {'locate_text','locate_text_batch'}:
    assert y['inputSchema']['properties'].pop('ocr_language')['type']=='string'
    if strict:
     schema=y['outputSchema'] if name=='locate_text' else y['outputSchema']['properties']['results']['items']
     assert schema['properties'].pop('ocr_language')['type']=='string'
   assert x==y,(name,protocol,strict)
  records.append({'protocol':protocol,'strict':bool(strict),'same_16_other_tools':True,'language_additive_only_two_tools':True})
 return records
tool_receipts=tools_parity()
p=root/'blindsight/examples/ocr-engine-order/staggered-columns.png';q=['PART ONE','Start here']
rows=[]
if base:
 lang='eng+tel';v=blindsight.locate_text_batch(p,q,ocr_language=lang)
 unavailable(v,lang);assert cli(p,q,lang)==v
 for proto,strict in modes:assert unpack(requests(exe,'locate_text_batch',{'source':str(p),'queries':q,'ocr_language':lang,'format':'json'},proto,strict),proto)==v
 rows.append({'id':'base-missing-reader','result':normalize(v),'all_five_exact':True})
 (P/'installed-base-controls.json').write_text(json.dumps({'tools':tool_receipts,'results':rows},indent=2,ensure_ascii=False)+'\n')
 print('base explicit missing reader exact, schemas additive-only',flush=True)
 sys.exit(0)
bad=P/'bad-tessdata';env=dict(os.environ,TESSDATA_PREFIX=str(bad))
for l in ('missing','eng+missing','missing+eng','broken','eng+broken','broken+eng'):
 with prefix(bad):v=blindsight.locate_text_batch(p,q,ocr_language=l)
 unavailable(v,l);assert all('could not verify' in r['reason'] and str(bad) not in r['reason'] for r in v['results'])
 assert cli(p,q,l,env)==v
 for proto,strict in modes:assert unpack(requests(exe,'locate_text_batch',{'source':str(p),'queries':q,'ocr_language':l,'format':'json'},proto,strict,env),proto)==v
 rows.append({'id':l,'result':normalize(v),'all_five_exact':True})
 print(l,'actual missing/corrupt unavailable all five',flush=True)
# Actual old default with unchanged engine selection and result shape.
script='import json,sys,blindsight;p,q=sys.argv[1:];print(json.dumps(blindsight.locate_text_batch(p,json.loads(q))))'
f={c['id']:c for c in json.loads((P/'freeze.json').read_text())}
for id in ('english','cms-hin','cms-ara','irs-spa'):
 c=f[id];path=root/c['relative_path'];queries=[t['query'] for t in c['targets']]
 a=json.loads(subprocess.check_output([str(old),'-I','-c',script,str(path),json.dumps(queries)],text=True))
 b=blindsight.locate_text_batch(path,queries);assert a==b and all('ocr_language' not in x for x in b['results'])
 rows.append({'id':'old-default-'+id,'exact':True,'result':normalize(b)})
 print(id,'old default exact',flush=True)
# Valid explicit source through real loopback, invalid language and unsupported
# generic tool must not resolve a URL. Successful unavailable still reads the
# image metadata; no statement that preflight prevents source access.
p=root/f['cms-tel']['relative_path'];q=['మీకు లేదా ఎవరైనా','సమాచారం'];lang='tel+eng';b=p.read_bytes()
expected=blindsight.locate_text_batch(p,q,ocr_language=lang)
visits=[]
class Handler(http.server.BaseHTTPRequestHandler):
 def do_GET(self):
  visits.append(self.path);self.send_response(200);self.send_header('Content-Type','image/png');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def log_message(self,*args):pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler);t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
url=f'http://127.0.0.1:{server.server_port}/image';local_env=dict(os.environ,NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost')
try:
 for proto,strict in modes:
  before=len(visits)
  a=unpack(requests(exe,'locate_text_batch',{'source':url,'queries':q,'ocr_language':lang,'format':'json'},proto,strict,local_env),proto)
  assert a=={'results':[{**x,'source':url} for x in expected['results']]} and len(visits)==before+1
  for tool,args in [('locate_text_batch',{'source':url,'queries':q,'ocr_language':'eng+eng','format':'json'}),('describe_image',{'source':url,'ocr_language':'tel','format':'json'}),('read_text',{'source':url,'ocr_language':'tel'})]:
   r=requests(exe,tool,args,proto,strict,local_env,ping=True);assert r['isError'] and len(visits)==before+1
finally:server.shutdown();server.server_close();t.join()
assert len(visits)==3
for s,label in [('data:image/png;base64,'+base64.b64encode(b).decode(),'<data URI>'),(base64.b64encode(b).decode(),'<base64 image>')]:
 a=unpack(requests(exe,'locate_text_batch',{'source':s,'queries':q,'ocr_language':lang,'format':'json'},'2025-06-18',0),'2025-06-18')
 assert a=={'results':[{**x,'source':label} for x in expected['results']]}
# Actual explicit cropped source metadata and result from all transports.
crop=[0,0,1,1];v=blindsight.locate_text_batch(p,q,ocr_language=lang,crop=crop)
assert all('region' in x for x in v['results'])
for proto,strict in modes:
 assert unpack(requests(exe,'locate_text_batch',{'source':str(p),'queries':q,'ocr_language':lang,'crop':crop,'format':'json'},proto,strict),proto)==v
(P/'installed-controls-results.json').write_text(json.dumps({'tools':tool_receipts,'results':rows,'valid_loopback_one_fetch_each_three_protocols':True,'invalid_and_generic_unsupported_before_fetch_and_ping':True,'inline_data_and_bare_exact':True,'crop_three_protocols_exact':True,'crop_result':normalize(v)},indent=2,ensure_ascii=False)+'\n')
print('old defaults, tools, loopback, unsupported scope, inline and crop exact',flush=True)
